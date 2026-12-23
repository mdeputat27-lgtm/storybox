import math, subprocess, sys, wave, os, json
import numpy as np, cairo

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
SR = 44100
OUT = sys.argv[1] if len(sys.argv) > 1 else "lamp.mp4"
PREVIEW = sys.argv[2:]
rng = np.random.default_rng(11)

NARR = dict(voice="en-US-ChristopherNeural", rate="-8%", pitch="-2Hz")
THING = dict(voice="en-US-GuyNeural", rate="-30%", pitch="-28Hz")
SEGS = [
    dict(id="s1", card=None, scene="note", text="When I bought the old cabin by the lake, it came with one rule. Taped to the lamp beside the bed, in shaky handwriting, was a note. Never... turn off... the lamp."),
    dict(id="s2", card="NIGHT 1", scene="sleep", text="The first night, I did what the note said. I left the lamp on, and I slept like a baby."),
    dict(id="s3", card="NIGHT 2", scene="scratch", text="On the second night, I woke up at three in the morning. Something was scratching at the window. Slowly. Patiently. Like it had all the time in the world."),
    dict(id="s4", card="NIGHT 3", scene="corner", text="On the third night, the lamp flickered. Just for a second. And in that one second of darkness, I saw someone. Standing in the corner. Watching me."),
    dict(id="s5", card="NIGHT 5", scene="closer", text="Every night after that, the lamp flickered a little longer. And every night... it stood a little closer."),
    dict(id="s6", card="NIGHT 6", scene="awake", text="I bought ten new light bulbs. I stopped sleeping. I just sat in bed, with my eyes on the lamp, all night long."),
    dict(id="s7", card="NIGHT 7", scene="pop", text="On the seventh night, the bulb burned out. Pop. Total darkness. My hands were shaking so hard, I could barely screw in a new one."),
    dict(id="s8", card=None, scene="relief", text="Click. The light came back on. The corner was empty. I let out a long breath."),
    dict(id="s9", card=None, scene="behind", text="And then I felt it. Cold breath. Right behind my ear. And something whispered..."),
    dict(id="s10", card=None, scene="whisper", text="You can turn it off now. I'm already inside.", voice=THING),
]
INTRO, CARD, END = 2.8, 1.2, 4.0

# ---------------- TTS ----------------
def tts(seg):
    mp3 = os.path.join(HERE, f"v_{seg['id']}.mp3"); wav = mp3.replace(".mp3", ".wav")
    v = seg.get("voice", NARR)
    if not os.path.exists(mp3) or os.path.getsize(mp3) == 0:
        subprocess.run(["python3", os.path.join(HERE, "tts.py"), seg["text"], v["voice"], v["rate"], v["pitch"], mp3], check=True)
    af = "aresample=44100"
    if seg.get("voice"):
        af = "asetrate=44100*0.9,aresample=44100,aecho=0.8:0.7:60|120:0.35|0.25,highpass=f=80,volume=1.6"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-af", af, "-ac", "1", "-ar", "44100", wav], check=True)
    with wave.open(wav) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return a
for sg in SEGS:
    sg["audio"] = tts(sg); sg["vdur"] = len(sg["audio"]) / SR

# ---------------- timeline ----------------
TL = []; T = 0.0
TL.append(("intro", None, T, INTRO)); T += INTRO
for sg in SEGS:
    if sg["card"]: TL.append(("card", sg, T, CARD)); T += CARD
    lead = 0.5; tail = 0.9 if sg["scene"] not in ("whisper",) else 1.6
    sg["lead"] = lead; d = lead + sg["vdur"] + tail
    TL.append(("scene", sg, T, d)); sg["t0"] = T; T += d
TL.append(("end", None, T, END)); T += END
TOTAL = T
print("total", round(TOTAL, 1)); [print(k, (s or {}).get("scene"), round(t0,1), round(d,1)) for k,s,t0,d in TL]

def ease(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def seg(t, a, b): return ease((t - a) / (b - a)) if b > a else float(t >= a)
def lerp(a, b, k): return a + (b - a) * k

# ---------------- drawing ----------------
FLOOR = 1430
def text(ctx, s, size, x, y, col, alpha=1.0, face="Inter", weight=cairo.FONT_WEIGHT_BOLD, slant=cairo.FONT_SLANT_NORMAL):
    ctx.select_font_face(face, slant, weight); ctx.set_font_size(size)
    e = ctx.text_extents(s); ctx.move_to(x - e.width / 2 - e.x_bearing, y); ctx.set_source_rgba(*col, alpha); ctx.show_text(s)
def rr(ctx, x0, y0, w, h, r):
    ctx.new_sub_path(); ctx.arc(x0 + w - r, y0 + r, r, -math.pi / 2, 0); ctx.arc(x0 + w - r, y0 + h - r, r, 0, math.pi / 2)
    ctx.arc(x0 + r, y0 + h - r, r, math.pi / 2, math.pi); ctx.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); ctx.close_path()
def kf(t, keys):
    """keys: list of (time, value) with float or tuple values"""
    if t <= keys[0][0]: return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t < t1:
            k = seg(t, t0, t1)
            return tuple(lerp(a, b, k) for a, b in zip(v0, v1)) if isinstance(v0, tuple) else lerp(v0, v1, k)
    return keys[-1][1]

