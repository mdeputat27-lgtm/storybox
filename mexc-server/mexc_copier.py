#!/usr/bin/env python3
"""MEXC futures copier — Python version (one file, standard library only, Python 3.9+).

The 2nd account copies the main account's futures positions, LONG and SHORT:
  * every new entry of the main (open or add) -> +FUT_USD position on the same side, leverage FUT_LEV, isolated margin;
  * the main reduces -> we reduce in the same proportion; the main closes -> we close;
  * orders are IOC limits at the best price (a limit at the market price, nothing rests in the order book):
    open no more than 1 % worse than the main's average entry, close within 1 % of the best bid/ask;
  * guards: MAX_ORDERS entries in total, MAX_PER_COIN per coin, stop STOP_PCT % of price, SKIP_COINS,
    losses on a coin since its last profitable close add up and past BAN_MIN_LOSS $ the coin is paused
    BAN_DAYS days (BAN_AFTER=0 turns this off), no new entries after a loss of
    DAY_LOSS_USD in a day (Kyiv time), at least RESERVE_USD of free margin always stays;
  * positions the main already had when the copier started are not copied;
  * Telegram: every open / close with the result, a daily report at 09:00 Kyiv;
  * HTTP (add ?key=ACCESS_KEY): /status /pause /resume /daily /futtest /unban?coin=GALA

Settings come from environment variables or from the file ENV_FILE (default /etc/mexc-copier.env), lines KEY=VALUE:
  MAIN_KEY, MAIN_SECRET   API key of the main account (read only is enough)
  COPY_KEY, COPY_SECRET   API key of the 2nd account (futures trading on, withdrawals OFF)
  BOT_TOKEN, OWNER_CHAT   Telegram bot token and your chat id
  ACCESS_KEY              password for the HTTP links
  LIVE=1                  real orders (without it: test mode, nothing is sent to the exchange)
  PORT=8080, STATE_FILE=/var/lib/mexc-copier/py-state.json, CONFIG_URL (optional config.json to pull every 3 min)
  FUT_USD=200 FUT_LEV=3 MAX_ORDERS=8 MAX_PER_COIN=3 STOP_PCT=-10 RESERVE_USD=100
  SKIP_COINS=GUA,BTW BAN_AFTER=2 BAN_MIN_LOSS=2 BAN_DAYS=7 DAY_LOSS_USD=30

Run:  python3 mexc_copier.py
Run only ONE copier at a time (stop the old one first: systemctl stop mexc-copier), otherwise every trade is doubled.
"""
import hashlib
import hmac
import json
import math
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from zoneinfo import ZoneInfo
    KYIV = ZoneInfo("Europe/Kyiv")
except Exception:  # no tz database: fixed UTC+2
    KYIV = timezone(timedelta(hours=2))

BASE = "https://api.mexc.com"
POLL_SEC = 10
ERR_COOLDOWN = 600
CHASE, SLIP, CLOSE_SLIP = 0.01, 0.002, 0.01


# ---------- settings ----------
def load_env(path):
    env = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    env.update(os.environ)
    return env


ENV = load_env(os.environ.get("ENV_FILE", "/etc/mexc-copier.env"))
LIMITS = {"FUT_USD": (5, 5000), "FUT_LEV": (1, 20), "MAX_ORDERS": (1, 30), "MAX_PER_COIN": (0, 30), "STOP_PCT": (-50, -1),
          "RESERVE_USD": (0, 100000), "BAN_AFTER": (0, 20), "BAN_MIN_LOSS": (0, 1000), "BAN_DAYS": (0, 60), "DAY_LOSS_USD": (0, 100000), "FUT_ON": (0, 1),
          "FUT_MIN_USD": (5, 5000), "MAX_COINS": (0, 50)}
CFG = {"FUT_USD": 200, "FUT_LEV": 3, "MAX_ORDERS": 8, "MAX_PER_COIN": 3, "STOP_PCT": -10, "RESERVE_USD": 100,
       "BAN_AFTER": 2, "BAN_MIN_LOSS": 2, "BAN_DAYS": 7, "DAY_LOSS_USD": 30, "FUT_ON": 1, "FUT_MIN_USD": 100, "MAX_COINS": 0, "SKIP_COINS": "GUA,BTW"}


def apply_settings(src, notify_changes=False):
    changed = []
    for k, (lo, hi) in LIMITS.items():
        if k not in src:
            continue
        try:
            v = float(src[k])
        except (TypeError, ValueError):
            continue
        if lo <= v <= hi and v != CFG[k]:
            changed.append(f"{k}: {CFG[k]} → {v:g}")
            CFG[k] = v
    if isinstance(src.get("UNBAN"), str):
        CFG["UNBAN"] = src["UNBAN"]
    if isinstance(src.get("SKIP_COINS"), str) and src["SKIP_COINS"] != CFG["SKIP_COINS"]:
        changed.append(f"SKIP_COINS: {CFG['SKIP_COINS'] or '—'} → {src['SKIP_COINS'] or '—'}")
        CFG["SKIP_COINS"] = src["SKIP_COINS"]
    if changed and notify_changes:
        notify("⚙️ Налаштування копіювальника змінено:\n" + esc("\n".join(changed)))


