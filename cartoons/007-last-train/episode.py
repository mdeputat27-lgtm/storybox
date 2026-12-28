"""Episode 007: The Last Train (empty night subway)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER TAKE", "THE LAST TRAIN")
END = ("Would YOU get on", "the last train?")
SEGS = [
    dict(id="s1", scene="arrive", text="I caught the very last train home. Ten past one in the morning. The doors slid open, and the whole carriage was empty. Just me."),
    dict(id="s2", card="1:14 AM", scene="far", text="At the second stop, the lights flickered. And through the little window, in the next carriage, someone was standing. Very tall. Facing me."),
    dict(id="s3", scene="closer", fade_out=False, text="The lights flickered again. Now it was in my carriage. At the far end. It hadn't moved. I hadn't seen it move."),
    dict(id="s4", scene="closer2", fade_in=False, text="Flicker. Halfway down the carriage. Flicker. Five seats away. Its head was bent against the ceiling. And it was smiling."),
    dict(id="s5", card="1:19 AM", scene="cab", text="I ran to the front and banged on the driver's door. Help me! Please! Nobody answered. Through the glass, the driver's seat was empty."),
    dict(id="s6", scene="escape", fade_out=False, text="Then the train stopped. The doors opened. I threw myself out onto the platform, and the doors slammed shut behind me. It was still inside."),
    dict(id="s7", scene="leave", fade_in=False, fade_out=False, text="The train pulled away. And in the last window, I saw myself. Still sitting in my seat. Waving goodbye."),
    dict(id="s8", scene="hand", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Mind the gap."),
]

TRK = FLOOR + 40      # top of the rails on the platform scene
CEIL = 640            # carriage ceiling

# ---------------- platform ----------------
def platform(ctx, P, lt):
    lights = P.get("plights", 1.0)
    ctx.set_source_rgb(0.05, 0.06, 0.07); ctx.paint()
    # tiled back wall
    c = 0.12 + 0.35 * lights
    ctx.set_source_rgb(c * 0.95, c, c * 0.92); ctx.rectangle(-600, 520, 2500, FLOOR - 120 - 520); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.18); ctx.set_line_width(2)
    for y in range(520, FLOOR - 120, 40): ctx.move_to(-600, y); ctx.line_to(1900, y); ctx.stroke()
    for i in range(-15, 50):
        for y in range(520, FLOOR - 120, 80): ctx.move_to(i * 60, y); ctx.line_to(i * 60, y + 40); ctx.stroke()
    ctx.set_source_rgb(0.6 * lights + 0.1, 0.12, 0.1); ctx.rectangle(-600, 760, 2500, 36); ctx.fill()
    ctx.set_source_rgb(0.1, 0.12, 0.35); rr(ctx, 380, 600, 520, 110, 12); ctx.fill()
    text(ctx, "WILLOW ROW", 56, 640, 672, (0.95, 0.95, 1.0), 0.95)
    # lamps (go out one by one with plights_k list)
    for i, lx in enumerate(range(-400, 1800, 330)):
        on = P.get("lampon", lambda i: lights)(i)
        ctx.set_source_rgb(0.2 + 0.75 * on, 0.2 + 0.72 * on, 0.18 + 0.6 * on); rr(ctx, lx, 470, 160, 22, 8); ctx.fill()
        if on > 0.1:
            g = cairo.RadialGradient(lx + 80, 490, 10, lx + 80, 700, 420); g.add_color_stop_rgba(0, 1, 1, 0.9, 0.18 * on); g.add_color_stop_rgba(1, 1, 1, 0.9, 0)
            ctx.set_source(g); ctx.rectangle(lx - 340, 470, 840, 1000); ctx.fill()
    # platform floor + yellow edge
    ctx.set_source_rgb(0.16 + 0.25 * lights, 0.16 + 0.25 * lights, 0.17 + 0.25 * lights); ctx.rectangle(-600, FLOOR - 120, 2500, 120); ctx.fill()
    ctx.set_source_rgb(0.85 * lights + 0.1, 0.75 * lights + 0.08, 0.1); ctx.rectangle(-600, FLOOR - 14, 2500, 14); ctx.fill()
    ctx.set_source_rgb(0.03, 0.03, 0.03); ctx.rectangle(-600, FLOOR, 2500, 500); ctx.fill()
    ctx.set_source_rgb(0.35, 0.35, 0.38)
    for y in (TRK + 30, TRK + 80): ctx.rectangle(-600, y, 2500, 8); ctx.fill()

def train(ctx, P, lt, x0):
    """train body from x0 to the right (long), floor level at FLOOR-120."""
    top = 780; bot = FLOOR + 30
    ctx.set_source_rgb(0.62, 0.64, 0.68); rr(ctx, x0, top, 3200, bot - top, 40); ctx.fill()
    ctx.set_source_rgb(0.75, 0.12, 0.1); ctx.rectangle(x0, top + 300, 3200, 24); ctx.fill()
    inner = P.get("tlight", 1.0)
    for k in range(9):
        wx = x0 + 60 + k * 340
        ctx.set_source_rgb(0.85 * inner + 0.05, 0.85 * inner + 0.05, 0.7 * inner + 0.05); rr(ctx, wx, top + 70, 230, 190, 18); ctx.fill()
        ws = P.get("winseat")
        if ws is not None and k == ws:
            ctx.save(); rr(ctx, wx, top + 70, 230, 190, 18); ctx.clip()
            ctx.translate(wx + 115, top + 262); ctx.scale(0.4, 0.4); ctx.translate(0, -FLOOR)
            st = dict(mode="stand", x=0, facing=1, pose=dict(STAND, ru=-1.9 + 0.5 * math.sin(lt * 7), rf=-2.2 + 0.6 * math.sin(lt * 7)), eyes="open", mouth="smile", t=lt)
            man(ctx, st, 0.9)
            ctx.restore()
    # doors
    for k in range(3):
        dx = x0 + 330 + k * 1020; op = P.get("doors", 0.0)
        ctx.set_source_rgb(0.1, 0.1, 0.12); ctx.rectangle(dx, top + 50, 140, bot - top - 80); ctx.fill()
        ctx.set_source_rgb(0.55, 0.57, 0.6)
        ctx.rectangle(dx - 60 * op, top + 50, 70, bot - top - 80); ctx.fill(); ctx.rectangle(dx + 70 + 60 * op, top + 50, 70, bot - top - 80); ctx.fill()
    ctx.set_source_rgb(1, 0.95, 0.7); ctx.arc(x0 + 30, bot - 90, 14, 0, 2 * math.pi); ctx.fill()

# ---------------- carriage interior ----------------
def carriage(ctx, P, lt):
    L = P.get("clight", 1.0)
    ctx.set_source_rgb(0.02, 0.02, 0.025); ctx.paint()
    c = 0.1 + 0.55 * L
    ctx.set_source_rgb(c * 0.9, c * 0.92, c * 0.95); ctx.rectangle(-700, CEIL, 2700, FLOOR - CEIL); ctx.fill()
    # windows with tunnel streaks
    scroll = lt * 2600 * P.get("speed", 1.0)
    for k in range(-3, 8):
        wx = -600 + k * 420
        ctx.save(); rr(ctx, wx, CEIL + 110, 300, 230, 20); ctx.clip()
        ctx.set_source_rgb(0.03, 0.03, 0.04); ctx.paint()
        ctx.set_source_rgba(0.5, 0.45, 0.3, 0.5)
        for j in range(4):
            sx = ((j * 260 - scroll) % 1200) - 300 + wx
            ctx.rectangle(sx, CEIL + 160 + j * 40, 140, 4); ctx.fill()
        ctx.restore()
    # ceiling strip lights
    for k in range(-3, 8):
        ctx.set_source_rgb(0.3 + 0.7 * L, 0.3 + 0.7 * L, 0.28 + 0.65 * L); rr(ctx, -560 + k * 420, CEIL + 20, 220, 18, 8); ctx.fill()
    # grab poles
    ctx.set_source_rgb(0.5 + 0.3 * L, 0.5 + 0.3 * L, 0.52 + 0.3 * L)
    for k in range(-3, 8): ctx.rectangle(-380 + k * 420, CEIL, 12, FLOOR - CEIL); ctx.fill()
    # seats along the back wall
    for k in range(-3, 8):
        sx = -580 + k * 420
        ctx.set_source_rgb(0.12 + 0.35 * L, 0.1 + 0.12 * L, 0.3 + 0.35 * L); rr(ctx, sx, 1180, 360, 70, 16); ctx.fill(); rr(ctx, sx, 1000, 360, 190, 20); ctx.fill()
    ctx.set_source_rgb(0.08 + 0.2 * L, 0.08 + 0.2 * L, 0.09 + 0.2 * L); ctx.rectangle(-700, FLOOR - 10, 2700, 600); ctx.fill()
    # far end door with small window (next carriage)
    ctx.set_source_rgb(0.3 * L + 0.05, 0.3 * L + 0.05, 0.33 * L + 0.05); ctx.rectangle(-700, CEIL, 120, FLOOR - CEIL); ctx.fill()
    # driver's door at the right end
    ctx.set_source_rgb(0.25 + 0.3 * L, 0.25 + 0.3 * L, 0.28 + 0.3 * L); ctx.rectangle(1700, CEIL, 200, FLOOR - CEIL); ctx.fill()
    ctx.set_source_rgb(0.05, 0.05, 0.06); rr(ctx, 1730, CEIL + 120, 140, 200, 12); ctx.fill()
    text(ctx, "DRIVER", 26, 1800, CEIL + 380, (0.1, 0.1, 0.1), 0.8)

def endwindow(ctx, P, lt):
    """close-up of the connecting door window, creature in the next carriage."""
    L = P.get("clight", 1.0)
    ctx.set_source_rgb(0.2 + 0.3 * L, 0.2 + 0.3 * L, 0.23 + 0.3 * L); ctx.paint()
    ctx.save(); rr(ctx, 360, 640, 560, 760, 40); ctx.clip()
    ctx.set_source_rgb(0.06 + 0.25 * L, 0.06 + 0.25 * L, 0.07 + 0.25 * L); ctx.paint()
    for k in range(4):
        ctx.set_source_rgb(0.3 + 0.5 * L, 0.3 + 0.5 * L, 0.28 + 0.5 * L); ctx.rectangle(460 + k * 110, 660, 50, 10); ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.1, 0.1, 0.11); ctx.set_line_width(20); rr(ctx, 360, 640, 560, 760, 40); ctx.stroke()

def cab(ctx, P, lt):
    ctx.set_source_rgb(0.3, 0.31, 0.34); ctx.paint()
    ctx.set_source_rgb(0.02, 0.02, 0.03); rr(ctx, 330, 560, 620, 640, 30); ctx.fill()
    ctx.save(); rr(ctx, 330, 560, 620, 640, 30); ctx.clip()
    # empty cab: dashboard, seat, tunnel ahead
    ctx.set_source_rgb(0.05, 0.05, 0.07); ctx.rectangle(330, 560, 620, 300); ctx.fill()
    ctx.set_source_rgba(1, 0.95, 0.7, 0.25); ctx.move_to(560, 700); ctx.line_to(720, 700); ctx.line_to(950, 860); ctx.line_to(330, 860); ctx.close_path(); ctx.fill()
    ctx.set_source_rgb(0.12, 0.12, 0.14); ctx.rectangle(330, 900, 620, 300); ctx.fill()
    ctx.set_source_rgb(0.2, 0.08, 0.08); rr(ctx, 520, 940, 220, 170, 30); ctx.fill(); rr(ctx, 560, 860, 140, 120, 30); ctx.fill()
    for k in range(5):
        on = (int(lt * 3) + k) % 2
        ctx.set_source_rgb(0.9 * on, 0.2 + 0.6 * (1 - on), 0.1); ctx.arc(380 + k * 40, 900, 7, 0, 2 * math.pi); ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.15, 0.15, 0.17); ctx.set_line_width(24); rr(ctx, 330, 560, 620, 640, 30); ctx.stroke()
    text(ctx, "DRIVER ONLY", 40, 640, 1280, (0.85, 0.75, 0.1), 0.9)

def draw_world(ctx, P, light, lt, sg, d):
    st = P.get("set", "car")
    if st == "plat":
        platform(ctx, P, lt)
        if P.get("trainx") is not None: train(ctx, P, lt, P["trainx"])
        if P["cr"] and P.get("crbehind"): draw_creature(ctx, P, lt)
        if P["mn"]: man(ctx, P["mn"], P.get("plights", 1.0) * 0.8 + 0.2)
        if P["cr"] and not P.get("crbehind"): draw_creature(ctx, P, lt)
        return
    if st == "win":
        endwindow(ctx, P, lt)
        if P["cr"]:
            ctx.save(); rr(ctx, 360, 640, 560, 760, 40); ctx.clip(); draw_creature(ctx, P, lt); ctx.restore()
        return
    if st == "cab":
        cab(ctx, P, lt)
        if P["mn"]: man(ctx, P["mn"], 0.8)
        return
    carriage(ctx, P, lt)
    if P["cr"]: draw_creature(ctx, P, lt)
    if P["mn"]: man(ctx, P["mn"], P.get("clight", 1.0) * 0.8 + 0.2)

SEAT = dict(STAND, tilt=0.05, lu=0.5, lf=1.3, ru=0.4, rf=1.2)
def SITM(t, **kw):
    d = dict(mode="sit", x=640, facing=-1, pose=SEAT, eyes="open", t=t, sink=0); d.update(kw); return d

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0)
    if sc_ == "arrive":
        P["set"] = "plat"
        if t < 0.55 * d:
            P["trainx"] = lerp(1500, -300, seg(t, 0.0, 0.4 * d)); P["doors"] = seg(t, 0.42 * d, 0.5 * d)
            P["mn"] = dict(mode="walk" if t < 0.3 * d else "stand", x=lerp(-150, 420, seg(t, 0, 0.3 * d)), facing=1, pose=walkpose(t) if t < 0.3 * d else STAND, eyes="open", t=t)
            P["cam"] = kf(t, [(0, (1.15, 520, 1080)), (0.55 * d, (1.3, 400, 1100))])
        else:
            P["set"] = "car"; P["mn"] = SITM(t, pupil=math.sin(t * 0.8)); P["speed"] = seg(t, 0.55 * d, 0.8 * d)
            P["cam"] = kf(t, [(0.55 * d, (1.0, 640, 1000)), (d, (1.2, 640, 1050))])
    elif sc_ == "far":
        fl = flick(t, [(0.3 * d, 0.5)])
        P["clight"] = fl; P["mn"] = SITM(t, eyes="open" if t < 0.4 * d else "wide", pupil=-1)
        if t < 0.55 * d:
            P["cam"] = kf(t, [(0, (1.2, 640, 1050)), (0.55 * d, (1.0, -60, 1000))])
            if t > 0.35 * d: P["cr"] = dict(kind="stand", x=-500, top=CEIL + 20, scale=0.75, eyes=1.0, alpha=0.9)
        else:
            P["set"] = "win"; P["clight"] = 0.8
            P["cr"] = dict(kind="stand", x=640, top=lerp(760, 720, seg(t, 0.55 * d, d)), scale=0.85, eyes=1.0, headtilt=0.15 * math.sin(t * 0.7))
            P["cam"] = kf(t, [(0.55 * d, (1.1, 640, 1020)), (d, (1.5, 640, 920))])
    elif sc_ in ("closer", "closer2"):
        if sc_ == "closer":
            fls = [(0.25 * d, 0.6)]; xs = [(-560, 0.7), (-560, 0.8)]
        else:
            fls = [(0.15 * d, 0.45), (0.5 * d, 0.45)]; xs = [(-560, 0.8), (-60, 0.9), (330, 1.0)]
        fl = flick(t, fls); P["clight"] = fl
        stage = sum(1 for a, L in fls if t > a + L * 0.5)
        x, s = xs[min(stage, len(xs) - 1)]
        if sc_ == "closer" and stage == 0: P["cr"] = None
        else: P["cr"] = dict(kind="stand", x=x, top=FLOOR - 790 * s, scale=s, eyes=1.0, headtilt=0.35 if s >= 0.9 else 0.1, lean=0.15 * (s - 0.7), mouth=0.6 if stage >= 2 else 0.0)
        P["mn"] = SITM(t, eyes="wide", pupil=-1, mouth="o" if stage >= 1 else None, shake=1.5 + stage)
        P["shake"] = 4 if fl < 0.6 and t > 0.1 else 0
        P["cam"] = kf(t, [(0, (1.05, 300, 1020)), (d, (1.15, 380 if sc_ == "closer2" else 200, 1030))])
    elif sc_ == "cab":
        if t < 0.35 * d:
            P["mn"] = dict(mode="walk", x=lerp(640, 1620, seg(t, 0, 0.35 * d)), facing=1, pose=walkpose(t, 9, 0.6, dict(STAND, tilt=0.25)), eyes="wide", mouth="o", t=t)
            P["cr"] = dict(kind="stand", x=330, top=FLOOR - 790, scale=1.0, eyes=1.0, headtilt=0.35, mouth=0.6)
            P["cam"] = kf(t, [(0, (1.05, 700, 1030)), (0.35 * d, (1.2, 1500, 1030))])
        else:
            P["set"] = "cab"; bang = abs(math.sin(t * 9)) if t < 0.7 * d else 0
            P["mn"] = dict(mode="stand", x=1060, facing=-1, pose=dict(STAND, tilt=-0.15, ru=-1.9 + 0.5 * bang, rf=-2.2 + 0.6 * bang, lu=-1.6, lf=-1.9), eyes="wide", mouth="o", t=t, shake=2)
            P["shake"] = 6 * bang
            P["cam"] = kf(t, [(0.35 * d, (1.2, 760, 950)), (d, (1.55, 640, 860))])
    elif sc_ == "escape":
        P["set"] = "plat"; P["trainx"] = -300
        if t < 0.3 * d:
            P["set"] = "car"; P["speed"] = 1 - seg(t, 0, 0.25 * d)
            P["cr"] = dict(kind="stand", x=lerp(1200, 1480, seg(t, 0, 0.3 * d)), top=FLOOR - 790, scale=1.0, eyes=1.0, headtilt=0.35, reach=0.5, mouth=0.6)
            P["mn"] = dict(mode="stand", x=1680, facing=-1, pose=dict(STAND, tilt=-0.2), eyes="wide", mouth="o", t=t, shake=3)
            P["cam"] = (1.15, 1450, 1030)
        else:
            P["doors"] = 1 - seg(t, 0.55 * d, 0.65 * d)
            k = seg(t, 0.3 * d, 0.5 * d)
            P["mn"] = dict(mode="walk" if k < 1 else "stand", x=lerp(400, 640, k), facing=1, pose=walkpose(t, 10, 0.6, dict(STAND, tilt=0.3)) if k < 1 else dict(STAND, tilt=-0.1), eyes="wide", mouth="o", pupil=-1, t=t, shake=2 if k >= 1 else 0)
            P["cam"] = kf(t, [(0.3 * d, (1.25, 500, 1050)), (d, (1.3, 560, 1080))])
            P["shake"] = 7 if 0.58 * d < t < 0.68 * d else 0
    elif sc_ == "leave":
        P["set"] = "plat"; P["doors"] = 0.0
        P["trainx"] = lerp(-300, -3400, seg(t, 0.05 * d, d) ** 1.3)
        P["winseat"] = 8
        P["mn"] = dict(mode="stand", x=640, facing=-1, pose=dict(STAND, tilt=-0.08), eyes="wide", mouth="o", pupil=-1, t=t, shake=1.5)
        tx = P["trainx"] + 60 + 8 * 340 + 115
        P["cam"] = kf(t, [(0, (1.3, 560, 1050)), (0.35 * d, (1.6, max(tx, 260), 900)), (d, (1.3, 520, 1050))])
    elif sc_ == "hand":
        P["set"] = "plat"; P["plights"] = 1.0
        P["lampon"] = lambda i, t=t: 0.0 if t > (d - 1.5) - (6 - i) * 0.35 else 1.0
        P["mn"] = dict(mode="stand", x=640, facing=-1, pose=dict(STAND, tilt=-0.12), eyes="wide", mouth="o", pupil=1, t=t, shake=4)
        k = seg(t, 0, d - 2.0)
        P["cr"] = dict(kind="stand", x=lerp(900, 790, k), top=FLOOR - 800, scale=1.0, lean=-0.3 * k, headtilt=-0.5 * k, reach=0.8 * k, mouth=0.6, eyes=1.0)
        P["crbehind"] = True; P["black"] = t > d - 1.4
        P["cam"] = kf(t, [(0, (1.3, 680, 1050)), (d, (1.9, 720, 900))])
    return P

def train_rumble(A, dur, k=1.0):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR
    base = A.lowpass(A.rng.standard_normal(n), 0.015) * 1.2 + np.sin(2 * np.pi * 40 * tt) * 0.3
    clack = np.zeros(n)
    for j in range(int(dur / 0.45)):
        i = int(j * 0.45 * A.SR); m = min(1200, n - i); clack[i:i + m] += A.lowpass(A.rng.standard_normal(m), 0.2) * np.exp(-np.arange(m) / 200) * 0.8
    return (base + clack) * 0.35 * k
def door_hiss(A):
    n = int(0.8 * A.SR); return A.lowpass(A.rng.standard_normal(n), 0.5) * A.env(n, 0.05, 0.4) * 0.5
def chime(A):
    n = int(0.9 * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 784 * tt) * (tt < 0.4) + np.sin(2 * np.pi * 523 * tt) * (tt >= 0.4)) * np.exp(-((tt % 0.4) * 5)) * 0.3
def bang(A):
    n = int(0.2 * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 90 * tt) + A.rng.standard_normal(n) * 0.4) * np.exp(-tt * 25)

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ == "arrive": add(train_rumble(A, 0.45 * d), t0, 0.9); add(chime(A), t0 + 0.42 * d, 0.5); add(door_hiss(A), t0 + 0.42 * d, 0.5); add(train_rumble(A, 0.45 * d), t0 + 0.55 * d, 0.6)
    if sc_ in ("far", "closer", "closer2", "cab"): add(train_rumble(A, d), t0, 0.7)
    if sc_ == "far": add(A.buzz(0.5), t0 + 0.3 * d, 0.35); add(A.stinger(2.5), t0 + 0.45 * d, 0.4)
    if sc_ == "closer": add(A.buzz(0.6), t0 + 0.25 * d, 0.35); add(A.stinger(2.5), t0 + 0.3 * d, 0.45)
    if sc_ == "closer2":
        for a in (0.15, 0.5): add(A.buzz(0.45), t0 + a * d, 0.35); add(A.stinger(2.0), t0 + a * d + 0.3, 0.45)
        add(A.heartbeat(int(d * 1.8), 130), t0, 0.4)
    if sc_ == "cab":
        for j in range(10): add(bang(A), t0 + 0.38 * d + j * 0.35, 0.7)
    if sc_ == "escape": add(train_rumble(A, 0.3 * d, 0.6), t0, 0.7); add(door_hiss(A), t0 + 0.3 * d, 0.6); add(door_hiss(A), t0 + 0.55 * d, 0.6); add(bang(A), t0 + 0.62 * d, 0.9)
    if sc_ == "leave": add(train_rumble(A, d), t0, 0.8); add(A.stinger(3.0), t0 + 0.35 * d, 0.5)
    if sc_ == "hand":
        for i in range(7): add(A.click(), t0 + (d - 1.5) - (6 - i) * 0.35, 0.5)
        add(A.breath(1.5), t0 + 0.3, 0.4); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