# ---- room ----
def room(ctx, light, t, sky=0.0, moonx=None):
    base = 0.03 + 0.05 * light
    ctx.set_source_rgb(base * 0.9 + 0.015 * (1 - light), base * 0.85 + 0.02 * (1 - light), base * 1.1 + 0.02 + 0.045 * (1 - light)); ctx.paint()
    ctx.set_source_rgba(0, 0, 0, 0.25); ctx.set_line_width(3)
    for x in range(-260, 1500, 130): ctx.move_to(x, 300); ctx.line_to(x, FLOOR); ctx.stroke()
    ctx.set_source_rgb(base * 0.7, base * 0.6, base * 0.6); ctx.rectangle(-500, FLOOR, 2200, 900); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.3)
    for x in range(-500, 1700, 160): ctx.rectangle(x, FLOOR, 3, 900); ctx.fill()
    wx, wy, ww, wh = 150, 620, 260, 340
    top = (lerp(0.05, 0.45, sky), lerp(0.08, 0.5, sky), lerp(0.16, 0.65, sky))
    skyg = cairo.LinearGradient(0, wy, 0, wy + wh); skyg.add_color_stop_rgb(0, *top); skyg.add_color_stop_rgb(1, top[0] + 0.04, top[1] + 0.04, top[2] + 0.04)
    ctx.rectangle(wx, wy, ww, wh); ctx.set_source(skyg); ctx.fill()
    mx = moonx if moonx is not None else wx + 180
    ctx.save(); ctx.rectangle(wx, wy, ww, wh); ctx.clip()
    ctx.set_source_rgba(0.9, 0.92, 1.0, 0.9 * (1 - sky)); ctx.arc(mx, wy + 90, 34, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(0.02, 0.03, 0.05)
    for i, (x0, h0) in enumerate(((wx + 20, 150), (wx + 90, 210), (wx + 200, 130))):
        sw = 8 * math.sin(t * 0.9 + i)
        ctx.move_to(x0 - 40, wy + wh); ctx.line_to(x0 + sw, wy + wh - h0); ctx.line_to(x0 + 40, wy + wh); ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.12, 0.09, 0.07); ctx.set_line_width(14); ctx.rectangle(wx, wy, ww, wh); ctx.stroke()
    ctx.set_line_width(8); ctx.move_to(wx + ww / 2, wy); ctx.line_to(wx + ww / 2, wy + wh); ctx.move_to(wx, wy + wh / 2); ctx.line_to(wx + ww, wy + wh / 2); ctx.stroke()
    # curtains swaying
    cc = (0.25 + 0.25 * light, 0.07 + 0.08 * light, 0.07 + 0.06 * light)
    for side in (-1, 1):
        x0 = wx - 10 if side < 0 else wx + ww + 10
        sw = 14 * math.sin(t * 1.1 + side) + 6 * math.sin(t * 2.3)
        ctx.set_source_rgb(*cc); ctx.move_to(x0, wy - 40)
        ctx.line_to(x0 - side * 70, wy - 40)
        ctx.curve_to(x0 - side * (60 - sw), wy + 150, x0 - side * (75 + sw), wy + 300, x0 - side * (55 + sw * 1.4), wy + wh + 60)
        ctx.line_to(x0 + side * 5, wy + wh + 60); ctx.close_path(); ctx.fill()
    ctx.set_source_rgb(0.15, 0.11, 0.08); ctx.rectangle(wx - 100, wy - 50, ww + 200, 12); ctx.fill()
    ml = cairo.LinearGradient(0, wy + wh, 0, FLOOR + 200)
    ml.add_color_stop_rgba(0, 0.5, 0.6, 0.9, 0.05 + 0.1 * sky); ml.add_color_stop_rgba(1, 0.5, 0.6, 0.9, 0.0)
    ctx.move_to(wx, wy + wh); ctx.line_to(wx + ww, wy + wh); ctx.line_to(wx + ww + 250, FLOOR + 200); ctx.line_to(wx + 120, FLOOR + 200); ctx.close_path(); ctx.set_source(ml); ctx.fill()
    # door on the right
    ctx.set_source_rgb(0.1 + 0.15 * light, 0.07 + 0.1 * light, 0.05 + 0.07 * light); ctx.rectangle(1110, 880, 200, 550); ctx.fill()
    ctx.set_source_rgba(0.9, 0.75, 0.4, 0.5); ctx.arc(1135, 1160, 8, 0, 2 * math.pi); ctx.fill()

def wall_clock(ctx, t, speed=1.0, light=1.0):
    cx, cy = 760, 760
    ctx.set_source_rgb(0.2 + 0.4 * light, 0.18 + 0.35 * light, 0.15 + 0.3 * light); ctx.arc(cx, cy, 46, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(0.05, 0.04, 0.04); ctx.set_line_width(6); ctx.arc(cx, cy, 46, 0, 2 * math.pi); ctx.stroke()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for ang, L, wdt in ((t * speed * 0.5 + 3.0, 26, 6), (t * speed * 6 + 1.0, 38, 4)):
        ctx.set_line_width(wdt); ctx.move_to(cx, cy); ctx.line_to(cx + math.sin(ang) * L, cy - math.cos(ang) * L); ctx.stroke()

def bed(ctx, light):
    c = 0.18 + 0.3 * light
    ctx.set_source_rgb(c * 0.55, c * 0.38, c * 0.25)
    ctx.rectangle(560, 1230, 480, 120); ctx.fill(); ctx.rectangle(990, 1000, 40, 430); ctx.fill(); ctx.rectangle(560, 1340, 30, 90); ctx.fill()
    ctx.set_source_rgb(c * 0.85, c * 0.85, c * 0.82); ctx.rectangle(570, 1190, 420, 50); ctx.fill()
    ctx.set_source_rgb(c * 0.95, c * 0.95, c * 0.92)
    ctx.save(); ctx.translate(920, 1170); ctx.scale(1, 0.45); ctx.arc(0, 0, 70, 0, 2 * math.pi); ctx.fill(); ctx.restore()
def blanket(ctx, light, rise=0.0, flat=False, empty=False):
    c = 0.18 + 0.3 * light
    ctx.set_source_rgb(c * 0.75, c * 0.22, c * 0.2)
    ctx.move_to(570, 1245); ctx.line_to(570, 1205)
    if empty: ctx.curve_to(650, 1200, 780, 1195, 990, 1200)
    elif flat: ctx.curve_to(650, 1190, 780, 1190, 850, 1195)
    else: ctx.curve_to(650, 1120 - rise, 780, 1110 - rise, 850, 1170)
    ctx.line_to(990 if empty else 880, 1200); ctx.line_to(990 if empty else 880, 1245); ctx.close_path(); ctx.fill()

def lamp(ctx, light, t, note=False, swing=0.0):
    ctx.set_source_rgb(0.12 + 0.2 * light, 0.08 + 0.12 * light, 0.06 + 0.08 * light); ctx.rectangle(420, 1180, 120, 250); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.3); ctx.rectangle(432, 1240, 96, 4); ctx.fill(); ctx.arc(480, 1290, 6, 0, 2 * math.pi); ctx.fill()
    if light > 0.02:
        g = cairo.RadialGradient(480, 1090, 5, 480, 1090, 650 + 30 * light)
        g.add_color_stop_rgba(0, 1, 0.82, 0.5, 0.55 * light); g.add_color_stop_rgba(0.35, 1, 0.75, 0.45, 0.18 * light); g.add_color_stop_rgba(1, 1, 0.7, 0.4, 0)
        ctx.set_source(g); ctx.paint()
        for i in range(14):  # dust motes
            ph = (t * 0.05 + i * 0.137) % 1
            mx_ = 480 + 260 * math.sin(i * 2.1 + t * 0.3) ; my_ = 1250 - 400 * ph
            ctx.set_source_rgba(1, 0.9, 0.7, 0.35 * light * math.sin(math.pi * ph)); ctx.arc(mx_, my_, 2.5, 0, 2 * math.pi); ctx.fill()
    ctx.save(); ctx.translate(480, 1180); ctx.rotate(swing); ctx.translate(-480, -1180)
    ctx.set_source_rgb(0.25, 0.22, 0.2); ctx.rectangle(470, 1110, 20, 70); ctx.fill(); ctx.rectangle(445, 1170, 70, 12); ctx.fill()
    sh = (0.95, 0.85, 0.65) if light > 0.3 else (0.3 + 0.6 * light, 0.27 + 0.5 * light, 0.22 + 0.4 * light)
    ctx.set_source_rgb(*sh); ctx.move_to(440, 1110); ctx.line_to(520, 1110); ctx.line_to(500, 1040); ctx.line_to(460, 1040); ctx.close_path(); ctx.fill()
    if note:
        ctx.save(); ctx.translate(478, 1138); ctx.rotate(-0.08); ctx.set_source_rgb(0.92, 0.88, 0.75); ctx.rectangle(-30, -16, 60, 32); ctx.fill()
        ctx.set_source_rgba(0.2, 0.1, 0.08, 0.9); ctx.set_line_width(1.6)
        for i in range(3): ctx.move_to(-24, -8 + i * 8); ctx.line_to(20 - i * 6, -8 + i * 8); ctx.stroke()
        ctx.restore()
    ctx.restore()

