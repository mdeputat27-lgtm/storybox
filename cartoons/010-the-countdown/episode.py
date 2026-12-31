"""Episode 010: The Countdown (New Year's Eve party)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("NEVER COUNT DOWN", "IN THE DARK")
END = ("Who would YOU", "spend midnight with?")
SEGS = [
    dict(id="s1", scene="party", text="New Year's Eve. My best friend Sam was having a party. The flat was packed. Music, balloons, fairy lights. Everyone was dancing."),
    dict(id="s2", card="11:59 PM", scene="count", fade_out=False, text="One minute to midnight, we all started counting down together. Ten. Nine. Eight. Three. Two. One."),
    dict(id="s3", scene="dark", fade_in=False, fade_out=False, text="And at exactly midnight, the power went out. Total darkness. The only light came from the fireworks outside, flashing through the window."),
    dict(id="s4", scene="flash", fade_in=False, fade_out=False, text="Flash. Everyone was standing perfectly still. Flash. Someone very tall was standing in the corner. Flash. It was right beside me."),
    dict(id="s5", scene="back", fade_in=False, text="Then the lights came back on. Everyone cheered and hugged. Nothing in the corner. I laughed at myself, and checked my phone."),
    dict(id="s6", scene="msg", fade_out=False, text="There was a message from Sam. Sent at eight o'clock. So sorry, I'm really sick. Party's cancelled. Nobody's coming tonight."),
    dict(id="s7", scene="turn", fade_in=False, fade_out=False, text="I looked up slowly. The music had stopped. Every single person in the room had turned to look at me. And they were all smiling."),
    dict(id="s8", scene="hny", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="Happy new year."),
]

GUESTS = [(-120, 1), (120, -1), (330, 1), (900, -1), (1120, 1), (1340, -1)]   # (x, facing)
ME = 620

def room(ctx, P, lt):
    L = P.get("lights", 1.0)
    ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.paint()
    c = 0.08 + 0.42 * L
    ctx.set_source_rgb(c * 0.6, c * 0.55, c * 0.85); ctx.rectangle(-700, 380, 2700, FLOOR - 380); ctx.fill()
    # window with city + fireworks
    ctx.set_source_rgb(0.02, 0.02, 0.07); rr(ctx, 420, 520, 440, 400, 8); ctx.fill()
    ctx.save(); rr(ctx, 420, 520, 440, 400, 8); ctx.clip()
    for i in range(9):
        ctx.set_source_rgb(0.05, 0.05, 0.09); h = 90 + (i * 53) % 140; ctx.rectangle(420 + i * 52, 920 - h, 48, h); ctx.fill()
        for j in range(3):
            if (i + j) % 2: ctx.set_source_rgb(0.9, 0.8, 0.4); ctx.rectangle(430 + i * 52, 930 - h + j * 30, 8, 10); ctx.fill()
    for fw in P.get("fireworks", []):
        fx, fy, ph, col = fw
        for k in range(14):
            a = k * 2 * math.pi / 14; r = 20 + 80 * ph
            ctx.set_source_rgba(*col, 1 - ph); ctx.arc(fx + math.cos(a) * r, fy + math.sin(a) * r + 20 * ph * ph, 4, 0, 2 * math.pi); ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.85 * L + 0.1, 0.85 * L + 0.1, 0.9 * L + 0.1); ctx.set_line_width(14); rr(ctx, 420, 520, 440, 400, 8); ctx.stroke()
    # fairy lights garland
    for i in range(40):
        x = -600 + i * 65; y = 450 + 40 * math.sin(i * 0.5)
        on = L * (0.6 + 0.4 * math.sin(lt * 4 + i))
        col = [(1, 0.3, 0.3), (0.3, 1, 0.4), (0.4, 0.6, 1), (1, 0.85, 0.3)][i % 4]
        ctx.set_source_rgba(*col, 0.25 + 0.75 * on); ctx.arc(x, y, 8, 0, 2 * math.pi); ctx.fill()
    # balloons bobbing
    for i, (bx, col) in enumerate(((-350, (0.9, 0.2, 0.3)), (-260, (0.95, 0.8, 0.2)), (1500, (0.3, 0.5, 0.95)), (1600, (0.9, 0.3, 0.8)))):
        by = 650 + 18 * math.sin(lt * 1.3 + i)
        ctx.set_source_rgb(*[v * (0.25 + 0.75 * L) for v in col]); ctx.save(); ctx.translate(bx, by); ctx.scale(1, 1.2); ctx.arc(0, 0, 55, 0, 2 * math.pi); ctx.fill(); ctx.restore()
        ctx.set_source_rgba(0.8, 0.8, 0.8, 0.5); ctx.set_line_width(2); ctx.move_to(bx, by + 66); ctx.line_to(bx + 10 * math.sin(lt + i), by + 300); ctx.stroke()
    # big clock
    ctx.set_source_rgb(0.95 * L + 0.05, 0.95 * L + 0.05, 0.92 * L + 0.05); ctx.arc(1050, 640, 80, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(0.1, 0.1, 0.1); ctx.set_line_width(8); ctx.arc(1050, 640, 80, 0, 2 * math.pi); ctx.stroke()
    mins = P.get("clockmin", 59.0)
    for ang, ln, w in ((-math.pi / 2 + (11 + mins / 60) / 12 * 2 * math.pi, 45, 8), (-math.pi / 2 + mins / 60 * 2 * math.pi, 65, 5)):
        ctx.set_line_width(w); ctx.move_to(1050, 640); ctx.line_to(1050 + math.cos(ang) * ln, 640 + math.sin(ang) * ln); ctx.stroke()
    # floor
    ctx.set_source_rgb(0.15 * L + 0.03, 0.1 * L + 0.02, 0.08 * L + 0.02); ctx.rectangle(-700, FLOOR, 2700, 600); ctx.fill()
    # confetti
    for i in range(P.get("confetti", 0)):
        x = (i * 97) % 2000 - 500; y = 300 + ((i * 53 + lt * 200) % 1100)
        ctx.set_source_rgb(*[(1, 0.3, 0.3), (0.3, 1, 0.4), (0.4, 0.6, 1), (1, 0.85, 0.3)][i % 4]); ctx.rectangle(x, y, 10, 6); ctx.fill()

def guest(ctx, x, f, t, P, i):
    L = P.get("lights", 1.0)
    mode = P.get("gmode", "dance")
    lift = 0
    if mode == "dance":
        ph = t * 4 + i * 1.3
        pose = dict(STAND, tilt=0.15 * math.sin(ph), lu=-2.4 + 0.6 * math.sin(ph), lf=-2.6, ru=-2.3 + 0.6 * math.cos(ph), rf=-2.6, lt=0.2 * math.sin(ph), rt=-0.2 * math.sin(ph))
        lift = abs(math.sin(ph)) * 30
    elif mode == "jump":
        ph = t * 5 + i
        pose = dict(STAND, lu=-2.8, lf=-2.9, ru=-2.8, rf=-2.9); lift = abs(math.sin(ph)) * 70
    elif mode == "cheer":
        ph = t * 6 + i
        pose = dict(STAND, lu=-2.6 + 0.3 * math.sin(ph), lf=-2.8, ru=-2.6 + 0.3 * math.cos(ph), rf=-2.8); lift = abs(math.sin(ph)) * 40
    else:
        pose = STAND
    turn = P.get("gturn", None)
    fac = f if turn is None else (1 if x < ME else -1)
    st = dict(mode="stand", x=x, facing=fac, pose=pose, eyes="open", t=t, mouth="o" if mode == "jump" else None)
    ctx.save(); ctx.translate(0, -lift); man(ctx, st, 0.06 + 0.84 * L)
    if P.get("glow"):
        g = P["glow"]
        for ex in (13, 30):
            gx = x + ex * fac; gy = FLOOR - 378 - 5
            gr = cairo.RadialGradient(gx, gy, 1, gx, gy, 22); gr.add_color_stop_rgba(0, 1, 1, 0.9, g); gr.add_color_stop_rgba(1, 1, 0.8, 0.4, 0)
            ctx.set_source(gr); ctx.arc(gx, gy, 22, 0, 2 * math.pi); ctx.fill()
        if P.get("smile"):
            ctx.set_source_rgba(0.5, 0.0, 0.0, g); ctx.set_line_width(5); ctx.arc(x + 22 * fac, FLOOR - 378 + 8, 16, 0.15 * math.pi, 0.85 * math.pi); ctx.stroke()
    ctx.restore()

def draw_world(ctx, P, light, lt, sg, d):
    room(ctx, P, lt)
    if P["cr"]: draw_creature(ctx, P, lt)
    if P.get("guests", True):
        for i, (x, f) in enumerate(GUESTS): guest(ctx, x, f, lt, P, i)
    if P["mn"]: man(ctx, P["mn"], 0.1 + 0.8 * P.get("lights", 1.0))

def count_overlay(nums):
    def f(ctx, t):
        for (a, b, s) in nums:
            if a <= t < b:
                k = (t - a) / (b - a)
                text(ctx, s, 260 - 60 * k, 540, 760, (1, 0.95, 0.7), 1 - 0.6 * k)
    return f

def phone(alpha, d):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        X, Y, Wd, Ht = 270, 420, 540, 900
        ctx.set_source_rgba(0.05, 0.05, 0.06, a); rr(ctx, X - 20, Y - 20, Wd + 40, Ht + 40, 56); ctx.fill()
        ctx.set_source_rgba(0.96, 0.96, 0.97, a); rr(ctx, X, Y, Wd, Ht, 40); ctx.fill()
        text(ctx, "Sam", 44, X + Wd / 2, Y + 80, (0.1, 0.1, 0.1), a)
        text(ctx, "8:02 PM", 28, X + Wd / 2, Y + 130, (0.5, 0.5, 0.5), a)
        k = seg(t, 0.12 * d, 0.2 * d)
        ctx.set_source_rgba(0.88, 0.88, 0.9, a * k); rr(ctx, X + 30, Y + 180, 440, 270, 28); ctx.fill()
        for j, (s, col) in enumerate((("So sorry, I'm", (0.1, 0.1, 0.1)), ("really sick.", (0.1, 0.1, 0.1)), ("Party's cancelled.", (0.1, 0.1, 0.1)), ("Nobody's coming.", (0.8, 0.1, 0.1)))):
            text(ctx, s, 34, X + 250, Y + 235 + j * 55, col, a * k)
    return f

def fireworks_at(t, rate=1.0):
    out = []
    for k in range(6):
        p = (t * 0.8 * rate + k / 6) % 1
        out.append((470 + (k * 73) % 340, 600 + (k * 41) % 150, p, [(1, 0.4, 0.4), (0.4, 1, 0.5), (0.5, 0.7, 1), (1, 0.9, 0.4)][k % 4]))
    return out

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=1.0)
    me = dict(mode="stand", x=ME, facing=1, pose=STAND, eyes="open", t=t)
    if sc_ == "party":
        ph = t * 4
        me["pose"] = dict(STAND, lu=-2.3 + 0.5 * math.sin(ph), lf=-2.6, ru=-2.4 + 0.5 * math.cos(ph), rf=-2.6, tilt=0.12 * math.sin(ph))
        P["mn"] = me; P["clockmin"] = 50 + 9 * t / d; P["fireworks"] = fireworks_at(t, 0.4)
        P["cam"] = kf(t, [(0, (0.85, 620, 1000)), (0.5 * d, (0.95, 400, 1020)), (d, (0.95, 850, 1020))])
    elif sc_ == "count":
        P["gmode"] = "jump"; P["clockmin"] = 59 + t / d
        me["pose"] = dict(STAND, lu=-2.8, lf=-2.9, ru=-2.8, rf=-2.9); me["mouth"] = "o"; P["mn"] = me
        P["fireworks"] = fireworks_at(t, 0.6)
        segs = []
        for k, s in enumerate(["10", "9", "8"]): segs.append((0.25 * d + k * 0.12 * d, 0.25 * d + (k + 1) * 0.12 * d, s))
        for k, s in enumerate(["3", "2", "1"]): segs.append((0.7 * d + k * 0.1 * d, 0.7 * d + (k + 1) * 0.1 * d, s))
        P["overlay"] = count_overlay(segs)
        P["cam"] = kf(t, [(0, (0.95, 620, 1020)), (d, (1.2, 640, 1000))])
    elif sc_ == "dark":
        P["lights"] = 0.0; P["gmode"] = "still"; P["clockmin"] = 0
        fl = 0.0
        for a in (0.35, 0.6, 0.8):
            if a * d < t < a * d + 0.25: fl = 0.8
        P["lights"] = fl; P["fireworks"] = fireworks_at(t, 1.0)
        me.update(eyes="wide", pupil=math.sin(t * 2)); P["mn"] = me
        P["cam"] = kf(t, [(0, (1.2, 640, 1000)), (d, (1.0, 640, 1000))])
    elif sc_ == "flash":
        P["gmode"] = "still"; P["clockmin"] = 0; P["fireworks"] = fireworks_at(t, 1.0)
        flashes = [(0.08, 1400), (0.38, 1100), (0.7, 820)]
        P["lights"] = 0.0
        for a, cx in flashes:
            if a * d < t < a * d + 0.9:
                P["lights"] = 0.85; P["cr"] = dict(kind="stand", x=cx, top=FLOOR - 820, scale=1.0, eyes=1.0, headtilt=-0.2 if cx < 900 else 0.1, lean=-0.2 if cx < 900 else 0, mouth=0.5 if cx < 900 else 0)
        me.update(eyes="wide", pupil=1, shake=3, mouth="o"); P["mn"] = me
        P["shake"] = 5 if P["lights"] > 0 else 0
        P["cam"] = kf(t, [(0, (0.95, 900, 1000)), (0.4 * d, (1.0, 900, 1000)), (d, (1.3, 720, 980))])
    elif sc_ == "back":
        P["gmode"] = "cheer"; P["confetti"] = 120; P["clockmin"] = 0.5 + t / d; P["fireworks"] = fireworks_at(t, 0.6)
        me.update(eyes="open", pose=dict(STAND, ru=-1.0, rf=-1.6 if t > 0.75 * d else -0.4), mouth=None); P["mn"] = me
        P["cam"] = kf(t, [(0, (0.9, 620, 1000)), (0.7 * d, (1.0, 640, 1000)), (d, (1.5, 640, 980))])
    elif sc_ == "msg":
        P["gmode"] = "cheer" if t < 0.6 * d else "still"; P["confetti"] = 60; P["clockmin"] = 2
        me.update(eyes="wide", pupil=0.5, pose=dict(STAND, ru=-1.0, rf=-1.6), shake=1.5 if t > 0.5 * d else 0); P["mn"] = me
        P["overlay"] = phone(lambda tt: seg(tt, 0.05 * d, 0.12 * d), d)
        P["cam"] = (1.5, 640, 980)
    elif sc_ == "turn":
        P["gmode"] = "still"; P["clockmin"] = 3
        P["gturn"] = t > 0.35 * d; P["glow"] = seg(t, 0.55 * d, 0.75 * d); P["smile"] = t > 0.75 * d
        me.update(eyes="wide", pupil=math.sin(t * 3), shake=3, mouth="o", pose=dict(STAND, ru=-0.8, rf=-1.3)); P["mn"] = me
        P["cam"] = kf(t, [(0, (1.5, 640, 980)), (0.35 * d, (0.85, 620, 1000)), (d, (0.95, 620, 1000))])
    elif sc_ == "hny":
        P["gmode"] = "still"; P["gturn"] = True; P["glow"] = 1.0; P["smile"] = True; P["clockmin"] = 3; P["lights"] = 0.6
        P["cr"] = dict(kind="stand", x=lerp(980, 820, seg(t, 0, d - 2)), top=FLOOR - 830, scale=1.0, lean=-0.35, headtilt=-0.5, reach=0.6 * seg(t, 0, d - 2), mouth=0.6, eyes=1.0)
        me.update(eyes="wide", pupil=1, shake=5, mouth="o"); P["mn"] = me
        P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (1.1, 700, 980)), (d, (1.8, 700, 900))])
    return P

def party_music(A, dur, k=1.0):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR; out = np.zeros(n)
    beat = 0.5
    for j in range(int(dur / beat)):
        s = int(j * beat * A.SR); m = min(int(0.2 * A.SR), n - s); u = np.arange(m) / A.SR
        out[s:s + m] += np.sin(2 * np.pi * 60 * u * np.exp(-u * 8)) * np.exp(-u * 12) * 0.8
    bass = np.sin(2 * np.pi * np.array([55, 55, 73, 65])[(tt / 1.0).astype(int) % 4] * tt) * 0.25
    return A.lowpass(out + bass, 0.3) * k
def boom(A):
    n = int(1.0 * A.SR); tt = np.arange(n) / A.SR
    return (A.lowpass(A.rng.standard_normal(n), 0.05) * 2 + np.sin(2 * np.pi * 40 * tt)) * np.exp(-tt * 4) * 0.5
def crowd(A, dur):
    n = int(dur * A.SR); return A.lowpass(A.rng.standard_normal(n), 0.08) * 0.8 * (0.7 + 0.3 * np.sin(np.arange(n) / A.SR * 2))
def buzz_phone(A):
    n = int(0.5 * A.SR); tt = np.arange(n) / A.SR; return np.sign(np.sin(2 * np.pi * 160 * tt)) * 0.2 * ((tt % 0.25) < 0.18)

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ == "party": add(party_music(A, d), t0, 0.5); add(crowd(A, d), t0, 0.3)
    if sc_ == "count": add(party_music(A, d, 0.6), t0, 0.5); add(crowd(A, d), t0, 0.4)
    if sc_ == "dark":
        add(A.click(), t0, 1.0); add(A.stinger(2.5), t0 + 0.05, 0.4)
        for a in (0.35, 0.6, 0.8): add(boom(A), t0 + a * d, 0.6)
    if sc_ == "flash":
        for a in (0.08, 0.38, 0.7): add(boom(A), t0 + a * d, 0.6); add(A.stinger(1.5), t0 + a * d, 0.35)
        add(A.heartbeat(int(d * 1.8), 120), t0, 0.4)
    if sc_ == "back": add(A.click(), t0, 0.6); add(party_music(A, d), t0 + 0.2, 0.5); add(crowd(A, d), t0, 0.6)
    if sc_ == "msg": add(party_music(A, 0.6 * d), t0, 0.4); add(buzz_phone(A), t0 + 0.08 * d, 0.6); add(A.stinger(2.5), t0 + 0.55 * d, 0.45)
    if sc_ == "turn": add(A.stinger(3.0), t0 + 0.36 * d, 0.5); add(A.breath(2.0), t0 + 0.6 * d, 0.35)
    if sc_ == "hny": add(A.breath(1.5), t0 + 0.2, 0.4); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
