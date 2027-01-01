"""Episode 011: The Mirror (bathroom at night)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER LOOK TOO LONG", "IN THE MIRROR")
END = ("Would YOU look", "in the mirror tonight?")
SEGS = [
    dict(id="s1", scene="brush", text="Every night, I brush my teeth in front of the bathroom mirror. Same routine. Same sink. Same tired face looking back at me."),
    dict(id="s2", card="11:48 PM", scene="late", text="But tonight, my reflection was late. I raised my hand. And the reflection raised its hand, a second after me."),
    dict(id="s3", scene="keeps", fade_out=False, text="I froze. But my reflection didn't. It kept brushing its teeth. Slowly. For two more seconds. Then it stopped, and looked at me."),
    dict(id="s4", scene="smile", fade_in=False, text="I laughed, nervously. My reflection didn't laugh. It just smiled. Wider. And wider. Much wider than I can smile."),
    dict(id="s5", scene="towel", text="I threw a towel over the mirror, switched off the light, and ran to bed. I didn't look back."),
    dict(id="s6", card="3:00 AM", scene="hall", fade_out=False, text="At three a.m., I woke up thirsty. Down the hall, the bathroom door was open. The towel was lying on the floor."),
    dict(id="s7", scene="empty", fade_in=False, fade_out=False, text="I stood in the doorway, and looked into the mirror. The bathroom was there. The door was there. But I wasn't. No reflection at all."),
    dict(id="s8", scene="behind", fade_in=False, fade_out=False, text="Then I felt a breath on the back of my neck. And a hand on my shoulder. Cold. And smooth. Like glass."),
    dict(id="s9", scene="turn", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Your turn to stay in the mirror."),
]

MIR = (760, 640, 360, 460)   # x, y, w, h of the mirror
ME = 520

def bathroom(ctx, P, lt, inside_mirror=False):
    L = P.get("light", 1.0)
    c = 0.1 + 0.6 * L
    ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.paint()
    ctx.set_source_rgb(c * 0.75, c * 0.88, c * 0.9); ctx.rectangle(-700, 380, 2700, FLOOR - 380); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.12); ctx.set_line_width(2)
    for y in range(380, FLOOR, 60): ctx.move_to(-700, y); ctx.line_to(2000, y); ctx.stroke()
    for x in range(-700, 2000, 60): ctx.move_to(x, 380); ctx.line_to(x, FLOOR); ctx.stroke()
    # ceiling light
    ctx.set_source_rgb(0.3 + 0.7 * L, 0.3 + 0.7 * L, 0.28 + 0.6 * L); rr(ctx, 780, 470, 320, 30, 12); ctx.fill()
    # sink
    ctx.set_source_rgb(0.9 * L + 0.08, 0.9 * L + 0.08, 0.92 * L + 0.08); rr(ctx, 740, 1130, 400, 70, 20); ctx.fill()
    ctx.rectangle(900, 1200, 80, FLOOR - 1200); ctx.fill()
    ctx.set_source_rgb(0.6 * L + 0.05, 0.6 * L + 0.05, 0.65 * L + 0.05); rr(ctx, 925, 1080, 30, 60, 8); ctx.fill()
    # door on the left
    ctx.set_source_rgb(0.5 * L + 0.05, 0.38 * L + 0.04, 0.25 * L + 0.03); ctx.rectangle(-500, 760, 300, FLOOR - 760); ctx.fill()
    ctx.set_source_rgb(0.08 * L + 0.03, 0.08 * L + 0.03, 0.08 * L + 0.03); ctx.rectangle(-500, FLOOR, 2700, 600); ctx.fill()
    # towel rail
    if not P.get("towel_on") and not P.get("towel_floor"):
        ctx.set_source_rgb(0.75 * L + 0.05, 0.3 * L + 0.03, 0.3 * L + 0.03); rr(ctx, 1240, 900, 140, 220, 10); ctx.fill()
    if P.get("towel_floor"):
        ctx.set_source_rgb(0.75 * L + 0.05, 0.3 * L + 0.03, 0.3 * L + 0.03); ctx.save(); ctx.translate(900, FLOOR + 30); ctx.scale(1, 0.3); ctx.arc(0, 0, 120, 0, 2 * math.pi); ctx.fill(); ctx.restore()

def reflection(ctx, P, lt):
    x, y, w, h = MIR
    L = P.get("light", 1.0)
    ctx.save(); rr(ctx, x, y, w, h, 16); ctx.clip()
    ctx.set_source_rgb(0.2 + 0.35 * L, 0.27 + 0.4 * L, 0.32 + 0.42 * L); ctx.paint()
    # mirrored room: tiles + door behind
    ctx.set_source_rgba(0, 0, 0, 0.1); ctx.set_line_width(2)
    for yy in range(y, y + h, 45): ctx.move_to(x, yy); ctx.line_to(x + w, yy); ctx.stroke()
    ctx.set_source_rgb(0.45 * L + 0.05, 0.34 * L + 0.04, 0.22 * L + 0.03); ctx.rectangle(x + w - 110, y + 120, 90, h); ctx.fill()
    if P.get("refl", True):
        st = P.get("rst")
        if st:
            ctx.save(); ctx.translate(x + w * 0.45, y + h * 0.42 + 378 * 0.85); ctx.scale(0.85, 0.85); ctx.translate(0, -FLOOR)
            man(ctx, st, 0.2 + 0.7 * L)
            sm = P.get("rsmile", 0.0)
            if sm > 0:
                hx = 0 - 22; hy = FLOOR - 378
                ctx.set_source_rgb(0.05, 0.02, 0.02); ctx.set_line_width(5 + 3 * sm)
                ctx.arc(hx, hy + 6, 14 + 20 * sm, 0.1 * math.pi, 0.9 * math.pi); ctx.stroke()
                ctx.set_source_rgb(0.95, 0.95, 0.9)
                for k in range(int(4 + 6 * sm)):
                    a = 0.15 * math.pi + k * (0.7 * math.pi / (4 + 6 * sm)); r = 14 + 20 * sm
                    ctx.rectangle(hx + math.cos(a) * r - 3, hy + 6 + math.sin(a) * r - 6, 6, 6); ctx.fill()
            ctx.restore()
    if P.get("mcr"):
        ctx.save(); ctx.translate(x + w * 0.5, y + 60); ctx.scale(0.55, 0.55)
        creature_shape(ctx, 1.0, 0, -0.3, 0, 0.3, (0.02, 0.02, 0.03), 1.0, lt, 1.0, 0.6, False); ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.08); ctx.move_to(x + 30, y); ctx.line_to(x + 110, y); ctx.line_to(x + 10, y + h); ctx.line_to(x - 70, y + h); ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.55 * L + 0.1, 0.55 * L + 0.1, 0.58 * L + 0.1); ctx.set_line_width(18); rr(ctx, x, y, w, h, 16); ctx.stroke()
    if P.get("towel_on"):
        k = P["towel_on"]
        ctx.set_source_rgb(0.75 * L + 0.05, 0.3 * L + 0.03, 0.3 * L + 0.03)
        ctx.move_to(x - 20, y - 20); ctx.line_to(x + w + 20, y - 20); ctx.line_to(x + w + 30, y - 20 + (h + 60) * k); ctx.line_to(x - 30, y - 20 + (h + 60) * k); ctx.close_path(); ctx.fill()

def hallway(ctx, P, lt):
    ctx.set_source_rgb(0.01, 0.01, 0.02); ctx.paint()
    ctx.set_source_rgb(0.07, 0.07, 0.1); ctx.rectangle(-700, 380, 2700, FLOOR - 380); ctx.fill()
    # moonlight from a window far left
    g = cairo.LinearGradient(-500, 0, 700, 0); g.add_color_stop_rgba(0, 0.5, 0.55, 0.8, 0.25); g.add_color_stop_rgba(1, 0.5, 0.55, 0.8, 0)
    ctx.set_source(g); ctx.rectangle(-700, 380, 1500, FLOOR - 380); ctx.fill()
    # bathroom doorway (right), showing the bathroom and its mirror inside, lit by a nightlight
    ctx.set_source_rgb(0.15, 0.2, 0.22); ctx.rectangle(820, 700, 420, FLOOR - 700); ctx.fill()
    ctx.set_source_rgb(0.2, 0.15, 0.1); ctx.set_line_width(20); ctx.rectangle(820, 700, 420, FLOOR - 700); ctx.stroke()
    ctx.set_source_rgb(0.5, 0.3, 0.3); ctx.save(); ctx.translate(1030, FLOOR - 20); ctx.scale(1, 0.25); ctx.arc(0, 0, 90, 0, 2 * math.pi); ctx.fill(); ctx.restore()
    ctx.set_source_rgb(0.06, 0.05, 0.05); ctx.rectangle(-700, FLOOR, 2700, 600); ctx.fill()

def draw_world(ctx, P, light, lt, sg, d):
    if P.get("set") == "hall":
        hallway(ctx, P, lt)
        if P["cr"]: draw_creature(ctx, P, lt)
        if P["mn"]: man(ctx, P["mn"], 0.45)
        return
    bathroom(ctx, P, lt)
    reflection(ctx, P, lt)
    if P["cr"]: draw_creature(ctx, P, lt)
    if P["mn"]: man(ctx, P["mn"], 0.2 + 0.7 * P.get("light", 1.0))

def brushpose(t, on=True):
    if not on: return dict(STAND, ru=0.2, rf=0.3)
    return dict(STAND, ru=1.55 + 0.08 * math.sin(t * 14), rf=3.0 + 0.12 * math.sin(t * 14))
RAISE = dict(STAND, ru=2.4, rf=2.9)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0)
    me = dict(mode="stand", x=ME, facing=1, pose=brushpose(t), eyes="open", t=t)
    def refl(tt, **kw):
        s = dict(mode="stand", x=0, facing=-1, pose=brushpose(tt), eyes="open", t=tt); s.update(kw); return s
    if sc_ == "brush":
        me["pose"] = brushpose(t); P["mn"] = me; P["rst"] = refl(t)
        if t < 0.25 * d:
            me["mode"] = "walk"; me["x"] = lerp(-100, ME, seg(t, 0, 0.25 * d)); me["pose"] = walkpose(t); P["rst"] = refl(t, mode="walk", pose=walkpose(t))
            P["refl"] = t > 0.18 * d
        P["cam"] = kf(t, [(0, (1.0, 500, 1000)), (d, (1.3, 760, 950))])
    elif sc_ == "late":
        up = seg(t, 0.35 * d, 0.45 * d) * (1 - seg(t, 0.75 * d, 0.85 * d))
        upr = seg(t, 0.42 * d, 0.52 * d) * (1 - seg(t, 0.82 * d, 0.92 * d))
        me["pose"] = bpose(brushpose(t, False), RAISE, up); me["eyes"] = "wide" if t > 0.5 * d else "open"; me["pupil"] = 1
        P["mn"] = me; P["rst"] = refl(t, pose=bpose(brushpose(t, False), RAISE, upr))
        P["cam"] = kf(t, [(0, (1.3, 760, 950)), (d, (1.7, 860, 900))])
    elif sc_ == "keeps":
        me["pose"] = brushpose(t, False); me["eyes"] = "wide"; me["pupil"] = 1; me["shake"] = 1.5; P["mn"] = me
        brushing = t < 0.55 * d
        P["rst"] = refl(t * 0.6, pose=brushpose(t * 0.6, brushing), eyes="open" if brushing else "wide", pupil=0 if brushing else 1)
        P["cam"] = kf(t, [(0, (1.5, 820, 920)), (d, (2.0, 900, 880))])
    elif sc_ == "smile":
        me["pose"] = brushpose(t, False); me["eyes"] = "wide"; me["pupil"] = 1; me["shake"] = 2 + seg(t, 0.5 * d, d) * 2; P["mn"] = me
        me["mouth"] = "o" if t > 0.55 * d else None
        P["rst"] = refl(t, pose=brushpose(t, False), eyes="wide", pupil=1); P["rsmile"] = seg(t, 0.3 * d, 0.85 * d)
        P["cam"] = kf(t, [(0, (1.7, 880, 900)), (0.5 * d, (2.3, 920, 860)), (d, (1.6, 780, 920))])
        P["shake"] = 3 if t > 0.7 * d else 0
    elif sc_ == "towel":
        k = seg(t, 0.1 * d, 0.3 * d); P["towel_on"] = k; P["rst"] = refl(t, pose=brushpose(t, False), eyes="wide", pupil=1); P["rsmile"] = 1.0
        if t < 0.35 * d:
            me["pose"] = dict(STAND, ru=2.2 - 0.6 * k, rf=2.6 - 0.4 * k, lu=1.8, lf=2.4); me["eyes"] = "wide"; me["mouth"] = "o"; P["mn"] = me
        else:
            P["light"] = 1.0 if t < 0.45 * d else 0.08
            me["mode"] = "walk"; me["facing"] = -1; me["x"] = lerp(ME, -500, seg(t, 0.45 * d, 0.9 * d)); me["pose"] = walkpose(t, 10, 0.6, dict(STAND, tilt=0.25)); me["eyes"] = "wide"; me["mouth"] = "o"; P["mn"] = me
        P["cam"] = kf(t, [(0, (1.4, 800, 920)), (0.4 * d, (1.2, 700, 950)), (d, (1.0, 300, 1000))])
    elif sc_ == "hall":
        P["set"] = "hall"
        me.update(mode="walk" if t < 0.6 * d else "stand", x=lerp(-200, 700, seg(t, 0.1 * d, 0.6 * d)), pose=walkpose(t, 3, 0.3) if t < 0.6 * d else STAND, eyes="open" if t < 0.6 * d else "wide", pupil=1)
        P["mn"] = me
        P["cam"] = kf(t, [(0, (1.0, 300, 1000)), (0.6 * d, (1.1, 750, 1000)), (d, (1.5, 1000, 1100))])
    elif sc_ == "empty":
        P["light"] = 0.35; P["towel_floor"] = True; P["refl"] = False
        me.update(pose=STAND, eyes="wide", pupil=1, shake=2, x=ME); P["mn"] = me
        P["cam"] = kf(t, [(0, (1.1, 700, 950)), (0.5 * d, (1.6, 940, 880)), (d, (1.8, 940, 870))])
    elif sc_ == "behind":
        P["light"] = 0.35; P["towel_floor"] = True; P["refl"] = False
        me.update(pose=STAND, eyes="wide", pupil=1, shake=4, mouth="o" if t > 0.5 * d else None, x=ME); P["mn"] = me
        k = seg(t, 0.1 * d, 0.8 * d)
        P["cr"] = dict(kind="stand", x=lerp(200, 390, k), top=FLOOR - 820, scale=1.0, lean=0.35 * k, headtilt=0.5 * k, reach=0.8 * k, eyes=1.0)
        P["cam"] = kf(t, [(0, (1.8, 940, 870)), (0.3 * d, (1.2, 500, 960)), (d, (1.5, 460, 900))])
    elif sc_ == "turn":
        P["light"] = 0.35 * (1 - seg(t, d - 1.7, d - 1.5)); P["towel_floor"] = True; P["refl"] = True
        P["rst"] = refl(t, pose=dict(STAND, ru=0.2, rf=0.3, lu=2.2, lf=2.8), eyes="wide", pupil=1, mouth="o", shake=5)
        P["mcr"] = False
        me.update(facing=-1, pose=STAND, eyes="wide", pupil=-1, shake=5, mouth="o", x=ME); P["mn"] = None
        P["cr"] = dict(kind="stand", x=lerp(430, ME, seg(t, 0, d - 2)), top=FLOOR - 820, scale=1.0, lean=0.2, headtilt=0.3, reach=0.5, mouth=0.7, eyes=1.0)
        P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (1.3, 700, 940)), (0.4 * d, (1.8, 940, 870)), (d, (1.5, 700, 900))])
    return P

def brush_snd(A, dur):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR
    return A.lowpass(A.rng.standard_normal(n), 0.35) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 2.2 * tt))) * 0.25
def tap_water(A, dur):
    n = int(dur * A.SR); return A.lowpass(A.rng.standard_normal(n), 0.2) * 0.35
def glass(A):
    n = int(1.5 * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 2300 * tt) + 0.6 * np.sin(2 * np.pi * 3450 * tt)) * np.exp(-tt * 3) * 0.2

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ == "brush":
        for k in range(4): add(A.step(), t0 + 0.2 + k * 0.6, 0.4)
        add(tap_water(A, 1.5), t0 + 0.27 * d, 0.5); add(brush_snd(A, 0.6 * d), t0 + 0.4 * d, 0.6)
    if sc_ == "late": add(A.stinger(2.5), t0 + 0.5 * d, 0.45)
    if sc_ == "keeps": add(brush_snd(A, 0.55 * d), t0, 0.6); add(A.stinger(3.0), t0 + 0.55 * d, 0.5); add(A.heartbeat(int(d * 1.5), 110), t0, 0.35)
    if sc_ == "smile": add(glass(A), t0 + 0.3 * d, 0.6); add(A.stinger(3.0), t0 + 0.7 * d, 0.5)
    if sc_ == "towel":
        add(A.click(), t0 + 0.45 * d, 0.8)
        for k in range(6): add(A.step(), t0 + 0.5 * d + k * 0.3, 0.6)
    if sc_ == "hall":
        for k in range(6): add(A.step(), t0 + 0.15 * d + k * 0.7, 0.35)
        add(A.creak(), t0 + 0.65 * d, 0.5)
    if sc_ == "empty": add(A.stinger(3.0), t0 + 0.55 * d, 0.5); add(A.heartbeat(int(d * 1.8), 120), t0, 0.4)
    if sc_ == "behind": add(A.breath(2.0), t0 + 0.15 * d, 0.5); add(glass(A), t0 + 0.6 * d, 0.5)
    if sc_ == "turn": add(glass(A), t0 + 0.2, 0.6); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
