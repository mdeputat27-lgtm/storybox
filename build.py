#!/usr/bin/env python3
"""StoryBox video builder.

Usage:
    python3 build.py stories/001-blackwater-bridge            # long video + short
    python3 build.py stories/001-blackwater-bridge --only long
    python3 build.py stories/001-blackwater-bridge --only short

Output goes to <story>/out/: long.mp4, long_thumb.jpg, short.mp4
"""
import argparse
import asyncio
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
FONT_DIR = Path(__file__).parent / "assets" / "fonts"
FONT_CAPTION = str(FONT_DIR / "Inter-ExtraBold.otf")
FONT_TITLE = str(FONT_DIR / "Inter-Black.otf")
FPS = 30

FORMATS = {
    "long": dict(w=1920, h=1080, img_w=1920, img_h=1080, voice="en-US-ChristopherNeural",
                 rate="-6%", pitch="-4Hz", pad=0.9, words_per_caption=7),
    "short": dict(w=1080, h=1920, img_w=1080, img_h=1920, voice="en-US-ChristopherNeural",
                  rate="+4%", pitch="-4Hz", pad=0.35, words_per_caption=1),
}

VOICES = {"en-US-ChristopherNeural", "en-US-AndrewNeural", "en-US-BrianNeural", "en-US-GuyNeural",
          "en-US-AvaNeural", "en-US-EmmaNeural", "en-US-JennyNeural", "en-GB-RyanNeural", "en-GB-SoniaNeural"}


# the avatar is the (male) channel owner: only on stories told by a man; spec "avatar": true/false overrides
MALE_VOICES = {"en-US-ChristopherNeural", "en-US-AndrewNeural", "en-US-BrianNeural", "en-US-GuyNeural", "en-GB-RyanNeural"}


def targets(story):
    """Videos a story produces: 'long' plus one entry per Short ('short' or 'short_1'..'short_N')."""
    # Shorts-only days (no long video): the story has no "scenes" or sets "long": false
    out = ["long"] if story.get("scenes") and story.get("long", True) else []
    if story.get("shorts"):
        out += [f"short_{i + 1}" for i in range(len(story["shorts"]))]
    elif story.get("short"):
        out.append("short")
    return out


def spec_for(story, name):
    if name == "long":
        return story
    if name == "short":
        return story["short"]
    return story["shorts"][int(name.split("_")[1]) - 1]


def display_title(title):
    """'THE DOOR THAT WASN'T THERE | kicker' -> 'The Door That Wasn't There' (str.title() would give "Wasn'T")."""
    return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", lambda m: m[0].capitalize(), title.split("|")[0].strip())


def kind(name):
    return "long" if name == "long" else "short"


def log(*a):
    print("[storybox]", *a, flush=True)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-3000:])
        raise RuntimeError("command failed: " + " ".join(cmd[:6]))
    return r.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", str(path)]).strip())


# ---------------------------------------------------------------- images
CONFIG = json.loads((Path(__file__).parent / "config.json").read_text())


