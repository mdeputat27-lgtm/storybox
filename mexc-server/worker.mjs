// MEXC copier — сервер (Node), та сама логіка, що й у Cloudflare Worker v6 (закриття лімітками)
//
// Основний акаунт (ф'ючерси) — лише джерело сигналів. Усі угоди — на СПОТІ другого акаунта.
//   • Кожен новий вхід LONG на основному (відкриття або докупівля) → окрема лімітка на купівлю
//     на ENTRY_PCT нижче ціни, на випадкову суму USD_MIN…USD_MAX з круглою кількістю монет.
//   • Після купівлі — 4 лімітки на продаж: +5 / +10 / +15 / +20 % по 25 %.
//   • Основний частково закрив → закривається ОДИН вхід (спершу невиконана лімітка, інакше найстаріший).
//     Основний закрив усе → закриваються всі входи цієї монети.
//   • Форс-стоп: ціна −20 % від середнього входу монети → закриваються всі її входи.
//   • Закриття — НЕ по ринку, а ЛІМІТКОЮ по поточній ціні покупця (bid). Якщо за 20 с не виконалась —
//     переставляю по новій ціні, доки не продасться.
//   • SHORT основного ігнорується. Якщо на 2-му акаунті щось скасовано вручну — повторно не купую;
//     купівля лише за новим входом основного.
//   • До MAX_ORDERS ордерів (входів) одночасно на всі монети.
//
// Змінні (необов'язкові): USD_MIN=120, USD_MAX=170, MAX_ORDERS=3, ENTRY_PCT=-1.7
// Секрети: MAIN_KEY / MAIN_SECRET, COPY_KEY / COPY_SECRET, BOT_TOKEN, ACCESS_KEY, LIVE="1" (бойовий режим).
// Прив'язка KV: PHOTOS → tg-photos. Тригер: Cron "* * * * *".

const BASE = "https://api.mexc.com";
const RUN_MS = 50_000;
const POLL_MS = 10_000;
const ERR_COOLDOWN_MS = 10 * 60_000;
const KV_STATE = "mexc:spot6";
const TP = [
  { pct: 5, part: 1 / 4 },  // частка від того, що лишилось → по 25 % від покупки на кожному рівні
  { pct: 10, part: 1 / 3 },
  { pct: 15, part: 1 / 2 },
  { pct: 20, part: 1 },
];
const STOP_PCT = -20; // форс-стоп: ціна −20 % від середнього входу → скасувати лімітки, продати все
const EXIT_REPRICE_MS = 20_000; // лімітка закриття не виконалась за 20 с → переставити по новій ціні

const num = (v, d) => (v !== undefined && v !== "" && Number.isFinite(Number(v)) ? Number(v) : d);
const cfg = (env) => ({
  usdMin: Number(env.USD_MIN) || 120,
  usdMax: Number(env.USD_MAX) || 170,
  max: Number(env.MAX_ORDERS) || 3,
  entryPct: env.ENTRY_PCT !== undefined && env.ENTRY_PCT !== "" ? Number(env.ENTRY_PCT) : -1.7, // лімітка на купівлю нижче ціни
  delayMs: (env.DELAY_SEC !== undefined && env.DELAY_SEC !== "" ? Number(env.DELAY_SEC) : 0) * 1000,
  reserve: env.RESERVE_USD !== undefined && env.RESERVE_USD !== "" ? Number(env.RESERVE_USD) : 100, // after a buy at least this much USDT stays free
  perCoin: Number(env.MAX_PER_COIN) || 0, // 0 = no per-coin limit
  stopPct: Number(env.STOP_PCT) || STOP_PCT,
  skip: String(env.SKIP_COINS || "").toUpperCase().split(/[\s,]+/).filter(Boolean), // coins never copied
  banAfter: num(env.BAN_AFTER, 2), // N closes in a row at a loss → coin paused for BAN_DAYS (0 = off)
  banDays: num(env.BAN_DAYS, 7),
  dayLoss: num(env.DAY_LOSS_USD, 30), // realised loss today (Kyiv time) ≥ this → no new entries until tomorrow (0 = off)
  breakeven: num(env.BREAKEVEN, 1) === 1, // after the first take-profit the rest of the lot is sold if price comes back to the entry
});