apply_settings(ENV)
LIVE = ENV.get("LIVE") == "1"


def skip_coins():
    return [c for c in CFG["SKIP_COINS"].upper().replace(" ", ",").split(",") if c]


# ---------- state (one JSON file) ----------
STATE_FILE = ENV.get("STATE_FILE", "/var/lib/mexc-copier/py-state.json")
LOCK = threading.RLock()


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {}
    st.setdefault("paused", False)
    st.setdefault("fut", {"init": 0, "pos": {}})
    st.setdefault("guard", {"ban": {}, "streak": {}})
    st.setdefault("log", [])
    st.setdefault("pnl", 0.0)
    st.setdefault("daily", "")
    return st


STATE = load_state()


def save_state():
    with LOCK:
        os.makedirs(os.path.dirname(STATE_FILE) or ".", exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(STATE, f)
        os.replace(tmp, STATE_FILE)


# ---------- helpers ----------
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def money(v):
    return f"{'+' if v >= 0 else '−'}{abs(v):.2f} $"


def fmt(v):
    return f"{float(v):.6g}"


def kyiv_day(ts=None):
    return datetime.fromtimestamp(ts if ts is not None else time.time(), KYIV).strftime("%Y-%m-%d")


def coin(sym):
    return sym.split("_")[0]


def fname(k):
    return f"{'LONG' if k.endswith(':L') else 'SHORT'} {coin(k.split(':')[0])}"


def trades(n):
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} угода"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} угоди"
    return f"{n} угод"