def fetch_image(prompt, w, h, seed, dest, models=None):
    """Cloudflare Workers AI (FLUX.2). The API token is injected by the network proxy."""
    import base64
    import uuid
    if dest.exists() and dest.stat().st_size > 10_000:
        return
    acc = os.environ.get("CF_ACCOUNT_ID") or CONFIG["cloudflare_account_id"]
    for attempt in range(6):
        models_ = models or CONFIG["image_models"]
        model = models_[0 if attempt < 3 else -1]
        fields = {"prompt": prompt, "width": str(w), "height": str(h), "seed": str(seed + attempt)}
        boundary = uuid.uuid4().hex
        body = b"".join(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
            for k, v in fields.items()) + f"--{boundary}--\r\n".encode()
        token = (os.environ.get("CF_API_TOKEN") or "proxy-injected").strip()
        req = urllib.request.Request(
            f"https://api.cloudflare.com/client/v4/accounts/{acc.strip()}/ai/run/{model}", data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "User-Agent": "StoryBoxBuilder/1.0",
                     "Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.loads(r.read())
            img = (data.get("result") or {}).get("image")
            if img:
                dest.write_bytes(base64.b64decode(img))
                return
            log("image: unexpected response", str(data)[:300])
        except urllib.error.HTTPError as e:
            log(f"image attempt {attempt + 1} ({model}) failed: {e} :: {e.read()[:400]!r}")
            time.sleep(5)
            continue
        except Exception as e:  # noqa: BLE001
            log(f"image attempt {attempt + 1} ({model}) failed: {e}")
            time.sleep(5)
    raise RuntimeError("could not fetch image: " + prompt)


# ---------------------------------------------------------------- visual variety
SHOTS = [
    "wide establishing shot of the location, small figure in the distance",
    "extreme close-up of a single object, shallow depth of field",
    "medium shot from behind the character, over the shoulder",
    "low angle shot looking up, dramatic perspective",
    "close-up of hands doing something, face out of frame",
    "high angle shot looking down at the scene",
    "dark silhouette against a light source",
    "detail shot of the environment, empty of people",
    "side profile portrait in moody light",
    "point of view shot through a doorway or window",
]


def shot_for(sc, i):
    """Camera framing for scene i: the scene's own `shot` if given, else a rotating list."""
    return sc.get("shot") or SHOTS[(i * 3) % len(SHOTS)]


def dhash(path, size=12):
    im = Image.open(path).convert("L").resize((size + 1, size), Image.LANCZOS)
    px = list(im.getdata())
    return [px[r * (size + 1) + c] > px[r * (size + 1) + c + 1] for r in range(size) for c in range(size)]


def similarity(a, b):
    ha, hb = dhash(a), dhash(b)
    return sum(x == y for x, y in zip(ha, hb)) / len(ha)


# ---------------------------------------------------------------- voice
async def _tts(text, voice, rate, pitch, mp3):
    com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch,
                               boundary="WordBoundary", proxy=PROXY)
    words = []
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 1e7
                words.append([s, s + chunk["duration"] / 1e7, chunk["text"]])
    return words


def restore_punctuation(text, words):
    """Edge TTS word boundaries drop punctuation; map them back onto the script's tokens."""
    tokens = text.split()
    norm = lambda x: re.sub(r"[^\w']", "", x.lower())
    j, out = 0, []
    for a, b, w in words:
        k = j
        while k < len(tokens) and norm(w) not in norm(tokens[k]):
            k += 1
        if k < len(tokens):
            out.append([a, b, tokens[k]])
            j = k + 1
        else:
            out.append([a, b, w])
    return out


def tts(text, cfg, mp3, words_json):
    if mp3.exists() and words_json.exists():
        return json.loads(words_json.read_text())
    for attempt in range(7):
        try:
            words = asyncio.run(_tts(text, cfg["voice"], cfg["rate"], cfg["pitch"], mp3))
            words_json.write_text(json.dumps(words))
            return words
        except Exception as e:  # noqa: BLE001
            log(f"tts attempt {attempt + 1} ({cfg['voice']}) failed: {e}")
            time.sleep(5 + attempt * 5)
    raise VoiceFailed(cfg["voice"])


class VoiceFailed(RuntimeError):
    """The chosen narrator voice keeps failing; build() retries the whole video with the default voice."""


# ---------------------------------------------------------------- captions
def ass_time(t):
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


HOOK_DUR = 1.7   # Shorts: big hook text for the first seconds (also gives a meaningful auto cover frame)