// ---------- helpers ----------
const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const esc = (s) => String(s ?? "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
const isLive = (env) => String(env.LIVE || "") === "1";
const testTag = (env) => (isLive(env) ? "" : "🧪 ТЕСТ — ");
const coin = (k) => k.split("_")[0];
const floorTo = (v, d) => { const m = 10 ** d; return Math.floor(v * m + 1e-9) / m; };
const roundTo = (v, d) => Number(v.toFixed(d));
const fmt = (v) => String(Number(v.toPrecision(6)));

const keyCache = new Map();
async function hmacHex(secret, msg) {
  let k = keyCache.get(secret);
  if (!k) {
    k = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    keyCache.set(secret, k);
  }
  return hex(await crypto.subtle.sign("HMAC", k, enc.encode(msg)));
}

// Futures private REST (main account). Signature = HMAC_SHA256(secret, apiKey + timestamp + params).
async function futures(env, path, params = {}) {
  const t = String(Date.now());
  const qs = Object.keys(params).sort().map((k) => `${k}=${encodeURIComponent(params[k])}`).join("&");
  const sig = await hmacHex(env.MAIN_SECRET, env.MAIN_KEY + t + qs);
  const r = await fetch(BASE + path + (qs ? "?" + qs : ""), {
    headers: { ApiKey: env.MAIN_KEY, "Request-Time": t, Signature: sig, "Content-Type": "application/json", "Recv-Window": "30" },
  });
  const txt = await r.text();
  let j;
  try { j = JSON.parse(txt); } catch { throw new Error(`основний ${path}: HTTP ${r.status} ${txt.slice(0, 200)}`); }
  if (!j.success) throw new Error(`основний ${path}: ${j.code} ${j.message || txt.slice(0, 200)}`);
  return j.data;
}

// Raw futures call with any key pair. Never throws on API errors; keeps the raw text (order ids exceed JS number precision).
async function futRaw(key, secret, method, path, params = {}) {
  const t = String(Date.now());
  let url = BASE + path, body, signStr;
  if (method === "GET") {
    const qs = Object.keys(params).sort().map((k) => `${k}=${encodeURIComponent(params[k])}`).join("&");
    signStr = key + t + qs;
    if (qs) url += "?" + qs;
  } else {
    body = typeof params === "string" ? params : JSON.stringify(params);
    signStr = key + t + body;
  }
  const r = await fetch(url, { method, body, headers: { ApiKey: key, "Request-Time": t, Signature: await hmacHex(secret, signStr), "Content-Type": "application/json", "Recv-Window": "30" } });
  const txt = await r.text();
  try { return { ...JSON.parse(txt), _raw: txt }; } catch { return { success: false, code: `HTTP ${r.status}`, message: txt.slice(0, 200), _raw: txt }; }
}

// /futtest: can the 2nd account trade futures through the API? Places 1 BTC contract as a post-only limit
// 50 % below the price (cannot fill) and cancels it right away.
async function futTest(env) {
  const K = env.COPY_KEY, S = env.COPY_SECRET, out = ["ТЕСТ Ф'ЮЧЕРСІВ (2-й акаунт)"];
  const line = (name, j) => out.push(`${j.success ? "✅" : "❌"} ${name}: ${j.success ? "OK" : `код ${j.code} — ${j.message || j.msg || ""}`}`);
  const a = await futRaw(K, S, "GET", "/api/v1/private/account/assets");
  line("доступ до ф'ючерсного рахунку", a);
  if (a.success) {
    const u = (a.data || []).find((x) => x.currency === "USDT");
    out.push(`   USDT на ф'ючерсному рахунку: ${u ? Number(u.availableBalance).toFixed(2) : "0"}`);
  }
  const sym = "BTC_USDT";
  const tk = await (await fetch(`${BASE}/api/v1/contract/ticker?symbol=${sym}`)).json().catch(() => ({}));
  const last = Number(tk?.data?.lastPrice) || 0;
  if (!last) { out.push("❌ не вдалось узяти ціну BTC — спробуйте ще раз"); return out.join("\n"); }
  const price = Math.round(last * 0.5 * 10) / 10;
  const o = await futRaw(K, S, "POST", "/api/v1/private/order/submit", { symbol: sym, price, vol: 1, leverage: 1, side: 1, type: 2, openType: 1 });
  line(`тестова лімітка LONG 1 контракт BTC (≈${(price * 0.0001).toFixed(2)} $) по ${price}, на 50 % нижче ціни — виконатись не може`, o);
  if (o.success) {
    const id = (o._raw.match(/"data"\s*:\s*(?:\{[^}]*"orderId"\s*:\s*)?"?(\d+)/) || [])[1];
    const c = id ? await futRaw(K, S, "POST", "/api/v1/private/order/cancel", `[${id}]`) : { success: false, code: "-", message: "немає id ордера" };
    line("скасування тестової лімітки", c);
    if (!c.success) line("скасування всіх ліміток BTC (запасний варіант)", await futRaw(K, S, "POST", "/api/v1/private/order/cancel_all", { symbol: sym }));
  }
  const msg = `${o.code} ${o.message || o.msg || ""}`;
  out.push("", o.success
    ? "ВИСНОВОК: ✅ API ф'ючерсів для 2-го акаунта ВІДКРИТИЙ — копіювання ф'ючерсів зробити можна."
    : /balance|insufficient|2005/i.test(msg)
      ? "ВИСНОВОК: 🟡 API відкритий, але на ф'ючерсному рахунку немає грошей. Перекиньте 10 USDT зі споту на ф'ючерси і запустіть тест ще раз."
      : "ВИСНОВОК: ❌ біржа не прийняла ордер — надішліть цей текст, розберу код помилки.");
  await notify(env, esc(out.join("\n")));
  return out.join("\n");
}

// Main account: open LONG futures positions only → { "ETH_USDT": vol }
async function mainLongs(env) {
  const list = (await futures(env, "/api/v1/private/position/open_positions")) || [];
  const map = {};
  for (const p of list) {
    if (Number(p.positionType) !== 1) continue; // SHORT ігноруємо
    const vol = Number(p.holdVol) || 0;
    if (vol > 0) map[p.symbol] = (map[p.symbol] || 0) + vol;
  }
  return map;
}

// Spot v3 private REST (copy account). Signature = HMAC_SHA256(secret, query string).
async function spot(env, method, path, params = {}) {
  const q = new URLSearchParams({ ...params, recvWindow: "10000", timestamp: String(Date.now()) }).toString();
  const sig = await hmacHex(env.COPY_SECRET, q);
  const r = await fetch(`${BASE}${path}?${q}&signature=${sig}`, {
    method,
    headers: { "X-MEXC-APIKEY": env.COPY_KEY, "Content-Type": "application/json" },
  });
  const txt = await r.text();
  let j;
  try { j = JSON.parse(txt); } catch { j = null; }
  const bad = !r.ok || !j || (!Array.isArray(j) && j.code !== undefined && Number(j.code) !== 200 && Number(j.code) !== 0 && !j.orderId);
  if (bad) {
    const e = new Error(`2-й ${path}: ${j?.code ?? r.status} ${j?.msg || txt.slice(0, 200)}`);
    e.code = Number(j?.code);
    throw e;
  }
  return j;
}

const infos = new Map();
async function spotInfo(sym) {
  if (infos.has(sym)) return infos.get(sym);
  const r = await fetch(`${BASE}/api/v3/exchangeInfo?symbol=${sym}`);
  const j = await r.json().catch(() => ({}));
  const s = (j.symbols || [])[0];
  const info = s && (s.status === "1" || s.status === "ENABLED") && s.isSpotTradingAllowed !== false
    ? { sym, base: s.baseAsset, qtyDp: Number(s.baseAssetPrecision) || 0, pxDp: Number(s.quotePrecision) || 2, minQty: Number(s.baseSizePrecision) || 0 }
    : null;
  infos.set(sym, info);
  return info;
}
async function spotPrice(sym) {
  const r = await fetch(`${BASE}/api/v3/ticker/price?symbol=${sym}`);
  const j = await r.json().catch(() => ({}));
  return Number(j.price) || 0;
}
async function spotBid(sym) {
  const r = await fetch(`${BASE}/api/v3/ticker/bookTicker?symbol=${sym}`);
  const j = await r.json().catch(() => ({}));
  return Number(j.bidPrice) || 0;
}
// Limit sell at the current best bid (instead of a market order).
async function placeExit(env, s, q, info) {
  const bid = roundTo(await spotBid(s.sym), info?.pxDp ?? 8);
  if (!(bid > 0) || q * bid < 1) return null;
  const o = await spot(env, "POST", "/api/v3/order", { symbol: s.sym, side: "SELL", type: "LIMIT", quantity: String(q), price: String(bid) });
  return { id: o.orderId, q, p: bid, ts: Date.now() };
}
// Follow exit limits: filled → report; stale → cancel and re-place at the new bid; cancelled by hand → drop.
async function checkExits(env, s) {
  if (!s.exits?.length || !isLive(env)) return false;
  const info = await spotInfo(s.sym);
  const keep = [];
  for (const x of s.exits) {
    let d;
    try { d = await spot(env, "GET", "/api/v3/order", { symbol: s.sym, orderId: x.id }); }
    catch (e) { if (e.code === -2013) d = { status: "CANCELED", executedQty: "0" }; else { keep.push(x); continue; } }
    const exec = Number(d.executedQty) || 0;
    if (d.status === "FILLED") {
      const quote = (x.got || 0) + (Number(d.cummulativeQuoteQty) || exec * (Number(d.price) || x.p));
      const avg = quote / (x.q0 || x.q);
      await notify(env, `✅ ${esc(s.base)}: закриття виконано — продано ${fmt(x.q0 || x.q)} по ${fmt(avg)}`);
      if (x.parts?.length) await reportLots(env, s.base, x.parts, avg);
      continue;
    }
    if (d.status === "CANCELED" || d.status === "PARTIALLY_CANCELED") {
      await notify(env, `⚪️ ${esc(s.base)}: лімітку закриття скасовано вручну${exec ? ` (продано ${fmt(exec)})` : ""} — більше не переставляю`);
      continue;
    }
    if (Date.now() - x.ts < EXIT_REPRICE_MS && d.status !== "CANCELED") { keep.push(x); continue; }
    let rest = x.q - exec, got = Number(d.cummulativeQuoteQty) || exec * x.p;
    if (d.status !== "CANCELED") {
      try {
        const c = await spot(env, "DELETE", "/api/v3/order", { symbol: s.sym, orderId: x.id });
        const ex = Number(c.executedQty) || exec;
        rest = x.q - ex; got = Number(c.cummulativeQuoteQty) || (ex === exec ? got : ex * x.p);
      } catch (e) { keep.push(x); continue; }
    }
    rest = floorTo(Math.min(rest, await freeBalance(env, s.base)), info?.qtyDp ?? 6);
    try {
      const n = rest > 0 ? await placeExit(env, s, rest, info) : null;
      if (n) keep.push({ ...n, q0: x.q0 || x.q, got: (x.got || 0) + got, parts: x.parts });
    } catch (e) { keep.push({ ...x, ts: Date.now() }); await errOnce(env, s, `❌ ${esc(s.base)}: не вдалось переставити лімітку закриття: ${esc(e.message)}`); }
  }
  const changed = keep.length !== s.exits.length || keep.some((x, i) => x.id !== s.exits[i].id);
  s.exits = keep;
  return changed;
}
// ---------- P&L ----------
const KV_PNL = "mexc:pnl";
const money = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(2)} $`;
async function addPnl(env, v) {
  const t = Number(await env.PHOTOS.get(KV_PNL)) || 0;
  await env.PHOTOS.put(KV_PNL, String(t + v));
  return t + v;
}
// part = { n, q (sold now), entry, qty (bought), rev0 (already sold by take-profits, $) }
async function reportLots(env, base, parts, price) {
  const lines = [];
  let sum = 0;
  for (const p of parts) {
    const cost = p.entry * p.qty;
    const pnl = (p.rev0 || 0) + p.q * price - cost;
    const avg = ((p.rev0 || 0) + p.q * price) / p.qty;
    sum += pnl;
    lines.push(`🏁 <b>${esc(base)} вхід №${p.n} закрито</b>: куплено ${fmt(p.qty)} по ${fmt(p.entry)} → продано в середньому по ${fmt(avg)} · <b>${money(pnl)}</b> (${pnl >= 0 ? "+" : ""}${((avg / p.entry - 1) * 100).toFixed(2)} %)`);
  }
  if (!lines.length) return;
  const total = await addPnl(env, sum);
  await notify(env, `${testTag(env)}${lines.join("\n")}\n💼 Всього заробіток копіювальника: <b>${money(total)}</b> (без комісій)`);
  await trackResult(env, base, sum);
}

// ---------- loss guards: auto-pause a coin after N losing closes in a row, daily loss limit ----------
const KV_GUARD = "mexc:guard";
const kyivDay = (t = Date.now()) => new Date(t).toLocaleDateString("en-CA", { timeZone: "Europe/Kyiv" });
async function loadGuard(env) {
  const g = (await env.PHOTOS.get(KV_GUARD, "json")) || {};
  g.ban ||= {}; g.streak ||= {};
  if (g.day !== kyivDay()) Object.assign(g, { day: kyivDay(), dayPnl: 0, dayWarned: false });
  return g;
}
async function trackResult(env, base, pnl) {
  const C = cfg(env), g = await loadGuard(env), msgs = [];
  g.dayPnl = (g.dayPnl || 0) + pnl;
  if (pnl < 0) {
    g.streak[base] = (g.streak[base] || 0) + 1;
    if (C.banAfter > 0 && C.banDays > 0 && g.streak[base] >= C.banAfter) {
      g.ban[base] = Date.now() + C.banDays * 86400_000;
      g.streak[base] = 0;
      msgs.push(`⛔️ <b>${esc(base)}</b>: ${C.banAfter} закриття поспіль у мінус → не копіюю ${C.banDays} дн. (до ${kyivDay(g.ban[base])})`);
    }
  } else g.streak[base] = 0;
  if (C.dayLoss > 0 && g.dayPnl <= -C.dayLoss && !g.dayWarned) {
    g.dayWarned = true;
    msgs.push(`🧯 <b>Денний ліміт мінуса</b>: за сьогодні ${money(g.dayPnl)} (ліміт −${C.dayLoss} $) → нових входів до завтра не роблю. Відкриті угоди працюють як і раніше.`);
  }
  await env.PHOTOS.put(KV_GUARD, JSON.stringify(g));
  if (msgs.length) await notify(env, msgs.join("\n"));
}
async function freeBalance(env, asset) {
  const a = await spot(env, "GET", "/api/v3/account");
  const b = (a.balances || []).find((x) => x.asset === asset);
  return Number(b?.free) || 0;
}

// ---------- telegram ----------
async function notify(env, text) {
  try {
    const owner = await env.PHOTOS.get("owner");
    if (!owner || !env.BOT_TOKEN) return;
    await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendMessage`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: owner, text, parse_mode: "HTML", disable_web_page_preview: true }),
    });
  } catch {}
}

