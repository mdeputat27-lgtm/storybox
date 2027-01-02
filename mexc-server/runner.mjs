// Runs worker.mjs on a plain Linux server: cron every minute → loop, KV → JSON file, HTTP on PORT.
import fs from "node:fs";
import http from "node:http";
import crypto from "node:crypto";
import worker from "./worker.mjs";

const ENV_FILE = process.env.MEXC_ENV || "/etc/mexc-copier.env";
const STATE_FILE = process.env.MEXC_STATE || "/var/lib/mexc-copier/state.json";

const env = {};
for (const line of fs.readFileSync(ENV_FILE, "utf8").split("\n")) {
  const m = line.match(/^\s*([A-Z_]+)\s*=\s*(.*?)\s*$/);
  if (m) env[m[1]] = m[2].replace(/^["']|["']$/g, "");
}

let db = {};
try { db = JSON.parse(fs.readFileSync(STATE_FILE, "utf8")); } catch {}
const save = () => { fs.writeFileSync(STATE_FILE + ".tmp", JSON.stringify(db)); fs.renameSync(STATE_FILE + ".tmp", STATE_FILE); };
env.PHOTOS = {
  get: async (k, type) => {
    const v = k === "owner" ? env.OWNER_CHAT : db[k];
    return v == null ? null : type === "json" ? JSON.parse(v) : v;
  },
  put: async (k, v) => { db[k] = v; save(); },
  delete: async (k) => { delete db[k]; save(); },
};

// node runner.mjs --check : are the keys valid and does MEXC accept orders from this IP?
if (process.argv.includes("--check")) {
  const BASE = "https://api.mexc.com";
  const call = async (key, secret, method, path, params = {}) => {
    const q = new URLSearchParams({ ...params, recvWindow: "10000", timestamp: String(Date.now()) }).toString();
    const sig = crypto.createHmac("sha256", secret).update(q).digest("hex");
    const r = await fetch(`${BASE}${path}?${q}&signature=${sig}`, { method, headers: { "X-MEXC-APIKEY": key, "Content-Type": "application/json" } });
    return r.status + " " + (await r.text()).slice(0, 200);
  };
  const ip = await fetch("https://api.ipify.org").then((r) => r.text()).catch(() => "?");
  console.log("IP сервера:", ip);
  const px = Number((await (await fetch(`${BASE}/api/v3/ticker/price?symbol=BTCUSDT`)).json()).price);
  console.log("2-й акаунт, баланс:", (await call(env.COPY_KEY, env.COPY_SECRET, "GET", "/api/v3/account")).slice(0, 120));
  console.log("2-й акаунт, тест ордера (нічого не купує):",
    await call(env.COPY_KEY, env.COPY_SECRET, "POST", "/api/v3/order/test", { symbol: "BTCUSDT", side: "BUY", type: "LIMIT", quantity: "0.0001", price: String(Math.round(px * 0.5)) }));
  const t = String(Date.now());
  const sig = crypto.createHmac("sha256", env.MAIN_SECRET).update(env.MAIN_KEY + t).digest("hex");
  const r = await fetch("https://contract.mexc.com/api/v1/private/position/open_positions", { headers: { ApiKey: env.MAIN_KEY, "Request-Time": t, Signature: sig, "Content-Type": "application/json" } });
  console.log("Основний акаунт, позиції:", r.status, (await r.text()).slice(0, 120));
  process.exit(0);
}

// HTTP: http://IP:PORT/status?key=ACCESS_KEY  (/pause /resume /reset /history)
const PORT = Number(env.PORT) || 8080;
http.createServer(async (req, res) => {
  try {
    const r = await worker.fetch(new Request(`http://localhost${req.url}`, { headers: req.headers }), env);
    res.writeHead(r.status, { "content-type": r.headers.get("content-type") || "text/plain; charset=utf-8" });
    res.end(await r.text());
  } catch (e) { res.writeHead(500); res.end(String(e.message)); }
}).listen(PORT);

// Every request gives up after 20 s, so one hung connection cannot stall the loop.
{ const f = globalThis.fetch; globalThis.fetch = (u, o = {}) => f(u, { signal: AbortSignal.timeout(20_000), ...o }); }

// Settings from GitHub (config.json next to this file in the repo): only these keys, only sane values.
const CONFIG_URL = env.CONFIG_URL || "https://raw.githubusercontent.com/mdeputat27-lgtm/storybox/claude/kind-gates-2av3uo/mexc-server/config.json";
const LIMITS = { ENTRY_PCT: [-20, 0], MAX_ORDERS: [1, 30], USD_MIN: [5, 2000], USD_MAX: [5, 2000], RESERVE_USD: [0, 100000], MAX_PER_COIN: [0, 30], STOP_PCT: [-50, -1], BAN_AFTER: [0, 20], BAN_MIN_LOSS: [0, 1000], BAN_DAYS: [0, 60], DAY_LOSS_USD: [0, 100000], BREAKEVEN: [0, 1], FUT_ON: [0, 1], FUT_USD: [5, 5000], FUT_LEV: [1, 20], FUT_MIN_USD: [5, 5000], MAX_COINS: [0, 50] };
async function pullConfig() {
  try {
    const r = await fetch(`${CONFIG_URL}?t=${Date.now()}`);
    if (!r.ok) return;
    const c = await r.json();
    const changed = [];
    for (const [k, [lo, hi]] of Object.entries(LIMITS)) {
      const v = Number(c[k]);
      if (c[k] === undefined || !Number.isFinite(v) || v < lo || v > hi || String(v) === env[k]) continue;
      changed.push(`${k}: ${env[k] ?? "—"} → ${v}`);
      env[k] = String(v);
    }
    for (const k of ["SKIP_COINS", "UNBAN"]) {
      if (typeof c[k] === "string" && c[k] !== (env[k] || "")) {
        if (k === "SKIP_COINS") changed.push(`${k}: ${env[k] || "—"} → ${c[k] || "—"}`);
        env[k] = c[k];
      }
    }
    if (Number(env.USD_MIN) > Number(env.USD_MAX)) env.USD_MAX = env.USD_MIN;
    if (changed.length && env.BOT_TOKEN && env.OWNER_CHAT) {
      await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/sendMessage`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ chat_id: env.OWNER_CHAT, text: "⚙️ Налаштування копіювальника змінено:\n" + changed.join("\n") }),
      });
    }
    if (changed.length) console.log("config:", changed.join(", "));
  } catch (e) { console.error("config pull failed:", e.message); }
}
await pullConfig();
setInterval(pullConfig, 3 * 60_000);

console.log(`MEXC copier started, LIVE=${env.LIVE || "0"}, http :${PORT}`);
while (true) {
  const t0 = Date.now();
  let job = Promise.resolve();
  try { await worker.scheduled({}, env, { waitUntil: (p) => { job = p; } }); await job; }
  catch (e) { console.error("run error:", e); }
  await new Promise((r) => setTimeout(r, Math.max(1000, 60_000 - (Date.now() - t0))));
}