def build_ass(fmt, cfg, timeline, title, path, hook=None):
    w, h = cfg["w"], cfg["h"]
    if fmt == "long":
        cap = "Style: Cap,Inter ExtraBold,58,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,2,160,160,70,1"
        ttl = "Style: Title,Inter Black,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,2,0,1,5,3,5,120,120,0,1"
        sub = "Style: Sub,Inter ExtraBold,44,&H0000C8FF,&H0000C8FF,&H00000000,&H00000000,-1,0,0,0,100,100,6,0,1,3,2,5,120,120,0,1"
    else:
        cap = "Style: Cap,Inter Black,120,&H00FFFFFF,&H0000D7FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,7,3,5,80,80,0,1"
        ttl = sub = cap
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        cap, ttl.replace("Style: Cap", "Style: Title"), sub.replace("Style: Cap", "Style: Sub"), "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if fmt == "long" and title:
        main, _, kicker = title.partition("|")
        text = main.strip()
        if kicker.strip():
            text += "\\N{\\fs44\\c&H00C8FF&\\fsp6}" + kicker.strip().upper()
        lines.append(f"Dialogue: 1,{ass_time(0.3)},{ass_time(6.0)},Title,,0,0,0,,"
                     f"{{\\fad(800,800)\\an5\\pos({w // 2},{h // 2})}}{text}")
    if fmt == "short" and hook:
        words_ = hook.upper().split()
        mid = (len(words_) + 1) // 2
        text = " ".join(words_[:mid]) + ("\\N{\\c&H0000D7FF&}" + " ".join(words_[mid:]) if words_[mid:] else "")
        lines.append(f"Dialogue: 3,{ass_time(0)},{ass_time(HOOK_DUR)},Cap,,0,0,0,,"
                     f"{{\\an5\\pos({w // 2},{int(h * 0.40)})\\fs118\\bord9\\fad(0,180)}}{text}")
    n = cfg["words_per_caption"]
    for offset, words, scene_end, cy in timeline:
        # chunk by size, but never carry a sentence end into the middle of a caption
        chunks, cur = [], []
        for wd in words:
            cur.append(wd)
            if len(cur) >= n or wd[2].rstrip('"\'').endswith((".", "!", "?", ",")) and len(cur) >= max(2, n // 2) \
                    or wd[2].rstrip('"\'').endswith((".", "!", "?")):
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        for i, ch in enumerate(chunks):
            start = offset + ch[0][0]
            if fmt == "short" and hook and start < HOOK_DUR - 0.1:
                continue
            end = offset + (chunks[i + 1][0][0] if i + 1 < len(chunks) else min(ch[-1][1] + 0.4, scene_end))
            text = " ".join(x[2] for x in ch)
            if fmt == "short":
                text = text.upper().strip(",;:")
                text = (f"{{\\an5\\pos({w // 2},{cy})\\fscx70\\fscy70\\t(0,80,\\fscx108\\fscy108)"
                        f"\\t(80,140,\\fscx100\\fscy100)}}") + text
            else:
                text = f"{{\\an5\\pos({w // 2},{cy})}}" + text
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,{text}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- caption placement
def caption_y(img_path, cfg, fmt):
    """Pick a caption height that avoids faces and the busiest part of the frame."""
    import cv2
    import numpy as np
    w, h = cfg["w"], cfg["h"]
    im = cv2.imread(str(img_path))
    ih, iw = im.shape[:2]
    sc = max(w / iw, h / ih)
    im = cv2.resize(im, (int(iw * sc + 0.5), int(ih * sc + 0.5)))
    y0, x0 = (im.shape[0] - h) // 2, (im.shape[1] - w) // 2
    im = im[y0:y0 + h, x0:x0 + w]
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    cost = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 40, 120).astype(np.float32) / 255.0
    cost = cv2.blur(cost, (61, 61))
    cost += (gray.astype(np.float32) / 255.0) * 0.15   # bright areas are usually the subject
    faces = []
    for casc in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
        det = cv2.CascadeClassifier(cv2.data.haarcascades + casc)
        faces += list(det.detectMultiScale(gray, 1.1, 6, minSize=(int(w * 0.06), int(w * 0.06))))
    for (fx, fy, fw, fh) in faces:
        # face plus head/upper body below it, padded for the slow camera zoom
        ax, ay = int(fx - fw * 0.5), int(fy - fh * 0.5)
        cost[max(ay, 0):min(int(fy + fh * 2.2), h), max(ax, 0):min(int(fx + fw * 1.5), w)] += 8.0
    if fmt == "short":
        cands = [(0.72, 0.0), (0.62, 0.02), (0.80, 0.03), (0.50, 0.05), (0.36, 0.06), (0.22, 0.08)]
        band = 0.07
    else:
        cands = [(0.89, 0.0), (0.11, 0.04)]
        band = 0.08
    best = None
    for frac, bias in cands:
        a, b = int(h * (frac - band / 2)), int(h * (frac + band / 2))
        c = float(cost[a:b, int(w * 0.1):int(w * 0.9)].mean()) + bias
        if best is None or c < best[0]:
            best = (c, frac)
    return int(h * best[1])


# ---------------------------------------------------------------- video
MOTION = json.loads((Path(__file__).parent / "config.json").read_text()).get("motion", True)
HIT_SFX = {"impact": "impact", "scream": "impact", "glass": "impact", "thunder": "thunder"}


def _animate_hook(img, sc, anim):
    """Real AI video for the first seconds of a Short (Higgsfield); False when disabled or failing."""
    try:
        import hooks
        return hooks.animate(img, hooks.hook_prompt(sc), anim, seconds=int(CONFIG.get("hook_seconds", 5)))
    except Exception as e:  # noqa: BLE001 - an animation failure must never cost the video
        log(f"animated hook failed, using code motion: {e}")
        return False