// ---------- state ----------
// st = { init, paused, pos: { "ETH_USDT": { skip, obs:[{t,v}], bought, closed, sym, base, qty, entry, tps:[{id, pct, q, p, done}] } } }
async function loadState(env) {
  const st = (await env.PHOTOS.get(KV_STATE, "json")) || { init: 0, paused: false, pos: {} };
  st.pos ||= {};
  return st;
}
async function saveState(env, st) { await env.PHOTOS.put(KV_STATE, JSON.stringify(st)); }

const looseErr = {};
async function errOnce(env, s, text) {
  if (Date.now() - (s.lastErr || 0) < ERR_COOLDOWN_MS) return;
  s.lastErr = Date.now();
  await notify(env, text);
}

// ---------- sizing ----------
// Random amount USD_MIN…USD_MAX, quantity rounded to a "round" number of coins (2 significant digits).
function niceQty(price, C, qtyDp) {
  const target = C.usdMin + Math.random() * (C.usdMax - C.usdMin);
  const raw = target / price;
  const ok = (q) => q > 0 && q * price >= C.usdMin && q * price <= C.usdMax;
  const sig = (v, n, f) => { const m = 10 ** (Math.floor(Math.log10(v)) - n + 1); return f(v / m) * m; };
  const cands = [Math.round(raw), sig(raw, 2, Math.round), sig(raw, 2, Math.floor), sig(raw, 2, Math.ceil), sig(raw, 3, Math.round)];
  for (const q of cands) { const v = floorTo(q, qtyDp); if (ok(v)) return v; }
  return floorTo(raw, qtyDp);
}

