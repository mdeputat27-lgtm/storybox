"""Episode 008: The Baby Monitor (babysitting, living room + nursery)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER TRUST", "THE BABY MONITOR")
END = ("Would YOU babysit", "in this house?")
SEGS = [
    dict(id="s1", scene="arrive", text="I was babysitting for a new family on my street. Their baby was asleep upstairs. They gave me the baby monitor and left for dinner."),
    dict(id="s2", card="10:40 PM", scene="sing", text="An hour later, the monitor crackled. And through the static, someone was singing. A slow, soft lullaby. In the baby's room."),
    dict(id="s3", scene="stairs", text="I ran upstairs and threw open the door. The mobile above the crib was still turning. The baby was fast asleep. Nobody else was there."),
    dict(id="s4", card="11:05 PM", scene="whisper", text="I went back down to the sofa. My hands were shaking. Then the monitor crackled again. And a voice whispered: she's checking on you now."),
    dict(id="s5", scene="text", text="I texted the parents. Is someone else in the house? The reply came straight away. What monitor? We don't have a baby monitor."),
    dict(id="s6", scene="screen", fade_out=False, text="I looked down at the little screen in my hands. It wasn't showing the nursery. It was showing the living room. Me, on the sofa."),
    dict(id="s7", scene="behind", fade_in=False, fade_out=False, text="And behind the sofa, someone was standing. Very tall. Bending down. Right over my shoulder. I didn't turn around."),
    dict(id="s8", scene="shh", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Shhh. The baby's sleeping."),
]

def living(ctx, P, lt):
    L = P.get("lamp", 1.0)
    ctx.set_source_rgb(0.03, 0.03, 0.04); ctx.paint()
    c = 0.1 + 0.4 * L
    ctx.set_source_rgb(c * 0.95, c * 0.85, c * 0.7); ctx.rectangle(-600, 400, 2400, FLOOR - 400); ctx.fill()
    # wallpaper stripes
    ctx.set_source_rgba(0, 0, 0, 0.06)
    for i in range(-12, 40): ctx.rectangle(i * 70, 400, 30, FLOOR - 400); ctx.fill()
    # window with night + swaying tree
    ctx.set_source_rgb(0.03, 0.04, 0.09); rr(ctx, -380, 640, 300, 380, 10); ctx.fill()
    ctx.set_source_rgb(0.01, 0.01, 0.02); ctx.set_line_width(8); sw = 25 * math.sin(lt * 0.9)
    for k in range(4): ctx.move_to(-230, 1020); ctx.curve_to(-230 + sw, 900, -300 + k * 50 + sw, 760, -340 + k * 70 + sw * 1.5, 680); ctx.stroke()
    ctx.set_source_rgb(0.25 * L + 0.1, 0.2 * L + 0.08, 0.15 * L + 0.05); ctx.set_line_width(14); rr(ctx, -380, 640, 300, 380, 10); ctx.stroke()
    # stairs on the right
    ctx.set_source_rgb(c * 0.6, c * 0.45, c * 0.3)
    for k in range(9): ctx.rectangle(1260 + k * 55, FLOOR - (k + 1) * 85, 600, 85); ctx.fill()
    ctx.set_source_rgb(c * 0.45, c * 0.33, c * 0.22); ctx.set_line_width(10); ctx.move_to(1240, FLOOR - 200); ctx.line_to(1800, FLOOR - 960); ctx.stroke()
    # framed pictures
    for px in (300, 820):
        ctx.set_source_rgb(0.25 * L, 0.18 * L, 0.1 * L); rr(ctx, px, 620, 150, 190, 6); ctx.fill()
        ctx.set_source_rgb(0.6 * L + 0.05, 0.62 * L + 0.05, 0.55 * L + 0.05); rr(ctx, px + 14, 634, 122, 162, 4); ctx.fill()
    # floor lamp
    ctx.set_source_rgb(0.1, 0.1, 0.1); ctx.rectangle(1080, 820, 10, FLOOR - 820); ctx.fill()
    ctx.set_source_rgb(0.95 * L + 0.1, 0.85 * L + 0.1, 0.55 * L + 0.08); ctx.move_to(1030, 830); ctx.line_to(1140, 830); ctx.line_to(1120, 740); ctx.line_to(1050, 740); ctx.close_path(); ctx.fill()
    if L > 0.05:
        g = cairo.RadialGradient(1085, 820, 20, 1085, 900, 700); g.add_color_stop_rgba(0, 1, 0.85, 0.5, 0.3 * L); g.add_color_stop_rgba(1, 1, 0.8, 0.4, 0)
        ctx.set_source(g); ctx.paint()
    # TV glow on the left
    tv = 0.5 + 0.2 * math.sin(lt * 5) + 0.1 * math.sin(lt * 13)
    ctx.set_source_rgb(0.05, 0.05, 0.06); rr(ctx, -40, 900, 260, 170, 8); ctx.fill()
    ctx.set_source_rgb(0.3 * tv, 0.45 * tv, 0.7 * tv); rr(ctx, -28, 912, 236, 146, 4); ctx.fill()
    ctx.set_source_rgb(0.12, 0.08, 0.06); ctx.rectangle(-60, 1070, 300, FLOOR - 1070); ctx.fill()
    # floor and rug
    ctx.set_source_rgb(0.18 * L + 0.04, 0.12 * L + 0.03, 0.08 * L + 0.02); ctx.rectangle(-600, FLOOR, 2400, 600); ctx.fill()
    ctx.set_source_rgb(0.4 * L + 0.05, 0.12 * L + 0.03, 0.12 * L + 0.03); ctx.save(); ctx.translate(640, FLOOR + 60); ctx.scale(1, 0.18); ctx.arc(0, 0, 420, 0, 2 * math.pi); ctx.fill(); ctx.restore()

def sofa_back(ctx, L):
    ctx.set_source_rgb(0.15 + 0.3 * L, 0.25 + 0.3 * L, 0.2 + 0.25 * L); rr(ctx, 400, 1020, 560, 200, 40); ctx.fill()
def sofa_front(ctx, L):
    ctx.set_source_rgb(0.12 + 0.28 * L, 0.2 + 0.28 * L, 0.16 + 0.24 * L); rr(ctx, 380, 1200, 600, 120, 30); ctx.fill()
    rr(ctx, 360, 1110, 80, 230, 30); ctx.fill(); rr(ctx, 920, 1110, 80, 230, 30); ctx.fill()
    ctx.set_source_rgb(0.05, 0.04, 0.03); ctx.rectangle(400, 1330, 20, 60); ctx.fill(); ctx.rectangle(940, 1330, 20, 60); ctx.fill()

def nursery(ctx, P, lt):
    ctx.set_source_rgb(0.02, 0.02, 0.04); ctx.paint()
    ctx.set_source_rgb(0.16, 0.18, 0.3); ctx.rectangle(-600, 400, 2400, FLOOR - 400); ctx.fill()
    for i in range(40):  # star wallpaper
        ctx.set_source_rgba(0.9, 0.85, 0.5, 0.25); ctx.arc((i * 173) % 1800 - 300, 450 + (i * 97) % 800, 5, 0, 2 * math.pi); ctx.fill()
    # nightlight glow
    g = cairo.RadialGradient(200, 1250, 10, 200, 1250, 600); g.add_color_stop_rgba(0, 1, 0.75, 0.4, 0.45); g.add_color_stop_rgba(1, 1, 0.7, 0.3, 0)
    ctx.set_source(g); ctx.paint()
    ctx.set_source_rgb(1, 0.85, 0.5); ctx.arc(200, 1250, 22, 0, 2 * math.pi); ctx.fill()
    # door (opens)
    op = P.get("door", 1.0)
    ctx.set_source_rgb(0.5, 0.45, 0.35); ctx.rectangle(1130, 760, 260, FLOOR - 760); ctx.fill()
    ctx.set_source_rgb(0.25, 0.22, 0.18); ctx.move_to(1130, 760); ctx.line_to(1130 + 260 * (1 - op) + 20 * op, 760 + 40 * op); ctx.line_to(1130 + 260 * (1 - op) + 20 * op, FLOOR - 40 * op); ctx.line_to(1130, FLOOR); ctx.close_path(); ctx.fill()
    # crib
    ctx.set_source_rgb(0.85, 0.82, 0.75); ctx.set_line_width(10)
    ctx.rectangle(420, 1060, 460, 260); ctx.stroke()
    for k in range(12): ctx.move_to(440 + k * 38, 1060); ctx.line_to(440 + k * 38, 1320); ctx.stroke()
    ctx.rectangle(410, 1320, 20, 110); ctx.fill(); ctx.rectangle(870, 1320, 20, 110); ctx.fill()
    # baby bundle
    ctx.set_source_rgb(0.75, 0.82, 0.95); rr(ctx, 560, 1250, 200, 60, 30); ctx.fill()
    ctx.set_source_rgb(0.95, 0.85, 0.78); ctx.arc(570, 1270, 26, 0, 2 * math.pi); ctx.fill()
    # mobile, turning
    ctx.set_source_rgb(0.7, 0.7, 0.72); ctx.set_line_width(4); ctx.move_to(650, 400); ctx.line_to(650, 880); ctx.stroke()
    rot = lt * P.get("mobile", 1.2)
    for k in range(4):
        a = rot + k * math.pi / 2; mx = 650 + math.cos(a) * 140; dep = math.sin(a)
        ctx.move_to(650, 880); ctx.line_to(mx, 900); ctx.stroke(); ctx.move_to(mx, 900); ctx.line_to(mx, 960); ctx.stroke()
        ctx.set_source_rgba(1, 0.85, 0.3, 0.6 + 0.4 * dep); 
        if k % 2: ctx.arc(mx, 980, 22, 0, 2 * math.pi)
        else:
            ctx.move_to(mx, 955); ctx.line_to(mx + 18, 1000); ctx.line_to(mx - 18, 1000); ctx.close_path()
        ctx.fill(); ctx.set_source_rgb(0.7, 0.7, 0.72)

def draw_world(ctx, P, light, lt, sg, d):
    if P.get("set") == "nursery":
        nursery(ctx, P, lt)
        if P["mn"]: man(ctx, P["mn"], 0.6)
        return
    L = P.get("lamp", 1.0)
    living(ctx, P, lt)
    if P["cr"]: draw_creature(ctx, P, lt)
    sofa_back(ctx, L)
    if P["mn"]: man(ctx, P["mn"], 0.3 + 0.6 * L)
    sofa_front(ctx, L)
    if P.get("monitor_in_hand"):
        mx = P["mn"]["x"] + (40 if P["mn"].get("facing", 1) > 0 else -40)
        ctx.set_source_rgb(0.9, 0.9, 0.92); rr(ctx, mx - 30, 1080, 60, 90, 10); ctx.fill()
        ctx.set_source_rgb(0.2, 0.9, 0.4 if not P.get("red") else 0.2); ctx.arc(mx, 1095, 6, 0, 2 * math.pi); ctx.fill()

def monitor_overlay(alpha, mode, d):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        X, Y, Wd, Ht = 200, 420, 680, 900
        ctx.set_source_rgba(0.88, 0.88, 0.9, a); rr(ctx, X - 30, Y - 30, Wd + 60, Ht + 60, 60); ctx.fill()
        ctx.set_source_rgba(0.04, 0.05, 0.05, a); rr(ctx, X, Y, Wd, Ht - 260, 20); ctx.fill()
        # speaker grill + sound bars
        for k in range(9):
            lv = abs(math.sin(t * 7 + k * 0.9)) * (1.0 if mode != "idle" else 0.15)
            ctx.set_source_rgba(0.2, 0.9, 0.4, a * (0.4 + 0.6 * lv)); rr(ctx, X + 120 + k * 50, Y + Ht - 120 - 100 * lv, 30, 100 * lv + 10, 6); ctx.fill()
        if mode in ("sing", "whisper", "idle"):
            ctx.save(); rr(ctx, X, Y, Wd, Ht - 260, 20); ctx.clip()
            rng = np.random.default_rng(int(t * 15))
            for i in range(160):
                ctx.set_source_rgba(1, 1, 1, a * 0.12 * rng.random()); ctx.rectangle(X + rng.random() * Wd, Y + rng.random() * (Ht - 260), 40, 3); ctx.fill()
            text(ctx, "NURSERY", 44, X + Wd / 2, Y + 70, (0.2, 0.9, 0.4), a)
            if mode == "sing": text(ctx, "hush now... la la laa...", 42, X + Wd / 2, Y + 340 + 20 * math.sin(t * 3), (0.9, 0.9, 0.9), a * 0.8)
            if mode == "whisper": text(ctx, "she's checking on you", 44, X + Wd / 2, Y + 340, (1, 0.35, 0.3), a * (0.6 + 0.4 * math.sin(t * 5)))
            ctx.restore()
        if mode == "living":
            ctx.save(); rr(ctx, X, Y, Wd, Ht - 260, 20); ctx.clip()
            ctx.translate(X, Y); ctx.scale(Wd / 1080, (Ht - 260) / 1300); ctx.translate(-80, -380)
            k = min(1.0, t / (0.35 * d))
            ctx.set_source_rgba(0.35, 0.4, 0.38, a); ctx.paint()
            ctx.set_source_rgba(0.2, 0.25, 0.24, a); rr(ctx, 400, 1020, 560, 300, 40); ctx.fill()
            ctx.set_source_rgba(0.75, 0.8, 0.78, a); ctx.arc(650, 1000, 46, 0, 2 * math.pi); ctx.fill(); ctx.rectangle(630, 1040, 40, 120); ctx.fill()
            if t > 0.5 * d:
                ctx.push_group(); ctx.translate(800, 560 + 60 * seg(t, 0.5 * d, d)); creature_shape(ctx, 1.0, -0.3, -0.5 * seg(t, 0.5 * d, d), 0, 0.5, (0.02, 0.02, 0.02), 1.0, t, 1.0, 0.0, False)
                ctx.pop_group_to_source(); ctx.paint_with_alpha(a * seg(t, 0.5 * d, 0.62 * d))
            ctx.restore()
            text(ctx, "LIVING ROOM", 44, X + Wd / 2, Y + 70, (1, 0.35, 0.3), a)
            text(ctx, "● REC", 34, X + Wd - 90, Y + Ht - 300, (1, 0.2, 0.2), a * (0.5 + 0.5 * (math.sin(t * 6) > 0)))
    return f

def phone_text(alpha, d):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        X, Y, Wd, Ht = 270, 420, 540, 900
        ctx.set_source_rgba(0.05, 0.05, 0.06, a); rr(ctx, X - 20, Y - 20, Wd + 40, Ht + 40, 56); ctx.fill()
        ctx.set_source_rgba(0.96, 0.96, 0.97, a); rr(ctx, X, Y, Wd, Ht, 40); ctx.fill()
        text(ctx, "Mrs Carter", 40, X + Wd / 2, Y + 80, (0.1, 0.1, 0.1), a)
        k1 = seg(t, 0.15 * d, 0.22 * d); k2 = seg(t, 0.55 * d, 0.62 * d)
        if k1 > 0:
            ctx.set_source_rgba(0.2, 0.5, 1, a * k1); rr(ctx, X + 140, Y + 180, 370, 130, 28); ctx.fill()
            text(ctx, "Is someone else", 32, X + 325, Y + 235, (1, 1, 1), a * k1); text(ctx, "in the house?", 32, X + 325, Y + 280, (1, 1, 1), a * k1)
        if 0.3 * d < t < 0.55 * d:
            for i in range(3):
                ctx.set_source_rgba(0.5, 0.5, 0.5, a * (0.4 + 0.6 * (int(t * 4) % 3 == i))); ctx.arc(X + 80 + i * 30, Y + 380, 9, 0, 2 * math.pi); ctx.fill()
        if k2 > 0:
            ctx.set_source_rgba(0.88, 0.88, 0.9, a * k2); rr(ctx, X + 30, Y + 350, 420, 180, 28); ctx.fill()
            text(ctx, "What monitor?", 34, X + 240, Y + 410, (0.1, 0.1, 0.1), a * k2)
            text(ctx, "We don't have", 34, X + 240, Y + 455, (0.8, 0.1, 0.1), a * k2); text(ctx, "a baby monitor.", 34, X + 240, Y + 500, (0.8, 0.1, 0.1), a * k2)
    return f

SOFA = dict(STAND, tilt=0.0, lu=0.4, lf=1.4, ru=0.5, rf=1.5)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0)
    sofa = lambda **kw: dict(dict(mode="sit", x=680, facing=1, pose=SOFA, eyes="open", t=t, sink=-40), **kw)
    if sc_ == "arrive":
        if t < 0.5 * d:
            P["mn"] = dict(mode="walk", x=lerp(1500, 900, seg(t, 0, 0.45 * d)), facing=-1, pose=walkpose(t), eyes="open", t=t)
            P["cam"] = kf(t, [(0, (1.1, 1100, 1050)), (0.5 * d, (1.2, 850, 1080))])
        else:
            k = seg(t, 0.5 * d, 0.65 * d)
            P["mn"] = sofa(pupil=math.sin(t * 0.7), pose=bpose(STAND, SOFA, k)) if k >= 1 else dict(mode="walk", x=lerp(900, 680, k), facing=-1, pose=walkpose(t), eyes="open", t=t)
            P["monitor_in_hand"] = k >= 1
            P["cam"] = kf(t, [(0.5 * d, (1.2, 800, 1080)), (d, (1.35, 680, 1080))])
    elif sc_ == "sing":
        P["mn"] = sofa(eyes="wide" if t > 0.3 * d else "open", pupil=0.5); P["monitor_in_hand"] = True; P["lamp"] = 0.8
        P["overlay"] = monitor_overlay(lambda tt: seg(tt, 0.15 * d, 0.25 * d), "sing" if t > 0.25 * d else "idle", d)
        P["cam"] = kf(t, [(0, (1.35, 680, 1080)), (d, (1.6, 700, 1060))])
    elif sc_ == "stairs":
        if t < 0.35 * d:
            k = seg(t, 0, 0.35 * d); x = lerp(700, 1600, k)
            P["mn"] = dict(mode="walk", x=x, facing=1, pose=walkpose(t, 10, 0.6, dict(STAND, tilt=0.25)), eyes="wide", mouth="o", t=t)
            P["stairsy"] = True; P["cam"] = kf(t, [(0, (1.2, 800, 1050)), (0.35 * d, (1.2, 1300, 900))])
            if x > 1260: P["mn"]["lift"] = (x - 1260) * 85 / 55
        else:
            P["set"] = "nursery"; P["door"] = seg(t, 0.35 * d, 0.45 * d)
            P["mn"] = dict(mode="stand", x=lerp(1260, 1000, seg(t, 0.4 * d, 0.6 * d)), facing=-1, pose=dict(STAND, tilt=-0.05), eyes="wide", pupil=math.sin(t * 2), t=t, shake=2)
            P["cam"] = kf(t, [(0.35 * d, (1.2, 900, 1050)), (0.6 * d, (1.3, 700, 1000)), (d, (1.6, 650, 1000))])
    elif sc_ == "whisper":
        P["mn"] = sofa(eyes="wide", pupil=0.5, shake=2 if t > 0.4 * d else 1, mouth="o" if t > 0.6 * d else None); P["monitor_in_hand"] = True; P["lamp"] = 0.6
        P["overlay"] = monitor_overlay(lambda tt: seg(tt, 0.35 * d, 0.45 * d), "whisper" if t > 0.6 * d else "idle", d)
        P["cam"] = kf(t, [(0, (1.3, 680, 1080)), (d, (1.55, 700, 1050))])
    elif sc_ == "text":
        P["mn"] = sofa(eyes="wide", pupil=0.5, shake=2); P["lamp"] = 0.55
        P["overlay"] = phone_text(lambda tt: seg(tt, 0.05 * d, 0.12 * d), d)
        P["cam"] = (1.5, 690, 1050)
    elif sc_ == "screen":
        P["mn"] = sofa(eyes="wide", pupil=0.5, shake=3, mouth="o"); P["monitor_in_hand"] = True; P["red"] = True; P["lamp"] = 0.5
        P["overlay"] = monitor_overlay(lambda tt: seg(tt, 0.05 * d, 0.15 * d), "living", d)
        P["cam"] = (1.5, 690, 1050)
    elif sc_ == "behind":
        P["lamp"] = 0.45 * flick(t, [(0.7 * d, 0.3)])
        P["mn"] = sofa(eyes="wide", pupil=-1, shake=4, mouth="o"); P["monitor_in_hand"] = True; P["red"] = True
        k = seg(t, 0.1 * d, 0.9 * d)
        P["cr"] = dict(kind="stand", x=lerp(860, 800, k), top=lerp(470, 560, k), scale=1.0, lean=-0.25 * k, headtilt=-0.5 * k, reach=0.4 * k, eyes=1.0)
        P["cam"] = kf(t, [(0, (1.6, 700, 1050)), (0.4 * d, (1.2, 720, 900)), (d, (1.5, 740, 860))])
    elif sc_ == "shh":
        P["lamp"] = 0.4; P["mn"] = sofa(eyes="wide", pupil=-1, shake=5, mouth="o"); P["monitor_in_hand"] = True; P["red"] = True
        P["cr"] = dict(kind="stand", x=780, top=600, scale=1.0, lean=-0.35, headtilt=-0.6, reach=0.6 + 0.2 * seg(t, 0, d - 1.8), eyes=1.0, mouth=0.6)
        P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (1.6, 740, 900)), (d, (2.1, 740, 880))])
    return P

_orig_man = man
def man(ctx, st, light):  # noqa: F811  (lets the figure climb the stairs)
    lift = st.get("lift", 0.0)
    if lift:
        ctx.save(); ctx.translate(0, -lift); _orig_man(ctx, st, light); ctx.restore()
    else:
        _orig_man(ctx, st, light)

def static(A, dur):
    n = int(dur * A.SR); return A.rng.standard_normal(n) * 0.08 * (0.6 + 0.4 * np.sin(np.arange(n) / A.SR * 9))
def lullaby(A, dur):
    n = int(dur * A.SR); out = np.zeros(n); notes = [523, 659, 587, 523, 494, 523, 587, 392]
    for i in range(int(dur / 0.7)):
        f = notes[i % len(notes)] * 0.5; m = int(0.7 * A.SR); s = int(i * 0.7 * A.SR); m = min(m, n - s)
        tt = np.arange(m) / A.SR; out[s:s + m] += np.sin(2 * np.pi * f * tt) * np.sin(np.pi * tt / 0.7) * 0.35 * (1 + 0.3 * np.sin(2 * np.pi * 5 * tt))
    return A.lowpass(out, 0.3)
def music_box(A, dur):
    n = int(dur * A.SR); out = np.zeros(n); notes = [1047, 1319, 1175, 1047, 988, 1047, 1175, 784]
    for i in range(int(dur / 0.45)):
        s = int(i * 0.45 * A.SR); m = min(int(0.6 * A.SR), n - s); tt = np.arange(m) / A.SR
        out[s:s + m] += np.sin(2 * np.pi * notes[i % 8] * tt) * np.exp(-tt * 6) * 0.25
    return out
def buzzphone(A):
    n = int(0.5 * A.SR); tt = np.arange(n) / A.SR; return np.sign(np.sin(2 * np.pi * 160 * tt)) * 0.2 * ((tt % 0.25) < 0.18)

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ == "arrive":
        for k in range(8): add(A.step(), t0 + 0.2 + k * 0.6, 0.35)
        add(A.click(), t0 + 0.2, 0.5)
    if sc_ == "sing": add(static(A, 0.75 * d), t0 + 0.25 * d, 0.6); add(lullaby(A, 0.7 * d), t0 + 0.3 * d, 0.7)
    if sc_ == "stairs":
        for k in range(8): add(A.step(), t0 + k * 0.3, 0.6)
        add(A.creak(), t0 + 0.37 * d, 0.6); add(music_box(A, 0.6 * d), t0 + 0.4 * d, 0.5)
    if sc_ == "whisper": add(static(A, 0.6 * d), t0 + 0.4 * d, 0.6); add(A.breath(1.5), t0 + 0.62 * d, 0.5); add(A.stinger(2.5), t0 + 0.62 * d, 0.4)
    if sc_ == "text": add(buzzphone(A), t0 + 0.55 * d, 0.6); add(A.stinger(2.5), t0 + 0.6 * d, 0.45)
    if sc_ == "screen": add(static(A, d), t0, 0.35); add(A.stinger(3.0), t0 + 0.5 * d, 0.5); add(A.heartbeat(int(d * 1.8), 120), t0, 0.4)
    if sc_ == "behind": add(A.breath(2.0), t0 + 0.3 * d, 0.45); add(A.buzz(0.4), t0 + 0.7 * d, 0.3)
    if sc_ == "shh": add(A.breath(1.5), t0 + 0.2, 0.4); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