def _with_animated_hook(img, anim, audio, dur, cfg, idx, out, sc, hits, motion):
    """Scene = AI clip for its first seconds, then code motion continues from the clip's last frame."""
    w, h = cfg["w"], cfg["h"]
    a_len = min(duration(anim), dur)
    last = out.with_name(f"anim_{idx:02d}_last.jpg")
    run(["ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.1", "-i", str(anim), "-frames:v", "1",
         "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", "-q:v", "2", str(last)])
    base = out.with_name(out.stem + "_base.mp4")
    motion.render(last, audio, dur, cfg, idx, base, sc, [(t, k) for t, k in hits if t > a_len], fps=FPS, fade_in=False)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(base), "-i", str(anim), "-filter_complex",
         f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},setpts=PTS-STARTPTS,"
         f"eq=contrast=1.06:saturation=0.85,vignette=PI/4.5,trim=0:{a_len:.3f}[a];"
         f"[0:v][a]overlay=eof_action=pass:enable='lt(t,{a_len:.3f})',format=yuv420p[v]",
         "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
         "-t", f"{dur:.3f}", str(out)])
    base.unlink(missing_ok=True)


def stock_scene_clip(video, audio, dur, cfg, out):
    """Stock footage scene: fill the frame, loop if short, same grade as the AI scenes."""
    if out.exists():
        return
    w, h = cfg["w"], cfg["h"]
    run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(video), "-i", str(audio),
         "-filter_complex",
         f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},setsar=1,"
         "eq=contrast=1.08:saturation=0.7:brightness=-0.04,vignette=PI/4.5,"
         f"fade=t=out:st={max(dur - 0.5, 0):.3f}:d=0.5,format=yuv420p[v];"
         f"[1:a]apad,atrim=0:{dur:.3f},aresample=48000[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-ac", "2", str(out)])


def scene_clip(img, audio, dur, cfg, idx, out, sc=None, words=()):
    if out.exists():
        return
    if MOTION is True or (MOTION == "shorts" and cfg["h"] > cfg["w"]):   # free code-only animation: depth parallax + fog/rain/snow/dust/flicker + shake on hits
        try:
            import motion
            hits = [(_anchor_time(x.get("at", 0), words, dur), HIT_SFX[x["name"]])
                    for x in (sc or {}).get("sfx", []) if x.get("name") in HIT_SFX]
            short = cfg["h"] > cfg["w"]
            # the very first frame of a Short must be fully visible (no fade from black)
            fade_in = not (short and idx == 0)
            anim = out.with_name(f"anim_{idx:02d}.mp4")
            if idx == 0 and (short or CONFIG.get("animated_hook_long")) and _animate_hook(img, sc or {}, anim):
                _with_animated_hook(img, anim, audio, dur, cfg, idx, out, sc, hits, motion)
            else:
                motion.render(img, audio, dur, cfg, idx, out, sc, hits, fps=FPS, fade_in=fade_in)
            return
        except Exception as e:  # noqa: BLE001 - never lose a video because of the effects
            log(f"motion failed for {out.name}, falling back to Ken Burns: {e}")
            out.unlink(missing_ok=True)
    w, h = cfg["w"], cfg["h"]
    frames = int(round(dur * FPS))
    zmax = 1.16
    step = (zmax - 1) / max(frames, 1)
    mode = idx % 4
    if mode in (0, 2):   # slow push in
        z = f"min(1+{step:.7f}*on,{zmax})"
    else:                # slow pull out
        z = f"max({zmax}-{step:.7f}*on,1)"
    # gentle drift direction varies by scene
    xs = ["iw/2-(iw/zoom/2)", "(iw-iw/zoom)*on/{f}", "iw/2-(iw/zoom/2)", "(iw-iw/zoom)*(1-on/{f})"][mode].format(f=frames)
    ys = "ih/2-(ih/zoom/2)"
    vf = (
        f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
        f"zoompan=z='{z}':x='{xs}':y='{ys}':d={frames}:s={w}x{h}:fps={FPS},"
        "eq=contrast=1.06:saturation=0.85,vignette=PI/4.5,"
        f"fade=t=in:st=0:d=0.5,fade=t=out:st={max(dur - 0.5, 0):.3f}:d=0.5,format=yuv420p"
    )
    run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(img), "-i", str(audio),
         "-filter_complex", f"[0:v]{vf}[v];[1:a]apad,atrim=0:{dur:.3f},aresample=48000[a]",
         "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
         "-ac", "2", str(out)])


# ---------------------------------------------------------------- sound design
ASSETS = Path(__file__).parent / "assets"
MUSIC_CREDIT = ('"{title}" Kevin MacLeod (incompetech.com)\n'
                "Licensed under Creative Commons: By Attribution 4.0 License\n"
                "http://creativecommons.org/licenses/by/4.0/")