// ---------- lots ----------
// s = { skip, last (main volume seen last time), lots: [lot] }
// lot = { n, st: "pending" | "open" | "closed", id, px, q, entry, qty, tps: [{id, pct, q, p, done, how}], at }
const activeLots = (st) => Object.values(st.pos).flatMap((s) => s.lots || []).filter((l) => l.st !== "closed");

async function openLot(env, k, s, C, st) {
  const info = await spotInfo(k.replace("_", ""));
  if (!info) {
    s.nospot = true;
    await notify(env, `⚠️ ${esc(coin(k))}: немає на споті MEXC — пропускаю`);
    return;
  }
  const act = activeLots(st).length;
  if (act >= C.max) { await notify(env, `⚠️ ${esc(coin(k))}: новий вхід основного не копіюю — вже ${act} ордерів (ліміт ${C.max})`); return; }
  if (C.skip.includes(String(info.base).toUpperCase())) { await notify(env, `🚫 ${esc(info.base)}: монета в чорному списку — не копіюю`); return; }
  const g = await loadGuard(env);
  if ((g.ban[info.base] || 0) > Date.now()) { await notify(env, `⛔️ ${esc(info.base)}: монета на паузі після мінусів до ${kyivDay(g.ban[info.base])} — не копіюю`); return; }
  if (C.dayLoss > 0 && g.dayPnl <= -C.dayLoss) { await notify(env, `🧯 ${esc(info.base)}: денний ліміт мінуса (${money(g.dayPnl)}) — новий вхід не відкриваю до завтра`); return; }
  const mine = s.lots.filter((l) => l.st !== "closed").length;
  if (C.perCoin > 0 && mine >= C.perCoin) { await notify(env, `⚠️ ${esc(info.base)}: новий вхід не копіюю — на цій монеті вже ${mine} ордерів (ліміт ${C.perCoin} на монету)`); return; }
  s.sym = info.sym; s.base = info.base;
  const now = await spotPrice(info.sym);
  const px = roundTo(now * (1 + C.entryPct / 100), info.pxDp);
  const q = niceQty(px, C, info.qtyDp);
  if (isLive(env)) {
    const free = await freeBalance(env, "USDT");
    if (free - q * px < C.reserve) {
      await notify(env, `💰 ${esc(info.base)}: новий вхід не відкриваю — вільно ${free.toFixed(0)} $, а після ордера на ${(q * px).toFixed(0)} $ має лишатися щонайменше ${C.reserve} $`);
      return;
    }
  }
  const lot = { n: (s.lots.reduce((a, l) => Math.max(a, l.n), 0) || 0) + 1, st: "pending", id: null, px, q, at: Date.now() };
  if (isLive(env)) {
    const o = await spot(env, "POST", "/api/v3/order", { symbol: info.sym, side: "BUY", type: "LIMIT", quantity: String(q), price: String(px) });
    if (!o.orderId) throw new Error(`біржа не прийняла лімітку на купівлю: ${JSON.stringify(o).slice(0, 300)}`);
    lot.id = o.orderId;
  }
  s.lots.push(lot);
  await notify(env, `${testTag(env)}🟡 <b>Лімітка на купівлю</b> ${esc(info.base)} (вхід №${lot.n}): ${fmt(q)} по ${fmt(px)} = ${(q * px).toFixed(0)} $ (${C.entryPct} % від ${fmt(now)}) · ордерів ${act + 1}/${C.max}`);
}

