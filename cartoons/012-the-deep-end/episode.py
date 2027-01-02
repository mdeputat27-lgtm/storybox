"""Episode 012: The Deep End (empty hotel pool at night)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER SWIM", "ALONE AT NIGHT")
END = ("Would YOU swim", "in the deep end?")
SEGS = [
    dict(id="s1", scene="deck", text="I work the night shift at a hotel. At two in the morning, when it's quiet, I sneak down for a swim in the pool. Nobody's ever there."),
    dict(id="s2", card="2:14 AM", scene="swim", text="I swam my lengths, under the water. And down at the deep end, on the bottom of the pool, I saw a dark shape. Lying very still."),
    dict(id="s3", scene="gone", text="I came up for air, took a breath, and looked down again. The shape was gone. The bottom of the pool was empty."),
    dict(id="s4", scene="ankle", fade_out=False, text="Then something cold brushed against my ankle. Slowly. Like fingers. I swam for the edge as fast as I could, and dragged myself out."),
    dict(id="s5", scene="dark", fade_in=False, fade_out=False, text="The pool lights went out. In the dark water, a pale face rose up to the surface. Watching me. Then it sank down again."),
    dict(id="s6", scene="call", text="I ran to the phone on the wall and called the front desk. The night manager sounded confused. The pool? It's been drained all week."),
    dict(id="s7", scene="empty", fade_out=False, text="I turned around. The pool was empty. Dry. Not a drop of water in it. But I was soaking wet. And something was standing at the bottom."),
    dict(id="s8", scene="come", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Come back in. The water's lovely."),
]

WATER = FLOOR + 30          # water surface
def pool_bottom(x):          # deep end on the left
    return lerp(FLOOR + 560, FLOOR + 300, min(1, max(0, (x - 100) / 900)))

def pool(ctx, P, lt):
    L = P.get("plight", 1.0); wet = P.get("water", 1.0)
    ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.paint()
    # hall walls + big windows with night
    c = 0.08 + 0.35 * L
    ctx.set_source_rgb(c * 0.8, c * 0.85, c * 0.9); ctx.rectangle(-700, 300, 2700, FLOOR - 300); ctx.fill()
    for k in range(5):
        ctx.set_source_rgb(0.02, 0.03, 0.07); rr(ctx, -500 + k * 480, 480, 340, 460, 10); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.6); ctx.arc(-380 + k * 480 + 40 * k, 560, 2, 0, 2 * math.pi); ctx.fill()
    # exit sign
    ctx.set_source_rgb(0.1, 0.9, 0.3); rr(ctx, 1450, 360, 160, 60, 6); ctx.fill()
    text(ctx, "EXIT", 34, 1530, 402, (0.02, 0.1, 0.03), 1)
    # wall phone
    ctx.set_source_rgb(0.85 * L + 0.1, 0.8 * L + 0.1, 0.7 * L + 0.1); rr(ctx, 1620, 900, 70, 120, 8); ctx.fill()
    # deck
    ctx.set_source_rgb(0.35 * L + 0.05, 0.38 * L + 0.05, 0.4 * L + 0.05); ctx.rectangle(-700, FLOOR, 2700, 40); ctx.fill()
    # pool basin (tiles)
    ctx.set_source_rgb(0.12 + 0.4 * L * (0.6 + 0.4 * (1 - wet)), 0.2 + 0.45 * L, 0.28 + 0.45 * L)
    ctx.move_to(-300, FLOOR + 40); ctx.line_to(1500, FLOOR + 40); ctx.line_to(1500, pool_bottom(1500)); ctx.line_to(1000, pool_bottom(1000)); ctx.line_to(100, pool_bottom(100)); ctx.line_to(-300, pool_bottom(-300)); ctx.close_path(); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.15); ctx.set_line_width(2)
    for x in range(-300, 1500, 50): ctx.move_to(x, FLOOR + 40); ctx.line_to(x, pool_bottom(x)); ctx.stroke()
    ctx.set_source_rgb(0.05, 0.08, 0.2); ctx.rectangle(-300, pool_bottom(-300) - 20, 1800, 8) if False else None
    # lane line on bottom
    ctx.set_source_rgba(0.05, 0.1, 0.25, 0.7); ctx.set_line_width(14); ctx.move_to(-300, pool_bottom(-300) - 10)
    for x in range(-300, 1501, 100): ctx.line_to(x, pool_bottom(x) - 10)
    ctx.stroke()
    # pool lights (underwater)
    if L > 0.05 and wet > 0:
        for lx in (0, 500, 1000):
            g = cairo.RadialGradient(lx, FLOOR + 200, 5, lx, FLOOR + 200, 350); g.add_color_stop_rgba(0, 0.7, 0.95, 1, 0.5 * L); g.add_color_stop_rgba(1, 0.4, 0.8, 1, 0)
            ctx.set_source(g); ctx.arc(lx, FLOOR + 200, 350, 0, 2 * math.pi); ctx.fill()
    # rails, ladder
    ctx.set_source_rgb(0.7, 0.72, 0.75); ctx.set_line_width(10)
    ctx.move_to(1420, FLOOR - 140); ctx.curve_to(1380, FLOOR - 180, 1340, FLOOR - 120, 1340, FLOOR + 40); ctx.line_to(1340, FLOOR + 240); ctx.stroke()
    for k in range(4): ctx.move_to(1340, FLOOR + 60 + k * 50); ctx.line_to(1420, FLOOR + 60 + k * 50); ctx.stroke()
    # deck below continues right (floor under man)
    ctx.set_source_rgb(0.25 * L + 0.04, 0.27 * L + 0.04, 0.3 * L + 0.04); ctx.rectangle(1500, FLOOR, 800, 800); ctx.rectangle(-700, FLOOR, 400, 800); ctx.fill()

def water(ctx, P, lt):
    L = P.get("plight", 1.0); wet = P.get("water", 1.0)
    if wet <= 0: return
    ctx.save()
    ctx.move_to(-300, WATER)
    for x in range(-300, 1501, 20): ctx.line_to(x, WATER + 6 * math.sin(x * 0.02 + lt * 2) * wet)
    ctx.line_to(1500, pool_bottom(1500)); ctx.line_to(1000, pool_bottom(1000)); ctx.line_to(100, pool_bottom(100)); ctx.line_to(-300, pool_bottom(-300)); ctx.close_path()
    ctx.set_source_rgba(0.1 + 0.2 * L, 0.35 + 0.35 * L, 0.55 + 0.35 * L, 0.55 * wet); ctx.fill()
    # caustic shimmer
    if L > 0.1:
        for i in range(30):
            x = (i * 97 + lt * 40) % 1800 - 300; y = WATER + 30 + (i * 53) % 400
            if y < pool_bottom(x):
                ctx.set_source_rgba(1, 1, 1, 0.08 * L); ctx.save(); ctx.translate(x, y); ctx.scale(1, 0.3); ctx.arc(0, 0, 30 + 10 * math.sin(lt + i), 0, 2 * math.pi); ctx.fill(); ctx.restore()
    ctx.restore()

def swimmer(ctx, x, y, t, facing=1, kick=1.0, light=0.8):
    """horizontal swimming figure centred at (x,y)."""
    ctx.save(); ctx.translate(x, y); ctx.rotate(math.pi / 2 * facing); ctx.translate(0, -(FLOOR - 176))
    s = math.sin(t * 8) * kick
    pose = dict(STAND, lt=0.3 * s, rt=-0.3 * s, ls=0.2 * s, rs=-0.2 * s, lu=math.pi - 0.2 + 0.4 * s, lf=math.pi - 0.1, ru=math.pi - 0.2 - 0.4 * s, rf=math.pi - 0.1)
    man(ctx, dict(mode="stand", x=0, facing=1, pose=pose, eyes="open", t=t), light)
    ctx.restore()

def draw_world(ctx, P, light, lt, sg, d):
    pool(ctx, P, lt)
    if P.get("shape"):
        sx, a = P["shape"]
        ctx.set_source_rgba(0.02, 0.02, 0.04, 0.85 * a); ctx.save(); ctx.translate(sx, pool_bottom(sx) - 40); ctx.scale(1, 0.35); ctx.arc(0, 0, 120, 0, 2 * math.pi); ctx.fill(); ctx.restore()
        ctx.set_source_rgba(0.02, 0.02, 0.04, 0.85 * a); ctx.arc(sx - 120, pool_bottom(sx) - 60, 34, 0, 2 * math.pi); ctx.fill()
    if P.get("hand"):
        hx, hy, k = P["hand"]
        ctx.set_source_rgba(0.02, 0.02, 0.04, 0.9); ctx.set_line_width(12)
        ctx.move_to(hx - 260, pool_bottom(hx - 260)); ctx.curve_to(hx - 200, hy + 200, hx - 100 * k, hy + 60, hx, hy); ctx.stroke()
        for f in range(4): ctx.move_to(hx, hy); ctx.line_to(hx + 30 + f * 6, hy - 20 + f * 12); ctx.stroke()
    if P["cr"]: draw_creature(ctx, P, lt)
    if P.get("swim"):
        sx, sy, f = P["swim"]; swimmer(ctx, sx, sy, lt, f, P.get("kick", 1.0), 0.3 + 0.6 * P.get("plight", 1.0))
    water(ctx, P, lt)
    if P.get("face"):
        k = P["face"]; fx = 500; fy = WATER + 60 - 60 * k
        ctx.set_source_rgba(0.85, 0.9, 0.92, 0.9 * k); ctx.save(); ctx.translate(fx, fy); ctx.scale(0.8, 1.0); ctx.arc(0, 0, 46, 0, 2 * math.pi); ctx.fill(); ctx.restore()
        ctx.set_source_rgba(0.02, 0.02, 0.02, k)
        for ex in (-14, 14): ctx.arc(fx + ex, fy - 6, 8, 0, 2 * math.pi); ctx.fill()
        ctx.save(); ctx.translate(fx, fy + 20); ctx.scale(1, 0.5); ctx.arc(0, 0, 10, 0, 2 * math.pi); ctx.fill(); ctx.restore()
    if P["mn"]:
        man(ctx, P["mn"], 0.3 + 0.6 * max(P.get("plight", 1.0), 0.2))
        if P.get("wetdrips"):
            for i in range(5):
                ph = (lt * 1.5 + i / 5) % 1; mx = P["mn"]["x"]
                ctx.set_source_rgba(0.6, 0.85, 1, 0.8 * (1 - ph)); ctx.arc(mx - 20 + i * 10, FLOOR - 250 + 240 * ph, 4, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgba(0.5, 0.75, 0.95, 0.6); ctx.save(); ctx.translate(P["mn"]["x"], FLOOR + 10); ctx.scale(1, 0.2); ctx.arc(0, 0, 60, 0, 2 * math.pi); ctx.fill(); ctx.restore()
    if P.get("phone"):
        ctx.set_source_rgb(0.85, 0.8, 0.7); ctx.set_line_width(6); mx = P["mn"]["x"]
        ctx.move_to(1655, 1000); ctx.curve_to(1640, 1150, mx + 60, 1150, mx + 50, FLOOR - 370); ctx.stroke()

def phone_overlay(alpha, d):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        ctx.set_source_rgba(0.05, 0.05, 0.06, 0.85 * a); rr(ctx, 120, 380, 840, 300, 40); ctx.fill()
        text(ctx, "FRONT DESK", 36, 540, 450, (0.6, 0.8, 1), a)
        k = seg(t, 0.35 * d, 0.45 * d)
        text(ctx, "\u201cThe pool? It's been", 44, 540, 540, (1, 1, 1), a * k)
        text(ctx, "drained all week.\u201d", 44, 540, 605, (1, 0.35, 0.3), a * k)
    return f

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0)
    if sc_ == "deck":
        if t < 0.65 * d:
            P["mn"] = dict(mode="walk", x=lerp(2000, 1550, seg(t, 0, 0.5 * d)), facing=-1, pose=walkpose(t), eyes="open", t=t)
            if t > 0.5 * d: P["mn"].update(mode="stand", pose=dict(STAND, ru=2.8, rf=3.0, lu=2.8, lf=3.0))
            P["cam"] = kf(t, [(0, (0.8, 1100, 1200)), (0.6 * d, (0.9, 1200, 1250))])
        else:
            k = seg(t, 0.65 * d, 0.8 * d)
            P["swim"] = (lerp(1450, 1100, k), lerp(FLOOR - 100, WATER + 120, k), -1); P["kick"] = 0.3
            if t > 0.8 * d: P["swim"] = (lerp(1100, 800, seg(t, 0.8 * d, d)), WATER + 120, -1); P["kick"] = 1.0
            P["cam"] = kf(t, [(0.65 * d, (0.9, 1200, 1350)), (d, (1.0, 900, 1500))])
    elif sc_ == "swim":
        x = lerp(900, 250, seg(t, 0, 0.55 * d)); P["swim"] = (x, WATER + 140, -1)
        P["shape"] = (-100, seg(t, 0.4 * d, 0.6 * d))
        P["cam"] = kf(t, [(0, (1.0, 800, 1550)), (0.55 * d, (1.0, 200, 1650)), (d, (1.3, -50, 1800))])
    elif sc_ == "gone":
        up = seg(t, 0, 0.3 * d)
        P["swim"] = (200, lerp(WATER + 140, WATER - 20, up) if t < 0.5 * d else lerp(WATER - 20, WATER + 140, seg(t, 0.5 * d, 0.65 * d)), -1); P["kick"] = 0.4
        P["shape"] = (-100, 1 - seg(t, 0.3 * d, 0.45 * d))
        P["cam"] = kf(t, [(0, (1.1, 150, 1500)), (0.5 * d, (1.1, 150, 1500)), (d, (1.2, -50, 1750))])
    elif sc_ == "ankle":
        k = seg(t, 0.35 * d, 0.85 * d)
        x = lerp(200, 1300, k); P["swim"] = (x, WATER + 60, 1); P["kick"] = 1.0 + 1.5 * (t > 0.35 * d)
        if t < 0.5 * d: P["hand"] = (x - 150, WATER + 60, seg(t, 0.05 * d, 0.3 * d))
        if t > 0.85 * d:
            P["swim"] = None; P["mn"] = dict(mode="stand", x=lerp(1400, 1600, seg(t, 0.85 * d, d)), facing=-1, pose=dict(STAND, tilt=0.2), eyes="wide", mouth="o", t=t, shake=3); P["wetdrips"] = True
        P["cam"] = kf(t, [(0, (1.2, 150, 1550)), (0.5 * d, (1.0, 700, 1500)), (0.85 * d, (0.95, 1250, 1350)), (d, (1.0, 1400, 1250))])
    elif sc_ == "dark":
        P["plight"] = 0.05 if t > 0.1 * d else 1 - seg(t, 0.05 * d, 0.1 * d)
        P["mn"] = dict(mode="stand", x=1600, facing=-1, pose=STAND, eyes="wide", pupil=-1, mouth="o" if t > 0.45 * d else None, t=t, shake=3); P["wetdrips"] = True
        P["face"] = seg(t, 0.35 * d, 0.5 * d) * (1 - seg(t, 0.8 * d, 0.95 * d))
        P["cam"] = kf(t, [(0, (1.0, 1300, 1300)), (0.35 * d, (1.3, 600, 1430)), (0.8 * d, (1.6, 520, 1460)), (d, (1.0, 1100, 1300))])
    elif sc_ == "call":
        P["plight"] = 0.05
        if t < 0.25 * d:
            P["mn"] = dict(mode="walk", x=lerp(1600, 1580, seg(t, 0, 0.25 * d)), facing=1, pose=walkpose(t, 8, 0.5), eyes="wide", t=t); P["wetdrips"] = True
        else:
            P["mn"] = dict(mode="stand", x=1580, facing=1, pose=dict(STAND, ru=2.6, rf=3.1), eyes="wide", pupil=1, mouth="o" if t > 0.5 * d else None, t=t, shake=2); P["wetdrips"] = True; P["phone"] = True
            P["overlay"] = phone_overlay(lambda tt: seg(tt, 0.3 * d, 0.38 * d), d)
        P["cam"] = kf(t, [(0, (1.0, 1400, 1250)), (d, (1.4, 1580, 1100))])
    elif sc_ == "empty":
        P["plight"] = 0.6; P["water"] = 0.0
        P["mn"] = dict(mode="stand", x=1580, facing=-1, pose=STAND, eyes="wide", pupil=-1, mouth="o" if t > 0.3 * d else None, t=t, shake=3); P["wetdrips"] = True
        if t > 0.6 * d: P["cr"] = dict(kind="stand", x=300, top=pool_bottom(300) - 800, scale=1.0, eyes=seg(t, 0.6 * d, 0.7 * d), headtilt=0.2, alpha=seg(t, 0.6 * d, 0.75 * d))
        P["cam"] = kf(t, [(0, (1.4, 1580, 1100)), (0.3 * d, (0.75, 900, 1350)), (d, (0.9, 600, 1450))])
    elif sc_ == "come":
        P["plight"] = 0.5 * (1 - seg(t, d - 1.7, d - 1.5)); P["water"] = 0.0
        k = seg(t, 0, d - 2)
        P["cr"] = dict(kind="stand", x=lerp(300, 700, k), top=pool_bottom(lerp(300, 700, k)) - 800, scale=1.0, eyes=1.0, headtilt=-0.3, lean=0.1, reach=0.8 * k, mouth=0.6)
        P["mn"] = dict(mode="stand", x=1580, facing=-1, pose=STAND, eyes="wide", pupil=-1, mouth="o", t=t, shake=5); P["wetdrips"] = True
        P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (0.9, 700, 1450)), (d, (1.5, 600, 1300))])
    return P

def water_amb(A, dur, k=1.0):
    n = int(dur * A.SR); return A.lowpass(A.rng.standard_normal(n), 0.03) * 0.8 * k
def splash(A):
    n = int(0.9 * A.SR); tt = np.arange(n) / A.SR; return A.lowpass(A.rng.standard_normal(n), 0.5) * np.exp(-tt * 5) * 0.8
def bubbles(A, dur):
    n = int(dur * A.SR); out = np.zeros(n)
    for j in range(int(dur * 6)):
        s = int(A.rng.random() * (n - 2000)); m = 1500; tt = np.arange(m) / A.SR; f = 400 + A.rng.random() * 600
        out[s:s + m] += np.sin(2 * np.pi * f * tt * (1 + tt * 8)) * np.exp(-tt * 40) * 0.3
    return out
def hum_off(A):
    n = int(0.8 * A.SR); tt = np.arange(n) / A.SR; return np.sin(2 * np.pi * 60 * tt * (1 - tt * 0.5)) * np.exp(-tt * 3) * 0.4

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ == "deck":
        for k in range(5): add(A.step(), t0 + 0.2 + k * 0.6, 0.35)
        add(splash(A), t0 + 0.7 * d, 0.7); add(bubbles(A, 0.3 * d), t0 + 0.7 * d, 0.5)
    if sc_ in ("swim", "gone", "ankle"): add(water_amb(A, d), t0, 0.5); add(bubbles(A, d), t0, 0.4)
    if sc_ == "swim": add(A.stinger(2.5), t0 + 0.5 * d, 0.4)
    if sc_ == "gone": add(splash(A), t0 + 0.28 * d, 0.4); add(A.stinger(2.5), t0 + 0.45 * d, 0.45)
    if sc_ == "ankle": add(A.stinger(2.0), t0 + 0.3 * d, 0.5); add(splash(A), t0 + 0.88 * d, 0.6); add(A.heartbeat(int(d * 1.5), 130), t0 + 0.3 * d, 0.4)
    if sc_ == "dark": add(hum_off(A), t0 + 0.08 * d, 0.6); add(A.stinger(3.0), t0 + 0.4 * d, 0.55); add(bubbles(A, 1.5), t0 + 0.35 * d, 0.5)
    if sc_ == "call":
        for k in range(4): add(A.step(), t0 + k * 0.3, 0.5)
        add(A.click(), t0 + 0.28 * d, 0.5); add(A.stinger(2.5), t0 + 0.45 * d, 0.45)
    if sc_ == "empty": add(A.stinger(3.0), t0 + 0.3 * d, 0.55); add(A.heartbeat(int(d * 1.8), 120), t0, 0.4)
    if sc_ == "come": add(bubbles(A, 2.0), t0 + 0.2, 0.5); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
