"""Narrator avatar (the channel owner as a 3D character) talking at the bottom of the frame.

- poses: assets/avatar/<pose>_closed.png + hand variants <pose>_vN.png + mouth shapes <pose>_<shape>.png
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


_CAS = None


def _face(img):
    global _CAS
    _CAS = _CAS or cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    gray = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY)
    faces = _CAS.detectMultiScale(gray, 1.1, 5, minSize=(80, 80))
    h, w = gray.shape
    if len(faces):
        return [float(v) for v in max(faces, key=lambda f: f[2] * f[3])]
    return [w * 0.3, h * 0.1, w * 0.4, h * 0.3]


def _mouth_mask(img):
    x, y, fw, fh = _face(img)
    h, w = img.shape[:2]
    mask = np.zeros((h, w), np.float32)
    cv2.ellipse(mask, (int(x + fw / 2), int(y + fh * 0.80)), (int(fw * 0.30), int(fh * 0.20)), 0, 0, 360, 1, -1)
    return cv2.GaussianBlur(mask, (0, 0), fw * 0.05)[..., None]


def _align(img, alpha, ref_face):
    """Scale/shift a hand variant so its face sits exactly where the pose's face is (no head jumps)."""
    x, y, fw, fh = _face(img)
    rx, ry, rw, rh = ref_face
    s = rw / fw if fw > 0 else 1.0
    if not 0.85 < s < 1.18:          # detection went wrong: keep as is
        s = 1.0
    tx, ty = (rx + rw / 2) - (x + fw / 2) * s, (ry + rh / 2) - (y + fh / 2) * s
    m = np.float32([[s, 0, tx], [0, s, ty]])
    h, w = img.shape[:2]
    return (cv2.warpAffine(img, m, (w, h), borderMode=cv2.BORDER_REPLICATE),
            cv2.warpAffine(alpha, m, (w, h), borderValue=0))


class Avatar:
    """Per pose: several hand positions (variants, face-aligned) + mouth shapes pasted onto whichever variant shows."""

    def __init__(self, height):
        self.poses = {}
        for p in POSES:
            c, a = _cutout(D / f"{p}_closed.png")
            ref = _face(c)
            variants = [(c, a)]
            for vf in sorted(D.glob(f"{p}_v[0-9].png")):
                vi, va = _cutout(vf)
                variants.append(_align(vi, va, ref))
            mouths = {"closed": c}
            for sh in SHAPES:
                mouths[sh], _ = _cutout(D / f"{p}_{sh}.png")
            mask = _mouth_mask(c)
            sc = height / c.shape[0]
            size = (int(c.shape[1] * sc), height)
            rs = lambda im: cv2.resize(im, size, interpolation=cv2.INTER_AREA)
            self.poses[p] = {"variants": [(rs(i), rs(al)) for i, al in variants],
                             "mouths": {k: rs(v) for k, v in mouths.items()},
                             "mask": rs(mask)[..., None]}

    def frame(self, pose, shape, vpos):
        """vpos: float index into the hand variants (fraction = cross-fade between neighbours)."""
        P = self.poses[pose]
        vs = P["variants"]
        i0 = int(vpos) % len(vs)
        i1 = (i0 + 1) % len(vs)
        t = vpos - int(vpos)
        img = vs[i0][0] * (1 - t) + vs[i1][0] * t if t > 0 else vs[i0][0]
        al = vs[i0][1] * (1 - t) + vs[i1][1] * t if t > 0 else vs[i0][1]
        m = P["mask"]
        img = img * (1 - m) + P["mouths"][shape] * m     # mouth always from the pose's own mouth set
        return img, al

    @staticmethod
    def available():
        return all((D / f"{p}_{m}.png").exists() for p in POSES for m in ("closed", *SHAPES))


def hand_track(poses, fps, seed=7):
    """Float variant index per frame: hold a hand position 0.7-1.4 s, then switch to the next with a 0.1 s blend."""
    rnd = np.random.default_rng(seed)
    out, cur, i, n = [], 0.0, 0, len(poses)
    while i < n:
        hold = int(fps * rnd.uniform(0.7, 1.4))
        out += [cur] * hold
        glide = 3   # ~0.1 s blend reads as motion blur; longer blends show ghost hands
        out += [cur + (k + 1) / glide for k in range(glide)]
        cur += 1.0
        i += hold + glide
    return out[:n]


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
    hands = hand_track(poses, fps)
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
        pose = poses[k]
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
        img, a = av.frame(pose, shape, hands[min(i, len(hands) - 1)])
        ah, aw = a.shape
        bob = int(round(np.sin(i / fps * 2 * np.pi * 0.35) * h * 0.004))
        sway = int(round(np.sin(i / fps * 2 * np.pi * 0.21) * w * 0.004))
        x0 = (int(w * 0.02) if corner == "left" else w - aw - int(w * 0.02)) + sway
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