async function placeTps(env, k, s, lot, entry, qty) {
  const info = await spotInfo(s.sym);
  Object.assign(lot, { st: "open", entry, qty, tps: [], rev: 0 });
  let left = qty;
  for (const lv of TP) {
    const q = lv.part >= 1 ? left : floorTo(left * lv.part, info.qtyDp);
    left = floorTo(left - q, info.qtyDp);
    const p = roundTo(entry * (1 + lv.pct / 100), info.pxDp);
    const tp = { pct: lv.pct, q, p, done: false, id: null };
    if (q > 0 && q * p >= 1) {
      if (isLive(env)) {
        try {
          tp.id = (await spot(env, "POST", "/api/v3/order", { symbol: s.sym, side: "SELL", type: "LIMIT", quantity: String(q), price: String(p) })).orderId;
        } catch (e) { await notify(env, `❌ ${esc(s.base)}: лімітка +${lv.pct} % не виставилась: ${esc(e.message)}`); }
      }
    } else { tp.done = true; tp.how = "small"; }
    lot.tps.push(tp);
  }
  await notify(env, `${testTag(env)}🟢 <b>Куплено</b> ${esc(s.base)} (вхід №${lot.n}): ${fmt(qty)} по ${fmt(entry)} = ${(qty * entry).toFixed(0)} $\n` +
    lot.tps.map((t) => `• +${t.pct} % → ${fmt(t.q)} по ${fmt(t.p)}`).join("\n"));
}

const lotLeft = (lot) => (lot.tps || []).filter((t) => !t.done).reduce((a, t) => a + t.q, 0);

// Pending buys, take-profit fills, manual cancels on the 2nd account.
async function checkLots(env, k, s) {
  let changed = false;
  const live = isLive(env);
  const lots = s.lots.filter((l) => l.st !== "closed");
  if (!lots.length) return false;
  let openIds = null, px = 0;
  if (live) openIds = new Set(((await spot(env, "GET", "/api/v3/openOrders", { symbol: s.sym })) || []).map((o) => String(o.orderId)));
  else px = await spotPrice(s.sym);
  const status = async (id) => {
    try { return await spot(env, "GET", "/api/v3/order", { symbol: s.sym, orderId: id }); }
    catch (e) { if (e.code === -2013) return { status: "CANCELED", executedQty: "0" }; throw e; }
  };
  for (const lot of lots) {
    if (lot.st === "pending") {
      if (live) {
        if (!lot.id || openIds.has(String(lot.id))) continue;
        const d = await status(lot.id);
        const exec = Number(d.executedQty) || 0;
        if (d.status === "FILLED" || exec > 0) {
          const info = await spotInfo(s.sym);
          await placeTps(env, k, s, lot, (Number(d.cummulativeQuoteQty) || 0) / exec || lot.px, floorTo(exec, info.qtyDp));
        } else {
          lot.st = "closed";
          await notify(env, `⚪️ ${esc(s.base)} (вхід №${lot.n}): лімітку на купівлю скасовано на біржі/вручну — не купую повторно`);
        }
        changed = true;
      } else if (px > 0 && px <= lot.px) { await placeTps(env, k, s, lot, lot.px, lot.q); changed = true; }
      continue;
    }
    for (const t of lot.tps.filter((t) => !t.done)) {
      if (live) {
        if (!t.id || openIds.has(String(t.id))) continue;
        const d = await status(t.id);
        t.done = true; t.how = d.status === "FILLED" ? "filled" : "manual"; changed = true;
        if (t.how === "filled") lot.rev = (lot.rev || 0) + t.q * t.p;
        await notify(env, t.how === "filled"
          ? `💰 <b>Фіксація +${t.pct} %</b> ${esc(s.base)} (вхід №${lot.n}): куплено по ${fmt(lot.entry)} → продано ${fmt(t.q)} по ${fmt(t.p)} · <b>${money(t.q * (t.p - lot.entry))}</b>`
          : `⚪️ ${esc(s.base)} (вхід №${lot.n}): лімітку +${t.pct} % скасовано вручну`);
      } else if (px >= t.p) {
        t.done = true; t.how = "filled"; changed = true;
        lot.rev = (lot.rev || 0) + t.q * t.p;
        await notify(env, `${testTag(env)}💰 <b>Фіксація +${t.pct} %</b> ${esc(s.base)} (вхід №${lot.n}): куплено по ${fmt(lot.entry)} → продано ${fmt(t.q)} по ${fmt(t.p)} · <b>${money(t.q * (t.p - lot.entry))}</b>`);
      }
    }
    if (lot.tps.every((t) => t.done)) {
      lot.st = "closed"; changed = true;
      const soldQ = lot.tps.filter((t) => t.how === "filled").reduce((a, t) => a + t.q, 0);
      if (soldQ > 0) await reportLots(env, s.base, [{ n: lot.n, q: 0, entry: lot.entry, qty: soldQ, rev0: lot.rev }], 0);
    }
  }
  return changed;
}

