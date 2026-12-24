"""Episode 003: Floor Thirteen (night shift elevator)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("DON'T STOP ON", "FLOOR 13")
END = ("Would YOU have", "taken the stairs?")
SEGS = [
    dict(id="s1", scene="intro", text="I work the night shift. Every night at two a.m., I take the elevator from the ninth floor down to the lobby. Same old elevator. Same flickering light."),
    dict(id="s2", card="NIGHT 1", scene="stop13", fade_out=False, text="One night, halfway down, the elevator stopped. The screen said thirteen. Our building doesn't have a thirteenth floor."),
    dict(id="s3", scene="dark", fade_in=False, text="The doors opened. Darkness. Cold air. And somewhere far away, a sound like someone... breathing."),
    dict(id="s4", card="NIGHT 2", scene="tall", fade_out=False, text="The next night, it stopped there again. Floor thirteen. This time, there was someone standing in the dark. Tall. Too tall. Its head bent against the ceiling."),
    dict(id="s5", scene="close", fade_in=False, text="I hit the close button again and again. The doors took forever. And it took one slow step towards me."),
    dict(id="s6", card="NIGHT 3", scene="stairs", fade_out=False, text="So the next night, I took the stairs. Nine floors down, in the dark. I ran the whole way."),
    dict(id="s7", scene="signs", fade_in=False, fade_out=False, text="But every landing I passed had the same number painted on the wall. Thirteen. Thirteen. Thirteen."),
    dict(id="s8", scene="lobbydoor", fade_in=False, fade_out=False, text="Finally, I saw a door marked lobby. I pushed it open, and stepped through... into the elevator."),
    dict(id="s9", scene="panel", fade_in=False, fade_out=False, text="The doors slid shut behind me. The light flickered. And the panel had only one button left."),
    dict(id="s10", scene="goingdown", fade_in=False, fade_out=False, lead=0.8, tail=2.2, voice=THING, text="Going down?"),
]

DX, DW, DY = 480, 330, 820   # doorway x, width, top y

def corridor(ctx, light, lt):
    base = 0.035 + 0.1 * light
    ctx.set_source_rgb(base * 1.0, base * 1.02, base * 0.95); ctx.paint()
    ctx.set_source_rgba(0, 0, 0, 0.18)
    for x in range(-300, 1500, 90): ctx.rectangle(x, 300, 3, FLOOR - 300); ctx.fill()
    ctx.set_source_rgb(base * 0.6, base * 0.55, base * 0.5); ctx.rectangle(-500, FLOOR, 2200, 900); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.25)
    for x in range(-500, 1700, 120): ctx.move_to(x, FLOOR); ctx.line_to(x - 200, FLOOR + 500); ctx.set_line_width(3); ctx.stroke()
    # ceiling lamps in corridor
    for lx in (-80, 1250):
        ctx.set_source_rgba(1, 0.95, 0.8, 0.25 + 0.6 * light); ctx.rectangle(lx - 60, 420, 120, 14); ctx.fill()
    # frame
    ctx.set_source_rgb(0.25 + 0.35 * light, 0.26 + 0.35 * light, 0.27 + 0.35 * light)
    ctx.rectangle(DX - 30, DY - 30, DW + 60, FLOOR - DY + 30); ctx.fill()

def car(ctx, P, lt):
    cl = P["car_light"]
    ctx.save(); ctx.rectangle(DX, DY, DW, FLOOR - DY); ctx.clip()
    ctx.set_source_rgb(0.12 + 0.4 * cl, 0.12 + 0.4 * cl, 0.11 + 0.36 * cl); ctx.paint()
    ctx.set_source_rgba(0, 0, 0, 0.18)
    for x in range(DX, DX + DW, 55): ctx.rectangle(x, DY, 2, FLOOR - DY); ctx.fill()
    ctx.set_source_rgb(0.5 * cl + 0.05, 0.5 * cl + 0.05, 0.5 * cl + 0.05); ctx.rectangle(DX, 1180, DW, 10); ctx.fill()  # handrail
    ctx.set_source_rgb(0.2 + 0.2 * cl, 0.18 + 0.18 * cl, 0.16 + 0.15 * cl); ctx.rectangle(DX, FLOOR - 30, DW, 30); ctx.fill()
    ctx.set_source_rgba(1, 1, 0.95, cl); ctx.rectangle(DX + 60, DY + 8, DW - 120, 12); ctx.fill()
    if P["cr"] and P["cr"].get("where") == "car": draw_creature(ctx, P, lt)
    if P["mn"] and P["mn"].get("where", "car") == "car": man(ctx, P["mn"], max(cl, 0.1))
    ctx.restore()
    # doors
    o = P["door"]; half = DW / 2; shift = half * o
    for side in (-1, 1):
        x0 = DX if side < 0 else DX + half
        x0 += side * shift
        ctx.save(); ctx.rectangle(DX, DY, DW, FLOOR - DY); ctx.clip()
        g = cairo.LinearGradient(x0, 0, x0 + half, 0); c = 0.3 + 0.35 * P["light"]
        g.add_color_stop_rgb(0, c * 0.85, c * 0.87, c * 0.9); g.add_color_stop_rgb(0.5, c, c * 1.02, c * 1.05); g.add_color_stop_rgb(1, c * 0.8, c * 0.82, c * 0.85)
        ctx.set_source(g); ctx.rectangle(x0, DY, half, FLOOR - DY); ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.5); ctx.rectangle(x0 + (half - 2 if side < 0 else 0), DY, 2, FLOOR - DY); ctx.fill()
        ctx.restore()
    # indicator
    ctx.set_source_rgb(0.03, 0.03, 0.03); rr(ctx, DX + DW / 2 - 70, DY - 120, 140, 70, 8); ctx.fill()
    num = P.get("floor", "9"); red = num == "13"
    col = (1, 0.15, 0.1) if red else (1, 0.6, 0.2)
    text(ctx, num, 50, DX + DW / 2, DY - 66, col, 0.6 + 0.4 * (math.sin(lt * 9) > -0.3 if red else 1))
    # call button
    ctx.set_source_rgb(0.3, 0.3, 0.32); rr(ctx, DX + DW + 60, 1080, 40, 70, 6); ctx.fill()
    ctx.set_source_rgba(1, 0.8, 0.3, 0.8); ctx.arc(DX + DW + 80, 1115, 9, 0, 2 * math.pi); ctx.fill()

def spill(ctx, P):
    cl = P["car_light"] * P["door"]
    if cl <= 0.01: return
    g = cairo.LinearGradient(0, FLOOR, 0, FLOOR + 400); g.add_color_stop_rgba(0, 1, 1, 0.92, 0.35 * cl); g.add_color_stop_rgba(1, 1, 1, 0.92, 0)
    o = DW * P["door"]
    ctx.move_to(DX + DW / 2 - o / 2, FLOOR); ctx.line_to(DX + DW / 2 + o / 2, FLOOR); ctx.line_to(DX + DW / 2 + o, FLOOR + 400); ctx.line_to(DX + DW / 2 - o, FLOOR + 400)
    ctx.close_path(); ctx.set_source(g); ctx.fill()
    g2 = cairo.RadialGradient(DX + DW / 2, 1150, 50, DX + DW / 2, 1150, 600); g2.add_color_stop_rgba(0, 1, 1, 0.9, 0.12 * cl); g2.add_color_stop_rgba(1, 1, 1, 0.9, 0)
    ctx.set_source(g2); ctx.paint()

def stairs(ctx, P, lt):
    off = P.get("scroll", 0.0)
    ctx.set_source_rgb(0.05, 0.05, 0.06); ctx.paint()
    # descending to the left: the world moves up and to the right as he runs
    for k in range(-3, 4):
        y0 = ((k * 700 - off) % 2800) - 900
        ctx.set_source_rgba(0.9, 0.1, 0.08, 0.85); 
        text(ctx, "13", 150, 250, y0 + 260, (0.75, 0.08, 0.06), 0.85)
        ctx.set_source_rgba(0.5, 0.5, 0.5, 0.2); ctx.rectangle(-400, y0 + 420, 2000, 6); ctx.fill()
    # stair flight under the man
    mx = P["mn"]["x"]; slope = 0.62; phase = (off * 0.5) % 60
    ctx.set_source_rgb(0.16, 0.16, 0.17)
    ctx.move_to(mx + 600, FLOOR - 600 * slope)
    xs = mx + 600 + phase
    while xs > mx - 700:
        y = FLOOR - (xs - mx) * slope
        ctx.line_to(xs, y); ctx.line_to(xs - 60, y); xs -= 60
    ctx.line_to(mx - 700, FLOOR + 900); ctx.line_to(mx + 600, FLOOR + 900); ctx.close_path(); ctx.fill()
    ctx.set_source_rgb(0.35, 0.35, 0.37); ctx.set_line_width(8)
    ctx.move_to(mx + 600, FLOOR - 600 * slope - 260); ctx.line_to(mx - 700, FLOOR + 700 * slope - 260); ctx.stroke()
    for k in range(-6, 8):
        px = mx + k * 110 - (off * 0.9) % 110
        ctx.set_line_width(5); ctx.move_to(px, FLOOR - (px - mx) * slope - 260); ctx.line_to(px, FLOOR - (px - mx) * slope - 5); ctx.stroke()

def draw_world(ctx, P, light, lt, sg, d):
    if P.get("set") == "stairs":
        stairs(ctx, P, lt)
        if P["mn"]: man(ctx, P["mn"], 0.5)
        return
    corridor(ctx, light, lt)
    car(ctx, P, lt)
    spill(ctx, P)
    if P["cr"] and P["cr"].get("where") == "corr": draw_creature(ctx, P, lt)
    if P["mn"] and P["mn"].get("where") == "corr": man(ctx, P["mn"], max(light, 0.2))
    if P.get("stairdoor") is not None:
        o = P["stairdoor"]; x0 = 1000
        ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.rectangle(x0, 900, 200, 530); ctx.fill()
        ctx.set_source_rgb(0.2 + 0.2 * light, 0.2 + 0.2 * light, 0.22 + 0.2 * light); ctx.rectangle(x0, 900, 200 * (1 - 0.8 * o), 530); ctx.fill()
        text(ctx, "LOBBY", 30, x0 + 100, 880, (0.8, 0.8, 0.75), 0.9)

def panel_overlay(alpha, lt):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        ctx.save(); ctx.translate(W / 2, 900)
        ctx.set_source_rgba(0.42, 0.43, 0.46, a); rr(ctx, -170, -380, 340, 700, 24); ctx.fill()
        ctx.set_source_rgba(0.2, 0.2, 0.22, a); rr(ctx, -150, -360, 300, 660, 18); ctx.fill()
        for r_ in range(5):
            for c_ in range(2):
                x = -60 + c_ * 120; y = -280 + r_ * 120
                ctx.set_source_rgba(0.1, 0.1, 0.11, a * 0.8); ctx.arc(x, y, 38, 0, 2 * math.pi); ctx.fill()
        glow = 0.7 + 0.3 * math.sin(t * 5)
        g = cairo.RadialGradient(0, 260, 5, 0, 260, 110); g.add_color_stop_rgba(0, 1, 0.15, 0.1, a * glow); g.add_color_stop_rgba(1, 1, 0.1, 0.05, 0)
        ctx.set_source(g); ctx.arc(0, 260, 110, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgba(0.95, 0.15, 0.1, a); ctx.arc(0, 260, 48, 0, 2 * math.pi); ctx.fill()
        text(ctx, "13", 46, 0, 276, (1, 0.9, 0.85), a)
        ctx.restore()
    return f

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt
    P = dict(car_light=1.0, door=0.0, floor="9", light=1.0)
    INSIDE = dict(mode="stand", x=DX + 200, facing=-1, pose=STAND, eyes="open", t=t, where="car")
    if sc_ == "intro":
        P["light"] = 0.8
        if t < 0.35 * d:
            P["door"] = 1.0; P["mn"] = dict(mode="walk", x=lerp(1150, DX + 200, seg(t, 0.4, 0.33 * d)), facing=-1, pose=walkpose(t), eyes="open", t=t,
                                             where="corr" if t < 0.25 * d else "car")
        else:
            P["door"] = 1 - seg(t, 0.4 * d, 0.6 * d)
            P["mn"] = dict(INSIDE, pose=bpose(STAND, dict(STAND, ru=1.5, rf=1.7), math.sin(math.pi * seg(t, 0.35 * d, 0.42 * d))))
            P["floor"] = str(max(1, 9 - int(max(0, t - 0.6 * d) / 1.2))) if t > 0.6 * d else "9"
        P["car_light"] = 1.0 - 0.6 * (math.sin(t * 40) > 0.85)
        P["cam"] = kf(t, [(0, (1.25, 800, 1060)), (0.35 * d, (1.35, 650, 1080)), (d, (1.45, DX + DW / 2, 1040))])
    elif sc_ == "stop13":
        P["light"] = 0.0
        num = 9 - int(t / 1.0); P["floor"] = str(max(4, num)) if t < 0.45 * d else "13"
        P["mn"] = dict(INSIDE, eyes="wide" if t > 0.45 * d else "open", pupil=1 if t > 0.5 * d else 0, mouth="o" if t > 0.75 * d else None, shake=2 if t > 0.45 * d else 0)
        P["shake"] = 10 if 0.45 * d < t < 0.45 * d + 0.4 else 0
        P["car_light"] = 0.9 - 0.5 * (math.sin(t * 33) > 0.8)
        P["cam"] = kf(t, [(0, (1.5, DX + DW / 2, 1060)), (0.45 * d, (1.5, DX + DW / 2, 1060)), (0.5 * d, (1.9, DX + DW / 2, 900)), (d, (1.7, DX + DW / 2, 960))])
    elif sc_ == "dark":
        P["light"] = 0.0; P["floor"] = "13"; P["door"] = seg(t, 0.05 * d, 0.3 * d)
        P["mn"] = dict(INSIDE, eyes="wide", pupil=1, t=t, shake=2, pose=dict(STAND, tilt=-0.1))
        P["car_light"] = 0.85
        if t > 0.55 * d: P["cr"] = dict(kind="stand", where="corr", x=140, top=640, eyes=seg(t, 0.55 * d, 0.7 * d), alpha=0.75 * seg(t, 0.55 * d, 0.8 * d), scale=0.95, headtilt=0.3)
        P["cam"] = kf(t, [(0, (1.5, DX + DW / 2, 1060)), (0.4 * d, (1.3, 500, 1080)), (d, (1.45, 300, 1020))])
    elif sc_ == "tall":
        P["light"] = 0.0; P["floor"] = "13" if t > 0.2 * d else "7"; P["door"] = seg(t, 0.25 * d, 0.45 * d)
        P["shake"] = 8 if 0.2 * d < t < 0.2 * d + 0.3 else 0
        P["mn"] = dict(INSIDE, eyes="wide", pupil=1, mouth="o" if t > 0.6 * d else None, shake=3)
        P["car_light"] = 0.85 - 0.4 * (math.sin(t * 29) > 0.85)
        P["cr"] = dict(kind="stand", where="corr", x=250, top=lerp(700, 640, seg(t, 0.5 * d, d)), lean=0.18, headtilt=0.45 + 0.1 * math.sin(t), scale=1.05, eyes=1.0)
        P["cam"] = kf(t, [(0, (1.5, DX + DW / 2, 1060)), (0.45 * d, (1.3, 520, 1060)), (0.75 * d, (1.6, 300, 900)), (d, (1.5, 380, 960))])
    elif sc_ == "close":
        P["light"] = 0.0; P["floor"] = "13"; P["door"] = 1 - seg(t, 0.3 * d, 0.92 * d)
        presses = math.sin(t * 14) > 0
        P["mn"] = dict(INSIDE, facing=1, x=DX + 230, pose=dict(STAND, ru=1.6 if presses else 1.3, rf=1.6 if presses else 1.9, tilt=0.15), eyes="wide", pupil=-1, mouth="o", t=t, shake=4)
        P["car_light"] = 0.85 - 0.5 * (math.sin(t * 31) > 0.8)
        P["cr"] = dict(kind="stand", where="corr", x=lerp(250, 400, seg(t, 0.55 * d, 0.85 * d)), top=640, lean=0.2, headtilt=0.4, reach=seg(t, 0.6 * d, 0.9 * d) * 0.8, scale=1.05)
        P["shake"] = 6 if t > 0.85 * d else 0
        P["cam"] = kf(t, [(0, (1.5, 520, 1050)), (d, (1.7, 560, 1020))])
    elif sc_ in ("stairs", "signs"):
        P["set"] = "stairs"; P["scroll"] = t * (420 if sc_ == "stairs" else 560)
        P["mn"] = dict(mode="walk", x=560, facing=-1, pose=walkpose(t, 11 if sc_ == "stairs" else 13, 0.65, dict(STAND, tilt=0.25)), eyes="wide", mouth="o" if sc_ == "signs" else None, t=t)
        P["shake"] = 3; P["cam"] = (1.35 + 0.1 * math.sin(t * 0.5), 560, 1020 + 20 * math.sin(t * 11))
    elif sc_ == "lobbydoor":
        if t < 0.55 * d:
            P["set"] = "stairs"; P["scroll"] = 3000 + t * 300
            P["mn"] = dict(mode="walk", x=560, facing=-1, pose=walkpose(t, 8, 0.5, dict(STAND, tilt=0.15)), eyes="open", t=t)
            P["cam"] = (1.35, 560, 1030)
            P["overlay"] = lambda ctx, tt: text(ctx, "LOBBY", 80, W / 2, 620, (0.85, 0.85, 0.8), seg(tt, 0.25 * d, 0.4 * d))
        else:
            P["light"] = 0.0; P["floor"] = "13"; P["door"] = 1.0; P["car_light"] = 0.9; P["stairdoor"] = 1.0 - seg(t, 0.9 * d, d)
            P["mn"] = dict(mode="walk" if t < 0.8 * d else "stand", x=lerp(1080, DX + 200, seg(t, 0.55 * d, 0.8 * d)), facing=-1,
                           pose=walkpose(t, 5) if t < 0.8 * d else STAND, eyes="open" if t < 0.82 * d else "wide", mouth="o" if t > 0.85 * d else None, t=t,
                           where="corr" if t < 0.7 * d else "car")
            P["cam"] = kf(t, [(0.55 * d, (1.3, 800, 1060)), (d, (1.5, DX + DW / 2, 1040))])
    elif sc_ == "panel":
        P["light"] = 0.0; P["floor"] = "13"; P["door"] = 1 - seg(t, 0.0, 0.25 * d)
        P["car_light"] = 0.8 - 0.6 * (math.sin(t * 27) > 0.7)
        P["mn"] = dict(INSIDE, facing=1, eyes="wide", pupil=1, mouth="o", t=t, shake=3)
        P["overlay"] = panel_overlay(lambda tt: seg(tt, 0.55 * d, 0.65 * d), t)
        P["cam"] = kf(t, [(0, (1.5, DX + DW / 2, 1050)), (d, (1.8, DX + DW / 2, 1000))])
    elif sc_ == "goingdown":
        P["light"] = 0.0; P["floor"] = "13"; P["door"] = seg(t, 0.0, 0.3 * d)
        P["car_light"] = 0.9 - 0.7 * (math.sin(t * 23) > 0.6) if t < d - 1.6 else 0.0
        P["mn"] = dict(INSIDE, x=DX + 230, facing=1 if t > 0.5 * d else -1, eyes="wide", pupil=1, mouth="o", t=t, shake=4)
        P["cr"] = dict(kind="stand", where="car", x=DX + 90, top=DY - 40, scale=0.82, lean=0.35, headtilt=0.6, reach=0.4 * seg(t, 0.3 * d, 0.7 * d), mouth=0.6, eyes=1.0)
        P["black"] = t > d - 1.6
        P["cam"] = kf(t, [(0, (1.5, DX + DW / 2, 1040)), (d, (2.1, DX + DW / 2, 1000))])
    return P

def ding(A):
    n = int(1.2 * A.SR); tt = np.arange(n) / A.SR
    a = np.sin(2 * np.pi * 1318 * tt) * np.exp(-tt * 3); b = np.sin(2 * np.pi * 1046 * tt) * np.exp(-np.maximum(0, tt - 0.25) * 3) * (tt > 0.25)
    return (a + b) * 0.35
def slide(A, dur=1.2):
    n = int(dur * A.SR); x = A.lowpass(A.rng.standard_normal(n), 0.05)
    return x * np.sin(np.pi * np.linspace(0, 1, n)) * 0.8
def hum(A, dur):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 60 * tt) + 0.4 * np.sin(2 * np.pi * 120 * tt)) * 0.04

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ in ("intro", "stop13", "close", "panel", "goingdown", "dark", "tall"): add(hum(A, d), t0, 1.0)
    if sc_ == "intro":
        for k in range(int(0.25 * d / 0.55)): add(A.step(), t0 + 0.4 + k * 0.55, 0.45)
        add(A.click(), t0 + 0.38 * d, 0.7); add(slide(A), t0 + 0.4 * d, 0.5)
    if sc_ == "stop13": add(A.pop(), t0 + 0.45 * d, 0.5); add(ding(A), t0 + 0.47 * d, 0.6); add(A.stinger(2.5), t0 + 0.5 * d, 0.3)
    if sc_ == "dark": add(slide(A), t0 + 0.05 * d, 0.5); add(A.breath(2.0), t0 + 0.6 * d, 0.35); add(A.breath(2.0), t0 + 0.6 * d + 2.2, 0.3)
    if sc_ == "tall": add(ding(A), t0 + 0.22 * d, 0.6); add(slide(A), t0 + 0.25 * d, 0.5); add(A.stinger(3.0), t0 + 0.55 * d, 0.45)
    if sc_ == "close":
        for k in range(int(d / 0.45)): add(A.click(), t0 + k * 0.45, 0.6)
        add(slide(A, 3.0), t0 + 0.3 * d, 0.5); add(A.step(), t0 + 0.7 * d, 0.9); add(A.heartbeat(int(d * 1.8), 120), t0, 0.5)
    if sc_ in ("stairs", "signs"):
        for k in range(int(d / 0.28)): add(A.step(), t0 + k * 0.28, 0.55)
        add(A.heartbeat(int(d * 2), 130), t0, 0.45)
        if sc_ == "signs":
            for k in range(3): add(A.stinger(1.2), t0 + 0.55 * d + k * 0.9, 0.18)
    if sc_ == "lobbydoor": add(A.creak(), t0 + 0.55 * d, 0.5); add(ding(A), t0 + 0.85 * d, 0.6); add(A.stinger(2.5), t0 + 0.88 * d, 0.4)
    if sc_ == "panel": add(slide(A), t0, 0.5); add(A.stinger(3.0), t0 + 0.55 * d, 0.45)
    if sc_ == "goingdown": add(slide(A), t0, 0.5); add(A.breath(1.6), t0 + 0.2 * d, 0.4); add(A.click(), t0 + d - 1.6, 1.0); add(A.stinger(3.5), t0 + d - 1.55, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
