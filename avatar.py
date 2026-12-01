"""Narrator avatar (the channel owner as a 3D character) talking at the bottom of the frame.

- poses: assets/avatar/<pose>_closed.png / <pose>_open.png on a green background (tools/avatar_poses.py)
- mouth: opens when the narration is loud (RMS of the voice track), with a little hysteresis
- pose: chosen per sentence from its words (question -> finger, scary words -> shock, "you" -> point,
  quiet/secret -> lean, otherwise idle), held at least 2.5 s
- gentle breathing bob; composited frame by frame onto the scene video
"""
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

D = Path(__file__).parent / "assets" / "avatar"
POSES = ["idle", "point", "finger", "shock"]   # "lean" dropped: its hand covers the mouth
SHAPES = ["slight", "ah", "oo"]   # "ee"/"fv" dropped: they read as a happy grin, wrong for horror
SCARY = re.compile(r"\b(dead|died|death|blood|scream\w*|behind|gone|burn\w*|grave|ghost|knock\w*|nobody|empty|"
                   r"wasn't|never|again|inside|run|alone|whisper\w*|eyes|face)\b", re.I)


def _cutout(path):
    im = cv2.imread(str(path), cv2.IMREAD_COLOR).astype(np.float32)
    b, g, r = im[..., 0], im[..., 1], im[..., 2]
    green = (g > 90) & (g > r * 1.25) & (g > b * 1.25)
    a = (~green).astype(np.float32)
    a = cv2.GaussianBlur(cv2.erode(a, np.ones((3, 3), np.uint8)), (0, 0), 1.2)
    im[..., 1] = np.minimum(g, np.maximum(r, b) * 1.05)   # remove green spill on the edges
    return im, a


def _mouth_patch(closed, opened, alpha):
    """Copy only the mouth area of the open version onto the closed one (no flicker of eyes/hair)."""
    gray = cv2.cvtColor(closed.astype(np.uint8), cv2.COLOR_BGR2GRAY)
    cas = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = cas.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
    h, w = gray.shape
    if len(faces):
        x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
    else:
        x, y, fw, fh = int(w * 0.3), int(h * 0.1), int(w * 0.4), int(h * 0.3)
    cx, cy = x + fw // 2, y + int(fh * 0.80)
    mask = np.zeros((h, w), np.float32)
    cv2.ellipse(mask, (cx, cy), (int(fw * 0.30), int(fh * 0.20)), 0, 0, 360, 1, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), fw * 0.05)[..., None]
    return closed * (1 - mask) + opened * mask


class Avatar:
    def __init__(self, height):
        self.frames = {}
        for p in POSES:
            c, a = _cutout(D / f"{p}_closed.png")
            imgs = {"closed": c, "alpha": a}
            for sh in SHAPES:
                o, _ = _cutout(D / f"{p}_{sh}.png")
                imgs[sh] = _mouth_patch(c, o, a)
            sc = height / c.shape[0]
            size = (int(c.shape[1] * sc), height)
            self.frames[p] = {k: cv2.resize(v, size, interpolation=cv2.INTER_AREA) for k, v in imgs.items()}

    @staticmethod
    def available():
        return all((D / f"{p}_{m}.png").exists() for p in POSES for m in ("closed", *SHAPES))


def pose_for(sentence):
    s = sentence.strip()
    if s.endswith("?"):
        return "finger"
    if SCARY.search(s) or s.endswith("!"):
        return "shock"
    if re.search(r"\byou\b|\byour\b", s, re.I):
        return "point"
    return "idle"


def schedule(words, total, fps):
    """Pose per frame from sentence boundaries. words: [[start, end, word], ...] in global seconds."""
    sents, cur = [], []
    for w in words:
        cur.append(w)
        if w[2].rstrip('"\'').endswith((".", "!", "?")):
            sents.append(cur); cur = []
    if cur:
        sents.append(cur)
    n = int(total * fps) + 1
    poses = ["idle"] * n
    last_change, current = -99.0, "idle"
    for k, s in enumerate(sents):
        t0 = s[0][0]
        want = pose_for(" ".join(x[2] for x in s))
        if k == 0:
            want = "point" if want == "idle" else want     # open on a strong gesture
        if want != current and t0 - last_change >= 2.5:
            current, last_change = want, t0
        for f in range(int(t0 * fps), n):
            poses[f] = current
    return poses