// Close one lot (main partially closed) or all lots (main fully closed / force stop).
async function closeLots(env, k, s, lots, why) {
  const live = isLive(env);
  const info = await spotInfo(s.sym);
  let sellQ = 0, cancelled = 0;
  const parts = [];
  for (const lot of lots) {
    if (lot.st === "closed") continue;
    if (lot.st === "pending") {
      if (live && lot.id) {
        try {
          const d = await spot(env, "DELETE", "/api/v3/order", { symbol: s.sym, orderId: lot.id });
          const ex = Number(d.executedQty) || 0;
          if (ex > 0) { sellQ += ex; parts.push({ n: lot.n, q: ex, entry: (Number(d.cummulativeQuoteQty) || ex * lot.px) / ex, qty: ex, rev0: 0 }); }
        } catch {}
      }
      cancelled++;
    } else {
      let q = 0;
      for (const t of lot.tps.filter((t) => !t.done)) {
        if (live && t.id) { try { await spot(env, "DELETE", "/api/v3/order", { symbol: s.sym, orderId: t.id }); } catch {} }
        q += t.q; t.done = true; t.how = "closed";
      }
      sellQ += q;
      const soldTp = lot.tps.filter((t) => t.how === "filled").reduce((a, t) => a + t.q, 0);
      if (q > 0 || soldTp > 0) parts.push({ n: lot.n, q, entry: lot.entry, qty: q + soldTp, rev0: lot.rev || 0 });
    }
    lot.st = "closed";
  }
  let sold = 0;
  const px = await spotPrice(s.sym);
  let exitPx = px;
  if (sellQ > 0) {
    if (live) {
      await sleep(800);
      const q = floorTo(Math.min(sellQ, await freeBalance(env, s.base)), info?.qtyDp ?? 6);
      if (q > 0) {
        const x = await placeExit(env, s, q, info);
        if (x) {
          // scale parts if the free balance was a bit smaller than planned
          const k = q / sellQ;
          (s.exits ||= []).push({ ...x, q0: q, got: 0, parts: parts.map((p) => ({ ...p, q: p.q * k })) });
          sold = q; exitPx = x.p;
        }
      }
    } else sold = sellQ;
  }
  const what = [sold ? `лімітка на продаж ${fmt(sold)} по ${fmt(exitPx)} (≈ ${(sold * exitPx).toFixed(0)} $)` : "", cancelled ? `скасовано ліміток на купівлю: ${cancelled}` : ""].filter(Boolean).join(", ");
  await notify(env, `${testTag(env)}${why} ${esc(s.base)}: ${what || "продавати нічого"}`);
  if (!live && parts.length) await reportLots(env, s.base, parts, px);
}

// Force stop: average entry of the coin's open lots −20 % → close ALL lots of this coin.
async function checkStop(env, k, s) {
  const open = s.lots.filter((l) => l.st === "open");
  if (!open.length) return false;
  const q = open.reduce((a, l) => a + lotLeft(l), 0);
  if (!(q > 0)) return false;
  const C = cfg(env);
  const px = await spotPrice(s.sym);
  if (!(px > 0)) return false;
  if (C.breakeven) {
    const hit = open.filter((l) => l.tps?.[0]?.how === "filled" && lotLeft(l) > 0 && px <= l.entry);
    if (hit.length) {
      await closeLots(env, k, s, hit, `🟰 <b>Беззбиток</b>: після фіксації +${TP[0].pct} % ціна повернулась до входу (${fmt(px)}) → закрито вхід №${hit.map((l) => l.n).join(", №")},`);
      return true;
    }
  }
  const avg = open.reduce((a, l) => a + l.entry * lotLeft(l), 0) / q;
  const stop = C.stopPct;
  if (px > avg * (1 + stop / 100)) return false;
  await closeLots(env, k, s, s.lots, `🛑 <b>Форс-стоп ${stop} %</b> (ціна ${fmt(px)}, середній вхід ${fmt(avg)}) →`);
  return true;
}

// ---------- sync ----------
async function syncOnce(env, st) {
  if (st.paused) return;
  const C = cfg(env);
  const main = await mainLongs(env);
  let dirty = false;
  const firstRun = !st.init;

  for (const k of new Set([...Object.keys(main), ...Object.keys(st.pos)])) {
    const cur = main[k] || 0;
    let s = st.pos[k];
    try {
      if (!s) {
        if (!cur) continue;
        s = st.pos[k] = firstRun ? { skip: true, last: cur, lots: [] } : { last: 0, lots: [] };
        dirty = true;
      }
      s.lots ||= [];

      // 2nd account: limit buys / take-profits / manual cancels / force stop
      if (!s.skip && s.sym) {
        try {
          if (await checkExits(env, s)) dirty = true;
          if (await checkLots(env, k, s)) dirty = true;
          if (await checkStop(env, k, s)) dirty = true;
        } catch (e) { await errOnce(env, s, `❌ ${esc(coin(k))}: ${esc(e.message)}`); }
      }

      const prev = s.last || 0;
      if (cur !== prev) {
        s.last = cur; dirty = true;
        if (s.skip) {
          if (!cur) delete st.pos[k]; // the old trade is over → next one is copied
        } else if (cur > prev) {
          if (!s.nospot) await openLot(env, k, s, C, st); // new entry on main → new lot
        } else if (cur > 0) {
          // partial close on main → close ONE lot (unfilled buy first, else the oldest)
          const live = s.lots.filter((l) => l.st !== "closed");
          const lot = live.find((l) => l.st === "pending") || live[0];
          if (lot) await closeLots(env, k, s, [lot], `🟠 <b>Основний частково закрив</b> → закрито вхід №${lot.n}`);
        } else {
          // main fully closed → close all lots
          if (s.lots.some((l) => l.st !== "closed")) await closeLots(env, k, s, s.lots, "🔴 <b>Основний закрив</b> →");
        }
      }
      if (!s.skip && !cur && !s.lots.some((l) => l.st !== "closed") && !s.exits?.length) { delete st.pos[k]; dirty = true; }
      else if (s.lots.length > 10) { s.lots = s.lots.filter((l) => l.st !== "closed").concat(s.lots.filter((l) => l.st === "closed").slice(-3)); }
    } catch (e) {
      await errOnce(env, s || (looseErr[k] ||= {}), `❌ ${esc(coin(k))}: ${esc(e.message)}`);
      dirty = true;
    }
  }
  if (firstRun) {
    st.init = Date.now();
    dirty = true;
    const skipped = Object.keys(st.pos).filter((k) => st.pos[k].skip);
    await notify(env, `✅ <b>Копіювальник MEXC (спот) запущено</b>${isLive(env) ? "" : " (🧪 тестовий режим)"}\n${rulesLine(env)}` +
      (skipped.length ? `\nВже відкриті позиції не копіюю: ${esc(skipped.map(coin).join(", "))}` : ""));
  }
  if (dirty) await saveState(env, st);
}