def _lib(name):
    f = ASSETS / name / "library.json"
    return json.loads(f.read_text()) if f.exists() else {}


def _anchor_time(at, words, scene_dur):
    """`at` is seconds into the scene, or a word/phrase the narrator says."""
    if isinstance(at, (int, float)):
        return float(at)
    norm = lambda x: re.sub(r"[^\w']", "", x.lower())
    target = [norm(x) for x in str(at).split()]
    toks = [norm(w[2]) for w in words]
    for i in range(len(toks)):
        if toks[i:i + len(target)] == target:
            return words[i][0]
    return scene_dur * 0.5


def build_sound(spec, scenes_t, total, work, rnd):
    """Render music.wav (ducked later under the voice) and sfx.wav. Returns credit lines."""
    music_lib, sfx_lib = _lib("music"), _lib("sfx")
    credits, used_music = [], {}

    # ---- music: consecutive scenes with the same mood share one track
    segs = []
    for (start, end, words), sc in zip(scenes_t, spec["scenes"]):
        mood = sc.get("mood") or (segs[-1][0] if segs else spec.get("mood", "eerie"))
        if segs and segs[-1][0] == mood:
            segs[-1][2] = end
        else:
            segs.append([mood, start, end])
    inputs, chains = [], []
    for k, (mood, a, b) in enumerate(segs):
        tracks = music_lib.get(mood) or music_lib.get("eerie") or []
        if not tracks:
            continue
        choices = [x for x in tracks if x["title"] not in used_music] or tracks
        tr = rnd.choice(choices)
        used_music[tr["title"]] = 1
        a2 = max(a - 1.5, 0)
        seg = min(b + 2.0, total) - a2
        off = 0 if k == 0 else rnd.uniform(5, 40)
        trk_len = duration(ASSETS / "music" / tr["file"])
        off = min(off, max(trk_len - seg - 1, 0))
        n = inputs.count("-i")
        inputs += ["-ss", f"{off:.2f}", "-stream_loop", "-1", "-i", str(ASSETS / "music" / tr["file"])]
        chains.append(f"[{n}:a]atrim=0:{seg:.2f},asetpts=PTS-STARTPTS,aresample=48000,"
                      f"aformat=channel_layouts=stereo,afade=t=in:d=2.5,"
                      f"afade=t=out:st={max(seg - 3, 0):.2f}:d=3,adelay={int(a2 * 1000)}:all=1[m{n}]")
    for title in used_music:
        credits.append(MUSIC_CREDIT.format(title=title))
    _mix(inputs, chains, "m", total, work / "music.wav", vol=0.20)

    # ---- sound effects and per-scene ambience
    inputs, chains = [], []
    for (start, end, words), sc in zip(scenes_t, spec["scenes"]):
        events = list(sc.get("sfx", []))
        if sc.get("ambience"):
            events.append({"name": sc["ambience"], "at": 0, "loop": True, "vol": sc.get("ambience_vol", 0.22)})
        for ev in events:
            opts = sfx_lib.get(ev["name"]) or []
            if not opts:
                log(f"sfx '{ev['name']}' not in library, skipped")
                continue
            c = rnd.choice(opts)
            t0 = start + _anchor_time(ev.get("at", 0), words, end - start)
            length = (end - start - (t0 - start)) if ev.get("loop") else ev.get("len", 6)
            length = max(min(length, total - t0), 0.3)
            n = inputs.count("-i")
            inputs += (["-stream_loop", "-1"] if ev.get("loop") else []) + ["-i", str(ASSETS / c["file"])]
            fade = min(1.5, length / 3)
            chains.append(f"[{n}:a]atrim=0:{length:.2f},asetpts=PTS-STARTPTS,aresample=48000,"
                          f"aformat=channel_layouts=stereo,volume={ev.get('vol', 0.6)},"
                          f"afade=t=in:d={0.6 if ev.get('loop') else 0.05},"
                          f"afade=t=out:st={max(length - fade, 0):.2f}:d={fade:.2f},"
                          f"adelay={int(t0 * 1000)}:all=1[s{n}]")
            if c["license"] not in ("CC0", "Public domain"):
                credits.append(f"Sound: {c['title'][5:]} by {c['artist']} ({c['license']}), Wikimedia Commons")
    _mix(inputs, chains, "s", total, work / "sfx.wav", vol=0.75)
    return list(dict.fromkeys(credits))


