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
  banAfter: num(env.BAN_AFTER, 2), // 0 = never pause a coin
  banMin: num(env.BAN_MIN_LOSS, 2), // losses on a coin since its last profitable close add up; past this ($) → pause BAN_DAYS
  banDays: num(env.BAN_DAYS, 7),
  dayLoss: num(env.DAY_LOSS_USD, 30), // realised loss today (Kyiv time) ≥ this → no new entries until tomorrow (0 = off)
  breakeven: num(env.BREAKEVEN, 1) === 1, // after the first take-profit the rest of the lot is sold if price comes back to the entry
  futOn: num(env.FUT_ON, 0) === 1, // futures copier (LONG + SHORT); while it is on, spot buying is off
  futUsd: num(env.FUT_USD, 200), // position size per entry of the main (notional, $)
  futLev: num(env.FUT_LEV, 3),
  futMin: num(env.FUT_MIN_USD, 100), // never open an entry smaller than this: if MEXC refuses it, skip the coin
  maxCoins: num(env.MAX_COINS, 0), // different coins at the same time (0 = no limit)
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
// Take coins off the pause: /unban?coin=GALA, or UNBAN in config.json (each new value is done once,
// so the same coin can be freed again later by writing it with another date, e.g. "GALA 2027-01-02").
async function unban(env, coins) {
  const g = await loadGuard(env), done = [];
  g.run ||= {};
  for (const c of coins) {
    if (g.ban[c]) { delete g.ban[c]; done.push(c); }
    g.run[c] = 0; g.streak[c] = 0;
  }
  await env.PHOTOS.put(KV_GUARD, JSON.stringify(g));
  if (done.length) await notify(env, `✅ Знято з паузи: <b>${esc(done.join(", "))}</b> — знову копіюю.`);
  return done;
}
const coinList = (v) => String(v || "").toUpperCase().split(/[\s,]+/).filter((c) => /^[A-Z][A-Z0-9]*$/.test(c));
async function applyUnban(env) {
  const v = String(env.UNBAN || "").trim();
  if (!v || (await env.PHOTOS.get("mexc:unbanDone")) === v) return;
  await env.PHOTOS.put("mexc:unbanDone", v);
  await unban(env, coinList(v));
}