const rulesLine = (env) => {
  const C = cfg(env);
  return `Правила: кожен вхід LONG основного → лімітка на купівлю на споті ${C.entryPct} % від ціни, ${C.usdMin}–${C.usdMax} $ (кругла кількість монет), до ${C.max} ордерів${C.perCoin ? ` (на одну монету до ${C.perCoin})` : ""}, вільних USDT після купівлі ≥ ${C.reserve} $; SHORT — нічого${C.skip.length ? `; не копіюю: ${C.skip.join(", ")}` : ""}\n` +
    `Продаж: +${TP.map((t) => t.pct).join(" / +")} % по 25 % · основний закрив частину → закриваю один вхід, закрив усе → усі · форс-стоп ${C.stopPct} % від середнього входу → усі входи монети` +
    `${C.breakeven ? ` · після +${TP[0].pct} % стоп на ціну входу` : ""}` +
    `${C.banAfter > 0 && C.banDays > 0 ? ` · ${C.banAfter} мінуси поспіль → монета на паузі ${C.banDays} дн.` : ""}` +
    `${C.dayLoss > 0 ? ` · за день −${C.dayLoss} $ → нових входів до завтра немає` : ""}`;
};

// ---------- one cron run ----------
async function run(env) {
  if (!env.MAIN_KEY || !env.COPY_KEY) return;
  const st = await loadState(env);
  if (st.paused) return;
  const start = Date.now();
  while (true) {
    await syncOnce(env, st).catch((e) => errOnce(env, looseErr._run ||= {}, `❌ Копіювальник: ${esc(e.message)}`));
    if (Date.now() - start + POLL_MS > RUN_MS) break;
    await sleep(POLL_MS);
  }
}


