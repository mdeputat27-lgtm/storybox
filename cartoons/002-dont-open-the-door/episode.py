"""Episode 002: Don't Open the Door."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine
import numpy as np

TITLE = ("DON'T OPEN", "THE DOOR")
END = ("Would YOU have", "opened the door?")
SEGS = [
    dict(id="s1", scene="rule", text="My grandma's cabin had one rule. If someone knocks after midnight... you don't open the door. Not for anyone."),
    dict(id="s2", card="NIGHT 1", scene="knock1", text="The first knock came at three thirty three. Three slow knocks. Knock. Knock. Knock. I didn't move. After a while, they stopped."),
    dict(id="s3", card="NIGHT 2", scene="voice", fade_out=False, text="The next night, the knocks came again. And then a voice. My mother's voice. Sweetheart, let me in. It's so cold out here."),
    dict(id="s4", scene="handle", fade_in=False, fade_out=False, text="I almost opened it. My hand was on the handle. Then I remembered. My mother lives three hundred miles away."),
    dict(id="s5", scene="phone", fade_in=False, fade_out=False, text="I called her. She picked up on the first ring, half asleep. She was at home. In bed."),
    dict(id="s6", scene="rattle", fade_in=False, text="And while she was talking... the knocking started again. Faster. Harder."),
    dict(id="s7", card="NIGHT 3", scene="barricade", fade_out=False, text="On the third night, I pushed the dresser against the door, and I waited. Three thirty three came. And went. No knocks. Nothing."),
    dict(id="s8", scene="closet", fade_in=False, fade_out=False, text="I finally smiled. Then I heard it. Three slow knocks. Knock. Knock. Knock. From inside the closet."),
    dict(id="s9", scene="inside", fade_in=False, fade_out=False, lead=0.8, tail=3.0, voice=THING, text="Thank you for letting me in."),
]

DOOR = (1110, 880, 200, 550)
WARD = (-60, 760, 190, 670)

def door(ctx, light, t, rattle=0.0, gap_light=0.0, shadow=False):
    x, y, w, h = DOOR; dx = rattle * math.sin(t * 70)
    c = (0.1 + 0.15 * light, 0.07 + 0.1 * light, 0.05 + 0.07 * light)
    ctx.set_source_rgb(0.02, 0.02, 0.03); ctx.rectangle(x - 12, y - 12, w + 24, h + 12); ctx.fill()
    ctx.set_source_rgb(*c); ctx.rectangle(x + dx, y, w, h); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.35); ctx.set_line_width(4)
    for yy in (y + 40, y + 300): ctx.rectangle(x + 30 + dx, yy, w - 60, 200); ctx.stroke()
    ctx.set_source_rgba(0.9, 0.75, 0.4, 0.7); ctx.arc(x + 30 + dx, y + 290, 9, 0, 2 * math.pi); ctx.fill()
    if gap_light > 0:
        ctx.set_source_rgba(1, 0.85, 0.6, gap_light); ctx.rectangle(x, y + h - 6, w, 6); ctx.fill()
        if shadow:
            for k in range(2):
                sx = x + 50 + 70 * k + 10 * math.sin(t * 2 + k)
                ctx.set_source_rgba(0, 0, 0, 0.95); ctx.rectangle(sx, y + h - 6, 34, 6); ctx.fill()

def wardrobe(ctx, light, t, open_=0.0, eyes=0.0):
    x, y, w, h = WARD; c = (0.13 + 0.2 * light, 0.09 + 0.13 * light, 0.06 + 0.08 * light)
    ctx.set_source_rgb(*c); ctx.rectangle(x, y, w, h); ctx.fill()
    ctx.set_source_rgb(0.01, 0.01, 0.02); ctx.rectangle(x + w / 2 - 2, y + 20, 4 + 70 * open_, h - 40); ctx.fill()
    if eyes > 0 and open_ > 0.2:
        for ex in (0, 22):
            g = cairo.RadialGradient(x + w / 2 + 20 + ex, y + 280, 1, x + w / 2 + 20 + ex, y + 280, 16)
            g.add_color_stop_rgba(0, 1, 1, 0.9, eyes); g.add_color_stop_rgba(1, 1, 0.9, 0.6, 0); ctx.set_source(g); ctx.arc(x + w / 2 + 20 + ex, y + 280, 16, 0, 2 * math.pi); ctx.fill()
    ctx.save(); ctx.translate(x + w / 2 + 2, 0); ctx.scale(1 - open_ * 0.5, 1); ctx.translate(-(x + w / 2 + 2), 0)
    ctx.set_source_rgb(*c); ctx.rectangle(x + w / 2 + 2, y + 20, w / 2 - 12, h - 40); ctx.fill(); ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.4); ctx.set_line_width(5); ctx.rectangle(x + 10, y + 20, w / 2 - 12, h - 40); ctx.stroke()
    ctx.set_source_rgba(0.9, 0.75, 0.4, 0.6); ctx.arc(x + w / 2 - 14, y + h / 2, 6, 0, 2 * math.pi); ctx.arc(x + w / 2 + 16 + 20 * open_, y + h / 2, 6, 0, 2 * math.pi); ctx.fill()

def dresser(ctx, light, x):
    c = (0.16 + 0.25 * light, 0.1 + 0.15 * light, 0.07 + 0.1 * light)
    ctx.set_source_rgb(*c); ctx.rectangle(x, 1170, 230, 260); ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.35); ctx.set_line_width(4)
    for k in range(3): ctx.rectangle(x + 15, 1185 + k * 80, 200, 66); ctx.stroke()

def draw_world(ctx, P, light, lt, sg, d):
    room(ctx, light, lt, 0.0, None)
    wall_clock(ctx, lt, P["clock"], max(light, 0.1))
    wardrobe(ctx, light, lt, P.get("w_open", 0.0), P.get("w_eyes", 0.0))
    draw_creature(ctx, P, lt)
    bed(ctx, light)
    if P["lie"]:
        lying(ctx, light, lt, P["lie"]["eyes"], P["lie"].get("pupil", 0.0)); blanket(ctx, light, P["rise"])
    else:
        if P["mn"] and P["mn"]["mode"] == "sit": man(ctx, P["mn"], light)
        blanket(ctx, light, flat=P["blanket"] == "flat", empty=P["blanket"] == "empty")
    lamp(ctx, light, lt)
    door(ctx, light, lt, P.get("rattle", 0.0), P.get("gap", 0.0), P.get("gapshadow", False))
    if P.get("dresser") is not None: dresser(ctx, light, P["dresser"])
    if P["extras"]: P["extras"](ctx, lt)
    if P["mn"] and P["mn"]["mode"] != "sit": man(ctx, P["mn"], max(light, 0.12))
    if P.get("phone"):
        hx, hy = P["phone"]
        g = cairo.RadialGradient(hx, hy, 2, hx, hy, 120); g.add_color_stop_rgba(0, 0.6, 0.8, 1, 0.5); g.add_color_stop_rgba(1, 0.6, 0.8, 1, 0)
        ctx.set_source(g); ctx.arc(hx, hy, 120, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.75, 0.9, 1); rr(ctx, hx - 10, hy - 22, 20, 40, 5); ctx.fill()

def knock_times(d, starts, n=3, gap=0.9):
    return [d * s + k * gap for s in starts for k in range(n)]

def rattle_at(lt, times, amp=4.0):
    for kt in times:
        if kt <= lt < kt + 0.18: return amp * (1 - (lt - kt) / 0.18)
    return 0.0

def clock333(ctx, lt):
    text(ctx, "3:33", 26, 480, 1215, (0.9, 0.2, 0.15), 0.6 + 0.4 * (math.sin(lt * 4) > 0))

SIT = dict(STAND, tilt=-0.03, lu=0.5, lf=1.0, ru=0.6, rf=1.1)

def plan(sg, lt, d):
    sc_ = sg["scene"]; t = lt; P = {}
    if sc_ == "rule":
        P["blanket"] = "flat"
        P["mn"] = dict(mode="sit", x=880, facing=1 if t > 0.45 * d else -1, pose=SIT, eyes="open", pupil=1, t=t)
        P["cam"] = kf(t, [(0, (1.3, 700, 1100)), (0.4 * d, (1.3, 760, 1100)), (0.7 * d, (1.6, 1100, 1120)), (d, (1.7, 1140, 1120))])
    elif sc_ == "knock1":
        kt = knock_times(d, [0.28]); P["rattle"] = rattle_at(t, kt); P["knocks"] = kt
        P["lie"] = dict(eyes="closed" if t < 0.25 * d else "wide", pupil=1 if t > 0.3 * d else 0)
        P["gap"] = 0.5; P["gapshadow"] = 0.25 * d < t < 0.75 * d; P["extras"] = clock333
        P["cam"] = kf(t, [(0, (1.3, 760, 1110)), (0.28 * d, (1.45, 900, 1130)), (0.6 * d, (1.45, 1000, 1150)), (d, (1.35, 800, 1110))])
    elif sc_ == "voice":
        kt = knock_times(d, [0.1]); P["rattle"] = rattle_at(t, kt); P["knocks"] = kt; P["gap"] = 0.5; P["gapshadow"] = True
        if t < 0.35 * d:
            P["blanket"] = "flat"; P["mn"] = dict(mode="sit", x=880, facing=1, pose=SIT, eyes="wide", pupil=1, t=t)
        else:
            P["blanket"] = "empty"; moving = 0.4 * d < t < 0.8 * d
            P["mn"] = dict(mode="walk" if moving else "stand", x=kf(t, [(0.35 * d, 860), (0.8 * d, 990)]), facing=1, pose=walkpose(t, 3, 0.25) if moving else STAND, eyes="open", pupil=1, t=t)
        P["cam"] = kf(t, [(0, (1.35, 860, 1110)), (d, (1.55, 1020, 1100))])
    elif sc_ == "handle":
        P["blanket"] = "empty"; P["gap"] = 0.5; P["gapshadow"] = True
        reach = seg(t, 0.05 * d, 0.3 * d) * (1 - seg(t, 0.6 * d, 0.75 * d))
        P["mn"] = dict(mode="stand", x=lerp(990, 1000, reach) - 60 * seg(t, 0.7 * d, 0.85 * d), facing=1,
                       pose=bpose(STAND, dict(STAND, tilt=0.12, ru=1.4, rf=1.5), reach), eyes="open" if t < 0.6 * d else "wide", pupil=1, mouth="o" if t > 0.62 * d else None, t=t,
                       shake=3 if t > 0.62 * d else 0)
        P["cam"] = kf(t, [(0, (1.6, 1060, 1110)), (0.3 * d, (2.0, 1100, 1080)), (0.6 * d, (2.0, 1100, 1080)), (d, (1.6, 1000, 1080))])
    elif sc_ == "phone":
        P["blanket"] = "empty"; P["gap"] = 0.5; P["gapshadow"] = True
        P["mn"] = dict(mode="stand", x=930, facing=1, pose=dict(STAND, ru=2.0, rf=3.6, tilt=-0.05), eyes="wide", pupil=-1, t=t, shake=1.5)
        P["phone"] = (930 + 36, 1036)
        P["cam"] = kf(t, [(0, (1.6, 980, 1080)), (d, (1.8, 960, 1040))])
    elif sc_ == "rattle":
        kt = [0.05 * d + k * 0.32 for k in range(int(0.9 * d / 0.32))]; P["rattle"] = rattle_at(t, kt, 7.0); P["knocks"] = kt
        P["blanket"] = "empty"; P["gap"] = 0.6; P["gapshadow"] = True; P["shake"] = 6 if t > 0.4 * d else 2
        P["mn"] = dict(mode="stand", x=lerp(930, 820, seg(t, 0.4 * d, 0.6 * d)), facing=1, pose=dict(STAND, ru=2.0, rf=3.6, tilt=-0.2, lu=1.4, lf=2.4), eyes="wide", pupil=1, mouth="o", t=t, shake=4)
        P["phone"] = (lerp(930, 820, seg(t, 0.4 * d, 0.6 * d)) + 36 - 0.2 * 200, 1036 + 10)
        P["cam"] = kf(t, [(0, (1.7, 980, 1080)), (d, (1.5, 1000, 1100))])
    elif sc_ == "barricade":
        push = seg(t, 0.05 * d, 0.35 * d)
        P["dresser"] = lerp(780, 1095, push); P["gap"] = 0.0; P["extras"] = clock333 if t > 0.45 * d else None
        if t < 0.38 * d:
            P["blanket"] = "empty"
            P["mn"] = dict(mode="walk", x=P["dresser"] - 60, facing=1, pose=walkpose(t, 2.5, 0.35, dict(STAND, tilt=0.35, ru=1.5, rf=1.6, lu=1.4, lf=1.5)), eyes="open", t=t)
        else:
            P["blanket"] = "flat"; P["mn"] = dict(mode="sit", x=880, facing=1, pose=SIT, eyes="wide", pupil=1 if (t % 3) < 1.5 else -1, t=t)
        P["clock"] = 1.0 if t < 0.45 * d else 12.0
        P["cam"] = kf(t, [(0, (1.4, 960, 1110)), (0.38 * d, (1.4, 980, 1110)), (0.5 * d, (1.3, 760, 1100)), (d, (1.35, 720, 1100))])
    elif sc_ == "closet":
        kt = knock_times(d, [0.42], gap=0.85); P["knocks"] = kt; P["dresser"] = 1095
        P["blanket"] = "flat"; turn = t > 0.5 * d
        P["mn"] = dict(mode="sit", x=880, facing=-1 if turn else 1, pose=SIT, eyes="open" if t < 0.35 * d else "wide", pupil=1, mouth="o" if turn else None, t=t, shake=3 if turn else 0)
        P["w_open"] = 0.04 * any(k <= t < k + 0.15 for k in kt) + 0.3 * seg(t, 0.85 * d, d)
        P["cam"] = kf(t, [(0, (1.35, 800, 1100)), (0.45 * d, (1.35, 760, 1100)), (0.6 * d, (1.6, 250, 1060)), (d, (1.9, 120, 1020))])
        P["shake"] = 4 if 0.42 * d < t < 0.42 * d + 2.6 else 0
    elif sc_ == "inside":
        P["dresser"] = 1095; P["blanket"] = "flat"
        P["mn"] = dict(mode="sit", x=880, facing=-1, pose=dict(SIT, tilt=-0.2), eyes="wide", pupil=1, mouth="o", t=t, shake=3)
        P["w_open"] = 0.3 + 0.7 * seg(t, 0.2 * d, d - 1.4); P["w_eyes"] = 1.0
        k = seg(t, 0.1 * d, d - 1.4)
        if k > 0: P["cr"] = dict(kind="stand", x=lerp(60, 200, k), top=lerp(700, 660, k), lean=0.25 * k, headtilt=0.3, reach=k, mouth=0.5, alpha=k)
        P["light"] = 1.0 if t < d - 1.2 else 0.0; P["black"] = t > d - 1.2
        P["cam"] = kf(t, [(0, (1.9, 140, 1020)), (d, (1.6, 300, 1050))])
    return P

def knock_snd(A, hard=1.0):
    n = int(0.12 * A.SR); tt = np.arange(n) / A.SR
    body = np.sin(2 * np.pi * (140 * np.exp(-tt * 20) + 70) * tt) * A.env(n, 0.001, 0.03)
    return (body + A.lowpass(A.rng.standard_normal(n), 0.3) * A.env(n, 0.0005, 0.01) * 0.8) * hard

def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add; P = plan(sg, 0.0, d)
    kts = plan(sg, d * 0.5, d).get("knocks") or []
    for kt in kts: add(knock_snd(A, 1.0 if sc_ != "rattle" else 0.8), t0 + kt, 0.9)
    if sc_ == "voice":
        for k in range(int(0.4 * d / 0.55)): add(A.step(), t0 + 0.4 * d + k * 0.55, 0.4)
    if sc_ == "handle": add(A.stinger(2.0), t0 + 0.62 * d, 0.35)
    if sc_ == "rattle": add(A.heartbeat(int(d * 1.6), 110), t0, 0.5)
    if sc_ == "barricade":
        n = int(0.3 * d * A.SR); add(A.lowpass(A.rng.standard_normal(n), 0.05) * 0.8, t0 + 0.05 * d, 0.5)
        add(A.heartbeat(int(d * 0.9), 70), t0 + 0.45 * d, 0.4)
    if sc_ == "closet": add(A.creak(), t0 + 0.85 * d, 0.5); add(A.stinger(3.0), t0 + 0.8 * d, 0.45)
    if sc_ == "inside": add(A.creak(), t0 + 0.2 * d, 0.5); add(A.breath(1.6), t0 + 0.4 * d, 0.3); add(A.click(), t0 + d - 1.2, 1.0); add(A.stinger(3.5), t0 + d - 1.15, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