def mouth_track(video, fps, total):
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(video), "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    hop = int(16000 / fps)
    n = int(total * fps) + 1
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(a) else 0 for i in range(n)])
    thr_on, thr_off = np.percentile(rms[rms > 0], 55) if (rms > 0).any() else 1, None
    thr_off = thr_on * 0.6
    open_, state, hold = np.zeros(n, bool), False, 0
    level = rms / max(thr_on, 1e-6)
    for i, v in enumerate(rms):
        if hold > 0:
            hold -= 1
        elif not state and v > thr_on:
            state, hold = True, 2
        elif state and v < thr_off:
            state, hold = False, 1
        open_[i] = state
    return open_, level


VOWELS = re.compile(r"[aeiouy]+")


def viseme(word, frac, level):
    """Mouth shape for the current point inside a spoken word."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return "slight"
    groups = VOWELS.findall(w) or ["a"]
    g = groups[min(int(frac * len(groups)), len(groups) - 1)]
    if level < 1.35:
        return "slight"
    if g.startswith(("oo", "o", "u")) or (w.startswith("w") and frac < 0.25):
        return "oo" if ("oo" in g or g in ("o", "u", "ou")) and frac > 0.1 else "ah"
    if g[0] in "eiy":
        return "slight" if level < 2.2 else "ah"
    return "ah"


def overlay(src, dst, words, cfg, fps=30, corner="left"):
    """Composite the talking avatar onto video `src` (with the narration audio) -> `dst` (video only + same audio)."""
    w, h = cfg["w"], cfg["h"]
    total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                  str(src)], capture_output=True, text=True).stdout.strip())
    short = h > w
    av = Avatar(int(h * (0.36 if short else 0.42)))
    poses = schedule(words, total, fps)
    mouth, level = mouth_track(src, fps, total)
    wi = 0
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                            "-r", str(fps), "-i", "-", "-i", str(src), "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                            "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "copy", str(dst)],
                           stdin=subprocess.PIPE)
    fsize = w * h * 3
    i = 0
    while True:
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype(np.float32)
        k = min(i, len(poses) - 1)
        f = av.frames[poses[k]]
        t = i / fps
        while wi < len(words) - 1 and words[wi][1] < t:
            wi += 1
        mi = min(i, len(mouth) - 1)
        if not mouth[mi]:
            shape = "closed"
        else:
            ws, we, wt = words[wi] if words else (0, 1, "a")
            frac = min(max((t - ws) / max(we - ws, 1e-3), 0), 1) if ws <= t <= we + 0.05 else 0.5
            shape = viseme(wt, frac, level[mi])
        img = f[shape]
        a = f["alpha"]
        ah, aw = a.shape
        bob = int(round(np.sin(i / fps * 2 * np.pi * 0.35) * h * 0.004))
        x0 = int(w * 0.02) if corner == "left" else w - aw - int(w * 0.02)
        y0 = h - ah + int(h * 0.02) + bob
        ys, ye = max(y0, 0), min(y0 + ah, h)
        xs, xe = max(x0, 0), min(x0 + aw, w)
        sub_a = a[ys - y0:ye - y0, xs - x0:xe - x0][..., None]
        sub_i = img[ys - y0:ye - y0, xs - x0:xe - x0]
        frame[ys:ye, xs:xe] = frame[ys:ye, xs:xe] * (1 - sub_a) + sub_i * sub_a
        enc.stdin.write(frame.astype(np.uint8).tobytes())
        i += 1
    enc.stdin.close()
    dec.wait()
    if enc.wait() != 0:
        raise RuntimeError("avatar overlay failed")
