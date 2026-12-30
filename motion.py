"""Free, code-only motion for still frames: 2.5D depth parallax + atmosphere effects.

- depth: MiDaS small (ONNX via OpenCV DNN, CPU). Without the model a soft heuristic depth is used,
  so a build never fails because of this module.
- camera: depth-aware dolly / pan / crane, foreground moves more than the background.
- atmosphere (chosen from the scene text, or forced with scene["fx"]): fog, rain, snow, dust,
  flicker (candles, lamps), shake + flash at impact/thunder moments,
  breathe (near figures breathe and sway), sweep (a beam of light slides across), shadow (something passes the light).
Frames are piped to ffmpeg as raw video.
"""
import os
import re
import subprocess
import urllib.request
from pathlib import Path

import cv2
import numpy as np

MODEL_URL = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"
MODEL = Path(os.environ.get("MIDAS_MODEL", Path(__file__).parent / "assets" / "models" / "midas_small.onnx"))
_net = None


def _load_net():
    global _net
    if _net is None:
        try:
            if not MODEL.exists():
                MODEL.parent.mkdir(parents=True, exist_ok=True)
                urllib.request.urlretrieve(MODEL_URL, MODEL)
            _net = cv2.dnn.readNet(str(MODEL))
        except Exception as e:  # noqa: BLE001
            print("motion: depth model unavailable, using heuristic depth:", e, flush=True)
            _net = False
    return _net


def depth_map(img):
    """0..1 float32, 1 = near the camera."""
    h, w = img.shape[:2]
    net = _load_net()
    if net:
        blob = cv2.dnn.blobFromImage(img, 1 / 255.0, (256, 256), (123.675, 116.28, 103.53), swapRB=True, crop=False)
        blob /= np.array([0.229, 0.224, 0.225], np.float32).reshape(1, 3, 1, 1)
        net.setInput(blob)
        d = net.forward()[0].astype(np.float32)
        d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    else:  # heuristic: lower part of the frame and sharp areas are nearer
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        sharp = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), 25)
        d = np.linspace(0, 1, h, dtype=np.float32)[:, None].repeat(w, 1) * 0.6 + sharp / (sharp.max() + 1e-6) * 0.4
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)
    return cv2.GaussianBlur(d, (0, 0), max(w, h) / 120)  # soft edges = fewer tearing artifacts


# ---------------------------------------------------------------- atmosphere
FX_WORDS = {
    "rain": r"\brain|storm|downpour|wet\b",
    "snow": r"\bsnow|blizzard|winter|frost|ice fishing|snowman|ski\b",
    "fog": r"\bfog|mist|forest|woods|cemetery|grave|field|moor|swamp|lake|river|bridge|road|highway|night sky\b",
    "flicker": r"\bcandle|lamp|lantern|flashlight|fire|fireplace|bulb|torch|tv\b|television|neon",
}


def pick_fx(sc):
    if sc.get("fx") is not None:
        return set(sc["fx"])
    txt = f"{sc.get('image', '')} {sc.get('ambience', '')}".lower()
    fx = {k for k, rx in FX_WORDS.items() if re.search(rx, txt)}
    if "rain" in fx:
        fx.discard("snow")
    if not fx & {"rain", "snow", "fog"}:
        fx.add("dust")      # quiet indoor scenes: slow dust in the air
    return fx


