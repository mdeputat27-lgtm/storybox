"""Episode 004: Keep Watching (night shift gas station + security monitor)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("THE CAMERA", "NEVER LIES")
END = ("Would YOU have", "looked behind you?")
SEGS = [
    dict(id="s1", scene="shift", text="I work nights at a gas station on an empty highway. After midnight, nobody comes. It's just me, the hum of the fridges, and the security monitor."),
    dict(id="s2", card="NIGHT 1", scene="pump", fade_out=False, text="At two forty, a man walked up to pump four. He just stood there. Not pumping gas. Not moving. Just facing the store."),
    dict(id="s3", scene="empty", fade_in=False, text="I looked down at the security monitor. Pump four was empty."),
    dict(id="s4", card="NIGHT 2", scene="window", text="The next night, he was back. Closer. Standing right outside the window, staring in. And on the monitor... still nothing."),
    dict(id="s5", scene="call", text="I called my manager. He laughed. He said, the cameras never lie, kid. If it's not on the screen, it's not there."),
    dict(id="s6", card="NIGHT 3", scene="bell", fade_out=False, text="On the third night, the bell above the door rang. The door swung open. Cold air rushed in. But nobody came in."),
    dict(id="s7", scene="screen", fade_in=False, fade_out=False, text="I looked at the monitor. And there it was. On the screen. Standing right behind me."),
    dict(id="s8", scene="turn", fade_in=False, fade_out=False, text="I spun around. Nothing. Just the shelves. I looked back at the screen. It was closer now. Its hand was on my shoulder."),
    dict(id="s9", scene="whisper", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Keep watching."),
]

WIN = (40, 640, 420, 520)
COUNTER = (600, 1180, 430, 250)

def outside(ctx, P, lt, view=False):
    x, y, w, h = WIN
    ctx.set_source_rgb(0.02, 0.025, 0.05); ctx.rectangle(x, y, w, h); ctx.fill()
    for i in range(40):
        sx = x + (i * 97) % w; sy = y + (i * 53) % (h * 0.4)
        ctx.set_source_rgba(1, 1, 1, 0.5); ctx.arc(sx, sy, 1.2, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(0.08, 0.08, 0.09); ctx.rectangle(x, y + h * 0.72, w, h * 0.28); ctx.fill()
    ctx.set_source_rgba(1, 0.85, 0.3, 0.6)
    for k in range(6): ctx.rectangle(x + k * 80 + (lt * 20) % 80 - 40, y + h * 0.86, 40, 5); ctx.fill()
    # canopy + pump
    ctx.set_source_rgb(0.75, 0.75, 0.72); ctx.rectangle(x + 30, y + 110, 300, 26); ctx.fill()
    g = cairo.LinearGradient(0, y + 136, 0, y + h * 0.72); g.add_color_stop_rgba(0, 1, 1, 0.9, 0.35); g.add_color_stop_rgba(1, 1, 1, 0.9, 0.04)
    ctx.move_to(x + 40, y + 136); ctx.line_to(x + 320, y + 136); ctx.line_to(x + 370, y + h * 0.72); ctx.line_to(x - 10, y + h * 0.72); ctx.close_path(); ctx.set_source(g); ctx.fill()
    ctx.set_source_rgb(0.8, 0.15, 0.12); rr(ctx, x + 160, y + 250, 60, 120, 6); ctx.fill()
    ctx.set_source_rgb(0.9, 0.9, 0.85); ctx.rectangle(x + 168, y + 262, 44, 26); ctx.fill()
    text(ctx, "4", 26, x + 190, y + 330, (1, 1, 1), 0.9)

def store(ctx, P, lt):
    L = P["light"]
    ctx.set_source_rgb(0.08 + 0.18 * L, 0.09 + 0.18 * L, 0.1 + 0.17 * L); ctx.paint()
    # floor tiles
    ctx.set_source_rgb(0.1 + 0.22 * L, 0.1 + 0.22 * L, 0.11 + 0.22 * L); ctx.rectangle(-500, FLOOR, 2200, 900); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.25); ctx.set_line_width(3)
    for xx in range(-500, 1700, 110): ctx.move_to(xx, FLOOR); ctx.line_to(xx - 160, FLOOR + 500); ctx.stroke()
    # ceiling lights
    for lx in (300, 760, 1200):
        fl = L * (0.6 + 0.4 * (math.sin(lt * 50 + lx) > -0.9))
        ctx.set_source_rgba(1, 1, 0.95, 0.4 + 0.6 * fl); ctx.rectangle(lx - 110, 470, 220, 14); ctx.fill()
    # shelves with products (back wall right side)
    for row in range(4):
        yy = 780 + row * 140
        ctx.set_source_rgb(0.25 + 0.2 * L, 0.25 + 0.2 * L, 0.27 + 0.2 * L); ctx.rectangle(560, yy + 100, 700, 12); ctx.fill()
        for k in range(14):
            cols = [(0.85, 0.2, 0.2), (0.2, 0.5, 0.85), (0.95, 0.75, 0.2), (0.3, 0.7, 0.35), (0.8, 0.4, 0.75)]
            c = cols[(k + row * 3) % 5]
            ctx.set_source_rgb(*(v * (0.3 + 0.6 * L) for v in c)); ctx.rectangle(570 + k * 48, yy + 40 + (k % 3) * 8, 38, 60 - (k % 3) * 8); ctx.fill()
    # fridge glow (right)
    ctx.set_source_rgba(0.6, 0.85, 1, 0.12 + 0.2 * L); ctx.rectangle(1280, 700, 300, 730); ctx.fill()
    # window + door frame
    outside(ctx, P, lt)
    x, y, w, h = WIN
    ctx.set_source_rgb(0.2, 0.2, 0.22); ctx.set_line_width(14); ctx.rectangle(x, y, w, h); ctx.stroke()
    ctx.set_source_rgba(0.8, 0.9, 1, 0.06); ctx.move_to(x + 40, y); ctx.line_to(x + 140, y); ctx.line_to(x + 40, y + h); ctx.line_to(x - 60, y + h); ctx.fill()
    # door (left of window region at x 470-620)
    o = P.get("door", 0.0)
    ctx.set_source_rgb(0.02, 0.025, 0.05); ctx.rectangle(470, 760, 140, 670); ctx.fill()
    ctx.set_source_rgba(0.7, 0.8, 0.9, 0.35); ctx.rectangle(470, 760, 140 * (1 - 0.85 * o), 670); ctx.fill()
    ctx.set_source_rgb(0.3, 0.3, 0.32); ctx.set_line_width(8); ctx.rectangle(470, 760, 140 * (1 - 0.85 * o), 670); ctx.stroke()
    bs = P.get("bell", 0.0) * math.sin(lt * 30)
    ctx.save(); ctx.translate(540, 740); ctx.rotate(bs * 0.5)
    ctx.set_source_rgb(0.85, 0.7, 0.3); ctx.move_to(-14, 0); ctx.line_to(14, 0); ctx.line_to(9, -26); ctx.line_to(-9, -26); ctx.close_path(); ctx.fill(); ctx.restore()

def counter(ctx, P, lt):
    x, y, w, h = COUNTER; L = P["light"]
    ctx.set_source_rgb(0.3 + 0.25 * L, 0.18 + 0.15 * L, 0.12 + 0.1 * L); ctx.rectangle(x, y, w, h); ctx.fill()
    ctx.set_source_rgb(0.4 + 0.3 * L, 0.38 + 0.3 * L, 0.36 + 0.3 * L); ctx.rectangle(x - 10, y - 14, w + 20, 18); ctx.fill()
    # register
    ctx.set_source_rgb(0.15, 0.15, 0.16); rr(ctx, x + 300, y - 90, 100, 76, 8); ctx.fill()
    ctx.set_source_rgba(0.3, 1, 0.5, 0.7); ctx.rectangle(x + 315, y - 80, 70, 20); ctx.fill()
    # monitor facing clerk
    ctx.set_source_rgb(0.1, 0.1, 0.11); rr(ctx, x + 30, y - 150, 150, 120, 8); ctx.fill()
    ctx.set_source_rgba(0.35, 0.55, 0.6, 0.85); ctx.rectangle(x + 40, y - 140, 130, 96); ctx.fill()
    ctx.set_source_rgba(1, 0.1, 0.1, 0.5 + 0.5 * (math.sin(lt * 4) > 0)); ctx.arc(x + 160, y - 130, 4, 0, 2 * math.pi); ctx.fill()
    g = cairo.RadialGradient(x + 105, y - 92, 5, x + 105, y - 92, 260); g.add_color_stop_rgba(0, 0.4, 0.7, 0.8, 0.15); g.add_color_stop_rgba(1, 0.4, 0.7, 0.8, 0)
    ctx.set_source(g); ctx.arc(x + 105, y - 92, 260, 0, 2 * math.pi); ctx.fill()

def draw_world(ctx, P, light, lt, sg, d):
    store(ctx, P, lt)
    cr = P["cr"]
    if cr and cr.get("where") == "outside":
        ctx.save(); x, y, w, h = WIN; ctx.rectangle(x, y, w, h); ctx.clip(); draw_creature(ctx, P, lt); ctx.restore()
    if P["mn"]: man(ctx, P["mn"], max(light, 0.2))
    if cr and cr.get("where") == "store": draw_creature(ctx, P, lt)
    counter(ctx, P, lt)
    if P.get("phone"):
        hx, hy = P["phone"]
        ctx.set_source_rgb(0.75, 0.9, 1); rr(ctx, hx - 10, hy - 22, 20, 40, 5); ctx.fill()

def cctv(mode, alpha, d):
    """screen space overlay: grainy security camera view"""
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        X, Y, Wd, Ht = 120, 420, 840, 620
        ctx.save()
        ctx.set_source_rgba(0.06, 0.06, 0.07, a); rr(ctx, X - 24, Y - 24, Wd + 48, Ht + 48, 26); ctx.fill()
        ctx.rectangle(X, Y, Wd, Ht); ctx.clip()
        ctx.push_group()
        Pm = dict(engine.DEFAULTS); Pm.update(light=0.8, cr=None, mn=None)
        if mode == "pump":
            ctx.translate(X, Y); ctx.scale(Wd / 420, Ht / 520); ctx.translate(-WIN[0], -WIN[1]); outside(ctx, Pm, t)
        else:  # interior seen from a high corner camera
            ctx.translate(X + Wd / 2, Y + Ht / 2); ctx.scale(0.75, 0.75); ctx.translate(-800, -1080)
            store(ctx, Pm, t)
            Pm["mn"] = dict(mode="stand", x=820, facing=-1, pose=STAND, eyes="wide", pupil=1, t=t)
            man(ctx, Pm["mn"], 0.8)
            k = min(1.0, max(0.0, t / max(d * 0.5, 0.1)))
            if mode == "behind": creature(ctx, 960, 640, t, 0.95, 0.95, lean=-0.1, headtilt=0.3)
            if mode == "closer": creature(ctx, 900, 650, t, 0.95, 0.97, lean=-0.3, headtilt=0.45, reach=0.55)
            counter(ctx, Pm, t)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(a)
        ctx.set_source_rgba(0.2, 0.55, 0.5, 0.35 * a); ctx.paint()
        for yy in range(Y, Y + Ht, 6):
            ctx.set_source_rgba(0, 0, 0, 0.18 * a); ctx.rectangle(X, yy, Wd, 2); ctx.fill()
        for i in range(140):
            ctx.set_source_rgba(1, 1, 1, 0.08 * a * ((i * 7919 + int(t * 30) * 31) % 3)); ctx.rectangle(X + (i * 1237 + int(t * 30) * 101) % Wd, Y + (i * 733 + int(t * 30) * 57) % Ht, 3, 3); ctx.fill()
        ctx.restore()
        text(ctx, "CAM 2", 34, X + 80, Y + 50, (1, 1, 1), 0.85 * a, face="DejaVu Sans Mono")
        text(ctx, "02:41:%02d" % int((t * 1) % 60), 34, X + Wd - 120, Y + 50, (1, 1, 1), 0.85 * a, face="DejaVu Sans Mono")
        ctx.set_source_rgba(1, 0.1, 0.1, a * (0.4 + 0.6 * (math.sin(t * 5) > 0))); ctx.arc(X + Wd - 40, Y + Ht - 40, 12, 0, 2 * math.pi); ctx.fill()
    return f

CLERK = dict(mode="stand", x=820, facing=-1, pose=STAND, eyes="open", t=0.0)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0); P["mn"] = dict(CLERK, t=t)
    if sc_ == "shift":
        P["mn"] = dict(CLERK, t=t, eyes="closed" if (t % 4) < 0.15 else "open", pose=dict(STAND, tilt=0.15 * math.sin(t * 0.8), ru=0.5 + 0.2 * math.sin(t), rf=1.4))
        P["cam"] = kf(t, [(0, (1.2, 640, 1050)), (0.5 * d, (1.35, 500, 1030)), (d, (1.45, 760, 1060))])
    elif sc_ == "pump":
        k = seg(t, 0.15 * d, 0.45 * d)
        P["cr"] = dict(kind="stand", where="outside", x=WIN[0] + lerp(-60, 120, k), top=WIN[1] + 160, scale=0.42, eyes=0.0 if t < 0.5 * d else 0.8, headtilt=0.0)
        P["mn"] = dict(CLERK, t=t, eyes="open" if t < 0.4 * d else "wide", pupil=-1, facing=-1)
        P["cam"] = kf(t, [(0, (1.3, 700, 1050)), (0.3 * d, (1.6, 260, 900)), (d, (1.9, 230, 880))])
    elif sc_ == "empty":
        P["cr"] = dict(kind="stand", where="outside", x=WIN[0] + 120, top=WIN[1] + 160, scale=0.42, eyes=0.8)
        P["mn"] = dict(CLERK, t=t, eyes="wide", pupil=-1 if t < 0.3 * d else 1, mouth="o" if t > 0.6 * d else None, shake=2)
        P["overlay"] = cctv("pump", lambda tt: seg(tt, 0.3 * d, 0.45 * d), d)
        P["cam"] = kf(t, [(0, (1.7, 300, 920)), (0.3 * d, (1.6, 700, 1060)), (d, (1.7, 720, 1080))])
    elif sc_ == "window":
        k = seg(t, 0.1 * d, 0.5 * d)
        P["cr"] = dict(kind="stand", where="outside", x=WIN[0] + lerp(140, 300, k), top=WIN[1] + lerp(150, -40, k), scale=lerp(0.45, 0.95, k), eyes=1.0, headtilt=0.2 * math.sin(t * 0.7), lean=-0.05)
        P["mn"] = dict(CLERK, t=t, eyes="wide", pupil=-1, mouth="o" if t > 0.5 * d else None, shake=2.5)
        if t > 0.72 * d: P["overlay"] = cctv("pump", lambda tt: seg(tt, 0.72 * d, 0.8 * d), d)
        P["cam"] = kf(t, [(0, (1.3, 600, 1040)), (0.5 * d, (1.5, 330, 950)), (d, (1.5, 360, 960))])
    elif sc_ == "call":
        P["mn"] = dict(CLERK, t=t, pose=dict(STAND, ru=2.0, rf=3.6), eyes="wide", pupil=-1, shake=1.5)
        P["phone"] = (820 - 36, 1036)
        P["cr"] = dict(kind="stand", where="outside", x=WIN[0] + 300, top=WIN[1] - 40, scale=0.95, eyes=1.0, alpha=0.9 * (0.5 + 0.5 * math.sin(t * 0.6)))
        P["cam"] = kf(t, [(0, (1.6, 760, 1040)), (0.6 * d, (1.6, 760, 1040)), (d, (1.35, 560, 1020))])
    elif sc_ == "bell":
        o = seg(t, 0.15 * d, 0.3 * d); P["door"] = o; P["bell"] = max(0.0, 1 - abs(t - 0.2 * d) / 1.5)
        P["mn"] = dict(CLERK, t=t, eyes="wide", pupil=-1, mouth="o" if t > 0.3 * d else None, shake=3, pose=dict(STAND, tilt=-0.12))
        P["light"] = 1.0 - 0.5 * (math.sin(t * 37) > 0.7) if t > 0.3 * d else 1.0
        P["shake"] = 5 if 0.15 * d < t < 0.3 * d else 0
        P["cam"] = kf(t, [(0, (1.4, 700, 1050)), (0.15 * d, (1.6, 540, 1000)), (0.5 * d, (1.6, 540, 1000)), (d, (1.5, 720, 1050))])
    elif sc_ == "screen":
        P["door"] = 1.0; P["mn"] = dict(CLERK, t=t, eyes="wide", pupil=1, mouth="o", shake=3)
        P["overlay"] = cctv("behind", lambda tt: seg(tt, 0.2 * d, 0.32 * d), d)
        P["cam"] = kf(t, [(0, (1.5, 760, 1060)), (d, (1.9, 740, 1040))])
    elif sc_ == "turn":
        P["door"] = 1.0; turned = 0.1 * d < t < 0.45 * d
        P["mn"] = dict(CLERK, t=t, facing=1 if turned else -1, eyes="wide", pupil=1 if turned else -1, mouth="o", shake=4)
        P["shake"] = 8 if 0.08 * d < t < 0.16 * d else 0
        P["cam"] = kf(t, [(0, (1.5, 820, 1050)), (0.15 * d, (1.3, 900, 1050)), (0.45 * d, (1.3, 900, 1050)), (0.55 * d, (1.6, 760, 1050)), (d, (1.8, 760, 1040))])
        if t > 0.55 * d: P["overlay"] = cctv("closer", lambda tt: seg(tt, 0.55 * d, 0.65 * d), d)
    elif sc_ == "whisper":
        P["door"] = 1.0; P["light"] = 1.0 - 0.7 * (math.sin(t * 25) > 0.6) if t < d - 1.6 else 0.0
        P["mn"] = dict(CLERK, t=t, eyes="wide", pupil=-1, mouth="o", shake=4)
        P["overlay"] = cctv("closer", lambda tt: 1.0 - seg(tt, d - 2.2, d - 1.7), d)
        k = seg(t, d - 2.2, d - 1.6)
        if k > 0: P["cr"] = dict(kind="stand", where="store", x=900, top=650, lean=-0.3, headtilt=0.45, reach=0.55, alpha=k, mouth=0.5)
        P["black"] = t > d - 1.4
        P["cam"] = kf(t, [(0, (1.8, 760, 1040)), (d, (2.2, 820, 980))])
    return P

def hum(A, dur):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 60 * tt) + 0.5 * np.sin(2 * np.pi * 180 * tt)) * 0.03 + A.lowpass(A.rng.standard_normal(n), 0.02) * 0.15
def bell(A):
    n = int(1.5 * A.SR); tt = np.arange(n) / A.SR; s = np.zeros(n)
    for f, a in ((1568, 1), (2350, 0.5), (3520, 0.3)): s += a * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3)
    return s * 0.3
def wind(A, dur):
    n = int(dur * A.SR); x = A.lowpass(A.rng.standard_normal(n), 0.04) - A.lowpass(A.rng.standard_normal(n), 0.005)
    return x * np.sin(np.pi * np.linspace(0, 1, n)) * 1.2

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    add(hum(A, d), t0, 1.0)
    if sc_ == "pump": add(A.stinger(2.5), t0 + 0.5 * d, 0.3)
    if sc_ == "empty": add(A.stinger(3.0), t0 + 0.45 * d, 0.45)
    if sc_ == "window": add(A.heartbeat(int(d * 1.5), 95), t0, 0.45); add(A.stinger(2.5), t0 + 0.5 * d, 0.35)
    if sc_ == "bell": add(bell(A), t0 + 0.15 * d, 0.8); add(wind(A, 4.0), t0 + 0.18 * d, 0.5); add(A.creak(), t0 + 0.15 * d, 0.4)
    if sc_ == "screen": add(A.stinger(3.0), t0 + 0.25 * d, 0.5)
    if sc_ == "turn": add(A.stinger(2.0), t0 + 0.6 * d, 0.5); add(A.heartbeat(int(d * 2), 130), t0, 0.5)
    if sc_ == "whisper": add(A.breath(1.5), t0 + 0.1, 0.4); add(A.click(), t0 + d - 1.4, 1.0); add(A.stinger(3.5), t0 + d - 1.35, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