def _mix(inputs, chains, prefix, total, out, vol):
    if not chains:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
             f"anullsrc=r=48000:cl=stereo", "-t", f"{total:.2f}", str(out)])
        return
    labels = "".join(f"[{prefix}{c.split(']')[0][1:].split(':')[0]}]" for c in chains)
    fc = ";".join(chains) + f";{labels}amix=inputs={len(chains)}:normalize=0:dropout_transition=0," \
         f"volume={vol},apad,atrim=0:{total:.2f}[out]"
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[out]",
         "-ar", "48000", "-ac", "2", str(out)])


def make_thumbnail(img, text, out, accent=(230, 20, 30)):
    """YouTube thumbnail: graded image, dark left side, huge glowing 2-3 line title."""
    im = Image.open(img).convert("RGB").resize((1280, 720), Image.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.35)
    im = ImageEnhance.Color(im).enhance(1.15)
    im = ImageEnhance.Sharpness(im).enhance(1.4)
    # left-side darkening so the text pops; vignette around the edges
    mask = Image.new("L", (1280, 720))
    md = ImageDraw.Draw(mask)
    for x in range(1280):
        md.line([(x, 0), (x, 720)], fill=int(max(0, 235 - x * 0.33)))
    im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), mask)
    vig = Image.new("L", (1280, 720), 0)
    ImageDraw.Draw(vig).ellipse((-200, -160, 1480, 880), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    im = Image.composite(im, Image.new("RGB", im.size, (0, 0, 0)), vig)

    words = text.upper().split()
    if len(words) <= 2:
        lines = words
    elif len(words) == 3:
        lines = [" ".join(words[:2]), words[2]] if len(words[2]) > 4 else [words[0], " ".join(words[1:])]
    else:
        half = (len(words) + 1) // 2
        lines = [" ".join(words[:half]), " ".join(words[half:])]
    d = ImageDraw.Draw(im)
    fonts = []
    for line in lines:
        size = 210
        f = ImageFont.truetype(FONT_TITLE, size)
        while d.textlength(line, font=f) > 700 and size > 80:
            size -= 6
            f = ImageFont.truetype(FONT_TITLE, size)
        fonts.append(f)
    heights = [f.size * 0.95 for f in fonts]
    y = (720 - sum(heights)) / 2 - 10
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    pos = []
    for line, f, hgt in zip(lines, fonts, heights):
        pos.append((50, y))
        gd.text((50, y), line, font=f, fill=accent + (255,), stroke_width=18, stroke_fill=accent + (255,))
        y += hgt
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    im = Image.alpha_composite(im.convert("RGBA"), glow)
    im = Image.alpha_composite(im, glow)
    d = ImageDraw.Draw(im)
    for i, (line, f, (x, yy)) in enumerate(zip(lines, fonts, pos)):
        fill = (255, 255, 255) if i < len(lines) - 1 else (255, 214, 0)
        d.text((x, yy), line, font=f, fill=fill, stroke_width=10, stroke_fill=(0, 0, 0))
    # accent bar under the title
    d.rectangle((54, y + 12, 54 + 260, y + 26), fill=accent)
    im.convert("RGB").save(out, quality=93)


def build(story_dir, name, _voice_override=None):
    try:
        return _build(story_dir, name, _voice_override)
    except VoiceFailed as e:
        default = FORMATS[kind(name)]["voice"]
        if _voice_override or str(e) == default:
            raise
        log(f"{name}: voice {e} keeps failing, rebuilding the whole video with {default}")
        work = story_dir / "out" / f"work_{name}"
        for pat in ("voice_*", "words_*", "clip_*", "joined*", "music.wav", "sfx.wav"):
            for f in work.glob(pat):
                f.unlink()
        return _build(story_dir, name, default)


def _build(story_dir, name, voice_override=None):
    story = json.loads((story_dir / "story.json").read_text())
    fmt = kind(name)
    spec = spec_for(story, name)
    cfg = dict(FORMATS[fmt])
    if spec.get("voice") in VOICES:     # variety: narrator voice chosen per story / per Short
        cfg["voice"] = spec["voice"]
    if voice_override:
        cfg["voice"] = voice_override
    work = story_dir / "out" / f"work_{name}"
    work.mkdir(parents=True, exist_ok=True)
    seed_base = random.Random(story["title"] + ("" if name in ("long", "short") else name)).randint(1, 10_000)

    timeline, clips, scenes_t, t = [], [], [], 0.0
    for i, sc in enumerate(spec["scenes"]):
        log(f"{name}: scene {i + 1}/{len(spec['scenes'])}")
        img = work / f"img_{i:02d}.jpg"
        stock_clip = work / f"stock_{i:02d}.mp4"
        use_stock = False
        if sc.get("stock"):   # real free stock footage (Pixabay) instead of an AI image
            try:
                import stock
                use_stock = stock.fetch(sc["stock"], stock_clip, seed=seed_base + i, vertical=fmt == "short")
            except Exception as e:  # noqa: BLE001
                log(f"{name}: stock video for scene {i + 1} failed ({e}), using an AI image")
            if use_stock and not img.exists():   # a still of the clip for caption placement
                run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", str(stock_clip), "-frames:v", "1",
                     "-vf", f"scale={cfg['w']}:{cfg['h']}:force_original_aspect_ratio=increase,crop={cfg['w']}:{cfg['h']}",
                     str(img)])
        if not use_stock:
            prompt = f"{sc['image']}, {shot_for(sc, i)}, {spec['style']}"
            fetch_image(prompt, cfg["img_w"], cfg["img_h"], seed_base + i, img)
        prev = work / f"img_{i - 1:02d}.jpg"
        # if the frame is nearly identical to the previous one, re-roll once with another framing
        if not use_stock and i > 0 and prev.exists() and not (work / f"img_{i:02d}.checked").exists():
            sim = similarity(img, prev)
            if sim > 0.80:
                log(f"{name}: scene {i + 1} too similar to previous ({sim:.0%}), regenerating with a new shot")
                img.unlink()
                alt = SHOTS[(i * 3 + 5) % len(SHOTS)]
                fetch_image(f"{sc['image']}, {alt}, {spec['style']}", cfg["img_w"], cfg["img_h"],
                            seed_base + i + 1000, img)
            (work / f"img_{i:02d}.checked").write_text("ok")
        mp3, wj = work / f"voice_{i:02d}.mp3", work / f"words_{i:02d}.json"
        words = restore_punctuation(sc["text"], tts(sc["text"], cfg, mp3, wj))
        dur = duration(mp3) + cfg["pad"] + (2.5 if fmt == "long" and i == 0 else 0)
        lead = 2.5 if fmt == "long" and i == 0 else 0  # silent title moment
        if lead:
            delayed = work / f"voice_{i:02d}_lead.m4a"
            if not delayed.exists():
                run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af",
                     f"adelay={int(lead * 1000)}|{int(lead * 1000)}", "-c:a", "aac", str(delayed)])
            mp3 = delayed
            words = [[a + lead, b + lead, x] for a, b, x in words]
        clip = work / f"clip_{i:02d}.mp4"
        if use_stock:
            stock_scene_clip(stock_clip, mp3, dur, cfg, clip)
        else:
            scene_clip(img, mp3, dur, cfg, i, clip, sc, words)
        cy = caption_y(img, cfg, fmt)
        if CONFIG.get("avatar", {}).get(fmt) and fmt == "short" and spec.get("avatar", cfg["voice"] in MALE_VOICES):
            cy = min(cy, int(cfg["h"] * 0.58))   # keep captions above the avatar
        timeline.append((t, words, t + dur, cy))
        scenes_t.append((t, t + dur, words))
        clips.append(clip)
        t += dur

    # YouTube chapters: scenes that carry a "chapter" field start a new chapter
    chapters = [(t0, sc["chapter"]) for (t0, _, _, _), sc in zip(timeline, spec["scenes"]) if sc.get("chapter")]
    if chapters:
        if chapters[0][0] > 1:
            chapters.insert(0, (0.0, "Intro"))
        chapters[0] = (0.0, chapters[0][1])
        fmt_t = lambda x: f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{int(x % 60):02d}" if x >= 3600 \
            else f"{int(x // 60):02d}:{int(x % 60):02d}"
        (story_dir / "out" / f"chapters_{name}.txt").write_text("\n".join(f"{fmt_t(t0)} {c}" for t0, c in chapters))

    lst = work / "list.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips))
    joined = work / "joined.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c", "copy", str(joined)])

    # the channel owner's talking avatar at the bottom of the frame (assets/avatar, avatar.py)
    if CONFIG.get("avatar", {}).get(fmt) and spec.get("avatar", cfg["voice"] in MALE_VOICES):
        try:
            import avatar
            if avatar.Avatar.available():
                gwords = [[t0 + a, t0 + b, x] for t0, ws, _, _ in timeline for a, b, x in ws]
                with_av = work / "joined_avatar.mp4"
                avatar.overlay(joined, with_av, gwords, cfg, fps=FPS, corner="left" if fmt == "short" else "right")
                joined = with_av
        except Exception as e:  # noqa: BLE001 - the avatar must never cost the video
            log(f"{name}: avatar overlay failed, continuing without it: {e}")

    ass = work / "captions.ass"
    build_ass(fmt, cfg, timeline, story.get("title") if fmt == "long" else None, ass,
              hook=spec.get("hook_text") or spec.get("tiktok_cover_text") if fmt == "short" else None)

    total = duration(joined)
    # Shorts: a ~2 s silent end card AFTER the twist, so the twist stays the last thing heard
    card = 0.0   # end card removed 2026-11-30: identical outro on every Short looked templated; Shorts now loop
    if card:
        w, h = cfg["w"], cfg["h"]
        with open(ass, "a", encoding="utf-8") as f:
            f.write(f"Dialogue: 2,{ass_time(total + 0.15)},{ass_time(total + card)},Cap,,0,0,0,,"
                    f"{{\\an5\\pos({w // 2},{int(h * 0.42)})\\fs120\\c&H0000D7FF&\\fad(150,0)}}SUBSCRIBE\n")
            f.write(f"Dialogue: 2,{ass_time(total + 0.45)},{ass_time(total + card)},Cap,,0,0,0,,"
                    f"{{\\an5\\pos({w // 2},{int(h * 0.50)})\\fs62\\fad(150,0)}}"
                    f"FOR A NEW STORY EVERY NIGHT\n")
            f.write(f"Dialogue: 2,{ass_time(total + 0.75)},{ass_time(total + card)},Cap,,0,0,0,,"
                    f"{{\\an5\\pos({w // 2},{int(h * 0.59)})\\fs84\\fad(150,0)}}LIKE IF IT GOT YOU\n")
    out = story_dir / "out" / f"{name}.mp4"
    credits = build_sound(spec, scenes_t, total, work, random.Random(story["title"] + name))
    (story_dir / "out" / f"credits_{name}.txt").write_text("\n\n".join(credits))
    # music ducks under the narration; sfx sit on top untouched
    # ass filter resolves paths relative to cwd, so run from the work dir
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined.resolve()),
           "-i", "music.wav", "-i", "sfx.wav", "-filter_complex",
           # narration: clean low end, even out level, lift it well above music and effects
           f"[0:a]apad=pad_dur={card:.2f},highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=10:release=200:makeup=2,"
           "volume=1.5,asplit=2[v][key];"
           "[1:a][key]sidechaincompress=threshold=0.015:ratio=10:attack=30:release=600:makeup=1[md];"
           "[v][md][2:a]amix=inputs=3:normalize=0:duration=first,"
           "loudnorm=I=-14:TP=-1.5:LRA=11[a];"
           f"[0:v]tpad=stop_mode=clone:stop_duration={card:.2f},"
           f"drawbox=enable='gte(t,{total:.2f})':color=black@0.45:t=fill,"
           f"ass=captions.ass:fontsdir={FONT_DIR.resolve()},"
           f"fade=t=out:st={max(total + card - (0.4 if card or fmt == 'short' else 1.5), 0):.2f}"
           f":d={0.4 if card or fmt == 'short' else 1.5}[vv]",
           "-map", "[vv]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", str(out.resolve())]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        raise RuntimeError("final render failed")

    if fmt == "long":
        thumb_bg = work / "thumb_bg.jpg"
        if story.get("thumbnail_image"):
            fetch_image(story["thumbnail_image"], 1920, 1080, seed_base + 99, thumb_bg,
                        models=[CONFIG.get("thumbnail_model", CONFIG["image_models"][0]), CONFIG["image_models"][0]])
        make_thumbnail(thumb_bg if thumb_bg.exists() else work / "img_00.jpg",
                       story.get("thumbnail_text", story["title"].split("|")[0]),
                       story_dir / "out" / "long_thumb.jpg")
    log(f"{name}: done -> {out} ({total / 60:.1f} min)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story_dir")
    ap.add_argument("--only", help="long, short, short_1 ... (default: everything the story defines)")
    a = ap.parse_args()
    sd = Path(a.story_dir)
    story = json.loads((sd / "story.json").read_text())
    names = [a.only] if a.only else targets(story)
    for name in sorted(names, key=lambda n: n == "long"):  # Shorts first, they are quick
        build(sd, name)


if __name__ == "__main__":
    main()
