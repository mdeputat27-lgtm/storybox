"""Episode 001: Don't Turn Off the Lamp."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from cartoon.engine import *  # noqa
import cartoon.engine as engine

TITLE = ("DON'T TURN OFF", "THE LAMP")
END = ("Would YOU have", "turned it off?")
SEGS = [
    dict(id="s1", card=None, scene="note", text="When I bought the old cabin by the lake, it came with one rule. Taped to the lamp beside the bed, in shaky handwriting, was a note. Never... turn off... the lamp."),
    dict(id="s2", card="NIGHT 1", scene="sleep", text="The first night, I did what the note said. I left the lamp on, and I slept like a baby."),
    dict(id="s3", card="NIGHT 2", scene="scratch", text="On the second night, I woke up at three in the morning. Something was scratching at the window. Slowly. Patiently. Like it had all the time in the world."),
    dict(id="s4", card="NIGHT 3", scene="corner", text="On the third night, the lamp flickered. Just for a second. And in that one second of darkness, I saw someone. Standing in the corner. Watching me."),
    dict(id="s5", card="NIGHT 5", scene="closer", text="Every night after that, the lamp flickered a little longer. And every night... it stood a little closer."),
    dict(id="s6", card="NIGHT 6", scene="awake", text="I bought ten new light bulbs. I stopped sleeping. I just sat in bed, with my eyes on the lamp, all night long."),
    dict(id="s7", card="NIGHT 7", scene="pop", fade_out=False, text="On the seventh night, the bulb burned out. Pop. Total darkness. My hands were shaking so hard, I could barely screw in a new one."),
    dict(id="s8", card=None, scene="relief", fade_in=False, fade_out=False, text="Click. The light came back on. The corner was empty. I let out a long breath."),
    dict(id="s9", card=None, scene="behind", fade_in=False, fade_out=False, text="And then I felt it. Cold breath. Right behind my ear. And something whispered..."),
    dict(id="s10", card=None, scene="whisper", fade_in=False, fade_out=False, tail=1.6, text="You can turn it off now. I'm already inside.", voice=THING),
]

def note_overlay(d):
    def f(ctx, lt):
        if lt <= d * 0.62: return
        a = seg(lt, d * 0.62, d * 0.7) * (1 - seg(lt, d - 0.5, d)); bob = 6 * math.sin(lt * 2)
        ctx.save(); ctx.translate(W / 2, 820 + bob); ctx.rotate(-0.05 + 0.02 * math.sin(lt * 1.3))
        ctx.set_source_rgba(0.93, 0.89, 0.76, a); ctx.rectangle(-330, -170, 660, 340); ctx.fill()
        ctx.set_source_rgba(0.6, 0.55, 0.4, 0.5 * a); ctx.rectangle(-60, -190, 120, 40); ctx.fill()
        text(ctx, "NEVER", 120, 0, -10, (0.55, 0.06, 0.05), a, "DejaVu Serif", cairo.FONT_WEIGHT_BOLD, cairo.FONT_SLANT_ITALIC)
        text(ctx, "turn off the lamp", 62, 0, 85, (0.25, 0.08, 0.06), a, "DejaVu Serif", cairo.FONT_WEIGHT_NORMAL, cairo.FONT_SLANT_ITALIC)
        ctx.restore()
    return f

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
        P["note"] = True; P["overlay"] = note_overlay(d)
    elif sc_ == "sleep":
        P["lie"] = dict(eyes="closed", roll=seg(t, 0.55 * d, 0.65 * d)); P["rise"] = 7 * math.sin(t * 1.7)
        P["cam"] = kf(t, [(0, (1.3, 680, 1100)), (d, (1.5, 760, 1130))]); P["extras"] = lambda ctx, lt: zzz(ctx, lt)
    elif sc_ == "scratch":
        P["extras"] = lambda ctx, lt: text(ctx, "3:00", 26, 480, 1215, (0.9, 0.2, 0.15), 0.6 + 0.4 * (math.sin(lt * 4) > 0))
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
        P["blanket"] = "flat"; P["light"] = 1.0 if t < d - 1.2 else 0.0; P["black"] = t > d - 1.2
        P["mn"] = dict(mode="sit", x=870, facing=1, pose=dict(STAND, tilt=-0.12, lu=0.4, lf=0.9, ru=0.5, rf=1.0), eyes="wide", pupil=1, mouth="o", t=t, shake=3)
        k = seg(t, 0, d - 1.5)
        P["cr"] = dict(kind="stand", x=lerp(960, 940, k), top=lerp(800, 760, k), lean=lerp(-0.32, -0.5, k), headtilt=-0.25, reach=0.3, mouth=0.4 + 0.4 * abs(math.sin(t * 6)) if t < d - 1.5 else 0.2, eyes=1.0)
        P["cam"] = kf(t, [(0, (2.1, 880, 990)), (d, (2.6, 900, 960))])
    return P


def sounds(sg, t0, d, A):
    sc_ = sg["scene"]; add = A.add
    walks = {"note": [(0.3, 0.33), (0.4, 0.5)], "scratch": [(0.62, 0.84)], "pop": [(0.3, 0.45)], "relief": [(0.75, 1.0)]}.get(sc_, [])
    for a_, b_ in walks:
        tt_ = a_ * d
        while tt_ < b_ * d: add(A.step(), t0 + tt_, 0.45); tt_ += 0.55
    if sc_ == "note": add(A.creak(), t0 + 0.05, 0.3); add(A.step(), t0 + 0.365 * d, 0.8)
    if sc_ == "scratch":
        add(A.creak(), t0 + 0.4 * d, 0.25); add(A.stinger(2.0), t0 + 0.82 * d, 0.4)
        for k in range(6): add(A.scratch(0.9), t0 + d * 0.28 + k * 1.1, 0.25)
    if sc_ == "corner":
        for p in (0.30, 0.50): add(A.buzz(0.25), t0 + d * p, 0.3)
        add(A.stinger(2.0), t0 + d * 0.52, 0.35)
    if sc_ == "closer":
        for p in (0.24, 0.61): add(A.buzz(0.2), t0 + d * p, 0.3)
        add(A.stinger(2.0), t0 + d * 0.62, 0.4)
    if sc_ == "awake": add(A.heartbeat(int(d * 1.3), 78), t0, 0.5)
    if sc_ == "pop": add(A.pop(), t0 + d * 0.22, 0.9); add(A.heartbeat(int(d * 1.6), 100), t0 + d * 0.3, 0.55)
    if sc_ == "relief": add(A.click(), t0 + 0.05, 0.9)
    if sc_ == "behind": add(A.breath(1.8), t0 + d * 0.45, 0.35); add(A.stinger(3.0), t0 + d * 0.6, 0.3)
    if sc_ == "whisper": add(A.click(), t0 + d - 1.2, 1.0); add(A.stinger(3.5), t0 + d - 1.15, 0.6)

if __name__ == "__main__":
    engine.main(sys.modules[__name__])