# ---- man (limb figure) ----
L_BODY, L_TH, L_SH, L_UP, L_FO, R_HEAD = 150, 88, 88, 72, 66, 46
def v(a, l): return (math.sin(a) * l, math.cos(a) * l)
def limb(ctx, p0, a1, l1, a2, l2, col, w):
    d1 = v(a1, l1); j = (p0[0] + d1[0], p0[1] + d1[1]); d2 = v(a2, l2); e = (j[0] + d2[0], j[1] + d2[1])
    ctx.set_source_rgb(*col); ctx.set_line_width(w); ctx.move_to(*p0); ctx.line_to(*j); ctx.line_to(*e); ctx.stroke(); return e
STAND = dict(tilt=0.0, lt=0.0, ls=0.0, rt=0.0, rs=0.0, lu=-0.15, lf=-0.05, ru=0.12, rf=0.2, bob=0.0)
def walkpose(t, speed=5.0, amp=0.4, base=STAND):
    s = math.sin(t * speed)
    return dict(base, lt=amp * s, ls=amp * s - 0.25 * max(0, -s), rt=-amp * s, rs=-amp * s - 0.25 * max(0, s),
                lu=-0.3 * s - 0.1, lf=-0.3 * s + 0.15, ru=0.3 * s + 0.1, rf=0.3 * s + 0.35, bob=-6 * abs(s))
def bpose(a, b, k): return {key: lerp(a[key], b[key], k) for key in a}