def http(method, url, body=None, headers=None, timeout=15):
    req = urllib.request.Request(url, data=body.encode() if body is not None else None, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def get_json(url):
    try:
        return json.loads(http("GET", url)[1])
    except Exception:
        return {}


def notify(text):
    if not ENV.get("BOT_TOKEN") or not ENV.get("OWNER_CHAT"):
        print(text)
        return False
    body = json.dumps({"chat_id": ENV["OWNER_CHAT"], "text": text, "parse_mode": "HTML", "disable_web_page_preview": True})
    try:
        return http("POST", f"https://api.telegram.org/bot{ENV['BOT_TOKEN']}/sendMessage", body, {"Content-Type": "application/json"})[0] == 200
    except Exception as e:
        print("telegram:", e)
        return False


LAST_ERR = {}
# Short network blips are not worth a message (the bot retries every 10 s): tell only after 5+ minutes without MEXC.
NET = {"since": 0.0, "told": 0.0}
NET_WORDS = ("urlopen error", "timed out", "Connection reset", "Connection refused", "Name or service not known",
             "Temporary failure in name resolution", "Network is unreachable", "Remote end closed", "EOF occurred")


def net_fail(why):
    now = time.time()
    NET["since"] = NET["since"] or now
    if now - NET["since"] >= 300 and now - NET["told"] >= 1800:
        NET["told"] = now
        notify(f"📡 Сервер не може достукатися до MEXC уже {round((now - NET['since']) / 60)} хв ({esc(str(why)[:120])}). "
               "Бот пробує кожні 10 с; відкриті угоди залишаються на біржі.")


def net_ok():
    if NET["told"]:
        notify(f"✅ Зв'язок з MEXC відновився (перерва {round((time.time() - NET['since']) / 60)} хв).")
    NET["since"] = NET["told"] = 0.0


def err_once(key, text):
    if any(w in text for w in NET_WORDS):
        return net_fail(text)
    if time.time() - LAST_ERR.get(key, 0) < ERR_COOLDOWN:
        return
    LAST_ERR[key] = time.time()
    notify(text)


# ---------- MEXC futures API ----------
def fut(key, secret, method, path, params=None):
    """Signed futures request. Signature = HMAC_SHA256(secret, apiKey + timestamp + query or body)."""
    t = str(int(time.time() * 1000))
    url, body = BASE + path, None
    if method == "GET":
        qs = "&".join(f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in sorted((params or {}).items()))
        sign = key + t + qs
        if qs:
            url += "?" + qs
    else:
        body = params if isinstance(params, str) else json.dumps(params, separators=(",", ":"))
        sign = key + t + body
    sig = hmac.new(secret.encode(), sign.encode(), hashlib.sha256).hexdigest()
    status, txt = http(method, url, body, {"ApiKey": key, "Request-Time": t, "Signature": sig,
                                           "Content-Type": "application/json", "Recv-Window": "30"})
    try:
        return json.loads(txt)
    except ValueError:
        return {"success": False, "code": f"HTTP {status}", "message": txt[:200]}


def main_api(method, path, params=None):
    return fut(ENV["MAIN_KEY"], ENV["MAIN_SECRET"], method, path, params)


def copy_api(method, path, params=None):
    return fut(ENV["COPY_KEY"], ENV["COPY_SECRET"], method, path, params)


def positions(api):
    """Open positions → {"XDP_USDT:L": {vol, avg, lev}}."""
    j = api("GET", "/api/v1/private/position/open_positions")
    if not j.get("success"):
        raise RuntimeError(f"позиції ф'ючерсів: {j.get('code')} {j.get('message', '')}")
    out = {}
    for p in j.get("data") or []:
        vol = float(p.get("holdVol") or 0)
        if vol <= 0:
            continue
        k = f"{p['symbol']}:{'L' if int(p['positionType']) == 1 else 'S'}"
        m = out.setdefault(k, {"vol": 0.0, "cost": 0.0, "lev": int(p.get("leverage") or 0)})
        m["cost"] += vol * float(p.get("holdAvgPrice") or p.get("openAvgPrice") or 0)
        m["vol"] += vol
    for m in out.values():
        m["avg"] = m["cost"] / m["vol"]
    return out


DETAILS = {}


def detail(sym):
    if sym not in DETAILS:
        d = get_json(f"{BASE}/api/v1/contract/detail?symbol={sym}").get("data")
        if not isinstance(d, dict):
            raise RuntimeError("немає даних контракту")
        ps = int(d.get("priceScale") or 0)
        DETAILS[sym] = {"cs": float(d["contractSize"]), "minVol": float(d.get("minVol") or 1), "vu": float(d.get("volUnit") or 1),
                        "vs": int(d.get("volScale") or 0), "ps": ps, "pu": float(d.get("priceUnit") or 10 ** -ps),
                        "maxLev": int(d.get("maxLeverage") or 20), "ok": int(d.get("state", 0)) == 0}
    return DETAILS[sym]


def ticker(sym):
    d = get_json(f"{BASE}/api/v1/contract/ticker?symbol={sym}").get("data") or {}
    return {"bid": float(d.get("bid1") or 0), "ask": float(d.get("ask1") or 0), "last": float(d.get("lastPrice") or 0)}


def fvol(v, D):
    n = math.floor(v / D["vu"] + 1e-9) * D["vu"]
    m = 10 ** D["vs"]
    return math.floor(n * m + 1e-9) / m


def num(v, decimals):
    return f"{v:.{decimals}f}" if decimals > 0 else str(int(round(v)))


def order(sym, side, vol, price, D, lev):
    """IOC limit. side: 1 open long, 2 close short, 3 open short, 4 close long."""
    n = price / D["pu"]
    n = math.ceil(n - 1e-9) if side in (1, 2) else math.floor(n + 1e-9)
    px = num(n * D["pu"], D["ps"])
    body = f'{{"symbol":"{sym}","price":{px},"vol":{num(vol, D["vs"])},"leverage":{int(lev)},"side":{side},"type":3,"openType":1}}'
    j = copy_api("POST", "/api/v1/private/order/submit", body)
    if not j.get("success"):
        e = RuntimeError(f"ордер не прийнято: {j.get('code')} {j.get('message', '')}")
        e.code = str(j.get("code"))
        raise e


def free_usdt():
    j = copy_api("GET", "/api/v1/private/account/assets")
    u = next((x for x in j.get("data") or [] if x.get("currency") == "USDT"), {})
    return float(u.get("availableBalance") or 0), float(u.get("equity") or u.get("cashBalance") or u.get("availableBalance") or 0)


# ---------- guards: pause a coin after losses in a row, daily loss limit ----------
def guard():
    g = STATE["guard"]
    if g.get("day") != kyiv_day():
        g.update(day=kyiv_day(), dayPnl=0.0, dayWarned=False)
    return g


def track_result(base, pnl):
    g, msgs = guard(), []
    g["dayPnl"] += pnl
    run = g.setdefault("run", {})
    if pnl < 0:
        run[base] = run.get(base, 0) + pnl  # losses on this coin since its last profitable close
        if CFG["BAN_AFTER"] > 0 and CFG["BAN_DAYS"] > 0 and run[base] < -CFG["BAN_MIN_LOSS"]:
            g["ban"][base] = time.time() + CFG["BAN_DAYS"] * 86400
            msgs.append(f"⛔️ <b>{esc(base)}</b>: мінус по монеті з останнього плюса {money(run[base])} (більше {CFG['BAN_MIN_LOSS']:g} $) → не копіюю {CFG['BAN_DAYS']:g} дн. (до {kyiv_day(g['ban'][base])})")
            run[base] = 0
    else:
        run[base] = 0
    if CFG["DAY_LOSS_USD"] > 0 and g["dayPnl"] <= -CFG["DAY_LOSS_USD"] and not g["dayWarned"]:
        g["dayWarned"] = True
        msgs.append(f"🧯 <b>Денний ліміт мінуса</b>: за сьогодні {money(g['dayPnl'])} (ліміт −{CFG['DAY_LOSS_USD']:g} $) → нових входів до завтра не роблю. Відкриті угоди працюють як і раніше.")
    if msgs:
        notify("\n".join(msgs))


def coin_list(v):
    return [c for c in str(v or "").upper().replace(",", " ").split() if c[:1].isalpha() and c.isalnum()]


def unban(coins):
    """Take coins off the pause. Also: UNBAN in config.json (each new value is done once)."""
    g, done = guard(), []
    for c in coins:
        if g["ban"].pop(c, None):
            done.append(c)
        g.setdefault("run", {})[c] = 0
    if done:
        notify(f"✅ Знято з паузи: <b>{esc(', '.join(done))}</b> — знову копіюю.")
    return done


def apply_unban():
    v = str(CFG.get("UNBAN") or "").strip()
    if v and STATE.get("unbanDone") != v:
        STATE["unbanDone"] = v
        unban(coin_list(v))


def block_reason(sym, lev):
    """Why a new entry must not be copied ("" = copy it)."""
    base, g, pos = coin(sym), guard(), STATE["fut"]["pos"]
    if base.upper() in skip_coins():
        return "монета в чорному списку"
    if g["ban"].get(base, 0) > time.time():
        return f"монета на паузі після мінусів до {kyiv_day(g['ban'][base])}"
    if CFG["DAY_LOSS_USD"] > 0 and g["dayPnl"] <= -CFG["DAY_LOSS_USD"]:
        return f"денний ліміт мінуса ({money(g['dayPnl'])})"
    total = sum(s.get("n", 0) for s in pos.values())
    if CFG["MAX_COINS"] > 0:
        coins = {k.split(":")[0] for k, s in pos.items() if not s.get("skip") and (s.get("n", 0) > 0 or s.get("vol", 0) > 0)}
        if sym not in coins and len(coins) >= CFG["MAX_COINS"]:
            return f"уже {len(coins)} монет одночасно (ліміт {CFG['MAX_COINS']:g})"
    if total >= CFG["MAX_ORDERS"]:
        return f"уже {total} входів (ліміт {CFG['MAX_ORDERS']:g})"
    mine = sum(s.get("n", 0) for k, s in pos.items() if k.startswith(sym + ":"))
    if CFG["MAX_PER_COIN"] > 0 and mine >= CFG["MAX_PER_COIN"]:
        return f"на цій монеті вже {mine} входів (ліміт {CFG['MAX_PER_COIN']:g})"
    free, need = free_usdt()[0], CFG["FUT_USD"] / lev
    if free - need < CFG["RESERVE_USD"]:
        return f"вільно {free:.0f} $ на ф'ючерсах, а після застави {need:.0f} $ має лишатися щонайменше {CFG['RESERVE_USD']:g} $"
    return ""


def report_closed(k, s):
    sym, ptype, p = k.split(":")[0], 1 if k.endswith(":L") else 2, None
    for i in range(3):
        if i:
            time.sleep(2)
        j = copy_api("GET", "/api/v1/private/position/list/history_positions", {"symbol": sym, "page_num": 1, "page_size": 10})
        data = j.get("data") if j.get("success") else []
        items = data if isinstance(data, list) else (data or {}).get("resultList") or []
        items = [x for x in items if int(x.get("positionType", 0)) == ptype and float(x.get("updateTime") or 0) >= (s.get("at", 0) - 60) * 1000]
        if items:
            p = max(items, key=lambda x: float(x.get("updateTime") or 0))
            break
    if not p:
        notify(f"🏁 <b>{esc(fname(k))} закрито</b> (результат подивіться в історії позицій MEXC)")
        return
    pnl = float(p.get("realised") or 0)
    STATE["pnl"] += pnl
    STATE["log"] = (STATE["log"] + [{"t": time.time(), "k": k, "pnl": pnl}])[-2000:]
    notify(f"🏁 <b>{esc(fname(k))} закрито</b>: вхід {fmt(p.get('openAvgPrice') or s.get('avg') or 0)} → вихід {fmt(p.get('closeAvgPrice') or 0)} · "
           f"<b>{money(pnl)}</b>\n💼 Всього на ф'ючерсах: <b>{money(STATE['pnl'])}</b>")
    track_result(coin(sym), pnl)


# ---------- MEXC limits on the 2nd account ----------
# 8819 = position size limit lowered → halve the entry until accepted, remember that size for this coin for 24 h.
# 6002 = opening positions forbidden → one message, retry every 30 min.
def limits():
    lim = STATE.setdefault("limits", {})
    caps, rej, block = lim.setdefault("caps", {}), lim.setdefault("rej", {}), lim.setdefault("block", {})
    for sym in [s for s, c in caps.items() if time.time() - c["at"] > 86400]:
        del caps[sym]
    for sym in [s for s, r in rej.items() if time.time() - r["at"] > 86400]:
        del rej[sym]
    for sym in [s for s, t in block.items() if t < time.time()]:
        del block[sym]
    return lim


REJ_MAX = 4  # MEXC refused to open a coin more than 4 times → do not try that coin for 1 day, quietly


def rejected(lim, sym):
    r = lim["rej"].setdefault(sym, {"n": 0})
    r["n"] += 1
    r["at"] = time.time()
    if r["n"] <= REJ_MAX:
        return False
    lim["block"][sym] = time.time() + 86400
    del lim["rej"][sym]
    until = datetime.fromtimestamp(lim["block"][sym], KYIV).strftime("%d.%m %H:%M")
    notify(f"⛔️ <b>{esc(coin(sym))}</b>: MEXC {r['n']} разів не дав відкрити позицію → цю монету не пробую 1 добу (до {until}).")
    return True


def blocked(sym):
    return limits()["block"].get(sym, 0) > time.time()


def open_with_limits(k, s, sym, long, cur, D, lev, px):
    lim, d = limits(), 1 if long else -1
    if blocked(sym):
        s["tgt"] = cur
        s["n"] = s["n"] if cur else 0
        return
    if lim.get("ban") and time.time() - lim["ban"] < 1800:
        return
    vol = fvol(s["tgt"] - cur, D)
    try:
        order(sym, 1 if long else 3, vol, px * (1 + d * SLIP), D, lev)
        lim["rej"].pop(sym, None)
        if lim.pop("ban", None):
            notify("✅ MEXC знову дозволяє відкривати позиції — копіювання продовжується.")
    except RuntimeError as e:
        code = getattr(e, "code", "")
        if code == "6002":
            first = not lim.get("ban")
            lim["ban"] = time.time()
            if first:
                notify("🚫 MEXC заборонив 2-му акаунту відкривати нові позиції (код 6002). Нові входи поки не відкриваю, пробую раз на 30 хв; "
                       "відкриті позиції закриваю як завжди. Причину MEXC пише в листі або в повідомленнях застосунку.")
        elif rejected(lim, sym):
            s["tgt"] = cur
            s["n"] = s["n"] if cur else 0
        elif code == "8819":
            usd_try = vol * D["cs"] * px  # halve the entry, never below FUT_MIN_USD
            half = fvol(max(usd_try / 2, CFG["FUT_MIN_USD"]) / (px * D["cs"]), D)
            if usd_try > CFG["FUT_MIN_USD"] * 1.05 and half >= D["minVol"] and half < vol:
                s["tgt"] = round(cur + half, D["vs"])
                cap = math.floor(half * D["cs"] * px)
                lim["caps"][sym] = {"usd": cap, "at": time.time()}
                if time.time() - lim.get("told", 0) > 86400:
                    lim["told"] = time.time()
                    notify(f"📏 {esc(coin(sym))}: MEXC обмежив розмір позиції (код 8819). Пробую менший вхід на цій монеті: ≈{cap} $ замість {CFG['FUT_USD']:g} $. Інші монети — як завжди.")
            else:
                s["tgt"] = cur
                s["n"] = s["n"] if cur else 0
                notify(f"⚠️ {esc(fname(k))}: MEXC не дає відкрити навіть {CFG['FUT_MIN_USD']:g} $ (ліміт розміру, код 8819) — пропускаю.")
        else:
            raise


# ---------- the copier ----------
def sync():
    if CFG["FUT_ON"] != 1:
        return
    fs = STATE["fut"]
    first = not fs["init"]
    if first:
        m = copy_api("GET", "/api/v1/private/position/position_mode")
        if m.get("success") and int(m.get("data") or 1) == 2:
            err_once("_mode", "❌ Ф'ючерси 2-го акаунта в режимі «одностороння позиція». Увімкніть у MEXC режим хеджування (Hedge mode) — тоді копіювання запрацює.")
            return
    # If the main account cannot be read (bad/expired key, MEXC error), nothing is opened or closed by the main's
    # moves, but our own stops still work — the positions of the 2nd account are never left without protection.
    main, main_err = None, None
    try:
        main = positions(main_api)
    except Exception as e:
        if first:
            raise
        main_err = e
    mine = positions(copy_api)
    for k in set(main or {}) | set(fs["pos"]):
        s = fs["pos"].get(k)
        if main is None and s is None:
            continue
        m, my = (main or {}).get(k), mine.get(k)
        mv = (m or {}).get("vol", 0.0) if main is not None else s["mv"]
        cur = (my or {}).get("vol", 0.0)
        try:
            if s is None:
                if not mv:
                    continue
                s = fs["pos"][k] = {"skip": True, "mv": mv} if first else {"mv": 0.0, "n": 0, "tgt": 0.0, "vol": 0.0}
            if s.get("skip"):
                if not mv:
                    del fs["pos"][k]
                continue
            sym, long = k.split(":")[0], k.endswith(":L")
            d = 1 if long else -1
            D = detail(sym)
            lev = min(CFG["FUT_LEV"], D["maxLev"])
            # 1) the main opened / added / reduced / closed
            if mv > s["mv"] and blocked(sym):
                pass  # MEXC kept refusing this coin → the entry is skipped quietly for a day
            elif mv > s["mv"]:
                why = "контракт зараз не торгується" if not D["ok"] else block_reason(sym, lev)
                add = 0.0
                if not why:
                    tk = ticker(sym)
                    px = tk["ask"] if long else tk["bid"]
                    usd = max(CFG["FUT_MIN_USD"], min(CFG["FUT_USD"], (limits()["caps"].get(sym) or {}).get("usd") or CFG["FUT_USD"]))
                    add = fvol(usd / (px * D["cs"]), D) if px > 0 else 0.0
                if why or add < D["minVol"]:
                    notify(f"⚠️ {esc(fname(k))}: новий вхід основного не копіюю — {why or 'мінімальний контракт більший за %g $' % CFG['FUT_USD']}")
                else:
                    s["tgt"] = round(s["tgt"] + add, D["vs"])
                    s["n"] += 1
                    s["waitNote"] = 0
            elif mv < s["mv"]:
                f = mv / s["mv"]
                s["tgt"] = fvol(s["tgt"] * f, D) if mv else 0.0
                s["n"] = max(1, round(s["n"] * f)) if mv else 0
            s["mv"] = mv
            # 2) stop: price went STOP_PCT against our average entry → close, no re-entry until the main closes
            if cur > 0 and not s.get("stopped"):
                px = ticker(sym)["last"]
                if px > 0 and d * (px / my["avg"] - 1) * 100 <= CFG["STOP_PCT"]:
                    s["stopped"] = True
                    notify(f"🛑 <b>Стоп {CFG['STOP_PCT']:g} %</b> {esc(fname(k))}: ціна {fmt(px)}, наш вхід {fmt(my['avg'])} → закриваю")
            if s.get("stopped"):
                s["tgt"] = 0.0
            # 3) what changed on our side since the last check
            if cur != s.get("vol", 0):
                if cur > s.get("vol", 0):
                    if not s.get("vol"):
                        s["at"] = time.time()
                    notify(f"{'🟢' if long else '🔴'} <b>{esc(fname(k))}</b>: {'додано' if s.get('vol') else 'відкрито'} — тепер {fmt(cur)} конт. "
                           f"≈ {cur * D['cs'] * my['avg']:.0f} $ по {fmt(my['avg'])} (плече {my['lev'] or lev:g}, вхід №{s['n']})")
                elif cur > 0:
                    notify(f"🟠 <b>{esc(fname(k))}</b>: закрито частину — лишилось {fmt(cur)} конт.")
                else:
                    report_closed(k, s)
                s["vol"] = cur
                s["avg"] = (my or {}).get("avg", s.get("avg"))
            # 4) bring our position to the target with an IOC limit at the best price
            if cur != s["tgt"] and LIVE:
                tk = ticker(sym)
                if cur < s["tgt"]:
                    px = tk["ask"] if long else tk["bid"]
                    ref = (m or {}).get("avg") or px
                    gap = d * (px / ref - 1) if px > 0 else 0
                    if main is None:
                        pass  # the main account is not visible right now → open nothing
                    elif px > 0 and gap <= CHASE:
                        s["gap"] = None
                        open_with_limits(k, s, sym, long, cur, D, lev, px)
                    elif px > 0:  # the price already ran away from the main's entry → wait for it to come back within 1 %
                        s["gap"] = round(gap * 100, 2)
                        if not s.get("waitNote"):
                            s["waitNote"] = time.time()
                            notify(f"⏳ <b>{esc(fname(k))}</b>: ціна вже на {s['gap']} % гірша за вхід основного ({fmt(ref)} → {fmt(px)}). "
                                   f"Входжу лише в межах {CHASE * 100:g} % — чекаю, доки ціна повернеться. Якщо основний закриє раніше, угоди не буде.")
                else:
                    px = tk["bid"] if long else tk["ask"]
                    if px > 0:
                        order(sym, 4 if long else 2, fvol(cur - s["tgt"], D) or cur, px * (1 - d * CLOSE_SLIP), D, (my or {}).get("lev") or lev)
            if not mv and not cur and not s["tgt"]:
                del fs["pos"][k]
        except Exception as e:
            err_once(k, f"❌ Ф'ючерси {esc(fname(k))}: {esc(e)}")
    if first:
        fs["init"] = time.time()
        skipped = [fname(k) for k, s in fs["pos"].items() if s.get("skip")]
        notify(f"✅ <b>Копіювання ф'ючерсів запущено</b>{'' if LIVE else ' (🧪 тест, ордери не ставлю)'} (LONG і SHORT, {CFG['FUT_USD']:g} $ на вхід, "
               f"плече {CFG['FUT_LEV']:g}, ізольована маржа)" + (f"\nВже відкриті позиції основного не копіюю: {esc(', '.join(skipped))}" if skipped else ""))
    if main_err:
        raise RuntimeError(f"не можу прочитати позиції ОСНОВНОГО акаунта ({main_err}). Нові угоди не копіюю; стопи на 2-му акаунті працюють.")


# ---------- statistics ----------
def stats(items):
    r = {"n": len(items), "plus": 0, "minus": 0, "pnl": 0.0, "L": [0, 0.0], "S": [0, 0.0]}
    for x in items:
        r["pnl"] += x["pnl"]
        r["plus" if x["pnl"] >= 0 else "minus"] += 1
        side = r["L"] if x["k"].endswith(":L") else r["S"]
        side[0] += 1
        side[1] += x["pnl"]
    return r


def stat_line(r):
    return (f"{trades(r['n'])} (плюс {r['plus']} / мінус {r['minus']}) · <b>{money(r['pnl'])}</b>\n"
            f"   LONG: {trades(r['L'][0])}, {money(r['L'][1])} · SHORT: {trades(r['S'][0])}, {money(r['S'][1])}")


def daily_text():
    log, y = STATE["log"], kyiv_day(time.time() - 86400)
    day = sorted((x for x in log if kyiv_day(x["t"]) == y), key=lambda x: -x["pnl"])
    lines = [f"📊 <b>Ф'ючерси — звіт за {y}</b>" + (" · ⏸ копіювання на паузі" if STATE["paused"] else "")]
    lines.append(f"Вчора: {stat_line(stats(day))}" if day else "Вчора закритих угод не було.")
    if len(day) > 1:
        lines.append(f"Найкраща: {esc(fname(day[0]['k']))} {money(day[0]['pnl'])} · найгірша: {esc(fname(day[-1]['k']))} {money(day[-1]['pnl'])}")
    if log:
        lines.append(f"З початку ({kyiv_day(STATE['fut']['init'] or log[0]['t'])}): {stat_line(stats(log))}")
    try:
        free, eq = free_usdt()
        lines.append(f"💰 Рахунок ф'ючерсів: {eq:.2f} USDT (вільно {free:.2f})")
    except Exception:
        pass
    opened = [f"{esc(fname(k))} ({s['n']} вх.)" for k, s in STATE["fut"]["pos"].items() if not s.get("skip") and s.get("vol")]
    lines.append(f"Відкрито зараз: {', '.join(opened)}" if opened else "Відкритих позицій зараз немає.")
    bans = [esc(b) for b, t in guard()["ban"].items() if t > time.time()]
    if bans:
        lines.append(f"На паузі після мінусів: {', '.join(bans)}")
    lines.append(f"⚙️ {CFG['FUT_USD']:g} $ на вхід (мінімум {CFG['FUT_MIN_USD']:g} $), плече {CFG['FUT_LEV']:g}, до {CFG['MAX_COINS'] or '∞'} монет і {CFG['MAX_ORDERS']:g} входів, стоп {CFG['STOP_PCT']:g} %, денний ліміт −{CFG['DAY_LOSS_USD']:g} $")
    return "\n".join(lines)


def daily_if_due():
    if datetime.now(KYIV).hour < 9 or STATE["daily"] == kyiv_day():
        return
    if notify(daily_text()):
        STATE["daily"] = kyiv_day()
        save_state()


def status_text():
    lines = [f"Копіювальник MEXC (ф'ючерси, Python): {'⏸ пауза' if STATE['paused'] else '▶️ працює'}{'' if LIVE else ' (🧪 тест)'}",
             f"Правила: {CFG['FUT_USD']:g} $ на вхід (мінімум {CFG['FUT_MIN_USD']:g} $), плече {CFG['FUT_LEV']:g}, до {CFG['MAX_COINS'] or '∞'} монет, {CFG['MAX_ORDERS']:g} входів (на монету до {CFG['MAX_PER_COIN']:g}), "
             f"стоп {CFG['STOP_PCT']:g} %, вільно ≥ {CFG['RESERVE_USD']:g} $, не копіюю: {', '.join(skip_coins()) or '—'}, "
             f"мінус по монеті разом більше {CFG['BAN_MIN_LOSS']:g} $ → пауза {CFG['BAN_DAYS']:g} дн., денний ліміт −{CFG['DAY_LOSS_USD']:g} $"]
    try:
        free, eq = free_usdt()
        lines.append(f"Рахунок ф'ючерсів: {eq:.2f} USDT, вільно {free:.2f}")
    except Exception as e:
        lines.append(f"Рахунок: {e}")
    g = guard()
    lines.append(f"Сьогодні: {money(g['dayPnl'])} · всього: {money(STATE['pnl'])}")
    if STATE["log"]:
        lines.append("Закриті угоди: " + stat_line(stats(STATE["log"])).replace("<b>", "").replace("</b>", ""))
    for k, s in STATE["fut"]["pos"].items():
        lines.append(f"  {fname(k)}: " + ("не копіюю (був відкритий до старту)" if s.get("skip") else
                                         f"входів {s['n']}, у нас {s.get('vol', 0):g} конт. (ціль {s['tgt']:g})" + (" · спрацював стоп" if s.get("stopped") else "")
                                         + (f" · ⏳ чекаю ціну: зараз на {s['gap']} % гірша за вхід основного (входжу в межах {CHASE * 100:g} %)"
                                            if s.get("gap") is not None and s.get("vol", 0) < s["tgt"] else "")))
    return "\n".join(lines)


def fut_test():
    out = ["ТЕСТ Ф'ЮЧЕРСІВ (2-й акаунт)"]

    def line(name, j):
        out.append(f"{'✅' if j.get('success') else '❌'} {name}: " + ("OK" if j.get("success") else f"код {j.get('code')} — {j.get('message', '')}"))
    a = copy_api("GET", "/api/v1/private/account/assets")
    line("доступ до ф'ючерсного рахунку", a)
    last = ticker("BTC_USDT")["last"]
    if not last:
        return "\n".join(out + ["❌ не вдалось узяти ціну BTC"])
    price = round(last * 0.5, 1)
    o = copy_api("POST", "/api/v1/private/order/submit", {"symbol": "BTC_USDT", "price": price, "vol": 1, "leverage": 1, "side": 1, "type": 2, "openType": 1})
    line(f"тестова лімітка LONG 1 контракт BTC по {price} (на 50 % нижче ціни — виконатись не може)", o)
    if o.get("success"):
        oid = o["data"]["orderId"] if isinstance(o.get("data"), dict) else o.get("data")
        line("скасування тестової лімітки", copy_api("POST", "/api/v1/private/order/cancel", f"[{oid}]"))
    out.append("ВИСНОВОК: " + ("✅ API ф'ючерсів відкритий." if o.get("success") else "❌ біржа не прийняла ордер — див. код вище."))
    return "\n".join(out)


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        key = urllib.parse.parse_qs(url.query).get("key", [""])[0]
        if not ENV.get("ACCESS_KEY") or key != ENV["ACCESS_KEY"]:
            return self.reply(403, "forbidden")
        try:
            with LOCK:
                if url.path == "/status":
                    return self.reply(200, status_text())
                if url.path in ("/pause", "/resume"):
                    STATE["paused"] = url.path == "/pause"
                    save_state()
                    notify("⏸ Копіювання на паузі" if STATE["paused"] else "▶️ Копіювання знову працює")
                    return self.reply(200, "paused" if STATE["paused"] else "resumed")
                if url.path == "/unban":
                    coins = coin_list(urllib.parse.parse_qs(url.query).get("coin", [""])[0])
                    if not coins:
                        bans = [f"{b} до {kyiv_day(t)}" for b, t in guard()["ban"].items() if t > time.time()]
                        return self.reply(200, f"На паузі: {', '.join(bans)}" if bans else "Монет на паузі немає.")
                    done = unban(coins)
                    save_state()
                    return self.reply(200, f"Знято з паузи: {', '.join(done)}" if done else f"{', '.join(coins)}: не була на паузі")
                if url.path == "/daily":
                    t = daily_text()
                    notify(t)
                    return self.reply(200, t.replace("<b>", "").replace("</b>", ""))
                if url.path == "/futtest":
                    t = fut_test()
                    notify(esc(t))
                    return self.reply(200, t)
            return self.reply(200, "/status /pause /resume /daily /futtest /unban")
        except Exception as e:
            return self.reply(500, str(e))

    def reply(self, code, text):
        data = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def pull_config():
    url = ENV.get("CONFIG_URL")
    if not url:
        return
    try:
        apply_settings(json.loads(http("GET", f"{url}?t={int(time.time())}")[1]), notify_changes=True)
    except Exception as e:
        print("config pull failed:", e)


def main():
    for k in ("MAIN_KEY", "MAIN_SECRET", "COPY_KEY", "COPY_SECRET"):
        if not ENV.get(k):
            raise SystemExit(f"Немає {k} — додайте його в {os.environ.get('ENV_FILE', '/etc/mexc-copier.env')} або в змінні середовища")
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", int(ENV.get("PORT", 8080))), Handler).serve_forever, daemon=True).start()
    print(f"MEXC copier (Python) started, LIVE={'1' if LIVE else '0'}, http :{ENV.get('PORT', 8080)}")
    last_cfg = 0.0
    while True:
        if time.time() - last_cfg > 180:
            pull_config()
            last_cfg = time.time()
        with LOCK:
            try:
                daily_if_due()
                apply_unban()
            except Exception as e:
                print("daily:", e)
            if not STATE["paused"]:
                try:
                    sync()
                    net_ok()
                except Exception as e:
                    err_once("_run", f"❌ Ф'ючерси: {esc(e)}")
                save_state()
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()