async function trackResult(env, base, pnl) {
  const C = cfg(env), g = await loadGuard(env), msgs = [];
  g.dayPnl = (g.dayPnl || 0) + pnl;
  g.run ||= {};
  if (pnl < 0) {
    g.run[base] = (g.run[base] || 0) + pnl; // losses on this coin since its last profitable close
    if (C.banAfter > 0 && C.banDays > 0 && g.run[base] < -C.banMin) {
      g.ban[base] = Date.now() + C.banDays * 86400_000;
      msgs.push(`⛔️ <b>${esc(base)}</b>: мінус по монеті з останнього плюса ${money(g.run[base])} (більше ${C.banMin} $) → не копіюю ${C.banDays} дн. (до ${kyivDay(g.ban[base])})`);
      g.run[base] = 0;
    }
  } else g.run[base] = 0;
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
// Short network blips (MEXC did not answer once) are not worth a message: the bot retries every 10 s.
// Tell only when MEXC has been unreachable for 5+ minutes (then at most every 30 min), and when it is back.
const NET = { since: 0, told: 0, why: "" };
const NET_RE = /fetch failed|ECONNRESET|ETIMEDOUT|ECONNREFUSED|ENOTFOUND|EAI_AGAIN|UND_ERR|socket hang up|timeout|aborted|network/i;
const isNetErr = (e) => NET_RE.test(`${e?.message || e} ${e?.cause?.code || ""} ${e?.name || ""}`);
async function netFail(env, e) {
  const now = Date.now();
  NET.since ||= now;
  NET.why = e?.cause?.code || e?.cause?.message || e?.message || String(e);
  if (now - NET.since >= 5 * 60_000 && now - NET.told >= 30 * 60_000) {
    NET.told = now;
    await notify(env, `📡 Сервер не може достукатися до MEXC уже ${Math.round((now - NET.since) / 60_000)} хв (${esc(String(NET.why).slice(0, 120))}). Бот пробує кожні 10 с; відкриті угоди залишаються на біржі.`);
  }
}
async function netOk(env) {
  if (NET.told) await notify(env, `✅ Зв'язок з MEXC відновився (перерва ${Math.round((Date.now() - NET.since) / 60_000)} хв).`);
  NET.since = 0; NET.told = 0;
}
async function errOnce(env, s, text) {
  if (NET_RE.test(text)) return netFail(env, { message: text });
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
  if (C.futOn) return; // spot buying is off while the futures copier runs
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
    `${C.banAfter > 0 && C.banDays > 0 ? ` · мінус по монеті разом більше ${C.banMin} $ (з останнього плюса) → монета на паузі ${C.banDays} дн.` : ""}` +
    `${C.dayLoss > 0 ? ` · за день −${C.dayLoss} $ → нових входів до завтра немає` : ""}`;
};

// ---------- FUTURES copier: the 2nd account copies the main's LONG and SHORT positions ----------
// Each new entry of the main (open or add) → +FUT_USD notional on the same side, leverage FUT_LEV, isolated margin.
// Main reduces → we reduce in the same proportion; main closes → we close. Orders are IOC limits at the best price
// (a limit at the market price, nothing rests in the book): open no more than 1 % worse than the main's average price,
// close within 1 % of the best bid/ask. Guards as on spot: MAX_ORDERS, MAX_PER_COIN, STOP_PCT, SKIP_COINS,
// pause after losses in a row, daily loss limit, RESERVE_USD of free margin.
const KV_FUT = "mexc:fut1";
const KV_FPNL = "mexc:futpnl";
const FUT_CHASE = 0.01, FUT_SLIP = 0.002, FUT_CLOSE_SLIP = 0.01;
const fkey = (sym, type) => `${sym}:${type === 1 ? "L" : "S"}`;
const fdir = (k) => (k.endsWith(":L") ? 1 : -1);
const fname = (k) => `${k.endsWith(":L") ? "LONG" : "SHORT"} ${coin(k.split(":")[0])}`;

async function futPositions(key, secret) {
  const j = await futRaw(key, secret, "GET", "/api/v1/private/position/open_positions");
  if (!j.success) throw new Error(`позиції ф'ючерсів: ${j.code} ${j.message || ""}`);
  const map = {};
  for (const p of j.data || []) {
    const vol = Number(p.holdVol) || 0;
    if (!(vol > 0)) continue;
    const m = (map[fkey(p.symbol, Number(p.positionType))] ||= { vol: 0, cost: 0, lev: Number(p.leverage) || 0 });
    m.cost += vol * Number(p.holdAvgPrice || p.openAvgPrice || 0);
    m.vol += vol;
  }
  for (const m of Object.values(map)) m.avg = m.cost / m.vol;
  return map;
}
const fdetails = new Map();
async function futDetail(sym) {
  if (fdetails.has(sym)) return fdetails.get(sym);
  const j = await (await fetch(`${BASE}/api/v1/contract/detail?symbol=${sym}`)).json().catch(() => ({}));
  const d = j?.data && !Array.isArray(j.data) ? j.data : null;
  if (!d) throw new Error("немає даних контракту");
  const ps = Number(d.priceScale) || 0;
  const info = { cs: Number(d.contractSize), minVol: Number(d.minVol) || 1, vu: Number(d.volUnit) || 1, vs: Number(d.volScale) || 0,
    ps, pu: Number(d.priceUnit) || 10 ** -ps, maxLev: Number(d.maxLeverage) || 20, ok: Number(d.state) === 0 };
  fdetails.set(sym, info);
  return info;
}
async function futTicker(sym) {
  const j = await (await fetch(`${BASE}/api/v1/contract/ticker?symbol=${sym}`)).json().catch(() => ({}));
  const d = j?.data || {};
  return { bid: Number(d.bid1) || 0, ask: Number(d.ask1) || 0, last: Number(d.lastPrice) || 0 };
}
const fvol = (v, D) => floorTo(Math.floor(v / D.vu + 1e-9) * D.vu, D.vs);
const fpx = (p, D, up) => Number(((up ? Math.ceil : Math.floor)(p / D.pu - (up ? 1e-9 : -1e-9)) * D.pu).toFixed(D.ps));
async function futOrder(env, sym, side, vol, price, D, lev) {
  const j = await futRaw(env.COPY_KEY, env.COPY_SECRET, "POST", "/api/v1/private/order/submit",
    { symbol: sym, price: fpx(price, D, side === 1 || side === 2), vol, leverage: lev, side, type: 3, openType: 1 });
  if (!j.success) throw Object.assign(new Error(`ордер не прийнято: ${j.code} ${j.message || ""}`), { code: String(j.code) });
}
async function futAvail(env) {
  const j = await futRaw(env.COPY_KEY, env.COPY_SECRET, "GET", "/api/v1/private/account/assets");
  return Number((j.data || []).find((x) => x.currency === "USDT")?.availableBalance) || 0;
}
// Why a new entry must not be copied ("" = copy it).
async function futBlock(env, C, st, sym, lev) {
  const base = coin(sym), g = await loadGuard(env);
  if (C.skip.includes(base.toUpperCase())) return "монета в чорному списку";
  if ((g.ban[base] || 0) > Date.now()) return `монета на паузі після мінусів до ${kyivDay(g.ban[base])}`;
  if (C.dayLoss > 0 && g.dayPnl <= -C.dayLoss) return `денний ліміт мінуса (${money(g.dayPnl)})`;
  const all = Object.values(st.pos).reduce((a, s) => a + (s.n || 0), 0);
  if (all >= C.max) return `уже ${all} входів (ліміт ${C.max})`;
  if (C.maxCoins > 0) {
    const coins = new Set(Object.entries(st.pos).filter(([, s]) => !s.skip && ((s.n || 0) > 0 || (s.vol || 0) > 0)).map(([k]) => k.split(":")[0]));
    if (!coins.has(sym) && coins.size >= C.maxCoins) return `уже ${coins.size} монет одночасно (ліміт ${C.maxCoins})`;
  }
  const mine = Object.entries(st.pos).filter(([k]) => k.startsWith(sym + ":")).reduce((a, [, s]) => a + (s.n || 0), 0);
  if (C.perCoin > 0 && mine >= C.perCoin) return `на цій монеті вже ${mine} входів (ліміт ${C.perCoin})`;
  const free = await futAvail(env), need = C.futUsd / lev;
  if (free - need < C.reserve) return `вільно ${free.toFixed(0)} $ на ф'ючерсах, а після застави ${need.toFixed(0)} $ має лишатися щонайменше ${C.reserve} $`;
  return "";
}
async function futClosed(env, k, s) {
  const sym = k.split(":")[0], type = fdir(k) > 0 ? 1 : 2;
  let p = null;
  for (let i = 0; i < 3 && !p; i++) {
    if (i) await sleep(2000);
    const j = await futRaw(env.COPY_KEY, env.COPY_SECRET, "GET", "/api/v1/private/position/list/history_positions", { symbol: sym, page_num: 1, page_size: 10 });
    const list = (j.success && (Array.isArray(j.data) ? j.data : j.data?.resultList)) || [];
    p = list.filter((x) => Number(x.positionType) === type && Number(x.updateTime) >= (s.at || 0) - 60_000)
      .sort((a, b) => Number(b.updateTime) - Number(a.updateTime))[0] || null;
  }
  if (!p) { await notify(env, `🏁 <b>${fname(k)} закрито</b> (результат подивіться в історії позицій MEXC)`); return; }
  const pnl = Number(p.realised) || 0;
  const total = (Number(await env.PHOTOS.get(KV_FPNL)) || 0) + pnl;
  await env.PHOTOS.put(KV_FPNL, String(total));
  await futLog(env, { t: Date.now(), k, pnl });
  await notify(env, `🏁 <b>${fname(k)} закрито</b>: вхід ${fmt(Number(p.openAvgPrice) || s.avg)} → вихід ${fmt(Number(p.closeAvgPrice))} · <b>${money(pnl)}</b>\n💼 Всього на ф'ючерсах: <b>${money(total)}</b>`);
  await trackResult(env, coin(sym), pnl);
}

// ---------- futures statistics: every closed trade is logged; daily report to Telegram at 09:00 Kyiv ----------
const KV_FLOG = "mexc:futlog";
async function futLog(env, rec) {
  const l = (await env.PHOTOS.get(KV_FLOG, "json")) || [];
  l.push(rec);
  await env.PHOTOS.put(KV_FLOG, JSON.stringify(l.slice(-2000)));
}
function futStats(list) {
  const r = { n: list.length, plus: 0, minus: 0, pnl: 0, L: { n: 0, pnl: 0 }, S: { n: 0, pnl: 0 } };
  for (const x of list) {
    r.pnl += x.pnl; x.pnl >= 0 ? r.plus++ : r.minus++;
    const side = x.k.endsWith(":L") ? r.L : r.S;
    side.n++; side.pnl += x.pnl;
  }
  return r;
}
const trades = (n) => `${n} ${n % 10 === 1 && n % 100 !== 11 ? "угода" : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? "угоди" : "угод"}`;
const statLine = (r) => `${trades(r.n)} (плюс ${r.plus} / мінус ${r.minus}) · <b>${money(r.pnl)}</b>\n   LONG: ${trades(r.L.n)}, ${money(r.L.pnl)} · SHORT: ${trades(r.S.n)}, ${money(r.S.pnl)}`;
async function futDailyText(env, paused) {
  const C = cfg(env);
  const log = (await env.PHOTOS.get(KV_FLOG, "json")) || [];
  const fs = (await env.PHOTOS.get(KV_FUT, "json")) || { pos: {} };
  const y = kyivDay(Date.now() - 86400_000);
  const day = log.filter((x) => kyivDay(x.t) === y);
  const best = [...day].sort((a, b) => b.pnl - a.pnl);
  const lines = [`📊 <b>Ф'ючерси — звіт за ${y}</b>${paused ? " · ⏸ копіювання на паузі" : ""}`];
  lines.push(day.length ? `Вчора: ${statLine(futStats(day))}` : "Вчора закритих угод не було.");
  if (day.length > 1) lines.push(`Найкраща: ${esc(fname(best[0].k))} ${money(best[0].pnl)} · найгірша: ${esc(fname(best.at(-1).k))} ${money(best.at(-1).pnl)}`);
  if (log.length) lines.push(`З початку (${kyivDay(fs.init || log[0].t)}): ${statLine(futStats(log))}`);
  try {
    const j = await futRaw(env.COPY_KEY, env.COPY_SECRET, "GET", "/api/v1/private/account/assets");
    const u = (j.data || []).find((x) => x.currency === "USDT");
    if (u) lines.push(`💰 Рахунок ф'ючерсів: ${(Number(u.equity) || Number(u.cashBalance) || Number(u.availableBalance) || 0).toFixed(2)} USDT (вільно ${Number(u.availableBalance).toFixed(2)})`);
  } catch {}
  const open = Object.entries(fs.pos).filter(([, s]) => !s.skip && s.vol > 0).map(([k, s]) => `${esc(fname(k))} (${s.n} вх.)`);
  lines.push(open.length ? `Відкрито зараз: ${open.join(", ")}` : "Відкритих позицій зараз немає.");
  const g = await loadGuard(env);
  const bans = Object.entries(g.ban).filter(([, t]) => t > Date.now()).map(([b]) => esc(b));
  if (bans.length) lines.push(`На паузі після мінусів: ${bans.join(", ")}`);
  lines.push(`⚙️ ${C.futUsd} $ на вхід (мінімум ${C.futMin} $), плече ${C.futLev}, до ${C.maxCoins || "∞"} монет і ${C.max} входів, стоп ${C.stopPct} %, денний ліміт −${C.dayLoss} $`);
  return lines.join("\n");
}
async function futDaily(env, paused) {
  if (!cfg(env).futOn) return;
  const hour = Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Kyiv", hour: "2-digit", hourCycle: "h23" }).format(new Date()));
  const today = kyivDay();
  if (hour < 9 || (await env.PHOTOS.get("mexc:futdaily")) === today) return;
  await env.PHOTOS.put("mexc:futdaily", today);
  await notify(env, await futDailyText(env, paused));
}

// MEXC limits on the 2nd account. 8819 = position size limit lowered → halve the entry until it is accepted and
// remember that size for this coin for 24 h (other coins keep the full size). 6002 = opening positions forbidden →
// one message, retry every 30 min.
const KV_FLIM = "mexc:futlimits";
async function futLimits(env) {
  const l = (await env.PHOTOS.get(KV_FLIM, "json")) || {};
  delete l.cap; delete l.capAt; // old account-wide cap, replaced by per-coin caps
  l.caps ||= {}; l.rej ||= {}; l.block ||= {};
  for (const [sym, c] of Object.entries(l.caps)) if (Date.now() - c.at > 24 * 3600e3) delete l.caps[sym];
  for (const [sym, r] of Object.entries(l.rej)) if (Date.now() - r.at > 24 * 3600e3) delete l.rej[sym];
  for (const [sym, t] of Object.entries(l.block)) if (t < Date.now()) delete l.block[sym];
  return l;
}
// MEXC refused to open a coin more than 4 times → do not try that coin for 1 day (and say nothing about it).
const FUT_REJ_MAX = 4;
async function futRejected(env, lim, sym) {
  const r = (lim.rej[sym] ||= { n: 0 });
  r.n += 1; r.at = Date.now();
  if (r.n <= FUT_REJ_MAX) { await saveLimits(env, lim); return false; }
  lim.block[sym] = Date.now() + 24 * 3600e3;
  delete lim.rej[sym];
  await saveLimits(env, lim);
  await notify(env, `⛔️ <b>${esc(coin(sym))}</b>: MEXC ${r.n} разів не дав відкрити позицію → цю монету не пробую 1 добу (до ${new Date(lim.block[sym]).toLocaleString("uk-UA", { timeZone: "Europe/Kyiv", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}).`);
  return true;
}
const saveLimits = (env, l) => env.PHOTOS.put(KV_FLIM, JSON.stringify(l));

async function futSync(env) {
  const C = cfg(env);
  if (!C.futOn) return;
  const st = (await env.PHOTOS.get(KV_FUT, "json")) || { init: 0, pos: {} };
  const first = !st.init;
  if (first) {
    const m = await futRaw(env.COPY_KEY, env.COPY_SECRET, "GET", "/api/v1/private/position/position_mode");
    if (m.success && Number(m.data) === 2) {
      await errOnce(env, looseErr._mode ||= {}, "❌ Ф'ючерси 2-го акаунта в режимі «одностороння позиція». Увімкніть у MEXC режим хеджування (Hedge mode) — тоді копіювання запрацює.");
      return;
    }
  }
  // If the main account cannot be read (bad/expired key, MEXC error), nothing is opened or closed by the main's
  // moves, but our own stops still work — the positions of the 2nd account are never left without protection.
  let main = null, mainErr = null;
  try { main = await futPositions(env.MAIN_KEY, env.MAIN_SECRET); } catch (e) { mainErr = e; }
  if (mainErr && first) throw mainErr;
  const mine = await futPositions(env.COPY_KEY, env.COPY_SECRET);
  let dirty = first;
  for (const k of new Set([...Object.keys(main || {}), ...Object.keys(st.pos)])) {
    let s = st.pos[k];
    if (!main && !s) continue;
    const m = main?.[k], my = mine[k], mv = main ? m?.vol || 0 : s.mv, cur = my?.vol || 0;
    try {
      if (!s) {
        if (!mv) continue;
        s = st.pos[k] = first ? { skip: true, mv } : { mv: 0, n: 0, tgt: 0, vol: 0 };
        dirty = true;
      }
      if (s.skip) { if (!mv) { delete st.pos[k]; dirty = true; } continue; }
      const sym = k.split(":")[0], dir = fdir(k), long = dir > 0;
      const D = await futDetail(sym);
      const lev = Math.min(C.futLev, D.maxLev);
      // 1) the main opened / added / reduced / closed
      const blocked = ((await futLimits(env)).block[sym] || 0) > Date.now(); // MEXC kept refusing this coin → skip it quietly
      if (mv > s.mv && blocked) {
        // the entry is not copied; no message while the coin is blocked
      } else if (mv > s.mv) {
        const why = !D.ok ? "контракт зараз не торгується" : await futBlock(env, C, st, sym, lev);
        const tk = why ? null : await futTicker(sym);
        const usd = Math.max(C.futMin, Math.min(C.futUsd, (await futLimits(env)).caps[sym]?.usd || Infinity));
        const add = tk ? fvol(usd / ((long ? tk.ask : tk.bid) * D.cs), D) : 0;
        if (why || !(add >= D.minVol)) await notify(env, `⚠️ ${fname(k)}: новий вхід основного не копіюю — ${why || `мінімальний контракт більший за ${Math.round(usd)} $`}`);
        else { s.tgt = floorTo(s.tgt + add, D.vs); s.n += 1; s.waitNote = 0; }
      } else if (mv < s.mv) {
        const f = mv / s.mv;
        s.tgt = mv ? fvol(s.tgt * f, D) : 0;
        s.n = mv ? Math.max(1, Math.round(s.n * f)) : 0;
      }
      if (mv !== s.mv) { s.mv = mv; dirty = true; }
      // 2) stop: price went STOP_PCT against our average entry → close, no re-entry until the main closes
      if (cur > 0 && !s.stopped) {
        const px = (await futTicker(sym)).last;
        if (px > 0 && dir * (px / my.avg - 1) * 100 <= C.stopPct) {
          s.stopped = true; dirty = true;
          await notify(env, `🛑 <b>Стоп ${C.stopPct} %</b> ${fname(k)}: ціна ${fmt(px)}, наш вхід ${fmt(my.avg)} → закриваю`);
        }
      }
      if (s.stopped) s.tgt = 0;
      // 3) what changed on our side since the last check
      if (cur !== (s.vol || 0)) {
        if (cur > (s.vol || 0)) {
          if (!s.vol) s.at = Date.now();
          await notify(env, `${long ? "🟢" : "🔴"} <b>${fname(k)}</b>: ${s.vol ? "додано" : "відкрито"} — тепер ${fmt(cur)} конт. ≈ ${(cur * D.cs * my.avg).toFixed(0)} $ по ${fmt(my.avg)} (плече ${my.lev || lev}, вхід №${s.n})`);
        } else if (cur > 0) await notify(env, `🟠 <b>${fname(k)}</b>: закрито частину — лишилось ${fmt(cur)} конт.`);
        else await futClosed(env, k, s);
        s.vol = cur; s.avg = my?.avg || s.avg; dirty = true;
      }
      // 4) bring our position to the target with an IOC limit at the best price
      if (cur !== s.tgt && isLive(env)) {
        const tk = await futTicker(sym);
        if (cur < s.tgt) {
          const px = long ? tk.ask : tk.bid, ref = m?.avg || px, gap = dir * (px / ref - 1);
          const lim = await futLimits(env);
          if (blocked) {
            s.tgt = cur; if (!cur) s.n = 0; dirty = true; // MEXC kept refusing this coin → stop trying for a day
          } else if (!main) {
            // the main account is not visible right now → open nothing
          } else if (lim.ban && Date.now() - lim.ban < 30 * 60_000) {
            // opening is forbidden by MEXC (6002): wait, retry every 30 min
          } else if (px > 0 && gap <= FUT_CHASE) {
            s.gap = null;
            const vol = fvol(s.tgt - cur, D);
            try {
              await futOrder(env, sym, long ? 1 : 3, vol, px * (1 + dir * FUT_SLIP), D, lev);
              if (lim.rej[sym]) { delete lim.rej[sym]; await saveLimits(env, lim); }
              if (lim.ban) { delete lim.ban; await saveLimits(env, lim); await notify(env, "✅ MEXC знову дозволяє відкривати позиції — копіювання продовжується."); }
            } catch (e) {
              dirty = true;
              if (e.code === "6002") {
                const first = !lim.ban;
                lim.ban = Date.now(); await saveLimits(env, lim);
                if (first) await notify(env, "🚫 MEXC заборонив 2-му акаунту відкривати нові позиції (код 6002). Нові входи поки не відкриваю, пробую раз на 30 хв; відкриті позиції закриваю як завжди. Причину MEXC пише в листі або в повідомленнях застосунку.");
              } else if (await futRejected(env, lim, sym)) {
                s.tgt = cur; if (!cur) s.n = 0; // more than 4 refusals on this coin → blocked for a day
              } else if (e.code === "8819") {
                // the exchange lowered the position size limit → halve this entry (never below FUT_MIN_USD) and remember it
                const usdTry = vol * D.cs * px, half = fvol(Math.max(usdTry / 2, C.futMin) / (px * D.cs), D);
                if (usdTry > C.futMin * 1.05 && half >= D.minVol && half < vol) {
                  s.tgt = floorTo(cur + half, D.vs);
                  lim.caps[sym] = { usd: Math.floor(half * D.cs * px), at: Date.now() }; await saveLimits(env, lim);
                  if (!lim.told || Date.now() - lim.told > 24 * 3600e3) { lim.told = Date.now(); await saveLimits(env, lim); await notify(env, `📏 ${esc(coin(sym))}: MEXC обмежив розмір позиції (код 8819). Пробую менший вхід на цій монеті: ≈${lim.caps[sym].usd} $ замість ${C.futUsd} $. Інші монети — як завжди.`); }
                } else {
                  s.tgt = cur; if (!cur) s.n = 0;
                  await notify(env, `⚠️ ${fname(k)}: MEXC не дає відкрити навіть ${C.futMin} $ (ліміт розміру, код 8819) — пропускаю.`);
                }
              } else throw e;
            }
          } else if (px > 0) {
            // the price already ran away from the main's entry → wait for it to come back within 1 %
            s.gap = Math.round(gap * 10000) / 100; dirty = true;
            if (!s.waitNote) {
              s.waitNote = Date.now();
              await notify(env, `⏳ <b>${fname(k)}</b>: ціна вже на ${s.gap} % гірша за вхід основного (${fmt(ref)} → ${fmt(px)}). Входжу лише в межах ${FUT_CHASE * 100} % — чекаю, доки ціна повернеться. Якщо основний закриє раніше, угоди не буде.`);
            }
          }
        } else {
          const px = long ? tk.bid : tk.ask;
          if (px > 0) await futOrder(env, sym, long ? 4 : 2, fvol(cur - s.tgt, D) || cur, px * (1 - dir * FUT_CLOSE_SLIP), D, my?.lev || lev);
        }
      }
      if (!mv && !cur && !s.tgt) { delete st.pos[k]; dirty = true; }
    } catch (e) {
      await errOnce(env, s || (looseErr[k] ||= {}), `❌ Ф'ючерси ${esc(fname(k))}: ${esc(e.message)}`);
    }
  }
  if (first) {
    st.init = Date.now();
    const skipped = Object.keys(st.pos).filter((k) => st.pos[k].skip).map(fname);
    await notify(env, `✅ <b>Копіювання ф'ючерсів запущено</b> (LONG і SHORT, ${C.futUsd} $ на вхід, плече ${C.futLev}, ізольована маржа). Купівля на споті вимкнена.` +
      (skipped.length ? `\nВже відкриті позиції основного не копіюю: ${esc(skipped.join(", "))}` : ""));
  }
  if (dirty) await env.PHOTOS.put(KV_FUT, JSON.stringify(st));
  if (mainErr) throw Object.assign(new Error(`не можу прочитати позиції ОСНОВНОГО акаунта (${mainErr.message}). Нові угоди не копіюю; стопи на 2-му акаунті працюють.`), { cause: mainErr.cause });
}

// ---------- one cron run ----------
async function run(env) {
  if (!env.MAIN_KEY || !env.COPY_KEY) return;
  const st = await loadState(env);
  await futDaily(env, st.paused).catch(() => {});
  await applyUnban(env).catch(() => {});
  if (st.paused) return;
  const start = Date.now();
  while (true) {
    let ok = true;
    // while the futures copier runs, the spot part only closes old lots: its errors repeat the futures ones, so they are only logged
    await syncOnce(env, st).catch(async (e) => { ok = false; if (cfg(env).futOn) return console.error("spot:", e.message); await (isNetErr(e) ? netFail(env, e) : errOnce(env, looseErr._run ||= {}, `❌ Копіювальник: ${esc(e.message)}`)); });
    await futSync(env).catch(async (e) => { ok = false; await (isNetErr(e) ? netFail(env, e) : errOnce(env, looseErr._fut ||= {}, `❌ Ф'ючерси: ${esc(e.message)}`)); });
    if (ok) await netOk(env);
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
  if (C.futOn) {
    const fs = (await env.PHOTOS.get(KV_FUT, "json")) || { pos: {} };
    let free = "?";
    try { free = (await futAvail(env)).toFixed(2); } catch {}
    lines.push(`Ф'ючерси: ▶️ увімкнено · ${C.futUsd} $ на вхід (мінімум ${C.futMin} $), плече ${C.futLev}, до ${C.maxCoins || "∞"} монет · вільно ${free} USDT · заробіток ${money(Number(await env.PHOTOS.get(KV_FPNL)) || 0)}`);
    const flog = (await env.PHOTOS.get(KV_FLOG, "json")) || [];
    if (flog.length) lines.push("  Закриті угоди: " + statLine(futStats(flog)).replace(/<[^>]+>/g, ""));
    for (const [k, s] of Object.entries(fs.pos)) lines.push(`  ${fname(k)}: ${s.skip ? "не копіюю (був відкритий до старту)" : `входів ${s.n}, у нас ${s.vol || 0} конт. (ціль ${s.tgt})${s.stopped ? " · спрацював стоп" : ""}${s.gap != null && (s.vol || 0) < s.tgt ? ` · ⏳ чекаю ціну: зараз на ${s.gap} % гірша за вхід основного (входжу в межах ${FUT_CHASE * 100} %)` : ""}`}`);
  } else lines.push("Ф'ючерси: вимкнено");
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
        case "/unban": {
          const coins = coinList(url.searchParams.get("coin"));
          const g = await loadGuard(env);
          if (!coins.length) {
            const bans = Object.entries(g.ban).filter(([, t]) => t > Date.now()).map(([b, t]) => `${b} до ${kyivDay(t)}`);
            return new Response(bans.length ? `На паузі: ${bans.join(", ")}\nЗняти: /unban?key=…&coin=НАЗВА` : "Монет на паузі немає.", { headers: { "content-type": "text/plain; charset=utf-8" } });
          }
          const done = await unban(env, coins);
          return new Response(done.length ? `Знято з паузи: ${done.join(", ")}` : `${coins.join(", ")}: не була на паузі (лічильник мінусів обнулено)`, { headers: { "content-type": "text/plain; charset=utf-8" } });
        }
        case "/daily": { const t = await futDailyText(env, (await loadState(env)).paused); await notify(env, t); return new Response(t.replace(/<[^>]+>/g, ""), { headers: { "content-type": "text/plain; charset=utf-8" } }); }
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
        default: return new Response("/status /pause /resume /reset /history /report /futtest /daily /unban");
      }
    } catch (e) {
      return new Response("error: " + e.message, { status: 500 });
    }
  },
};