def face(ctx, h, eyes, pupil=0.0, mouth=None):
    ctx.set_source_rgb(0.05, 0.04, 0.04)
    ex = [(h[0] + 13, h[1] - 5), (h[0] + 30, h[1] - 5)]
    if eyes == "closed":
        ctx.set_line_width(4)
        for e in ex: ctx.arc(e[0], e[1] - 2, 7, 0.15 * math.pi, 0.85 * math.pi); ctx.stroke()
    elif eyes == "open":
        for e in ex: ctx.arc(e[0] + 3 * pupil, e[1], 6, 0, 2 * math.pi); ctx.fill()
    else:  # wide
        for e in ex:
            ctx.set_source_rgb(1, 1, 1); ctx.arc(*e, 10, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgb(0.05, 0.04, 0.04); ctx.arc(e[0] + 5 * pupil, e[1], 4.2, 0, 2 * math.pi); ctx.fill()
    if mouth == "o": ctx.arc(h[0] + 22, h[1] + 22, 7, 0, 2 * math.pi); ctx.fill()

def man(ctx, st, light):
    c = 0.25 + 0.7 * max(light, 0.0); fig = (0.96 * c, 0.94 * c, 0.9 * c); back = tuple(x * 0.8 for x in fig)
    x = st["x"]; facing = st.get("facing", 1); pose = st.get("pose", STAND); mode = st["mode"]
    ctx.save()
    if facing < 0: ctx.translate(x, 0); ctx.scale(-1, 1); ctx.translate(-x, 0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    jit = st.get("shake", 0.0)
    if mode in ("stand", "walk"):
        hip = (x + jit * math.sin(st["t"] * 60), FLOOR - 176 + pose["bob"])
    else:  # sit in bed: hip at mattress
        hip = (x + jit * math.sin(st["t"] * 60), 1205 + st.get("sink", 0.0))
    tilt = pose["tilt"]
    neck = (hip[0] + math.sin(tilt) * L_BODY, hip[1] - math.cos(tilt) * L_BODY)
    head = (neck[0] + math.sin(tilt) * (R_HEAD + 6), neck[1] - math.cos(tilt) * (R_HEAD + 6))
    sh = (hip[0] + (neck[0] - hip[0]) * 0.86, hip[1] + (neck[1] - hip[1]) * 0.86)
    limb(ctx, sh, pose["lu"], L_UP, pose["lf"], L_FO, back, 26)
    if mode in ("stand", "walk"): limb(ctx, hip, pose["lt"], L_TH, pose["ls"], L_SH, back, 26)
    ctx.set_source_rgb(*fig); ctx.set_line_width(36); ctx.move_to(*hip); ctx.line_to(*neck); ctx.stroke()
    if mode in ("stand", "walk"): limb(ctx, hip, pose["rt"], L_TH, pose["rs"], L_SH, fig, 26)
    ctx.set_source_rgb(*fig); ctx.arc(*head, R_HEAD, 0, 2 * math.pi); ctx.fill()
    face(ctx, head, st.get("eyes", "open"), st.get("pupil", 0.0), st.get("mouth"))
    hand = limb(ctx, sh, pose["ru"], L_UP, pose["rf"], L_FO, fig, 26)
    if st.get("suitcase"):
        ctx.set_source_rgb(0.35 * c, 0.2 * c, 0.12 * c); rr(ctx, hand[0] - 45, hand[1], 90, 70, 8); ctx.fill()
    ctx.restore()
    hx = head[0] if facing > 0 else 2 * x - head[0]
    return (hx, head[1])

def lying(ctx, light, t, eyes="closed", pupil=0.0, roll=0.0):
    c = 0.25 + 0.7 * max(light, 0.15); fig = (0.96 * c, 0.94 * c, 0.9 * c)
    hx, hy = 905 + 6 * roll, 1150
    ctx.save(); ctx.translate(hx, hy); ctx.rotate(roll * 0.4)
    ctx.set_source_rgb(*fig); ctx.arc(0, 0, 46, 0, 2 * math.pi); ctx.fill()
    ctx.restore()
    if roll < 0.6:
        ctx.set_source_rgb(0.05, 0.04, 0.04)
        ex = [(hx - 14, hy - 4), (hx - 30, hy - 4)]
        if eyes == "closed":
            ctx.set_line_width(4)
            for e in ex: ctx.arc(e[0], e[1] - 2, 7, 0.15 * math.pi, 0.85 * math.pi); ctx.stroke()
        else:
            for e in ex:
                ctx.set_source_rgb(1, 1, 1); ctx.arc(*e, 10, 0, 2 * math.pi); ctx.fill()
                ctx.set_source_rgb(0.05, 0.04, 0.04); ctx.arc(e[0] + 5 * pupil, e[1], 4.2, 0, 2 * math.pi); ctx.fill()

# ---- creature ----
def creature_shape(ctx, scale, lean, headtilt, arm, reach, col, alpha, sway_t, eyes=1.0, mouth=0.0, halo=False):
    ctx.set_source_rgba(*col, alpha)
    ctx.save(); ctx.translate(0, 110); ctx.rotate(headtilt); ctx.translate(0, -110)
    ctx.save(); ctx.scale(0.8, 1.15); ctx.arc(0, 60, 52, 0, 2 * math.pi); ctx.fill(); ctx.restore()
    if not halo:
        for ex in (-18, 18):
            if eyes > 0:
                g = cairo.RadialGradient(ex, 55, 1, ex, 55, 24); g.add_color_stop_rgba(0, 1, 1, 0.92, alpha * eyes); g.add_color_stop_rgba(1, 1, 0.9, 0.6, 0)
                ctx.set_source(g); ctx.arc(ex, 55, 24, 0, 2 * math.pi); ctx.fill()
                ctx.set_source_rgba(1, 1, 0.95, alpha * eyes); ctx.arc(ex, 55, 5.5, 0, 2 * math.pi); ctx.fill()
        if mouth > 0:
            ctx.set_source_rgba(0.6, 0.05, 0.05, alpha * mouth); ctx.save(); ctx.translate(0, 95); ctx.scale(1, 0.4 + mouth)
            ctx.arc(0, 0, 16, 0, 2 * math.pi); ctx.fill(); ctx.restore()
        ctx.set_source_rgba(*col, alpha)
    ctx.restore()
    ctx.move_to(-28, 110); ctx.curve_to(-70, 300, -60, 560, -50, 760); ctx.line_to(50, 760); ctx.curve_to(60, 560, 70, 300, 28, 110); ctx.close_path(); ctx.fill()
    ctx.set_line_width(20 if halo else 16); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for s_ in (-1, 1):
        sw = 10 * math.sin(sway_t * 1.3 + s_)
        if s_ > 0 and reach > 0:
            ex_, ey_ = 80 + 260 * reach, 600 - 330 * reach
            ctx.move_to(40, 160); ctx.curve_to(110, 220, 80 + 180 * reach, 380 - 200 * reach, ex_, ey_); ctx.stroke()
            fx, fy = ex_, ey_; ang = -0.4 - 0.8 * reach
        else:
            a = arm if s_ > 0 else 0
            ctx.move_to(s_ * 40, 160); ctx.curve_to(s_ * 90, 300 - a * 80, s_ * 95 + sw, 450 - a * 150, s_ * (80 + a * 60) + sw, 600 - a * 260); ctx.stroke()
            fx, fy = s_ * (80 + a * 60) + sw, 600 - a * 260; ang = 0
        if not halo:
            ctx.set_line_width(6)
            for f in range(4):
                wig = 6 * math.sin(sway_t * 7 + f)
                ctx.move_to(fx, fy); ctx.line_to(fx + s_ * (f * 7 - 9) + math.sin(ang) * 60 + wig, fy + math.cos(ang) * 60); ctx.stroke()
            ctx.set_line_width(16)

def creature(ctx, x, top, t, scale=1.0, alpha=1.0, lean=0.0, headtilt=0.0, arm=0.0, reach=0.0, eyes=1.0, mouth=0.0, sway=True):
    sl = (0.04 * math.sin(t * 0.9) if sway else 0.0) + lean
    ht = headtilt + (0.12 * math.sin(t * 0.55) if sway else 0.0)
    blink = 0.0 if (t % 3.7) < 0.12 else 1.0
    for halo, col, al, sc in ((True, (0.16, 0.19, 0.3), alpha * 0.5, scale * 1.025), (False, (0.0, 0.0, 0.005), alpha, scale)):
        ctx.save(); ctx.translate(x, top + 760 * scale); ctx.rotate(sl); ctx.translate(0, -760 * scale); ctx.scale(sc, sc)
        creature_shape(ctx, sc, sl, ht, arm, reach, col, al, t, eyes * blink, mouth, halo); ctx.restore()

def caption(ctx, sg, lt):
    words = sg["text"].split(); vt = lt - sg["lead"]
    if vt < 0 or vt > sg["vdur"] + 0.3: return
    chunks = []; cur = []
    for w in words:
        cur.append(w)
        if len(cur) >= 5 or w.endswith((".", "?", "!", ",")) and len(cur) >= 3: chunks.append(" ".join(cur)); cur = []
    if cur: chunks.append(" ".join(cur))
    total = sum(len(c) + 3 for c in chunks); acc = 0; cur_c = chunks[-1]; start = 0.0
    for c in chunks:
        a0 = acc; acc += len(c) + 3
        if vt <= acc / total * sg["vdur"]: cur_c = c; start = a0 / total * sg["vdur"]; break
    pop = 1 + 0.12 * max(0.0, 1 - (vt - start) * 8)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(62 * pop)
    e = ctx.text_extents(cur_c); x = W / 2 - e.width / 2 - e.x_bearing; y = 1690
    ctx.set_source_rgba(0, 0, 0, 0.55); rr(ctx, x - 26, y - 70 * pop, e.width + 52, 100 * pop, 22); ctx.fill()
    col = (1, 0.35, 0.3) if sg.get("voice") else (1, 1, 1)
    ctx.move_to(x, y); ctx.set_source_rgb(*col); ctx.show_text(cur_c)

def flick(lt, windows):
    for a, L in windows:
        if a - 0.18 < lt < a: return 0.35 + 0.65 * (math.sin(lt * 85) > 0)
        if a <= lt < a + L: return 0.0
        if a + L <= lt < a + L + 0.12: return 0.5 + 0.5 * (math.sin(lt * 95) > 0)
    return 1.0

# ---- choreography ----
def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt
    P = dict(light=1.0, cam=(1.3, 640, 1100), mn=None, lie=None, cr=None, shake=0.0, sky=0.0, moonx=None, clock=1.0,
             note=False, suitcase_floor=None, blanket="mound", rise=0.0, swing=0.0, sparks=None)
    if sc_ == "note":
        if t < 0.33 * d:
            x = lerp(1150, 760, seg(t, 0.3, 0.33 * d)); P["mn"] = dict(mode="walk", x=x, facing=-1, pose=walkpose(t), eyes="open", suitcase=True, t=t)
        elif t < 0.4 * d:
            P["mn"] = dict(mode="stand", x=760, facing=-1, pose=bpose(STAND, dict(STAND, tilt=0.35, ru=0.4, rf=0.5), math.sin(math.pi * seg(t, 0.33 * d, 0.4 * d))), eyes="open", suitcase=t < 0.365 * d, t=t)
            if t >= 0.365 * d: P["suitcase_floor"] = 700
        elif t < 0.5 * d:
            P["suitcase_floor"] = 700; x = lerp(760, 590, seg(t, 0.4 * d, 0.5 * d))
            P["mn"] = dict(mode="walk", x=x, facing=-1, pose=walkpose(t), eyes="open", t=t)
        else:
            P["suitcase_floor"] = 700; k = seg(t, 0.5 * d, 0.58 * d)
            P["mn"] = dict(mode="stand", x=590, facing=-1, pose=bpose(STAND, dict(STAND, tilt=0.28, ru=1.2, rf=1.6), k), eyes="wide" if t > 0.62 * d else "open", pupil=0.5, t=t)
        P["cam"] = kf(t, [(0, (1.25, 760, 1080)), (0.45 * d, (1.3, 640, 1100)), (0.58 * d, (2.3, 500, 1110)), (d, (2.45, 495, 1110))])
        P["note"] = True
    elif sc_ == "sleep":
        P["lie"] = dict(eyes="closed", roll=seg(t, 0.55 * d, 0.65 * d)); P["rise"] = 7 * math.sin(t * 1.7)
        P["cam"] = kf(t, [(0, (1.3, 680, 1100)), (d, (1.5, 760, 1130))])
    elif sc_ == "scratch":
        P["cr"] = dict(kind="window", fy=560 + 40 * ((t % 3.2) / 3.2), peek=seg(t, 0.8 * d, 0.84 * d) * (1 - seg(t, 0.88 * d, 0.9 * d)))
        if t < 0.35 * d:
            P["lie"] = dict(eyes="closed" if t < 0.2 * d else "wide", pupil=-1 if t > 0.24 * d else 0)
        elif t < 0.55 * d:
            k = seg(t, 0.35 * d, 0.45 * d); P["blanket"] = "flat"
            P["mn"] = dict(mode="sit", x=880, facing=-1, pose=dict(STAND, tilt=lerp(-1.2, 0.0, k), lu=0.6, lf=1.2, ru=0.7, rf=1.3), sink=lerp(-20, 0, k), eyes="wide", pupil=1, t=t)
        else:
            P["blanket"] = "empty"
            x = kf(t, [(0.55 * d, 760), (0.62 * d, 700), (0.84 * d, 470), (0.9 * d, 560)])
            moving = 0.62 * d < t < 0.84 * d
            jump = 0.88 * d < t < 0.92 * d
            P["mn"] = dict(mode="walk" if moving else "stand", x=x, facing=-1, pose=walkpose(t, 3.2, 0.3) if moving else (dict(STAND, tilt=-0.25, lu=1.4, lf=2.4, ru=1.5, rf=2.5) if t > 0.86 * d else STAND),
                           eyes="wide", pupil=1, mouth="o" if t > 0.86 * d else None, t=t, shake=4 if t > 0.88 * d else 0)
            if jump: P["shake"] = 14
        P["cam"] = kf(t, [(0, (1.3, 700, 1110)), (0.35 * d, (1.45, 820, 1100)), (0.6 * d, (1.35, 620, 1080)), (0.84 * d, (1.75, 380, 950)), (d, (1.6, 420, 1000))])
    elif sc_ == "corner":
        L = flick(t, [(0.32 * d, 0.14), (0.52 * d, 0.95)]); P["light"] = L
        up = seg(t, 0.62 * d, 0.65 * d)
        if up <= 0: P["lie"] = dict(eyes="wide" if t > 0.1 * d else "closed", pupil=math.sin(t * 1.5) if t < 0.5 * d else -1)
        else:
            P["blanket"] = "flat"
            P["mn"] = dict(mode="sit", x=880, facing=-1, pose=dict(STAND, tilt=lerp(-1.2, 0.05, up), lu=0.8, lf=2.2, ru=0.9, rf=2.4, bob=0), eyes="wide", pupil=1, mouth="o", t=t,
                           shake=3, sink=-6 * abs(math.sin(t * 9)))
            if 0.62 * d < t < 0.68 * d: P["shake"] = 16
        if L < 0.05: P["cr"] = dict(kind="stand", x=300, top=640, headtilt=0.35 * seg(t, 0.53 * d, 0.58 * d), lean=0.05)
        P["cam"] = kf(t, [(0, (1.35, 680, 1110)), (0.5 * d, (1.35, 640, 1100)), (0.55 * d, (1.55, 420, 1020)), (0.6 * d, (1.55, 420, 1020)), (0.66 * d, (1.35, 700, 1100)), (d, (1.45, 760, 1100))])
    elif sc_ == "closer":
        L = flick(t, [(0.24 * d, 0.6), (0.6 * d, 1.5)]); P["light"] = L
        P["blanket"] = "flat"
        P["mn"] = dict(mode="sit", x=880, facing=-1, pose=dict(STAND, tilt=-0.05, lu=0.8, lf=2.2, ru=0.9, rf=2.4), eyes="wide", pupil=1, mouth="o" if L < 0.05 else None, t=t, shake=2.5)
        if L < 0.05:
            if t < 0.5 * d: P["cr"] = dict(kind="stand", x=440, top=620, headtilt=-0.2, lean=0.06)
            else:
                k = seg(t, 0.6 * d, 0.6 * d + 1.4)
                P["cr"] = dict(kind="stand", x=lerp(560, 640, k), top=600, headtilt=0.3 * k, lean=0.12 * k, reach=k)
        P["cam"] = kf(t, [(0, (1.35, 700, 1100)), (0.6 * d, (1.4, 680, 1090)), (0.6 * d + 1.4, (1.8, 720, 1040)), (d, (1.7, 720, 1050))])
    elif sc_ == "awake":
        P["blanket"] = "flat"; rock = math.sin(t * 2.2)
        P["mn"] = dict(mode="sit", x=880, facing=-1, pose=dict(STAND, tilt=0.1 + 0.12 * rock, lu=1.0, lf=2.0, ru=1.1, rf=2.1), eyes="wide",
                       pupil=1 if (t % 2.6) < 1.3 else -1, t=t, shake=1.5)
        cyc = (t / 3.0) % 1; P["sky"] = max(0, math.sin(math.pi * cyc)) ** 2 * 0.9
        P["moonx"] = 150 + 260 * cyc; P["clock"] = 18.0
        P["cam"] = kf(t, [(0, (1.3, 700, 1050)), (d, (1.45, 760, 1000))])
        P["cam"] = (P["cam"][0] * (1 + 0.012 * max(0, math.sin(t * 8.2)) ** 8), P["cam"][1], P["cam"][2])
        P["bulbs"] = True
    elif sc_ == "pop":
        p = 0.22 * d; P["light"] = (1.0 - 0.3 * (math.sin(t * 70) > 0.6)) if t < p else 0.0
        if t < p: P["blanket"] = "flat"; P["mn"] = dict(mode="sit", x=880, facing=-1, pose=dict(STAND, lu=1.0, lf=2.0, ru=1.1, rf=2.1), eyes="wide", pupil=1, t=t, shake=1.5)
        else:
            P["blanket"] = "empty"; P["sparks"] = p
            if t < 0.3 * d: P["mn"] = dict(mode="stand", x=780, facing=-1, pose=dict(STAND, lu=1.5, lf=2.6, ru=1.6, rf=2.7), eyes="wide", mouth="o", t=t, shake=4)
            elif t < 0.45 * d:
                P["mn"] = dict(mode="walk", x=lerp(780, 600, seg(t, 0.3 * d, 0.45 * d)), facing=-1, pose=walkpose(t, 4, 0.3), eyes="wide", t=t)
            else:
                j = 0.15 * math.sin(t * 40) + 0.1 * math.sin(t * 23)
                P["mn"] = dict(mode="stand", x=600, facing=-1, pose=dict(STAND, tilt=0.2, ru=1.9 + j, rf=2.6 + j, lu=1.7 - j, lf=2.4 + j), eyes="wide", t=t, shake=2)
                P["swing"] = 0.03 * math.sin(t * 30)
        if p <= t < p + 0.3: P["shake"] = 12
        P["cam"] = kf(t, [(0, (1.4, 720, 1080)), (p, (1.4, 720, 1080)), (0.45 * d, (1.7, 560, 1100)), (d, (2.1, 530, 1110))])
    elif sc_ == "relief":
        P["light"] = min(1.0, t / 0.15); P["blanket"] = "empty"
        if t < 0.55 * d:
            P["mn"] = dict(mode="stand", x=600, facing=-1, pose=dict(STAND, tilt=0.05), eyes="wide", pupil=1, t=t)
        elif t < 0.75 * d:
            k = seg(t, 0.55 * d, 0.7 * d)
            P["mn"] = dict(mode="stand", x=600, facing=-1, pose=bpose(STAND, dict(STAND, tilt=0.22, lu=0.05, ru=0.2), k), eyes="open", t=t, sink=0)
        else:
            P["mn"] = dict(mode="walk", x=lerp(600, 860, seg(t, 0.75 * d, d)), facing=1, pose=walkpose(t, 3.5, 0.3), eyes="open", t=t)
        P["cam"] = kf(t, [(0, (2.0, 540, 1100)), (0.2 * d, (1.6, 420, 1050)), (0.45 * d, (1.6, 360, 1020)), (0.65 * d, (1.4, 600, 1100)), (d, (1.35, 760, 1100))])
    elif sc_ == "behind":
        P["blanket"] = "flat"; k = seg(t, 0.3 * d, 0.85 * d)
        turn = seg(t, 0.85 * d, 0.95 * d)
        P["mn"] = dict(mode="sit", x=870, facing=-1 if turn < 0.5 else 1, pose=dict(STAND, tilt=-0.03, lu=0.4, lf=0.9, ru=0.5, rf=1.0), eyes="open" if t < 0.6 * d else "wide",
                       pupil=-1 if t > 0.75 * d else 0, mouth="o" if t > 0.8 * d else None, t=t, shake=2 * k)
        P["cr"] = dict(kind="stand", x=960, top=lerp(1150, 800, k), alpha=k, lean=-0.32 * k, headtilt=-0.15, reach=0.25 * k, eyes=k)
        P["cam"] = kf(t, [(0, (1.35, 760, 1100)), (d, (2.0, 880, 1000))])
    elif sc_ == "whisper":
        P["blanket"] = "flat"; P["light"] = 1.0 if t < d - 1.2 else 0.0
        P["mn"] = dict(mode="sit", x=870, facing=1, pose=dict(STAND, tilt=-0.12, lu=0.4, lf=0.9, ru=0.5, rf=1.0), eyes="wide", pupil=1, mouth="o", t=t, shake=3)
        k = seg(t, 0, d - 1.5)
        P["cr"] = dict(kind="stand", x=lerp(960, 940, k), top=lerp(800, 760, k), lean=lerp(-0.32, -0.5, k), headtilt=-0.25, reach=0.3, mouth=0.4 + 0.4 * abs(math.sin(t * 6)) if t < d - 1.5 else 0.2, eyes=1.0)
        P["cam"] = kf(t, [(0, (2.1, 880, 990)), (d, (2.6, 900, 960))])
    return P

def draw_scene(ctx, sg, lt, d):
    P = plan(sg, lt, d); light = P["light"]
    z, fx, fy = P["cam"]; z *= 1.0
    hx = 4 * math.sin(lt * 0.7) + 3 * math.sin(lt * 1.3); hy = 3 * math.cos(lt * 0.9)
    if P["shake"]: hx += P["shake"] * math.sin(lt * 90); hy += P["shake"] * math.cos(lt * 77)
    ctx.save(); ctx.translate(W / 2 + hx, 1050 + hy); ctx.scale(z, z); ctx.translate(-fx, -fy)
    room(ctx, light, lt, P["sky"], P["moonx"])
    wall_clock(ctx, lt, P["clock"], max(light, 0.1))
    cr = P["cr"]
    if cr and cr["kind"] == "window":
        ctx.save(); ctx.rectangle(150, 620, 260, 340); ctx.clip()
        creature(ctx, 330, cr["fy"] - 80 * cr["peek"], lt, 0.9, 0.97, arm=0.9 * (1 - cr["peek"]), eyes=cr["peek"])
        ctx.restore()
    if cr and cr["kind"] == "stand":
        creature(ctx, cr["x"], cr["top"], lt, 1.0, cr.get("alpha", 0.97), cr.get("lean", 0.0), cr.get("headtilt", 0.0), 0.0, cr.get("reach", 0.0), cr.get("eyes", 1.0), cr.get("mouth", 0.0))
    bed(ctx, light)
    if P["lie"]:
        lying(ctx, light, lt, P["lie"]["eyes"], P["lie"].get("pupil", 0.0), P["lie"].get("roll", 0.0))
        blanket(ctx, light, P["rise"])
    else:
        if P["mn"] and P["mn"]["mode"] == "sit": man(ctx, P["mn"], light)
        blanket(ctx, light, flat=P["blanket"] == "flat", empty=P["blanket"] == "empty")
    if P["suitcase_floor"]:
        c = 0.25 + 0.7 * light; ctx.set_source_rgb(0.35 * c, 0.2 * c, 0.12 * c); rr(ctx, P["suitcase_floor"] - 45, FLOOR - 70, 90, 70, 8); ctx.fill()
    lamp(ctx, light, lt, note=sg["scene"] == "note", swing=P["swing"])
    if P.get("bulbs"):
        ctx.set_source_rgb(0.55, 0.5, 0.42); ctx.rectangle(430, 1150, 50, 30); ctx.fill()
    if sg["scene"] == "scratch": text(ctx, "3:00", 26, 480, 1215, (0.9, 0.2, 0.15), 0.6 + 0.4 * (math.sin(lt * 4) > 0))
    if P["mn"] and P["mn"]["mode"] != "sit": man(ctx, P["mn"], max(light, 0.12))
    if sg["scene"] == "sleep":
        for i in range(3):
            ph = (lt * 0.5 + i / 3) % 1
            text(ctx, "z", 30 + 20 * ph, 930 + 60 * ph, 1080 - 150 * ph, (0.8, 0.8, 0.85), 1 - ph)
    if P["sparks"] is not None and P["sparks"] <= lt < P["sparks"] + 0.35:
        k = (lt - P["sparks"]) / 0.35
        for i in range(12):
            a = i * 0.52 + 0.3; r = 20 + 160 * k
            ctx.set_source_rgba(1, 0.85, 0.5, 1 - k); ctx.arc(480 + math.cos(a) * r, 1075 + math.sin(a) * r + 120 * k * k, 4, 0, 2 * math.pi); ctx.fill()
    ctx.restore()
    vg = cairo.RadialGradient(W / 2, H / 2, 400, W / 2, H / 2, 1150)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0); vg.add_color_stop_rgba(1, 0, 0, 0, 0.75); ctx.set_source(vg); ctx.paint()
    sc_ = sg["scene"]
    if sc_ == "note" and lt > d * 0.62:
        a = seg(lt, d * 0.62, d * 0.7) * (1 - seg(lt, d - 0.5, d)); bob = 6 * math.sin(lt * 2)
        ctx.save(); ctx.translate(W / 2, 820 + bob); ctx.rotate(-0.05 + 0.02 * math.sin(lt * 1.3))
        ctx.set_source_rgba(0.93, 0.89, 0.76, a); ctx.rectangle(-330, -170, 660, 340); ctx.fill()
        ctx.set_source_rgba(0.6, 0.55, 0.4, 0.5 * a); ctx.rectangle(-60, -190, 120, 40); ctx.fill()
        text(ctx, "NEVER", 120, 0, -10, (0.55, 0.06, 0.05), a, "DejaVu Serif", cairo.FONT_WEIGHT_BOLD, cairo.FONT_SLANT_ITALIC)
        text(ctx, "turn off the lamp", 62, 0, 85, (0.25, 0.08, 0.06), a, "DejaVu Serif", cairo.FONT_WEIGHT_NORMAL, cairo.FONT_SLANT_ITALIC)
        ctx.restore()
    caption(ctx, sg, lt)
    if sg["card"]: text(ctx, sg["card"], 92, W / 2, 230, (0.85, 0.82, 0.78), 0.9)
    if sc_ == "whisper" and lt > d - 1.2: ctx.set_source_rgb(0, 0, 0); ctx.paint()

def render(gt):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    for kind, sg, t0, d in TL:
        if t0 <= gt < t0 + d:
            lt = gt - t0
            if kind == "intro":
                ctx.set_source_rgb(0, 0, 0); ctx.paint(); a = seg(lt, 0.3, 1.0) * (1 - seg(lt, d - 0.4, d))
                fl = 0.6 + 0.4 * (math.sin(lt * 37) > -0.7) if lt < 1.6 else 1.0
                sz = 1 + 0.06 * lt / d
                ctx.save(); ctx.translate(W / 2, 1000); ctx.scale(sz, sz); ctx.translate(-W / 2, -1000)
                text(ctx, "DON'T TURN OFF", 104, W / 2 + 3 * math.sin(lt * 50) * (lt < 0.6), 900, (0.92, 0.9, 0.86), a * fl)
                text(ctx, "THE LAMP", 150, W / 2, 1060, (0.85, 0.12, 0.1), a * fl)
                ctx.restore()
                text(ctx, "a scary story", 46, W / 2, 1180, (0.6, 0.58, 0.55), a, weight=cairo.FONT_WEIGHT_NORMAL)
            elif kind == "card":
                ctx.set_source_rgb(0, 0, 0); ctx.paint(); a = seg(lt, 0, 0.25) * (1 - seg(lt, d - 0.25, d))
                sz = 1.15 - 0.15 * seg(lt, 0, 0.35)
                ctx.save(); ctx.translate(W / 2, 960); ctx.scale(sz, sz); ctx.translate(-W / 2, -960)
                text(ctx, sg["card"], 170, W / 2 + (4 * math.sin(lt * 70) if lt < 0.3 else 0), 1020, (0.92, 0.9, 0.86), a); ctx.restore()
            elif kind == "scene":
                draw_scene(ctx, sg, lt, d)
                sc_ = sg["scene"]
                fade = 0
                if sc_ not in ("relief", "behind", "whisper"): fade = 1 - seg(lt, 0, 0.3)
                if sc_ not in ("pop", "relief", "behind", "whisper"): fade = max(fade, seg(lt, d - 0.3, d))
                if fade > 0: ctx.set_source_rgba(0, 0, 0, fade); ctx.paint()
            else:
                ctx.set_source_rgb(0, 0, 0); ctx.paint(); a = seg(lt, 0.5, 1.1)
                text(ctx, "Would YOU have", 84, W / 2, 860, (0.92, 0.9, 0.86), a)
                text(ctx, "turned it off?", 84, W / 2, 970, (0.92, 0.9, 0.86), a)
                text(ctx, "Follow for more scary stories", 50, W / 2, 1160, (0.85, 0.12, 0.1), seg(lt, 1.2, 1.8))
                g = cairo.RadialGradient(W / 2, 1400, 1, W / 2, 1400, 30)
                for ex in (-22, 22):
                    ctx.set_source_rgba(1, 1, 0.9, seg(lt, 2.0, 2.6) * (0.0 if (lt % 2.3) < 0.1 else 1)); ctx.arc(W / 2 + ex, 1420, 7, 0, 2 * math.pi); ctx.fill()
            break
    return surf

if PREVIEW:
    for s in PREVIEW: render(float(s)).write_to_png(os.path.join(HERE, f"pv_{float(s):06.1f}.png"))
    sys.exit()

# ---------------- audio ----------------
def lowpass(x, a):
    y = np.zeros_like(x); acc = 0.0
    for i in range(len(x)): acc += a * (x[i] - acc); y[i] = acc
    return y
def env(n, atk, dec):
    tt = np.arange(n) / SR; return np.minimum(1, tt / max(atk, 1e-4)) * np.exp(-tt / dec)
N = int(SR * (TOTAL + 1)); au = np.zeros(N); bed_ = np.zeros(N)
def add(buf, sig, t, g=1.0):
    i = int(t * SR); n = min(len(sig), len(buf) - i)
    if n > 0: buf[i:i + n] += sig[:n] * g
tt = np.arange(N) / SR
# drone bed: low beating tones + dark wind
drone = (np.sin(2 * np.pi * 55 * tt) + 0.7 * np.sin(2 * np.pi * 55.7 * tt) + 0.35 * np.sin(2 * np.pi * 82.4 * tt + np.sin(tt * 0.3) * 2)) * 0.06
wind = lowpass(rng.standard_normal(N), 0.01) * (0.6 + 0.4 * np.sin(tt * 0.21)) * 0.5
bed_ += drone + wind
def scratch(dur=0.5):
    n = int(dur * SR); x = rng.standard_normal(n); x = x - lowpass(x, 0.3)
    mod = (np.sin(2 * np.pi * 23 * np.arange(n) / SR) > 0.2).astype(float)
    return x * mod * np.sin(np.pi * np.linspace(0, 1, n)) * 0.5
def buzz(dur=0.2):
    n = int(dur * SR); t_ = np.arange(n) / SR
    return (np.sign(np.sin(2 * np.pi * 120 * t_)) * 0.3 + rng.standard_normal(n) * 0.4) * (rng.random(n) > 0.5) * 0.5
def pop():
    n = int(0.12 * SR); return rng.standard_normal(n) * env(n, 0.0005, 0.015) * 1.5
def click():
    n = int(0.03 * SR); return rng.standard_normal(n) * env(n, 0.0003, 0.004) * 1.2
def stinger(dur=2.5):
    n = int(dur * SR); t_ = np.arange(n) / SR; s = np.zeros(n)
    for f in (110, 116.5, 155.6, 233, 246.9, 311): s += np.sin(2 * np.pi * f * t_ + rng.random() * 6)
    return s / 6 * np.minimum(1, t_ / 0.05) * np.exp(-t_ / 1.2) * 1.2 + rng.standard_normal(n) * env(n, 0.001, 0.15) * 0.4
def heartbeat(n_beats, bpm):
    out = np.zeros(int(SR * n_beats * 60 / bpm) + SR)
    for b in range(n_beats):
        for off, g in ((0, 1.0), (0.18, 0.7)):
            m = int(0.15 * SR); t_ = np.arange(m) / SR
            s = np.sin(2 * np.pi * (60 * np.exp(-t_ * 8) + 35) * t_) * env(m, 0.003, 0.05) * g
            i = int((b * 60 / bpm + off) * SR); out[i:i + m] += s
    return out
def breath(dur=1.6):
    n = int(dur * SR); x = rng.standard_normal(n); x = lowpass(x, 0.15) - lowpass(x, 0.02)
    return x * np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5 * 1.2

def step_snd():
    n = int(0.09 * SR); return lowpass(rng.standard_normal(n), 0.06) * env(n, 0.003, 0.02) * 1.6
def creak():
    n = int(0.5 * SR); t_ = np.arange(n) / SR; f = 180 + 60 * np.sin(t_ * 9)
    return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * (rng.random(n) > 0.6) * np.sin(np.pi * t_ / 0.5) * 0.3
for kind, sg, t0, d in TL:
    if kind == "scene":
        sc_ = sg["scene"]
        walks = {"note": [(0.3, 0.33), (0.4, 0.5)], "scratch": [(0.62, 0.84)], "pop": [(0.3, 0.45)], "relief": [(0.75, 1.0)]}.get(sc_, [])
        for a_, b_ in walks:
            tt_ = a_ * d
            while tt_ < b_ * d: add(au, step_snd(), t0 + tt_, 0.45); tt_ += 0.55
        if sc_ in ("scratch",): add(au, creak(), t0 + 0.4 * d, 0.25)
        if sc_ == "note": add(au, creak(), t0 + 0.05, 0.3); add(au, step_snd(), t0 + 0.365 * d, 0.8)
        if sc_ == "scratch": add(au, stinger(2.0), t0 + 0.82 * d, 0.4)
for kind, sg, t0, d in TL:
    if kind == "intro": add(au, stinger(3.0), t0 + 0.3, 0.5)
    elif kind == "card": add(au, buzz(0.15), t0, 0.15); add(au, heartbeat(1, 60), t0 + 0.2, 0.6)
    elif kind == "scene":
        add(au, sg["audio"], t0 + sg["lead"], 1.0)
        sc_ = sg["scene"]
        if sc_ == "scratch":
            for k in range(6): add(au, scratch(0.9), t0 + d * 0.28 + k * 1.1, 0.25)
        if sc_ in ("corner", "closer"):
            for x in np.arange(0, d, 1 / FPS):
                pass
            # buzz at flicker onsets
            if sc_ == "corner":
                for p in (0.30, 0.50): add(au, buzz(0.25), t0 + d * p, 0.3)
                add(au, stinger(2.0), t0 + d * 0.52, 0.35)
            else:
                for p in (0.24, 0.61): add(au, buzz(0.2), t0 + d * p, 0.3)
                add(au, stinger(2.0), t0 + d * 0.62, 0.4)
        if sc_ == "awake": add(au, heartbeat(int(d * 1.3), 78), t0, 0.5)
        if sc_ == "pop": add(au, pop(), t0 + d * 0.22, 0.9); add(au, heartbeat(int(d * 1.6), 100), t0 + d * 0.3, 0.55)
        if sc_ == "relief": add(au, click(), t0 + 0.05, 0.9)
        if sc_ == "behind": add(au, breath(1.8), t0 + d * 0.45, 0.35); add(au, stinger(3.0), t0 + d * 0.6, 0.3)
        if sc_ == "whisper": add(au, click(), t0 + d - 1.2, 1.0); add(au, stinger(3.5), t0 + d - 1.15, 0.6)
    else: add(au, stinger(3.0), t0 + 0.2, 0.25)
# duck the bed under voice
vmask = np.zeros(N)
for kind, sg, t0, d in TL:
    if kind == "scene":
        i0 = int((t0 + sg["lead"]) * SR); i1 = int((t0 + sg["lead"] + sg["vdur"]) * SR); vmask[i0:i1] = 1
vmask = lowpass(vmask, 0.0005)
mix = au + bed_ * (1 - 0.45 * vmask)
mix = mix[: int(SR * TOTAL)]; m = int(0.6 * SR); mix[-m:] *= np.linspace(1, 0, m)
mix = mix / np.max(np.abs(mix)) * 0.9
wav = os.path.join(HERE, "mix.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                       "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for i in range(int(TOTAL * FPS)): ff.stdin.write(bytes(render(i / FPS).get_data()))
ff.stdin.close(); ff.wait(); print("done", OUT, round(TOTAL, 1))
