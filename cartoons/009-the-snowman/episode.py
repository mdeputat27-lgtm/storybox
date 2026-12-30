"""Episode 009: The Snowman (snowy backyard, kitchen window)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER BUILD", "A SNOWMAN")
END = ("Would YOU build", "a snowman now?")
SEGS = [
    dict(id="s1", scene="build", text="Last winter, I built a snowman in my backyard. Coal eyes. Stick arms. I live alone, so I gave it my old red scarf, for company."),
    dict(id="s2", card="DAY 2", scene="turned", text="The next morning, I looked out of the kitchen window. The snowman had turned around. It was facing the house. Facing me."),
    dict(id="s3", card="DAY 3", scene="closer", text="The morning after that, it was halfway across the yard. Closer to the house. And there wasn't a single footprint in the snow."),
    dict(id="s4", card="3:00 AM", scene="glass", fade_out=False, text="That night, something tapped on the glass. Tap. Tap. Tap. I pulled back the curtain. Its face was pressed right against the window."),
    dict(id="s5", scene="smash", fade_in=False, text="In the morning, I took a shovel and smashed it to pieces. But it was hollow inside. Empty. Like a coat that someone had taken off."),
    dict(id="s6", scene="prints", fade_out=False, text="And from the hollow, long bare footprints went across the snow. All the way to my back door. Which was standing open."),
    dict(id="s7", scene="puddle", fade_in=False, fade_out=False, text="There were puddles on the kitchen floor. Melting snow. They led right up behind me. And something behind me was dripping."),
    dict(id="s8", scene="cold", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="It was so cold out there."),
]

HOUSE_X = 1250   # back wall of the house in the yard scene

def snowfall(ctx, lt, k=1.0, n=90):
    for i in range(n):
        x = ((i * 137 + lt * (18 + i % 5 * 6)) % 1900) - 400 + 20 * math.sin(lt + i)
        y = ((i * 211 + lt * (60 + (i % 7) * 12)) % 1500) + 300
        ctx.set_source_rgba(1, 1, 1, 0.7 * k); ctx.arc(x, y, 2 + (i % 3), 0, 2 * math.pi); ctx.fill()

def snowman(ctx, x, s, face=1.0, scarf=True, alpha=1.0, lt=0.0, broken=0.0):
    """x = centre, s = scale, base on FLOOR. face: 1 facing viewer, -1 facing away (back)."""
    ctx.save(); ctx.translate(x, FLOOR + 10); ctx.scale(s, s)
    if broken > 0:
        ctx.set_source_rgba(0.92, 0.94, 1.0, alpha)
        for i in range(9):
            a = i * 0.7; r = 40 + 160 * broken
            ctx.arc(math.cos(a) * r, -20 - abs(math.sin(a)) * 30, 30 + (i % 3) * 12, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgba(0.02, 0.02, 0.04, alpha); ctx.save(); ctx.scale(1, 0.35); ctx.arc(0, -40, 80, 0, 2 * math.pi); ctx.fill(); ctx.restore()
        ctx.restore(); return
    for (cy, r) in ((-110, 115), (-300, 88), (-445, 66)):
        ctx.set_source_rgba(0.92, 0.94, 1.0, alpha); ctx.arc(0, cy, r, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgba(0.6, 0.65, 0.8, 0.35 * alpha); ctx.arc(-r * 0.25, cy + r * 0.25, r * 0.85, 0.2, 2.6); ctx.fill()
    # stick arms
    ctx.set_source_rgba(0.25, 0.15, 0.08, alpha); ctx.set_line_width(9)
    for sx in (-1, 1):
        ctx.move_to(sx * 70, -320); ctx.line_to(sx * 190, -390 + 10 * math.sin(lt * 1.3 + sx)); ctx.stroke()
        ctx.move_to(sx * 160, -375); ctx.line_to(sx * 190, -420); ctx.stroke()
    if scarf:
        ctx.set_source_rgba(0.8, 0.1, 0.1, alpha); rr(ctx, -70, -385, 140, 30, 12); ctx.fill()
        ctx.rectangle(30 * face, -370, 30, 110); ctx.fill()
    if face > 0:
        ctx.set_source_rgba(0.02, 0.02, 0.02, alpha)
        for ex in (-24, 24): ctx.arc(ex * face, -465, 9, 0, 2 * math.pi); ctx.fill()
        for k in range(5): ctx.arc(-30 + k * 15, -415 + 6 * math.sin(k / 4 * math.pi), 5, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgba(1, 0.5, 0.1, alpha); ctx.move_to(0, -455); ctx.line_to(50, -445); ctx.line_to(0, -440); ctx.close_path(); ctx.fill()
    ctx.restore()

def yard(ctx, P, lt):
    day = P.get("day", 0.0)
    g = cairo.LinearGradient(0, 200, 0, FLOOR)
    g.add_color_stop_rgb(0, lerp(0.02, 0.55, day), lerp(0.03, 0.65, day), lerp(0.08, 0.8, day))
    g.add_color_stop_rgb(1, lerp(0.06, 0.8, day), lerp(0.08, 0.85, day), lerp(0.14, 0.9, day)); ctx.set_source(g); ctx.paint()
    if day < 0.5:
        ctx.set_source_rgba(0.95, 0.95, 1, 0.9); ctx.arc(200, 520, 40, 0, 2 * math.pi); ctx.fill()
    # fence and pines
    for i in range(-6, 14):
        c = lerp(0.03, 0.35, day); ctx.set_source_rgb(c * 0.8, c, c * 0.9)
        x = i * 150; ctx.move_to(x - 70, 1150); ctx.line_to(x, 700 + (i % 3) * 60); ctx.line_to(x + 70, 1150); ctx.fill()
    ctx.set_source_rgb(lerp(0.12, 0.5, day), lerp(0.09, 0.4, day), lerp(0.07, 0.3, day))
    for i in range(-10, 30): ctx.rectangle(i * 70, 1090, 40, 160); ctx.fill()
    ctx.rectangle(-600, 1130, 2400, 16); ctx.fill()
    # snow ground
    ctx.set_source_rgb(lerp(0.55, 0.93, day), lerp(0.6, 0.95, day), lerp(0.75, 1.0, day)); ctx.rectangle(-600, 1240, 2400, 800); ctx.fill()
    # house back wall on the right, door + window
    ctx.set_source_rgb(lerp(0.15, 0.55, day), lerp(0.12, 0.45, day), lerp(0.1, 0.38, day)); ctx.rectangle(HOUSE_X, 500, 900, FLOOR - 480); ctx.fill()
    op = P.get("backdoor", 0.0)
    ctx.set_source_rgb(0.25, 0.15, 0.08); ctx.rectangle(HOUSE_X + 60, 1020, 180, FLOOR - 1010); ctx.fill()
    if op > 0:
        ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.rectangle(HOUSE_X + 60, 1020, 180 * op, FLOOR - 1010); ctx.fill()
    ctx.set_source_rgb(1, 0.85, 0.5) if P.get("winlit", True) else ctx.set_source_rgb(0.05, 0.05, 0.08)
    rr(ctx, HOUSE_X + 300, 820, 220, 200, 6); ctx.fill()

def window_view(ctx, P, lt):
    """inside the kitchen looking out of the window at the yard."""
    ctx.save(); rr(ctx, 170, 540, 740, 760, 10); ctx.clip()
    ctx.save(); ctx.translate(540, 920); ctx.scale(0.6, 0.6); ctx.translate(-540, -1100)
    yard(ctx, dict(P, winlit=False), lt)
    sx, ss = P.get("sm", (540, 1.0)); snowman(ctx, sx, ss, P.get("face", 1.0), lt=lt, broken=P.get("broken", 0.0))
    snowfall(ctx, lt, 0.8)
    ctx.restore()
    if P.get("pressed"):
        k = P["pressed"]
        ctx.save(); ctx.translate(540, 880 + 300 * (1 - k)); ctx.scale(1.4 + 0.8 * k, 1.4 + 0.8 * k); ctx.translate(0, 455 - FLOOR - 10)
        snowman(ctx, 0, 1.0, 1.0, lt=lt); ctx.restore()
    ctx.restore()
    # frame + cross bars + frost
    ctx.set_source_rgb(0.85, 0.85, 0.82); ctx.set_line_width(26); rr(ctx, 170, 540, 740, 760, 10); ctx.stroke()
    ctx.set_line_width(14); ctx.move_to(540, 540); ctx.line_to(540, 1300); ctx.stroke(); ctx.move_to(170, 920); ctx.line_to(910, 920); ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.25)
    for (fx, fy) in ((180, 550), (900, 550), (180, 1290), (900, 1290)):
        g = cairo.RadialGradient(fx, fy, 5, fx, fy, 140); g.add_color_stop_rgba(0, 1, 1, 1, 0.5); g.add_color_stop_rgba(1, 1, 1, 1, 0); ctx.set_source(g); ctx.arc(fx, fy, 140, 0, 2 * math.pi); ctx.fill()

def kitchen(ctx, P, lt):
    L = P.get("klight", 0.8)
    ctx.set_source_rgb(0.03, 0.03, 0.04); ctx.paint()
    c = 0.12 + 0.45 * L
    ctx.set_source_rgb(c * 0.95, c * 0.92, c * 0.8); ctx.rectangle(-600, 380, 2400, FLOOR - 380); ctx.fill()
    # tiles + counter
    ctx.set_source_rgb(c * 0.75, c * 0.8, c * 0.82); ctx.rectangle(-600, 1000, 2400, 160); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.12); ctx.set_line_width(2)
    for i in range(-10, 40): ctx.move_to(i * 60, 1000); ctx.line_to(i * 60, 1160); ctx.stroke()
    ctx.set_source_rgb(0.3 * L + 0.05, 0.2 * L + 0.04, 0.12 * L + 0.03); ctx.rectangle(-600, 1160, 2400, FLOOR - 1160); ctx.fill()
    ctx.set_source_rgb(0.5 * L + 0.1, 0.45 * L + 0.1, 0.4 * L + 0.1); ctx.rectangle(-600, 1145, 2400, 24); ctx.fill()
    window_view(ctx, P, lt)
    ctx.set_source_rgb(0.12 * L + 0.04, 0.1 * L + 0.04, 0.09 * L + 0.04); ctx.rectangle(-600, FLOOR, 2400, 600); ctx.fill()
    # curtain
    cur = P.get("curtain", 0.1)
    ctx.set_source_rgb(0.55 * L + 0.1, 0.2 * L + 0.05, 0.2 * L + 0.05)
    ctx.rectangle(150, 520, 390 * cur + 20, 800); ctx.fill(); ctx.rectangle(890 - 390 * cur, 520, 390 * cur + 20, 800); ctx.fill()
    # puddles
    if P.get("puddles"):
        k = P["puddles"]
        for i in range(int(8 * k)):
            ctx.set_source_rgba(0.6, 0.75, 0.95, 0.55); ctx.save(); ctx.translate(1500 - i * 120, FLOOR + 50 + (i % 2) * 20); ctx.scale(1, 0.25); ctx.arc(0, 0, 50, 0, 2 * math.pi); ctx.fill(); ctx.restore()

def draw_world(ctx, P, light, lt, sg, d):
    if P.get("set") == "kitchen":
        kitchen(ctx, P, lt)
        if P["cr"]: draw_creature(ctx, P, lt)
        if P["mn"]: man(ctx, P["mn"], P.get("klight", 0.8) * 0.8 + 0.2)
        if P.get("drips"):
            for i in range(6):
                ph = (lt * 1.4 + i / 6) % 1
                ctx.set_source_rgba(0.7, 0.85, 1, 0.8 * (1 - ph)); ctx.arc(P["drips"] + (i - 3) * 25, 900 + 480 * ph, 6, 0, 2 * math.pi); ctx.fill()
        return
    yard(ctx, P, lt)
    if P.get("prints"):
        k = P["prints"]
        for i in range(int(16 * k)):
            px = lerp(560, HOUSE_X + 150, i / 15); py = 1330 + (i % 2) * 40
            ctx.save(); ctx.translate(px, py); ctx.scale(1.6, 0.6); ctx.set_source_rgba(0.1, 0.12, 0.2, 0.8); ctx.arc(0, 0, 18, 0, 2 * math.pi); ctx.fill()
            for tq in range(5): ctx.arc(20, -12 + tq * 6, 4, 0, 2 * math.pi); ctx.fill()
            ctx.restore()
    sx, ss = P.get("sm", (540, 1.0))
    if P.get("sm_show", True): snowman(ctx, sx, ss, P.get("face", 1.0), lt=lt, broken=P.get("broken", 0.0), alpha=P.get("sm_alpha", 1.0))
    if P["mn"]: man(ctx, P["mn"], 0.5 + 0.5 * P.get("day", 0.0))
    if P.get("shovel"):
        a = P["shovel"]; mx = P["mn"]["x"]
        ctx.save(); ctx.translate(mx + 40, FLOOR - 300); ctx.rotate(a); ctx.set_source_rgb(0.35, 0.22, 0.1); ctx.rectangle(-6, 0, 12, 260); ctx.fill()
        ctx.set_source_rgb(0.6, 0.6, 0.65); rr(ctx, -40, 250, 80, 90, 10); ctx.fill(); ctx.restore()
    snowfall(ctx, lt, P.get("snow", 1.0))

LOOK = dict(STAND, tilt=0.05, lu=0.3, lf=0.6, ru=0.35, rf=0.7)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0)
    if sc_ == "build":
        P["day"] = 0.9; P["snow"] = 0.4
        bld = seg(t, 0.1 * d, 0.7 * d)
        if bld < 1:
            P["sm"] = (540, 1.0); P["sm_alpha"] = 1.0; P["sm_show"] = True
            parts = int(bld * 4)
            P["sm_show"] = parts >= 3
            P["mn"] = dict(mode="walk", x=380 + 120 * math.sin(t * 1.4), facing=1 if math.cos(t * 1.4) > 0 else -1, pose=walkpose(t, 6, 0.4, dict(STAND, tilt=0.35, lu=1.0, lf=0.6, ru=1.0, rf=0.6)), eyes="open", t=t)
            if not P["sm_show"]:
                P["ball"] = parts
        else:
            P["mn"] = dict(mode="stand", x=300, facing=1, pose=dict(STAND, ru=-1.6 + 0.4 * math.sin(t * 6), rf=-2.0), eyes="open", mouth=None, t=t)
        P["cam"] = kf(t, [(0, (1.1, 540, 1050)), (d, (1.3, 460, 1050))])
    elif sc_ in ("turned", "closer", "glass", "smash_k"):
        P["set"] = "kitchen"; P["klight"] = 0.85
        if sc_ == "turned":
            P["day"] = 0.7; P["face"] = -1.0 if t < 0.45 * d else 1.0; P["sm"] = (540, 1.0)
            P["mn"] = dict(mode="walk" if t < 0.3 * d else "stand", x=lerp(1500, 1180, seg(t, 0, 0.3 * d)), facing=-1, pose=walkpose(t) if t < 0.3 * d else LOOK, eyes="open" if t < 0.45 * d else "wide", pupil=-1, t=t, mouth="o" if t > 0.6 * d else None)
            P["cam"] = kf(t, [(0, (1.1, 800, 1000)), (0.4 * d, (1.2, 700, 980)), (d, (1.7, 540, 900))])
        else:
            P["day"] = 0.6; P["sm"] = (900, 1.35)
            P["mn"] = dict(mode="stand", x=1180, facing=-1, pose=LOOK, eyes="wide", pupil=-1, t=t, shake=1.5, mouth="o" if t > 0.5 * d else None)
            P["cam"] = kf(t, [(0, (1.15, 760, 980)), (d, (1.75, 560, 920))])
    elif sc_ == "glass":
        pass
    if sc_ == "glass":
        P["set"] = "kitchen"; P["klight"] = 0.3 * flick(t, [(0.55 * d, 0.25)]) + 0.1; P["day"] = 0.0
        P["curtain"] = 1.0 - seg(t, 0.45 * d, 0.55 * d); P["sm"] = (1100, 1.6) if t < 0.5 * d else (3000, 1.0)
        P["pressed"] = seg(t, 0.5 * d, 0.58 * d) if t > 0.5 * d else 0
        tap = (t < 0.45 * d) and (math.sin(t * 6) > 0.95)
        P["shake"] = 4 if tap else 0
        P["mn"] = dict(mode="walk" if t < 0.4 * d else "stand", x=lerp(1500, 1000, seg(t, 0.05 * d, 0.4 * d)), facing=-1, pose=walkpose(t, 3, 0.3) if t < 0.4 * d else dict(LOOK, ru=-0.6, rf=-0.9 if t < 0.5 * d else 0.7), eyes="wide", pupil=-1, mouth="o" if t > 0.55 * d else None, t=t, shake=3 if t > 0.55 * d else 0)
        P["cam"] = kf(t, [(0, (1.15, 900, 980)), (0.45 * d, (1.3, 700, 950)), (0.58 * d, (1.8, 560, 900)), (d, (2.0, 560, 880))])
    elif sc_ == "smash":
        P["day"] = 0.75; P["snow"] = 0.3; P["sm"] = (800, 1.15)
        hits = [0.25, 0.4, 0.55]
        n = sum(1 for h in hits if t > h * d)
        P["broken"] = 0.0 if n == 0 else min(1.0, 0.35 * n)
        ph = (t * 3) % 1
        P["mn"] = dict(mode="stand", x=560, facing=1, pose=dict(STAND, tilt=0.15, ru=-1.5 + 2.5 * ph, rf=-1.2 + 2 * ph) if t < 0.62 * d else dict(STAND, tilt=0.35), eyes="wide", mouth="o" if t > 0.65 * d else None, t=t, shake=2)
        P["shovel"] = (-2.4 + 2.2 * ph) if t < 0.62 * d else 0.4
        P["shake"] = 7 if any(h * d < t < h * d + 0.15 for h in hits) else 0
        P["cam"] = kf(t, [(0, (1.2, 680, 1080)), (0.62 * d, (1.3, 760, 1100)), (d, (1.8, 800, 1250))])
    elif sc_ == "prints":
        P["day"] = 0.75; P["snow"] = 0.3; P["sm"] = (800, 1.15); P["broken"] = 1.0
        P["prints"] = seg(t, 0.15 * d, 0.65 * d); P["backdoor"] = seg(t, 0.75 * d, 0.85 * d) * 0.6 + 0.4
        P["mn"] = dict(mode="walk" if 0.2 * d < t < 0.7 * d else "stand", x=lerp(560, 1150, seg(t, 0.2 * d, 0.7 * d)), facing=1, pose=walkpose(t, 4, 0.35, dict(STAND, tilt=0.2)) if 0.2 * d < t < 0.7 * d else dict(STAND, tilt=-0.1), eyes="wide", pupil=1, mouth="o" if t > 0.75 * d else None, t=t)
        P["cam"] = kf(t, [(0, (1.6, 800, 1250)), (0.25 * d, (1.2, 800, 1100)), (0.7 * d, (1.3, 1200, 1100)), (d, (1.7, 1380, 1150))])
    elif sc_ == "puddle":
        P["set"] = "kitchen"; P["klight"] = 0.55; P["day"] = 0.5; P["sm"] = (800, 1.15); P["broken"] = 1.0
        P["puddles"] = seg(t, 0.1 * d, 0.6 * d)
        P["mn"] = dict(mode="walk" if t < 0.5 * d else "stand", x=lerp(1700, 760, seg(t, 0, 0.5 * d)), facing=-1, pose=walkpose(t, 3, 0.3) if t < 0.5 * d else dict(STAND, tilt=0.1), eyes="wide", pupil=1 if t > 0.6 * d else -1, t=t, shake=2 if t > 0.6 * d else 0)
        if t > 0.6 * d: P["drips"] = 1000
        P["cam"] = kf(t, [(0, (1.2, 1300, 1100)), (0.5 * d, (1.3, 900, 1150)), (d, (1.6, 860, 1050))])
    elif sc_ == "cold":
        P["set"] = "kitchen"; P["klight"] = 0.4; P["day"] = 0.3; P["sm"] = (800, 1.15); P["broken"] = 1.0; P["puddles"] = 1.0
        P["mn"] = dict(mode="stand", x=760, facing=1, pose=dict(STAND, tilt=-0.12), eyes="wide", pupil=1, mouth="o", t=t, shake=4)
        k = seg(t, 0, d - 2.0)
        P["cr"] = dict(kind="stand", x=lerp(1060, 960, k), top=FLOOR - 820, scale=1.0, lean=-0.35 * k, headtilt=-0.5 * k, reach=0.7 * k, mouth=0.6, eyes=1.0)
        P["drips"] = 980; P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (1.3, 900, 1000)), (d, (1.9, 900, 860))])
    return P

_orig_draw = draw_world
def draw_world(ctx, P, light, lt, sg, d):  # noqa: F811  (snowballs while building)
    _orig_draw(ctx, P, light, lt, sg, d)
    if P.get("ball") is not None and P.get("set") != "kitchen":
        for i in range(P["ball"] + 1):
            r = (115, 88, 66)[min(i, 2)]
            ctx.set_source_rgb(0.92, 0.94, 1.0); ctx.arc(540 + (i - 1) * 260 * (i < P["ball"]), FLOOR + 10 - r if i == P["ball"] else FLOOR + 10 - r, r, 0, 2 * math.pi); ctx.fill()

def drip(A):
    n = int(0.12 * A.SR); tt = np.arange(n) / A.SR
    return np.sin(2 * np.pi * (1400 - 4000 * tt) * tt) * np.exp(-tt * 40) * 0.4
def crunch(A):
    n = int(0.3 * A.SR); return A.lowpass(A.rng.standard_normal(n), 0.4) * A.env(n, 0.01, 0.12) * 0.6
def tap(A):
    n = int(0.08 * A.SR); tt = np.arange(n) / A.SR; return (np.sin(2 * np.pi * 2200 * tt) + A.rng.standard_normal(n) * 0.3) * np.exp(-tt * 70) * 0.6
def thud(A):
    n = int(0.3 * A.SR); tt = np.arange(n) / A.SR; return (np.sin(2 * np.pi * 70 * tt) + A.lowpass(A.rng.standard_normal(n), 0.3)) * np.exp(-tt * 15) * 0.8
def wind(A, dur):
    n = int(dur * A.SR); return A.lowpass(A.rng.standard_normal(n), 0.01) * 1.5 * (0.6 + 0.4 * np.sin(np.arange(n) / A.SR * 0.7))

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ in ("build", "smash", "prints"): add(wind(A, d), t0, 0.35)
    if sc_ == "build":
        for k in range(int(0.6 * d / 0.6)): add(crunch(A), t0 + 0.1 * d + k * 0.6, 0.4)
    if sc_ == "turned": add(A.stinger(2.5), t0 + 0.5 * d, 0.4)
    if sc_ == "closer": add(A.stinger(2.5), t0 + 0.4 * d, 0.45); add(A.heartbeat(int(d), 90), t0 + 0.5 * d, 0.35)
    if sc_ == "glass":
        for k in range(9):
            if k % 3 != 2: add(tap(A), t0 + 0.08 * d + k * 0.45, 0.7)
        add(A.stinger(3.0), t0 + 0.52 * d, 0.6)
    if sc_ == "smash":
        for h in (0.25, 0.4, 0.55): add(thud(A), t0 + h * d, 0.9)
        add(A.stinger(2.5), t0 + 0.65 * d, 0.4)
    if sc_ == "prints":
        for k in range(int(0.5 * d / 0.55)): add(crunch(A), t0 + 0.2 * d + k * 0.55, 0.45)
        add(A.creak(), t0 + 0.75 * d, 0.6)
    if sc_ in ("puddle", "cold"):
        for k in range(int(d / 0.7)): add(drip(A), t0 + 0.6 * d * (sc_ == "puddle") + k * 0.7, 0.5)
    if sc_ == "puddle": add(A.heartbeat(int(d * 1.6), 115), t0, 0.4)
    if sc_ == "cold": add(A.breath(1.5), t0 + 0.2, 0.4); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
