"""Episode 006: Turn Left (night drive, GPS)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("IN 200 METRES,", "TURN LEFT")
END = ("Would YOU have", "turned left?")
SEGS = [
    dict(id="s1", scene="drive", text="I was driving home late, on a forest road I'd never taken before. My phone said it was a shortcut. Twenty minutes faster."),
    dict(id="s2", card="11:52 PM", scene="gps1", text="Then the GPS said, in two hundred metres, turn left. But there was no road on the left. Just trees. So I kept going."),
    dict(id="s3", card="12:13 AM", scene="gps2", text="Ten minutes later, it said it again. Turn left. And then, in a voice that didn't sound like the GPS at all, it said, please. Turn left."),
    dict(id="s4", scene="off", text="I turned the phone off. The screen went black. But the voice kept talking. Why won't you turn left?"),
    dict(id="s5", card="12:31 AM", scene="road", fade_out=False, text="Then I saw someone. Standing in the middle of the road. In my headlights. I slammed on the brakes."),
    dict(id="s6", scene="empty", fade_in=False, fade_out=False, text="The car skidded to a stop. When I looked up, the road was empty. Nobody there. I let out a breath, and glanced at the mirror."),
    dict(id="s7", scene="mirror", fade_in=False, fade_out=False, text="Someone was sitting in the back seat. Long arms. Head bent against the roof. Leaning slowly forward, between the seats."),
    dict(id="s8", scene="whisper", fade_in=False, fade_out=False, lead=0.8, tail=2.4, voice=THING, text="You should have turned left."),
]

ROAD_Y = 1360

def road_world(ctx, P, lt):
    scroll = P.get("scroll", 0.0)
    g = cairo.LinearGradient(0, 200, 0, ROAD_Y); g.add_color_stop_rgb(0, 0.01, 0.015, 0.04); g.add_color_stop_rgb(1, 0.05, 0.06, 0.1)
    ctx.set_source(g); ctx.paint()
    for i in range(70):
        ctx.set_source_rgba(1, 1, 1, 0.5); ctx.arc((i * 137) % 1800 - 400, 250 + (i * 71) % 450, 1.3, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgba(0.95, 0.95, 1, 0.9); ctx.arc(1150, 640, 34, 0, 2 * math.pi); ctx.fill()
    for layer, (spd, col, h0) in enumerate(((0.25, 0.025, 380), (1.0, 0.012, 520))):
        ctx.set_source_rgb(col, col * 1.2, col * 1.1)
        for k in range(-3, 16):
            x = ((k * 160 - scroll * spd) % 2400) - 600; h = h0 + (k * 37 % 5) * 40
            ctx.move_to(x - 70, ROAD_Y - 20); ctx.line_to(x, ROAD_Y - 20 - h); ctx.line_to(x + 70, ROAD_Y - 20); ctx.fill()
            ctx.rectangle(x - 8, ROAD_Y - 40, 16, 30); ctx.fill()
    ctx.set_source_rgb(0.06, 0.06, 0.07); ctx.rectangle(-600, ROAD_Y - 20, 2400, 400); ctx.fill()
    ctx.set_source_rgba(0.9, 0.85, 0.5, 0.6)
    for k in range(-2, 14): ctx.rectangle(((k * 220 - scroll * 1.6) % 2640) - 600, ROAD_Y + 60, 110, 8); ctx.fill()

def car_side(ctx, P, lt, x=520):
    y = ROAD_Y + 20; bob = 2 * math.sin(lt * 23) if P.get("moving", True) else 0
    if P.get("beams", True):
        g = cairo.LinearGradient(x + 230, 0, x + 900, 0); g.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.45); g.add_color_stop_rgba(1, 1, 0.95, 0.7, 0)
        ctx.move_to(x + 220, y - 90); ctx.line_to(x + 1000, y - 260); ctx.line_to(x + 1000, y + 60); ctx.close_path(); ctx.set_source(g); ctx.fill()
    ctx.save(); ctx.translate(0, bob)
    ctx.set_source_rgb(0.25, 0.08, 0.07)
    ctx.move_to(x - 250, y - 40); ctx.line_to(x - 240, y - 120); ctx.line_to(x - 120, y - 135); ctx.line_to(x - 60, y - 220); ctx.line_to(x + 90, y - 220)
    ctx.line_to(x + 150, y - 135); ctx.line_to(x + 240, y - 120); ctx.line_to(x + 250, y - 40); ctx.close_path(); ctx.fill()
    ctx.set_source_rgba(0.35, 0.45, 0.6, 0.7)
    ctx.move_to(x - 105, y - 135); ctx.line_to(x - 55, y - 205); ctx.line_to(x + 10, y - 205); ctx.line_to(x + 10, y - 135); ctx.close_path(); ctx.fill()
    ctx.move_to(x + 25, y - 135); ctx.line_to(x + 25, y - 205); ctx.line_to(x + 85, y - 205); ctx.line_to(x + 130, y - 135); ctx.close_path(); ctx.fill()
    ctx.set_source_rgba(1, 0.95, 0.7, 1); ctx.arc(x + 240, y - 85, 10, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgba(1, 0.15, 0.1, 0.9 if P.get("brake") else 0.4); ctx.rectangle(x - 252, y - 110, 10, 26); ctx.fill()
    ctx.restore()
    rot = lt * (14 if P.get("moving", True) else 0)
    for wx in (x - 150, x + 150):
        ctx.set_source_rgb(0.03, 0.03, 0.03); ctx.arc(wx, y - 30, 44, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.4, 0.4, 0.42); ctx.arc(wx, y - 30, 18, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.1, 0.1, 0.1); ctx.set_line_width(4)
        for a in range(3): ctx.move_to(wx, y - 30); ctx.line_to(wx + math.cos(rot + a * 2.1) * 18, y - 30 + math.sin(rot + a * 2.1) * 18); ctx.stroke()

# ---- interior cutaway ----
def inside_world(ctx, P, lt):
    scroll = P.get("scroll", 0.0)
    ctx.set_source_rgb(0.015, 0.018, 0.03); ctx.paint()
    # windows with passing trees
    ctx.save()
    ctx.move_to(120, 1060); ctx.line_to(260, 780); ctx.line_to(1050, 780); ctx.line_to(1180, 1060); ctx.close_path(); ctx.clip()
    ctx.set_source_rgb(0.04, 0.05, 0.09); ctx.paint()
    ctx.set_source_rgba(0.9, 0.9, 1, 0.8); ctx.arc(900, 860, 22, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(0.01, 0.012, 0.015)
    for k in range(-2, 14):
        x = ((k * 150 - scroll * 2.2) % 2100) - 400
        ctx.move_to(x - 60, 1080); ctx.line_to(x, 820 + (k % 3) * 30); ctx.line_to(x + 60, 1080); ctx.fill()
    ctx.restore()
    # body, roof, pillars
    ctx.set_source_rgb(0.12, 0.05, 0.05); ctx.set_line_width(26); ctx.move_to(120, 1060); ctx.line_to(260, 780); ctx.line_to(1050, 780); ctx.line_to(1180, 1060); ctx.stroke()
    ctx.set_line_width(22); ctx.move_to(640, 780); ctx.line_to(640, 1060); ctx.stroke()
    ctx.set_source_rgb(0.1, 0.05, 0.05); ctx.rectangle(-200, 1060, 1700, 600); ctx.fill()
    # rear seat (left) and front seat (right)
    for sx, w in ((260, 260), (720, 220)):
        ctx.set_source_rgb(0.16, 0.14, 0.13); rr(ctx, sx, 1205, w, 70, 20); ctx.fill()
        rr(ctx, sx - 40, 900, 70, 360, 26); ctx.fill()
    # dashboard + wheel + phone
    ctx.set_source_rgb(0.08, 0.08, 0.09); ctx.move_to(1030, 1030); ctx.line_to(1250, 1000); ctx.line_to(1250, 1200); ctx.line_to(1030, 1200); ctx.close_path(); ctx.fill()
    gl = P.get("phone_on", 1.0)
    ctx.set_source_rgb(0.05, 0.05, 0.06); rr(ctx, 1080, 950, 70, 120, 10); ctx.fill()
    ctx.set_source_rgba(0.3, 0.6, 1.0, 0.85 * gl); rr(ctx, 1086, 958, 58, 104, 6); ctx.fill()
    if gl > 0:
        g = cairo.RadialGradient(1115, 1010, 5, 1115, 1010, 320); g.add_color_stop_rgba(0, 0.3, 0.6, 1, 0.25 * gl); g.add_color_stop_rgba(1, 0.3, 0.6, 1, 0)
        ctx.set_source(g); ctx.paint()
    # rear view mirror
    ctx.set_source_rgb(0.1, 0.1, 0.11); rr(ctx, 860, 800, 110, 40, 10); ctx.fill()
    ctx.set_source_rgba(0.4, 0.45, 0.55, 0.8); rr(ctx, 866, 806, 98, 28, 7); ctx.fill()

def wheel(ctx, x=990, y=1060, turn=0.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(0.35, 1.0); ctx.rotate(turn)
    ctx.set_source_rgb(0.05, 0.05, 0.05); ctx.set_line_width(22); ctx.arc(0, 0, 95, 0, 2 * math.pi); ctx.stroke()
    ctx.set_line_width(14); ctx.move_to(-95, 0); ctx.line_to(95, 0); ctx.stroke(); ctx.restore()

def draw_world(ctx, P, light, lt, sg, d):
    if P.get("set") == "road":
        road_world(ctx, P, lt)
        if P["cr"]: draw_creature(ctx, P, lt)
        car_side(ctx, P, lt, P.get("carx", 520))
        return
    inside_world(ctx, P, lt)
    if P["cr"]:
        ctx.save(); ctx.rectangle(140, 795, 1040, 600); ctx.clip(); draw_creature(ctx, P, lt); ctx.restore()
    if P["mn"]: man(ctx, P["mn"], 0.45 + 0.3 * P.get("phone_on", 1.0))
    wheel(ctx, turn=P.get("turn", 0.0))

def phone_overlay(alpha, msg, red=False, off=False):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        X, Y, Wd, Ht = 300, 360, 480, 840
        ctx.set_source_rgba(0.04, 0.04, 0.05, a); rr(ctx, X - 20, Y - 20, Wd + 40, Ht + 40, 50); ctx.fill()
        if off:
            ctx.set_source_rgba(0, 0, 0, a); rr(ctx, X, Y, Wd, Ht, 36); ctx.fill()
            if msg: text(ctx, msg, 40, X + Wd / 2, Y + Ht / 2, (1, 0.3, 0.25), a * (0.5 + 0.5 * math.sin(t * 6)))
            return
        ctx.set_source_rgba(0.88, 0.9, 0.85, a); rr(ctx, X, Y, Wd, Ht, 36); ctx.fill()
        ctx.set_source_rgba(0.55, 0.75, 0.55, a); ctx.rectangle(X + 30, Y + 220, Wd - 60, Ht - 300); ctx.fill()
        ctx.set_source_rgba(0.95, 0.95, 0.95, a); ctx.set_line_width(30); ctx.move_to(X + Wd / 2, Y + Ht - 80); ctx.line_to(X + Wd / 2, Y + 240); ctx.stroke()
        ctx.set_source_rgba(0.25, 0.5, 1, a); ctx.arc(X + Wd / 2, Y + Ht - 200, 18, 0, 2 * math.pi); ctx.fill()
        col = (0.85, 0.1, 0.08) if red else (0.15, 0.5, 0.25)
        ctx.set_source_rgba(*col, a); rr(ctx, X + 20, Y + 30, Wd - 40, 160, 20); ctx.fill()
        ctx.save(); ctx.translate(X + 90, Y + 110); ctx.set_source_rgba(1, 1, 1, a)
        ctx.move_to(30, -35); ctx.line_to(-25, 0); ctx.line_to(30, 35); ctx.line_to(30, 15); ctx.line_to(5, 0); ctx.line_to(30, -15); ctx.close_path(); ctx.fill(); ctx.restore()
        text(ctx, msg, 46, X + Wd / 2 + 40, Y + 128, (1, 1, 1), a)
    return f

def mirror_overlay(alpha):
    def f(ctx, t):
        a = alpha(t)
        if a <= 0: return
        X, Y, Wd, Ht = 120, 560, 840, 300
        ctx.set_source_rgba(0.06, 0.06, 0.07, a); rr(ctx, X - 20, Y - 20, Wd + 40, Ht + 40, 60); ctx.fill()
        ctx.save(); rr(ctx, X, Y, Wd, Ht, 46); ctx.clip()
        ctx.set_source_rgba(0.07, 0.08, 0.12, a); ctx.paint()
        k = min(1.0, t / 3.0)
        ctx.push_group(); ctx.translate(X + Wd / 2, Y + 80 - 40 * k); ctx.scale(1.4 + 0.5 * k, 1.4 + 0.5 * k)
        creature_shape(ctx, 1.0, 0, 0.3, 0, 0, (0, 0, 0.005), 1.0, t, 1.0, 0.3 * k, False)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(a)
        ctx.set_source_rgba(0.6, 0.7, 0.9, 0.08 * a); ctx.paint()
        ctx.restore()
    return f

DRIVE = dict(STAND, tilt=0.08, lu=1.25, lf=1.55, ru=1.3, rf=1.6)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = dict(light=0.5)
    P["scroll"] = t * 600; P["mn"] = dict(mode="sit", x=760, facing=1, pose=DRIVE, eyes="open", t=t)
    if sc_ == "drive":
        if t < 0.55 * d:
            P["set"] = "road"; P["carx"] = lerp(-300, 520, seg(t, 0, 0.35 * d)); P["cam"] = kf(t, [(0, (1.2, 520, 1150)), (d * 0.55, (1.35, 560, 1150))])
        else:
            P["turn"] = 0.1 * math.sin(t * 0.8); P["cam"] = kf(t, [(0.55 * d, (1.4, 760, 1050)), (d, (1.6, 900, 1030))])
    elif sc_ == "gps1":
        P["mn"]["eyes"] = "open"; P["mn"]["pupil"] = 1 if t < 0.5 * d else -1
        P["overlay"] = phone_overlay(lambda tt: seg(tt, 0.05 * d, 0.15 * d) * (1 - seg(tt, 0.45 * d, 0.52 * d)), "Turn left")
        if t > 0.5 * d:
            P["set"] = "road"; P["cam"] = (1.35, 640, 1150)
        else: P["cam"] = (1.6, 900, 1030)
    elif sc_ == "gps2":
        P["mn"].update(eyes="wide", pupil=1, shake=1.5)
        P["overlay"] = phone_overlay(lambda tt: seg(tt, 0.05 * d, 0.12 * d), "Turn left" if t < 0.5 * d else "Please.", red=t > 0.5 * d)
        P["cam"] = kf(t, [(0, (1.5, 880, 1030)), (d, (1.8, 920, 1010))])
    elif sc_ == "off":
        P["phone_on"] = 1.0 - seg(t, 0.15 * d, 0.2 * d)
        reach = math.sin(math.pi * seg(t, 0.05 * d, 0.25 * d))
        P["mn"].update(eyes="wide", pupil=1, mouth="o" if t > 0.45 * d else None, shake=2.5, pose=bpose(DRIVE, dict(DRIVE, ru=1.6, rf=1.4, tilt=0.2), reach))
        P["overlay"] = phone_overlay(lambda tt: seg(tt, 0.4 * d, 0.48 * d), "why won't you turn left?" if t > 0.45 * d else "", off=True)
        P["cam"] = kf(t, [(0, (1.6, 950, 1030)), (d, (1.8, 960, 1000))])
    elif sc_ == "road":
        P["set"] = "road"; stop = seg(t, 0.6 * d, 0.85 * d)
        P["scroll"] = 600 * (t - (t - 0.6 * d) * stop) if t > 0.6 * d else t * 600
        P["moving"] = stop < 1; P["brake"] = t > 0.6 * d
        P["cr"] = dict(kind="stand", x=lerp(1500, 1120, seg(t, 0.3 * d, 0.6 * d)) - (0 if stop > 0 else 0), top=ROAD_Y - 770, scale=1.0, eyes=1.0, headtilt=0.2)
        P["shake"] = 10 if 0.6 * d < t < 0.85 * d else 0
        P["cam"] = kf(t, [(0, (1.25, 650, 1130)), (0.55 * d, (1.3, 900, 1100)), (d, (1.45, 900, 1100))])
    elif sc_ == "empty":
        P["scroll"] = 0.0; P["phone_on"] = 0.0
        if t < 0.5 * d:
            P["set"] = "road"; P["moving"] = False; P["brake"] = True; P["cam"] = kf(t, [(0, (1.45, 900, 1100)), (0.5 * d, (1.3, 760, 1100))])
        else:
            P["mn"].update(eyes="open" if t < 0.75 * d else "wide", pupil=1 if t < 0.8 * d else -1, pose=dict(DRIVE, tilt=-0.05))
            P["cam"] = kf(t, [(0.5 * d, (1.5, 820, 1030)), (d, (1.9, 900, 950))])
    elif sc_ == "mirror":
        P["scroll"] = 0.0; P["phone_on"] = 0.0
        P["mn"].update(eyes="wide", pupil=-1, mouth="o", shake=3, pose=dict(DRIVE, tilt=-0.1))
        P["overlay"] = mirror_overlay(lambda tt: seg(tt, 0.0, 0.1 * d) * (1 - seg(tt, 0.55 * d, 0.62 * d)))
        if t > 0.55 * d:
            k = seg(t, 0.55 * d, d)
            P["cr"] = dict(kind="stand", x=lerp(380, 540, k), top=lerp(840, 810, k), scale=0.56, lean=0.35 * k + 0.15, headtilt=0.8, reach=0.6 * k, eyes=1.0)
        P["cam"] = kf(t, [(0, (1.6, 860, 1000)), (0.55 * d, (1.6, 860, 1000)), (0.65 * d, (1.3, 640, 1040)), (d, (1.5, 640, 1000))])
    elif sc_ == "whisper":
        P["scroll"] = 0.0; P["phone_on"] = 0.0
        P["mn"].update(eyes="wide", pupil=-1, mouth="o", shake=4, pose=dict(DRIVE, tilt=-0.15))
        k = seg(t, 0, d - 1.8)
        P["cr"] = dict(kind="stand", x=lerp(540, 650, k), top=810, scale=0.56, lean=0.5 + 0.15 * k, headtilt=0.85, reach=0.6, mouth=0.6, eyes=1.0)
        P["black"] = t > d - 1.5
        P["cam"] = kf(t, [(0, (1.5, 660, 1000)), (d, (2.0, 760, 940))])
    return P

def engine_snd(A, dur, on=1.0):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 48 * tt) * 0.5 + np.sign(np.sin(2 * np.pi * 24 * tt)) * 0.15 + A.lowpass(A.rng.standard_normal(n), 0.02) * 0.4) * 0.12 * on
def gps_chime(A):
    n = int(0.6 * A.SR); tt = np.arange(n) / A.SR
    return (np.sin(2 * np.pi * 880 * tt) * (tt < 0.25) + np.sin(2 * np.pi * 660 * tt) * (tt >= 0.25)) * np.exp(-((tt % 0.25) * 8)) * 0.3
def screech(A, dur=1.2):
    n = int(dur * A.SR); tt = np.arange(n) / A.SR; f = 1800 - 600 * tt / dur
    return (np.sin(2 * np.pi * np.cumsum(f) / A.SR) * 0.5 + A.rng.standard_normal(n) * 0.4) * np.sin(np.pi * tt / dur) * 0.5

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    if sc_ in ("drive", "gps1", "gps2", "off"): add(engine_snd(A, d), t0, 1.0)
    if sc_ == "road":
        add(engine_snd(A, 0.6 * d), t0, 1.0); add(screech(A, 0.25 * d), t0 + 0.6 * d, 0.6); add(A.stinger(2.5), t0 + 0.6 * d, 0.45)
    if sc_ in ("gps1", "gps2"): add(gps_chime(A), t0 + 0.05 * d, 0.6)
    if sc_ == "gps2": add(A.stinger(2.5), t0 + 0.5 * d, 0.35)
    if sc_ == "off": add(A.click(), t0 + 0.17 * d, 0.7); add(A.stinger(2.5), t0 + 0.45 * d, 0.4)
    if sc_ == "empty": add(A.heartbeat(int(d * 1.6), 110), t0, 0.5)
    if sc_ == "mirror": add(A.stinger(3.0), t0 + 0.05 * d, 0.55); add(A.breath(1.8), t0 + 0.6 * d, 0.35)
    if sc_ == "whisper": add(A.breath(1.5), t0 + 0.2, 0.4); add(A.click(), t0 + d - 1.5, 1.0); add(A.stinger(3.5), t0 + d - 1.45, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
