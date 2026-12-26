"""Episode 005: The Tent (camping alone, deep woods)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER CAMP", "ALONE")
END = ("Would YOU go", "camping alone?")
SEGS = [
    dict(id="s1", scene="arrive", text="I went camping alone, deep in the woods. Three days' walk from the nearest road. Just me, my tent, and a little campfire."),
    dict(id="s2", card="NIGHT 1", scene="circle", text="The first night, I heard footsteps circling the tent. Slow. Heavy. Round and round. Then they stopped. Right outside the door."),
    dict(id="s3", scene="prints", text="In the morning, there were footprints in the mud. Bare feet. Much bigger than mine. They went around the tent... and then straight up a tree."),
    dict(id="s4", card="NIGHT 2", scene="eyes", fade_out=False, text="The second night, I kept the fire burning. I sat beside it until three a.m. And across the fire, between the trees, two eyes were watching me."),
    dict(id="s5", scene="flare", fade_in=False, text="I threw a branch on the fire. The flames jumped up, and for one second, I saw it. Tall. Thin. Crouching low. And smiling."),
    dict(id="s6", card="NIGHT 3", scene="pack", text="On the third night, I packed everything. I'd leave at first light. I zipped myself into the tent and lay very, very still."),
    dict(id="s7", scene="zipper", fade_out=False, text="At three a.m., the zipper on the door began to move. Slowly. Tooth by tooth. Someone was opening it from outside."),
    dict(id="s8", scene="hold", fade_in=False, fade_out=False, text="I grabbed it with both hands and held it shut. I pulled with everything I had. And then, the pulling stopped. Silence."),
    dict(id="s9", scene="cold", fade_in=False, fade_out=False, text="That's when I felt cold air on my back. I turned around. The other door was already open. It had never been outside at all."),
    dict(id="s10", scene="shh", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Shhh. Go to sleep."),
]

FIRE = (330, FLOOR - 10)
TENT = (820, FLOOR)   # tent centre bottom

def forest_bg(ctx, lt, dawn=0.0):
    top = (lerp(0.02, 0.35, dawn), lerp(0.03, 0.42, dawn), lerp(0.08, 0.55, dawn))
    g = cairo.LinearGradient(0, 300, 0, FLOOR); g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, top[0] * 0.6, top[1] * 0.7, top[2] * 0.7)
    ctx.set_source(g); ctx.paint()
    if dawn < 0.5:
        for i in range(60):
            ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - dawn * 2)); ctx.arc((i * 137) % 1600 - 250, 350 + (i * 71) % 400, 1.4, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgba(0.95, 0.95, 1, 0.85 * (1 - dawn)); ctx.arc(1100, 500, 40, 0, 2 * math.pi); ctx.fill()
    # back trees
    for i in range(14):
        x = -300 + i * 140 + (i % 3) * 30; w = 40 + (i % 4) * 18
        c = 0.02 + 0.06 * dawn + 0.01 * (i % 3)
        ctx.set_source_rgb(c, c * 1.1, c * 1.05); ctx.rectangle(x, 300, w, FLOOR - 300); ctx.fill()
        ctx.move_to(x - 120, 560 + (i % 5) * 40); ctx.line_to(x + w / 2, 300); ctx.line_to(x + w + 120, 560 + (i % 5) * 40); ctx.fill()
    ctx.set_source_rgb(0.04 + 0.1 * dawn, 0.05 + 0.1 * dawn, 0.04 + 0.08 * dawn); ctx.rectangle(-500, FLOOR, 2200, 900); ctx.fill()

def fire(ctx, lt, size=1.0):
    x, y = FIRE
    g = cairo.RadialGradient(x, y - 40, 10, x, y - 40, 520 * size); g.add_color_stop_rgba(0, 1, 0.6, 0.2, 0.35); g.add_color_stop_rgba(1, 1, 0.5, 0.1, 0)
    ctx.set_source(g); ctx.paint()
    ctx.set_source_rgb(0.25, 0.15, 0.08)
    for a in (-0.4, 0.4): ctx.save(); ctx.translate(x, y); ctx.rotate(a); ctx.rectangle(-70, -10, 140, 20); ctx.fill(); ctx.restore()
    for k in range(5):
        fl = 60 + 40 * math.sin(lt * 9 + k * 1.7) + 30 * math.sin(lt * 13 + k)
        fl *= size
        ctx.set_source_rgba(1, 0.45 + 0.1 * k, 0.1, 0.85)
        ctx.move_to(x - 40 + k * 20, y - 10); ctx.curve_to(x - 50 + k * 20, y - fl * 0.6, x - 20 + k * 20, y - fl * 0.8, x - 30 + k * 20 + 8 * math.sin(lt * 7 + k), y - fl - 30)
        ctx.curve_to(x - 10 + k * 20, y - fl * 0.6, x + k * 20, y - fl * 0.3, x - 20 + k * 20, y - 10); ctx.close_path(); ctx.fill()
    for i in range(6):
        ph = (lt * 0.7 + i / 6) % 1
        ctx.set_source_rgba(1, 0.7, 0.3, 1 - ph); ctx.arc(x + 30 * math.sin(i * 2 + lt), y - 80 - 300 * ph * size, 3, 0, 2 * math.pi); ctx.fill()

def tent_out(ctx, light, zip_open=0.0):
    x, y = TENT; c = 0.18 + 0.5 * light
    ctx.set_source_rgb(c * 0.95, c * 0.45, c * 0.15)
    ctx.move_to(x - 230, y); ctx.line_to(x, y - 330); ctx.line_to(x + 230, y); ctx.close_path(); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.25); ctx.move_to(x, y - 330); ctx.line_to(x - 60, y); ctx.line_to(x + 60, y); ctx.close_path(); ctx.fill()
    ctx.set_source_rgba(0.02, 0.02, 0.02, 0.9); ctx.move_to(x, y - 300); ctx.line_to(x - 40 * zip_open - 2, y); ctx.line_to(x + 40 * zip_open + 2, y); ctx.close_path(); ctx.fill()
    ctx.set_source_rgb(0.4, 0.4, 0.42); ctx.set_line_width(3)
    for sx in (-1, 1): ctx.move_to(x + sx * 230, y); ctx.line_to(x + sx * 300, y + 10); ctx.stroke()

def tent_in(ctx, P, lt):
    L = P.get("torch", 0.6)
    ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.paint()
    c = 0.12 + 0.45 * L
    # back wall fabric (big triangle) + seams
    ctx.set_source_rgb(c * 0.95, c * 0.5, c * 0.2); ctx.move_to(60, FLOOR); ctx.line_to(640, 520); ctx.line_to(1220, FLOOR); ctx.close_path(); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.2); ctx.set_line_width(4)
    for k in range(1, 6): ctx.move_to(640, 520); ctx.line_to(60 + k * 193, FLOOR); ctx.stroke()
    # shadow of something walking past on the fabric
    if P.get("shadow") is not None:
        sx = P["shadow"]
        ctx.save(); ctx.move_to(60, FLOOR); ctx.line_to(640, 520); ctx.line_to(1220, FLOOR); ctx.close_path(); ctx.clip()
        creature_shape(ctx, 1.0, 0, 0.1 * math.sin(lt), 0, 0, (0, 0, 0), 0.45, lt, 0.0, 0.0, True) if False else None
        ctx.save(); ctx.translate(sx, 640); ctx.scale(1.1, 1.1); creature_shape(ctx, 1.1, 0, 0.0, 0, 0, (0.02, 0.01, 0.0), 0.55, lt, 0.0, 0.0, True); ctx.restore()
        ctx.restore()
    # doors: left door (zipper) and right door
    zl = P.get("zip_left", 0.0); zr = P.get("zip_right", 0.0)
    for side, z in ((-1, zl), (1, zr)):
        bx = 210 if side < 0 else 1070
        ctx.set_source_rgba(0, 0, 0, 0.3); ctx.set_line_width(5); ctx.move_to(bx, 760); ctx.line_to(bx, FLOOR); ctx.stroke()
        if z > 0:
            ctx.set_source_rgb(0.0, 0.0, 0.01); ctx.move_to(bx, 760); ctx.line_to(bx - 50 * z, FLOOR); ctx.line_to(bx + 50 * z, FLOOR); ctx.close_path(); ctx.fill()
        zy = lerp(760, FLOOR - 40, 1 - z) if side < 0 else 760 + (FLOOR - 800) * z
        ctx.set_source_rgb(0.75, 0.75, 0.78); rr(ctx, bx - 8, (FLOOR - (FLOOR - 760) * z) - 20 if side < 0 else zy, 16, 34, 4); ctx.fill()
    # floor + sleeping bag + lantern
    ctx.set_source_rgb(0.1 + 0.25 * L, 0.12 + 0.25 * L, 0.1 + 0.2 * L); ctx.rectangle(-200, FLOOR, 1700, 700); ctx.fill()
    if L > 0.05:
        g = cairo.RadialGradient(640, 1250, 10, 640, 1250, 700); g.add_color_stop_rgba(0, 1, 0.95, 0.75, 0.25 * L); g.add_color_stop_rgba(1, 1, 0.9, 0.6, 0)
        ctx.set_source(g); ctx.paint()

def draw_world(ctx, P, light, lt, sg, d):
    st = P.get("set", "camp")
    if st == "tent":
        tent_in(ctx, P, lt)
        if P["cr"]: draw_creature(ctx, P, lt)
        if P["lie"]:
            c = 0.25 + 0.6 * P.get("torch", 0.6)
            ctx.set_source_rgb(c * 0.3, c * 0.45, c * 0.75); rr(ctx, 380, 1330, 480, 80, 40); ctx.fill()
            lying_head(ctx, 900, 1340, P["lie"], c)
        if P["mn"]: man(ctx, P["mn"], P.get("torch", 0.6))
        return
    dawn = P.get("dawn", 0.0)
    forest_bg(ctx, lt, dawn)
    if P["cr"]:
        cr = P["cr"]; glow = P.get("crglow", 0.0)
        if glow > 0:
            g = cairo.RadialGradient(cr["x"], 1050, 30, cr["x"], 1050, 520); g.add_color_stop_rgba(0, 1, 0.5, 0.15, 0.55 * glow); g.add_color_stop_rgba(1, 1, 0.4, 0.1, 0)
            ctx.set_source(g); ctx.paint()
        draw_creature(ctx, P, lt)
    if P.get("bush", True):
        for bx in (-60, 120, 520, 1180):
            ctx.set_source_rgb(0.03 + 0.05 * dawn, 0.06 + 0.07 * dawn, 0.04 + 0.05 * dawn)
            for k in range(3): ctx.arc(bx + k * 60, FLOOR - 40, 70, 0, 2 * math.pi); ctx.fill()
    tent_out(ctx, max(light * 0.5, dawn), P.get("zip_out", 0.0))
    if P.get("fire", True): fire(ctx, lt, P.get("fire_size", 1.0))
    if P.get("prints"):
        k = P["prints"]
        for i in range(int(14 * k)):
            a = -math.pi * 0.9 + i * 0.32; px = TENT[0] + math.cos(a) * 320; py = FLOOR + 40 + math.sin(a) * 50 if i < 10 else FLOOR - (i - 9) * 90
            if i >= 10: px = 1160 + (i % 2) * 30
            ctx.save(); ctx.translate(px, py); ctx.rotate(a + math.pi / 2 if i < 10 else 0); ctx.scale(1, 1.6)
            ctx.set_source_rgba(0.02, 0.02, 0.01, 0.8); ctx.arc(0, 0, 14, 0, 2 * math.pi); ctx.fill()
            for tq in range(5): ctx.arc(-10 + tq * 5, -18, 3, 0, 2 * math.pi); ctx.fill()
            ctx.restore()
        ctx.set_source_rgb(0.05 + 0.1 * dawn, 0.04 + 0.08 * dawn, 0.03 + 0.06 * dawn); ctx.rectangle(1140, 300, 90, FLOOR - 300); ctx.fill()
    if P.get("sitlog"):
        ctx.set_source_rgb(0.3, 0.18, 0.1); rr(ctx, 380, 1205, 220, 60, 28); ctx.fill()
        ctx.set_source_rgb(0.45, 0.3, 0.18); ctx.arc(390, 1235, 26, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.25, 0.15, 0.08); ctx.rectangle(420, 1265, 140, FLOOR - 1265); ctx.fill()
    if P["mn"]: man(ctx, P["mn"], max(light, 0.35))

def lying_head(ctx, x, y, st, c):
    ctx.set_source_rgb(0.96 * c, 0.94 * c, 0.9 * c); ctx.arc(x, y, 44, 0, 2 * math.pi); ctx.fill()
    ex = [(x - 14, y - 4), (x - 30, y - 4)]
    if st.get("eyes") == "closed":
        ctx.set_source_rgb(0.05, 0.04, 0.04); ctx.set_line_width(4)
        for e in ex: ctx.arc(e[0], e[1] - 2, 7, 0.15 * math.pi, 0.85 * math.pi); ctx.stroke()
    else:
        for e in ex:
            ctx.set_source_rgb(1, 1, 1); ctx.arc(*e, 10, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgb(0.05, 0.04, 0.04); ctx.arc(e[0] + 5 * st.get("pupil", 0), e[1], 4.2, 0, 2 * math.pi); ctx.fill()

SIT = dict(STAND, tilt=0.12, lu=1.0, lf=1.9, ru=1.1, rf=2.0)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=0.6)
    if sc_ == "arrive":
        if t < 0.45 * d:
            P["mn"] = dict(mode="walk", x=lerp(-150, 520, seg(t, 0.3, 0.45 * d)), facing=1, pose=walkpose(t), eyes="open", t=t); P["fire_size"] = 0.0; P["fire"] = t > 0.4 * d
        else:
            P["mn"] = dict(mode="stand", x=520, facing=-1, pose=dict(STAND, tilt=0.2, ru=1.0, rf=1.4), eyes="open", t=t); P["fire_size"] = seg(t, 0.45 * d, 0.7 * d)
        P["cam"] = kf(t, [(0, (1.2, 500, 1060)), (0.5 * d, (1.3, 500, 1080)), (d, (1.35, 600, 1100))])
    elif sc_ == "circle":
        P["set"] = "tent"; P["torch"] = 0.15; P["lie"] = dict(eyes="closed" if t < 0.15 * d else "wide", pupil=math.sin(t * 0.9))
        P["shadow"] = 1400 - (t / (0.75 * d)) * 1600 if t < 0.75 * d else None
        if t > 0.75 * d: P["shadow"] = 220
        P["cam"] = kf(t, [(0, (1.3, 640, 1100)), (d, (1.5, 600, 1080))])
    elif sc_ == "prints":
        P["dawn"] = 0.8; P["fire_size"] = 0.15; P["prints"] = seg(t, 0.2 * d, 0.8 * d); P["light"] = 0.8
        P["mn"] = dict(mode="walk" if t < 0.6 * d else "stand", x=lerp(560, 1000, seg(t, 0.2 * d, 0.6 * d)), facing=1, pose=walkpose(t, 3, 0.3, dict(STAND, tilt=0.25)) if t < 0.6 * d else dict(STAND, tilt=-0.25), eyes="wide", pupil=1, mouth="o" if t > 0.7 * d else None, t=t)
        P["cam"] = kf(t, [(0, (1.3, 700, 1150)), (0.6 * d, (1.4, 950, 1150)), (d, (1.35, 1100, 800))])
    elif sc_ == "eyes":
        P["mn"] = dict(mode="sit", x=480, facing=-1, pose=SIT, eyes="wide", pupil=-1, t=t, shake=1.5, sink=0)
        P["sitlog"] = True
        if t > 0.55 * d: P["eyesdark"] = True
        P["cam"] = kf(t, [(0, (1.35, 450, 1100)), (0.55 * d, (1.35, 400, 1100)), (d, (1.7, 150, 1080))])
    elif sc_ == "flare":
        P["mn"] = dict(mode="sit", x=480, facing=-1, pose=dict(SIT, ru=1.8, rf=1.6) if t < 0.3 * d else SIT, eyes="wide", pupil=-1, mouth="o" if t > 0.35 * d else None, t=t, shake=3)
        P["sitlog"] = True; fl = seg(t, 0.3 * d, 0.35 * d) * (1 - seg(t, 0.6 * d, 0.75 * d)); P["fire_size"] = 1.0 + 1.2 * fl
        P["cr"] = dict(kind="stand", x=20, top=lerp(860, 780, fl), scale=0.9, lean=0.1, headtilt=0.45, mouth=0.7 * fl, alpha=0.3 + 0.7 * fl, eyes=1.0); P["crglow"] = fl
        P["shake"] = 6 if 0.3 * d < t < 0.4 * d else 0
        P["cam"] = kf(t, [(0, (1.5, 250, 1080)), (0.35 * d, (1.25, 220, 1060)), (d, (1.35, 220, 1060))])
    elif sc_ == "pack":
        if t < 0.55 * d:
            P["mn"] = dict(mode="walk", x=lerp(400, 760, seg(t, 0.05 * d, 0.5 * d)), facing=1, pose=walkpose(t, 4, 0.35), eyes="open", t=t); P["fire_size"] = 1 - seg(t, 0.3 * d, 0.55 * d)
            P["cam"] = kf(t, [(0, (1.3, 500, 1080)), (0.55 * d, (1.4, 780, 1100))])
        else:
            P["set"] = "tent"; P["torch"] = 0.55 - 0.4 * seg(t, 0.8 * d, d); P["lie"] = dict(eyes="wide", pupil=-1 if (t % 3) < 1.5 else 1)
            P["cam"] = kf(t, [(0.55 * d, (1.35, 640, 1110)), (d, (1.5, 700, 1120))])
    elif sc_ == "zipper":
        P["set"] = "tent"; P["torch"] = 0.35; P["zip_left"] = seg(t, 0.2 * d, 0.9 * d) * 0.6
        P["lie"] = dict(eyes="wide", pupil=-1) if t < 0.5 * d else None
        if t >= 0.5 * d: P["mn"] = dict(mode="sit", x=600, facing=-1, pose=dict(STAND, tilt=-0.1, lu=1.3, lf=1.6, ru=1.4, rf=1.7), eyes="wide", pupil=-1, mouth="o", t=t, shake=3, sink=130)
        P["cam"] = kf(t, [(0, (1.4, 640, 1110)), (0.3 * d, (1.8, 260, 1150)), (d, (1.7, 330, 1150))])
    elif sc_ == "hold":
        P["set"] = "tent"; P["torch"] = 0.35
        tug = 0.6 - 0.25 * seg(t, 0.1 * d, 0.3 * d) + (0.05 * math.sin(t * 25) if t < 0.65 * d else 0); P["zip_left"] = max(0.0, tug - 0.4 * seg(t, 0.65 * d, 0.7 * d))
        P["mn"] = dict(mode="sit", x=lerp(600, 330, seg(t, 0, 0.12 * d)), facing=-1, pose=dict(STAND, tilt=0.3 + (0.08 * math.sin(t * 25) if t < 0.65 * d else 0), lu=1.6, lf=1.6, ru=1.7, rf=1.7), eyes="wide", mouth="o", t=t, shake=5 if t < 0.65 * d else 1, sink=130)
        P["shake"] = 7 if t < 0.65 * d else 0
        P["cam"] = kf(t, [(0, (1.7, 330, 1150)), (0.65 * d, (1.9, 280, 1170)), (d, (1.6, 420, 1150))])
    elif sc_ == "cold":
        P["set"] = "tent"; P["torch"] = 0.3; P["zip_left"] = 0.0; P["zip_right"] = 1.0
        turn = t > 0.3 * d
        P["mn"] = dict(mode="sit", x=330, facing=1 if turn else -1, pose=dict(STAND, tilt=0.0, lu=0.8, lf=1.6, ru=0.9, rf=1.7), eyes="wide", pupil=1, mouth="o" if turn else None, t=t, shake=3, sink=130)
        P["cam"] = kf(t, [(0, (1.6, 400, 1150)), (0.35 * d, (1.3, 700, 1130)), (d, (1.5, 960, 1100))])
        if t > 0.75 * d: P["cr"] = dict(kind="stand", x=1060, top=lerp(900, 700, seg(t, 0.75 * d, d)), scale=0.8, lean=-0.35, headtilt=-0.4, eyes=seg(t, 0.8 * d, 0.9 * d), alpha=seg(t, 0.75 * d, 0.9 * d))
    elif sc_ == "shh":
        P["set"] = "tent"; P["torch"] = 0.3 * (1 - seg(t, d - 1.8, d - 1.5)); P["zip_right"] = 1.0
        P["mn"] = dict(mode="sit", x=330, facing=1, pose=dict(STAND, tilt=-0.15, lu=0.8, lf=1.6, ru=0.9, rf=1.7), eyes="wide", pupil=1, mouth="o", t=t, shake=4, sink=130)
        P["cr"] = dict(kind="stand", x=lerp(1060, 760, seg(t, 0, d - 1.8)), top=700, scale=0.8, lean=-0.5, headtilt=-0.45, reach=0.6 * seg(t, 0.2 * d, d - 1.8), mouth=0.5, eyes=1.0)
        P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (1.5, 800, 1080)), (d, (2.0, 640, 1060))])
    return P

_orig_draw = draw_world
def draw_world(ctx, P, light, lt, sg, d):  # noqa: F811  (adds the log seat and eyes in the dark)
    _orig_draw(ctx, P, light, lt, sg, d)
    if P.get("eyesdark"):
        k = min(1.0, max(0.0, (lt - 0.55 * d) / 1.0)); blink = 0 if (lt % 3.1) < 0.12 else 1
        for ex in (-14, 14):
            g = cairo.RadialGradient(60 + ex, 900, 1, 60 + ex, 900, 20); g.add_color_stop_rgba(0, 1, 0.85, 0.5, k * blink); g.add_color_stop_rgba(1, 1, 0.6, 0.2, 0)
            ctx.set_source(g); ctx.arc(60 + ex, 900, 20, 0, 2 * math.pi); ctx.fill()

def crackle(A, dur):
    n = int(dur * A.SR); out = A.lowpass(A.rng.standard_normal(n), 0.05) * 0.3
    for k in range(int(dur * 9)):
        i = int(A.rng.random() * (n - 800)); out[i:i + 400] += A.rng.standard_normal(400) * np.exp(-np.arange(400) / 60) * (0.5 + A.rng.random())
    return out * 0.5
def footstep_heavy(A):
    n = int(0.25 * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * (70 * np.exp(-tt * 10) + 35) * tt) * A.env(n, 0.003, 0.06) + A.lowpass(A.rng.standard_normal(n), 0.1) * A.env(n, 0.002, 0.03)) * 0.9
def zipper(A, dur, rate=18):
    n = int(dur * A.SR); out = np.zeros(n)
    for k in range(int(dur * rate)):
        i = int(k / rate * A.SR); m = min(300, n - i); out[i:i + m] += A.rng.standard_normal(m) * np.exp(-np.arange(m) / 40) * 0.7
    return out
def owl(A):
    n = int(1.2 * A.SR); tt = np.arange(n) / A.SR; f = 380 + 40 * np.sin(tt * 6)
    return np.sin(2 * np.pi * np.cumsum(f) / A.SR) * np.sin(np.pi * tt / 1.2) ** 2 * 0.3

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ in ("arrive", "eyes", "flare", "pack"): add(crackle(A, d), t0, 0.6)
    if sc_ == "arrive":
        for k in range(int(0.45 * d / 0.55)): add(A.step(), t0 + 0.3 + k * 0.55, 0.45)
        add(owl(A), t0 + 0.6 * d, 0.5)
    if sc_ == "circle":
        for k in range(int(0.75 * d / 0.9)): add(footstep_heavy(A), t0 + k * 0.9, 0.55)
        add(A.stinger(2.5), t0 + 0.75 * d, 0.4)
    if sc_ == "prints": add(owl(A), t0 + 0.2 * d, 0.3); add(A.stinger(2.5), t0 + 0.7 * d, 0.35)
    if sc_ == "eyes": add(A.heartbeat(int(d * 1.3), 85), t0 + 0.5 * d, 0.45)
    if sc_ == "flare": add(A.pop(), t0 + 0.3 * d, 0.6); add(A.stinger(3.0), t0 + 0.33 * d, 0.55)
    if sc_ == "pack": add(zipper(A, 1.2), t0 + 0.6 * d, 0.5)
    if sc_ == "zipper": add(zipper(A, 0.7 * d, 6), t0 + 0.2 * d, 0.55); add(A.heartbeat(int(d * 1.8), 120), t0, 0.45)
    if sc_ == "hold": add(zipper(A, 0.6 * d, 14), t0, 0.5); add(A.stinger(2.0), t0 + 0.68 * d, 0.3)
    if sc_ == "cold": add(A.breath(1.8), t0 + 0.5 * d, 0.35); add(A.stinger(3.0), t0 + 0.75 * d, 0.5)
    if sc_ == "shh": add(A.breath(1.5), t0 + 0.2, 0.4); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