def _noise(w, h, rnd, scale):
    n = rnd.random((max(h // scale, 2), max(w // scale, 2))).astype(np.float32)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(n, (0, 0), scale / 2)


class Atmosphere:
    def __init__(self, fx, w, h, frames, seed, hits):
        self.fx, self.w, self.h, self.frames = fx, w, h, frames
        rnd = np.random.default_rng(seed)
        self.rnd = rnd
        self.hits = hits  # [(frame, kind)] kind: impact | thunder
        if "fog" in fx:
            f = _noise(w * 2, h, rnd, 90) * 0.6 + _noise(w * 2, h, rnd, 30) * 0.4
            self.fog = np.clip((f - 0.35) * 1.6, 0, 1)
        n = {"rain": 420, "snow": 260, "dust": 70}
        self.parts = {}
        for k, cnt in n.items():
            if k in fx:
                self.parts[k] = np.c_[rnd.random(cnt) * w, rnd.random(cnt) * h, rnd.random(cnt)]
        if "shadow" in fx:      # something large passes in front of the light, once, slowly
            self.shadow_t = rnd.uniform(0.35, 0.6)
            self.shadow = _noise(w, h, rnd, 160)
        if "flicker" in fx:
            base = np.cumsum(rnd.normal(0, 1, frames + 1))
            base = (base - base.min()) / (np.ptp(base) + 1e-6)
            dips = (rnd.random(frames + 1) < 0.015).astype(np.float32)
            dips = np.convolve(dips, np.ones(3), "same")
            self.flick = 0.93 + 0.07 * base - 0.18 * np.clip(dips, 0, 1)

    def camera_jitter(self, i):
        dx = dy = 0.0
        for f0, kind in self.hits:
            k = i - f0
            if 0 <= k < 14:
                a = (1 - k / 14) * (14 if kind == "impact" else 8)
                dx += a * np.sin(k * 2.1)
                dy += a * np.cos(k * 2.7)
        return dx, dy

    def apply(self, frame, i, depth):
        out = frame.astype(np.float32)
        w, h = self.w, self.h
        if "fog" in self.fx:
            off = int(i * 0.8) % w
            fog = self.fog[:, off:off + w][..., None]
            far = (1 - depth)[..., None]
            out = out + (200 - out) * fog * (0.10 + 0.22 * far)
        if "flicker" in self.fx:
            out *= self.flick[i]
        if "sweep" in self.fx:     # a soft beam of light (headlights, a lantern) slides across the frame
            cyc = (i / max(self.frames, 1) * 1.6) % 1.0
            xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
            yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
            band = np.exp(-(((xx + yy * 0.35) - (cyc * 1.8 - 0.4)) ** 2) / 0.012)
            out = out + (255 - out) * (band * 0.16)[..., None] * (0.4 + 0.6 * depth[..., None])
        if "shadow" in self.fx:
            k = i / max(self.frames, 1) - self.shadow_t
            if -0.12 < k < 0.12:
                a = np.cos(k / 0.12 * np.pi / 2) ** 2
                xs = int((k / 0.12 + 1) / 2 * w * 1.5 - w * 0.5)
                m = np.roll(self.shadow, xs, axis=1) * (1 - depth) * 0.55 * a
                out = out * (1 - m[..., None])
        for f0, kind in self.hits:
            k = i - f0
            if kind == "thunder" and 0 <= k < 8:
                out += (255 - out) * (0.55 if k < 2 else 0.25 * (1 - k / 8))
        out = np.clip(out, 0, 255).astype(np.uint8)
        t = i / 30.0
        if "rain" in self.parts:
            p = self.parts["rain"]
            y = (p[:, 1] + t * (900 + 500 * p[:, 2])) % (h + 60) - 60
            x = (p[:, 0] + t * 120) % w
            ln = 25 + 30 * p[:, 2]
            layer = np.zeros_like(out)
            for xi, yi, li in zip(x, y, ln):
                cv2.line(layer, (int(xi), int(yi)), (int(xi + li * 0.13), int(yi + li)), (210, 210, 220), 1, cv2.LINE_AA)
            far = (0.15 + 0.85 * (1 - depth))[..., None]   # rain mostly in the distance / behind windows
            out = np.clip(out + layer * (0.40 * far), 0, 255).astype(np.uint8)
        for k, speed, rad, alpha in (("snow", 70, 3.5, 0.75), ("dust", 8, 1.6, 0.45)):
            if k in self.parts:
                p = self.parts[k]
                y = (p[:, 1] + t * speed * (0.5 + p[:, 2])) % h
                x = (p[:, 0] + np.sin(t * 0.7 + p[:, 2] * 6) * 25) % w
                layer = np.zeros_like(out)
                for xi, yi, s in zip(x, y, p[:, 2]):
                    cv2.circle(layer, (int(xi), int(yi)), max(1, int(rad * (0.5 + s))), (235, 235, 240), -1, cv2.LINE_AA)
                layer = cv2.GaussianBlur(layer, (0, 0), 1.2)
                out = cv2.addWeighted(out, 1.0, layer, alpha, 0)
        return out


# ---------------------------------------------------------------- render
def _ease(t):
    return t * t * (3 - 2 * t)


def render(img_path, audio, dur, cfg, idx, out, sc=None, hits_s=(), fps=30, extra_vf="", fade_in=True):
    """Write a scene clip with depth parallax + atmosphere. hits_s: [(seconds, 'impact'|'thunder')]."""
    sc = sc or {}
    w, h = cfg["w"], cfg["h"]
    frames = max(int(round(dur * fps)), 1)
    m = 1.14                                   # oversize margin for camera moves
    W, H = int(w * m), int(h * m)
    src = cv2.imread(str(img_path))
    src = cv2.resize(src, (W, H), interpolation=cv2.INTER_LANCZOS4)
    D = cv2.resize(depth_map(src), (w, h))
    fx = pick_fx(sc)
    atm = Atmosphere(fx, w, h, frames, idx * 7919 + 13, [(int(s * fps), k) for s, k in hits_s])

    U, V = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    cu, cv_ = (w - 1) / 2, (h - 1) / 2
    mode = idx % 4
    near = 0.35 + 0.9 * D                       # how strongly each pixel follows the camera
    amp = 0.045 * min(w, h)                     # max parallax shift in px
    breathe = "breathe" in fx
    fig = np.clip((D - 0.55) / 0.3, 0, 1).astype(np.float32)   # only the nearest things (figures) breathe

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
           "-r", str(fps), "-i", "-", "-i", str(audio),
           "-filter_complex",
           f"[0:v]eq=contrast=1.06:saturation=0.85,vignette=PI/4.5,{extra_vf}"
           f"{'fade=t=in:st=0:d=0.5,' if fade_in else ''}fade=t=out:st={max(dur - 0.5, 0):.3f}:d=0.5,format=yuv420p[v];"
           f"[1:a]apad,atrim=0:{dur:.3f},aresample=48000[a]",
           "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", "-r", str(fps),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-ac", "2",
           str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(frames):
            s = _ease(i / max(frames - 1, 1))
            if mode == 0:      # dolly in: near things grow faster
                z, dx, dy = 1 + 0.10 * s, 0.0, 0.0
            elif mode == 1:    # truck right
                z, dx, dy = 1.03, amp * (s - 0.5) * 2, 0.0
            elif mode == 2:    # crane up + slight push
                z, dx, dy = 1 + 0.05 * s, 0.0, -amp * (s - 0.5) * 1.6
            else:              # pull back + truck left
                z, dx, dy = 1.10 - 0.08 * s, -amp * (s - 0.5) * 1.4, 0.0
            jx, jy = atm.camera_jitter(i)
            zz = 1 + (z - 1) * near             # per-pixel zoom (parallax in depth)
            sx = sy = 0.0
            if breathe:                          # near figures breathe and sway a little: the picture feels alive
                t = i / fps
                zz = zz * (1 + 0.010 * np.sin(2 * np.pi * t / 4.2) * fig)
                sx = 0.004 * w * np.sin(2 * np.pi * t / 6.7 + 0.8) * fig
                sy = 0.003 * h * np.sin(2 * np.pi * t / 4.2) * fig
            mx = (U - cu) / zz + W / 2 - dx * near + jx - sx
            my = (V - cv_) / zz + H / 2 - dy * near + jy - sy
            frame = cv2.remap(src, mx.astype(np.float32), my.astype(np.float32),
                              cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            p.stdin.write(atm.apply(frame, i, D).tobytes())
    finally:
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError(f"ffmpeg failed for {out}")