// ---------- spot report of the 2nd account (/report?days=30&coins=EVAA,WLFI) ----------
async function spotReport(env, days, extra) {
  const since = Date.now() - days * 86400_000;
  const syms = new Set(extra.map((c) => c.toUpperCase().replace(/_?USDT$/, "") + "USDT"));
  // coins the main account traded in this period
  for (let page = 1; page <= 5; page++) {
    const d = await futures(env, "/api/v1/private/position/list/history_positions", { page_num: page, page_size: 100 });
    const list = Array.isArray(d) ? d : d?.resultList || [];
    for (const p of list) if (Number(p.updateTime) >= since) syms.add(String(p.symbol).replace("_", ""));
    if (list.length < 100 || Number(list[list.length - 1].updateTime) < since) break;
  }
  const st = await loadState(env);
  for (const k of Object.keys(st.pos || {})) syms.add(k.replace("_", ""));
  const acc = await spot(env, "GET", "/api/v3/account");
  for (const b of acc.balances || []) if (b.asset !== "USDT" && Number(b.free) + Number(b.locked) > 0) syms.add(b.asset + "USDT");

  const rows = [];
  let tot = { pnl: 0, fee: 0, plus: 0, minus: 0, buy: 0, sell: 0, open: 0 };
  for (const sym of syms) {
    let trades;
    try { trades = await spot(env, "GET", "/api/v3/myTrades", { symbol: sym, startTime: String(since), limit: "1000" }); }
    catch { continue; }
    if (!Array.isArray(trades) || !trades.length) continue;
    trades.sort((a, b) => a.time - b.time);
    let q = 0, cost = 0, pnl = 0, fee = 0, plus = 0, minus = 0, bought = 0, sold = 0;
    const sells = new Map(); // orderId → pnl
    for (const t of trades) {
      const qty = Number(t.qty), px = Number(t.price), quote = Number(t.quoteQty) || qty * px;
      const c = Number(t.commission) || 0;
      fee += t.commissionAsset === "USDT" ? c : t.commissionAsset === sym.replace("USDT", "") ? c * px : 0;
      if (t.isBuyer) { q += qty; cost += quote; bought += quote; }
      else {
        const avg = q > 0 ? cost / q : px;
        const sq = Math.min(qty, q);
        const r = sq * (px - avg);
        pnl += r; q -= sq; cost -= sq * avg; sold += quote;
        sells.set(t.orderId, (sells.get(t.orderId) || 0) + r);
      }
    }
    for (const r of sells.values()) r >= 0 ? plus++ : minus++;
    const now = q > 1e-12 ? await spotPrice(sym) : 0;
    const openVal = q * now, unreal = q > 1e-12 ? openVal - cost : 0;
    rows.push({ sym, pnl, fee, plus, minus, bought, sold, q, unreal });
    tot.pnl += pnl; tot.fee += fee; tot.plus += plus; tot.minus += minus; tot.buy += bought; tot.sell += sold; tot.open += unreal;
  }
  rows.sort((a, b) => a.pnl - b.pnl);
  const m = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(2)}$`;
  const out = [
    `ЗВІТ СПОТ (2-й акаунт) за ${days} дн.`,
    `Продажів у плюс: ${tot.plus}, у мінус: ${tot.minus}`,
    `Зафіксовано: ${m(tot.pnl)} · комісії: −${tot.fee.toFixed(2)}$ · разом: ${m(tot.pnl - tot.fee)}`,
    `Відкрите зараз (не продано): ${m(tot.open)}`,
    `Куплено на ${tot.buy.toFixed(0)}$, продано на ${tot.sell.toFixed(0)}$`,
    ``,
    `По монетах (монета: результат | плюс/мінус | куплено→продано | ще тримаю):`,
    ...rows.map((r) => `${r.sym.replace("USDT", "")}: ${m(r.pnl)} | ${r.plus}/${r.minus} | ${r.bought.toFixed(0)}$→${r.sold.toFixed(0)}$${r.q > 1e-12 ? ` | ${fmt(r.q)} шт (${m(r.unreal)})` : ""}`),
  ];
  return out.join("\n");
}

// ---------- HTTP: /status /pause /resume /reset /history ----------
async function statusText(env) {
  const st = await loadState(env);
  const C = cfg(env);
  const main = await mainLongs(env);
  const lines = [`Копіювальник MEXC (спот): ${st.paused ? "⏸ пауза" : "▶️ працює"}${isLive(env) ? "" : " (🧪 тест)"}`, rulesLine(env)];
  if (isLive(env)) {
    try {
      const a = await spot(env, "GET", "/api/v3/account");
      const usdt = (a.balances || []).find((x) => x.asset === "USDT");
      lines.push(`2-й акаунт, спот USDT: ${usdt ? Number(usdt.free).toFixed(2) : 0} вільно`);
    } catch (e) { lines.push(`2-й акаунт: ${e.message}`); }
  }
  lines.push(`Активних ордерів: ${activeLots(st).length}/${C.max}`);
  lines.push(`Всього заробіток: ${money(Number(await env.PHOTOS.get(KV_PNL)) || 0)} (без комісій)`);
  const g = await loadGuard(env);
  const bans = Object.entries(g.ban).filter(([, t]) => t > Date.now()).map(([b, t]) => `${b} до ${kyivDay(t)}`);
  lines.push(`Сьогодні: ${money(g.dayPnl || 0)}${C.dayLoss > 0 && g.dayPnl <= -C.dayLoss ? " — денний ліміт, нових входів немає" : ""}${bans.length ? ` · на паузі: ${bans.join(", ")}` : ""}`);
  for (const k of new Set([...Object.keys(main), ...Object.keys(st.pos)])) {
    const s = st.pos[k];
    const parts = (s?.lots || []).filter((l) => l.st !== "closed").map((l) =>
      l.st === "pending" ? `№${l.n} лімітка ${fmt(l.q)} по ${fmt(l.px)}` : `№${l.n} куплено ${fmt(l.qty)} по ${fmt(l.entry)}, продано ${l.tps.filter((t) => t.done).length}/4`);
    lines.push(`${coin(k)}: основний ${main[k] ? `LONG ${main[k]}` : "—"} | ${s?.skip ? "не копіюю" : s?.nospot ? "немає на споті" : parts.join("; ") || "—"}`);
  }
  return lines.join("\n");
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(run(env));
  },
  async fetch(req, env) {
    const url = new URL(req.url);
    const key = req.headers.get("x-access-key") || url.searchParams.get("key");
    if (!env.ACCESS_KEY || key !== env.ACCESS_KEY) return new Response("forbidden", { status: 403 });
    const st = await loadState(env);
    try {
      switch (url.pathname) {
        case "/status": return new Response(await statusText(env));
        case "/futtest": return new Response(await futTest(env), { headers: { "content-type": "text/plain; charset=utf-8" } });
        case "/pause": st.paused = true; await saveState(env, st); await notify(env, "⏸ Копіювання MEXC на паузі"); return new Response("paused");
        case "/resume": {
          const main = await mainLongs(env);
          for (const k of Object.keys(main)) if (!st.pos[k]) st.pos[k] = { skip: true, last: main[k], lots: [] };
          st.paused = false; await saveState(env, st);
          await notify(env, "▶️ Копіювання MEXC відновлено (позиції, відкриті під час паузи, не копіюю)");
          return new Response("resumed");
        }
        case "/history": {
          // Main account's closed futures positions (for the drawdown analysis).
          const out = [];
          for (let page = 1; page <= Number(url.searchParams.get("pages") || 10); page++) {
            const d = await futures(env, "/api/v1/private/position/list/history_positions", { page_num: page, page_size: 100 });
            const list = Array.isArray(d) ? d : d?.resultList || [];
            out.push(...list.map((p) => ({ symbol: p.symbol, type: p.positionType, open: p.openAvgPrice, close: p.closeAvgPrice, vol: p.closeVol ?? p.holdVol, lev: p.leverage, pnl: p.realised, t0: p.createTime, t1: p.updateTime })));
            if (list.length < 100) break;
          }
          return new Response(JSON.stringify(out), { headers: { "content-type": "application/json" } });
        }
        case "/reset": await env.PHOTOS.delete(KV_STATE); return new Response("state cleared");
        case "/report": return new Response(await spotReport(env, Math.min(90, Number(url.searchParams.get("days")) || 30), (url.searchParams.get("coins") || "").split(",").filter(Boolean)), { headers: { "content-type": "text/plain; charset=utf-8" } });
        default: return new Response("/status /pause /resume /reset /history /report /futtest");
      }
    } catch (e) {
      return new Response("error: " + e.message, { status: 500 });
    }
  },
};
