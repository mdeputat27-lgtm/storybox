#!/usr/bin/env python3
"""Moonlit Tales sleep-story builder (second channel).

A sleep video is different from a StoryBox horror video:
  * slow, soft narration, long scenes (one image per ~1-2 minutes), no captions;
  * a very slow pan over each picture, dark and calm grading;
  * calm piano music + a soft ambience bed (rain, fire, stream...) under the voice;
  * after the story ends the ambience keeps playing for `outro_minutes` over a dimmed
    last picture, so the video carries people through the night.

Usage:
    python3 sleep_build.py sleep/001-the-lamplighter

story.json fields (see SLEEP_STYLE.md): channel="moonlit", title, description, tags,
style, scenes[{text, image}], thumbnail_image, thumbnail_text, ambience, outro_minutes.
Output in <story>/out/: long.mp4, long_thumb.jpg, credits_long.txt, length.txt

Shorts (optional `shorts` list, see SLEEP_STYLE.md): vertical ~60 s calm moments that send viewers
to the full story -> short_1.mp4 ... with soft serif captions, music and the same ambience.
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from build import (ASSETS, CONFIG, MUSIC_CREDIT, ass_time, duration, fetch_image, log,  # noqa: E402
                   restore_punctuation, run, targets, tts)

FONT_DIR = ASSETS / "fonts"
SERIF = str(FONT_DIR / "CormorantGaramond-SemiBold.ttf")
SERIF_IT = str(FONT_DIR / "CormorantGaramond-MediumItalic.ttf")
CHANNEL_NAME = "Moonlit Tales"

W, H, FPS = 1920, 1080, 15   # slow pans look smooth at 15 fps and it halves the render time
VOICE = dict(voice="en-GB-SoniaNeural", rate="-12%", pitch="-2Hz")
SCENE_PAUSE = 2.4     # silence after each scene (seconds)
INTRO = 7.0           # title card before the narration starts
FADE = 2.0            # picture cross-fade through black between scenes
PAN = 1.10            # picture is upscaled by this factor, then slowly panned
GRADE = "eq=brightness=-0.03:saturation=0.82:contrast=0.97,vignette=PI/4"


def encode(img, vf, dur, out, fps=FPS):
    """Render a still (decoded once, then repeated by the loop filter) through `vf` for `dur` seconds."""
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(img), "-vf",
         f"loop=loop=-1:size=1:start=0,setpts=N/{fps}/TB,{vf},format=yuv420p",
         "-t", f"{dur:.3f}", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast",
         "-tune", "stillimage", "-crf", "22", "-g", str(fps * 10), "-an", str(out)])


def graded(img, sw, sh, extra=""):
    """Scale + colour-grade the still ONCE (doing it per frame is far too slow for 2-hour videos)."""
    out = img.with_name(img.stem + f"_g{sw}{'d' if extra else ''}.png")
    if not out.exists():
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(img), "-vf",
             f"scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},{GRADE}{extra}",
             "-frames:v", "1", str(out)])
    return out


def scene_video(img, dur, idx, out, title_files=None):
    """Still picture with a very slow pan (direction alternates), soft fades, optional title card."""
    if out.exists():
        return
    sw, sh = int(W * PAN) // 2 * 2, int(H * PAN) // 2 * 2
    img = graded(img, sw, sh)
    dx, dy = sw - W, sh - H
    path = [("0", "0", f"{dx}", f"{dy}"), (f"{dx}", "0", "0", f"{dy}"),
            (f"{dx}", f"{dy}", "0", "0"), ("0", f"{dy}", f"{dx}", "0")][idx % 4]
    x = f"{path[0]}+({path[2]}-{path[0]})*t/{dur:.3f}"
    y = f"{path[1]}+({path[3]}-{path[1]})*t/{dur:.3f}"
    vf = (f"crop={W}:{H}:x='{x}':y='{y}',"
          f"fade=t=in:st=0:d={FADE},fade=t=out:st={max(dur - FADE, 0):.3f}:d={FADE}")
    if title_files:
        main_txt, kicker_txt = title_files
        vf += (f",drawbox=x=0:y=0:w=iw:h=ih:color=black@0.35:t=fill:enable='lt(t,{INTRO})',"
               f"drawtext=fontfile='{SERIF}':textfile='{main_txt}':fontsize=96:fontcolor=0xFFF3D6:"
               f"x=(w-tw)/2:y=h/2-110:alpha='if(lt(t,1),t,if(lt(t,{INTRO - 1.5}),1,max(0,({INTRO}-t)/1.5)))',"
               f"drawtext=fontfile='{SERIF_IT}':textfile='{kicker_txt}':fontsize=50:fontcolor=0xF2CF85:"
               f"x=(w-tw)/2:y=h/2+20:alpha='if(lt(t,1.5),max(0,t-0.5),if(lt(t,{INTRO - 1.5}),1,max(0,({INTRO}-t)/1.5)))'")
    encode(img, vf, dur, out)


def outro_video(img, dur, work, text_file):
    """Dimmed last picture for the ambience-only part, with a gentle 'sleep well' line.

    Only the first 30 s are rendered with the text; the rest is one 60 s static chunk repeated
    with stream copy, so an hour of outro costs seconds instead of minutes. Returns the clip list."""
    img = graded(img, W, H, ",eq=brightness=-0.12:saturation=0.7")
    head, chunk = work / "clip_outro_head.mp4", work / "clip_outro_chunk.mp4"
    if not head.exists():
        encode(img, f"drawtext=fontfile='{SERIF_IT}':textfile='{text_file}':fontsize=64:fontcolor=0xFFF3D6:"
                    "x=(w-tw)/2:y=h*0.80:alpha='if(lt(t,3),t/3,if(lt(t,20),1,if(lt(t,24),(24-t)/4,0)))',"
                    "fade=t=in:st=0:d=3", 30, head)
    if not chunk.exists():
        encode(img, "null", 60, chunk)
    return [head] + [chunk] * max(int(round((dur - 30) / 60)), 0)


def music_bed(total, fade_at, out, rnd):
    """Calm tracks back to back (shuffled), fading out after the story ends."""
    lib = json.loads((ASSETS / "music" / "library.json").read_text()).get("calm", [])
    tracks = lib[:]
    rnd.shuffle(tracks)
    lst, t, used = [], 0.0, []
    while t < fade_at + 30 and tracks:
        tr = tracks[len(lst) % len(tracks)]
        lst.append(tr)
        if tr["title"] not in used:
            used.append(tr["title"])
        t += duration(ASSETS / "music" / tr["file"])
    listfile = out.with_suffix(".txt")
    listfile.write_text("".join(f"file '{(ASSETS / 'music' / x['file']).resolve()}'\n" for x in lst))
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listfile),
         "-af", f"aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=4,"
                f"afade=t=out:st={fade_at:.2f}:d=30,apad,atrim=0:{total:.2f}",
         "-ar", "48000", "-ac", "2", str(out)])
    return [MUSIC_CREDIT.format(title=x) for x in used]


def ambience_bed(name, total, story_end, out, rnd):
    """Looped ambience; quiet under the voice, a little louder once the story is over."""
    lib = json.loads((ASSETS / "sfx" / "library.json").read_text())
    opts = lib.get(name) or lib.get("rain")
    if name == "rain":   # the other rain file has thunder in it - not for sleeping
        opts = [o for o in opts if "Thunder" not in o["title"]] or opts
    c = rnd.choice(opts)
    vol = f"min(0.34,0.16+max(0,t-{story_end:.2f})*0.004)"
    run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(ASSETS / c["file"]),
         "-af", f"aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.2f},"
                f"volume='{vol}':eval=frame,afade=t=in:d=5,afade=t=out:st={total - 20:.2f}:d=20",
         "-ar", "48000", "-ac", "2", str(out)])
    return [] if c["license"] in ("CC0", "Public domain") else \
        [f"Sound: {c['title'][5:]} by {c['artist']} ({c['license']})"]


def make_thumbnail(img, text, badge, out):
    """Calm thumbnail: soft dark-blue grade, cream serif title, gold badge, channel mark."""
    im = Image.open(img).convert("RGB").resize((1280, 720), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(0.9)
    im = ImageEnhance.Brightness(im).enhance(0.92)
    shade = Image.new("L", (1280, 720))
    sd = ImageDraw.Draw(shade)
    for x in range(1280):
        sd.line([(x, 0), (x, 720)], fill=int(max(0, 215 - x * 0.30)))
    im.paste(Image.new("RGB", im.size, (8, 10, 36)), (0, 0), shade)
    d = ImageDraw.Draw(im)
    words = text.split()
    half = (len(words) + 1) // 2 if len(words) > 2 else len(words)
    lines = [" ".join(words[:half]), " ".join(words[half:])] if len(words) > 2 else [text]
    lines = [ln for ln in lines if ln]
    size = 120
    f = ImageFont.truetype(SERIF, size)
    while max(d.textlength(ln, font=f) for ln in lines) > 640 and size > 60:
        size -= 4
        f = ImageFont.truetype(SERIF, size)
    y = 360 - len(lines) * size * 0.5
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i, ln in enumerate(lines):
        gd.text((60, y + i * size * 1.0), ln, font=f, fill=(255, 210, 140, 200))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    im = Image.alpha_composite(im.convert("RGBA"), glow)
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        d.text((60, y + i * size * 1.0), ln, font=f, fill=(255, 243, 214), stroke_width=2,
               stroke_fill=(10, 10, 30))
    bf = ImageFont.truetype(SERIF, 40)
    bw = d.textlength(badge, font=bf)
    d.rounded_rectangle((60, 60, 60 + bw + 44, 120), radius=30, fill=(242, 207, 133))
    d.text((82, 66), badge, font=bf, fill=(20, 18, 50))
    mark = ASSETS / "brand" / "moonlit_avatar.png"
    x0 = 60
    if mark.exists():
        av = Image.open(mark).convert("RGB").resize((56, 56), Image.LANCZOS)
        m = Image.new("L", (56, 56), 0)
        ImageDraw.Draw(m).ellipse((0, 0, 55, 55), fill=255)
        im.paste(av, (60, 626), m)
        x0 = 130
    d.text((x0, 632), CHANNEL_NAME, font=ImageFont.truetype(SERIF_IT, 38), fill=(225, 220, 255))
    im.convert("RGB").save(out, quality=93)


def safe_tts(text, voice, mp3, wj):
    """Edge TTS sometimes returns 'No audio was received' for minutes at a time.
    build.tts already retries 4x quickly; here we wait longer between rounds before giving up."""
    import time
    for rnd_ in range(6):
        try:
            return tts(text, voice, mp3, wj)
        except RuntimeError:
            mp3.unlink(missing_ok=True)
            wait = 30 * (rnd_ + 1)
            log(f"sleep: narration service not answering, retrying in {wait}s ({rnd_ + 1}/6)")
            time.sleep(wait)
    raise RuntimeError("tts failed after long retries")


def length_label(seconds):
    h = seconds / 3600
    if h < 1:
        return f"{int(round(seconds / 60 / 5) * 5)} Minutes"
    h = int(h * 2 + 0.1) / 2   # round DOWN to the half hour (1h46 -> "1.5 Hours"), never overstate
    return f"{h:g} Hour" + ("" if h == 1 else "s")


def build(story_dir):
    story = json.loads((story_dir / "story.json").read_text())
    work = story_dir / "out" / "work_long"
    work.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(story["title"])
    seed_base = rnd.randint(1, 10_000)
    voice = dict(VOICE, **{k: story[k] for k in ("voice", "rate", "pitch") if k in story})

    main, _, kicker = story["title"].partition("|")
    (work / "title_main.txt").write_text(main.strip())
    (work / "title_kicker.txt").write_text((kicker.strip() or CHANNEL_NAME))
    (work / "outro.txt").write_text(story.get("outro_text", "Sleep well."))

    clips, voice_parts, t = [], [], 0.0
    n = len(story["scenes"])
    # narration streams at roughly real time, so voice 4 scenes at once (40 min of text -> ~10 min)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda i: safe_tts(story["scenes"][i]["text"], voice, work / f"voice_{i:02d}.mp3",
                                    work / f"words_{i:02d}.json"), range(n)))
    log(f"sleep: narration ready ({n} scenes)")
    for i, sc in enumerate(story["scenes"]):
        log(f"sleep: scene {i + 1}/{n}")
        img = work / f"img_{i:02d}.jpg"
        fetch_image(f"{sc['image']}, {story['style']}", W, H, seed_base + i, img)
        mp3, wj = work / f"voice_{i:02d}.mp3", work / f"words_{i:02d}.json"
        safe_tts(sc["text"], voice, mp3, wj)
        lead = INTRO if i == 0 else 0.0
        dur = lead + duration(mp3) + SCENE_PAUSE
        part = work / f"voice_{i:02d}.wav"
        if not part.exists():
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af",
                 f"aresample=48000,aformat=channel_layouts=stereo,adelay={int(lead * 1000)}:all=1,"
                 f"apad,atrim=0:{dur:.3f}", "-ar", "48000", "-ac", "2", str(part)])
        clip = work / f"clip_{i:02d}.mp4"
        scene_video(img, dur, i, clip,
                    (work / "title_main.txt", work / "title_kicker.txt") if i == 0 else None)
        clips.append(clip)
        voice_parts.append(part)
        t += dur
    story_end = t

    outro_s = float(story.get("outro_minutes", 60)) * 60
    if outro_s > 0:
        last = work / f"img_{n - 1:02d}.jpg"
        outro_img = work / "img_outro.jpg"
        if story.get("outro_image"):
            fetch_image(f"{story['outro_image']}, {story['style']}", W, H, seed_base + 500, outro_img)
        outro_clips = outro_video(outro_img if outro_img.exists() else last, outro_s, work, work / "outro.txt")
        clips += outro_clips
        outro_s = 30 + 60 * (len(outro_clips) - 1)
    total = story_end + outro_s

    (work / "list.txt").write_text("".join(f"file '{c.name}'\n" for c in clips))
    video = work / "video.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"),
         "-c", "copy", str(video)])
    (work / "voice_list.txt").write_text("".join(f"file '{p.name}'\n" for p in voice_parts))
    voice_wav = work / "voice.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "voice_list.txt"),
         "-c", "copy", str(voice_wav)])

    credits = music_bed(total, story_end, work / "music.wav", rnd)
    credits += ambience_bed(story.get("ambience", "rain"), total, story_end, work / "amb.wav", rnd)

    log("sleep: mixing audio")
    audio = work / "mix.m4a"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_wav), "-i", str(work / "music.wav"),
         "-i", str(work / "amb.wav"), "-filter_complex",
         "[0:a]highpass=f=80,lowpass=f=9000,acompressor=threshold=-22dB:ratio=2.5:attack=20:release=300:makeup=2,"
         "apad,atrim=0:" + f"{total:.2f}" + ",asplit=2[v][key];"
         "[1:a]volume=0.22[m];[m][key]sidechaincompress=threshold=0.02:ratio=4:attack=80:release=1200[md];"
         "[v][md][2:a]amix=inputs=3:normalize=0:duration=longest,"
         "loudnorm=I=-19:TP=-2:LRA=9[a]",
         "-map", "[a]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", str(audio)])

    out = story_dir / "out" / "long.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out)])
    (story_dir / "out" / "credits_long.txt").write_text("\n\n".join(dict.fromkeys(credits)))
    real = duration(out)
    (story_dir / "out" / "length.txt").write_text(length_label(real))

    thumb_bg = work / "thumb_bg.jpg"
    if story.get("thumbnail_image"):
        fetch_image(f"{story['thumbnail_image']}, {story['style']}", 1920, 1080, seed_base + 99, thumb_bg,
                    models=[CONFIG.get("thumbnail_model", CONFIG["image_models"][0]), CONFIG["image_models"][0]])
    make_thumbnail(thumb_bg if thumb_bg.exists() else work / "img_00.jpg",
                   story.get("thumbnail_text", main.strip()),
                   f"{length_label(real).upper()}  ·  SLEEP STORY",
                   story_dir / "out" / "long_thumb.jpg")
    log(f"sleep: done -> {out} ({real / 60:.1f} min, story {story_end / 60:.1f} min)")
    return out


# ---------------------------------------------------------------- Shorts
SW, SH, SFPS = 1080, 1920, 30
SHORT_VOICE_RATE = "-8%"     # a touch quicker than the long video, still calm
END_CARD = 4.5               # seconds of the subscribe / comment end card


def short_ass(words, lead, total, cover, path, comment=""):
    """Calm captions: 3-5 words at a time, cream serif, soft fade; cover line at the top; end card."""
    def esc(t):
        return t.replace("{", "(").replace("}", ")")
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {SW}", f"PlayResY: {SH}", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        "Style: Cap,Cormorant Garamond SemiBold,92,&H00D6F3FF,&H00D6F3FF,&H00301010,&H64000000,0,0,0,0,100,100,1,0,1,4,2,5,90,90,0,1",
        "Style: Cover,Cormorant Garamond SemiBold,84,&H0085CFF2,&H0085CFF2,&H00301010,&H64000000,0,0,0,0,100,100,1,0,1,4,2,8,80,80,260,1",
        "Style: End,Cormorant Garamond SemiBold,86,&H00D6F3FF,&H00D6F3FF,&H00301010,&H64000000,0,0,0,0,100,100,1,0,1,4,2,5,80,80,0,1",
        "Style: Ask,Cormorant Garamond Medium,70,&H0085CFF2,&H0085CFF2,&H00301010,&H64000000,0,1,0,0,100,100,1,0,1,3,2,5,80,80,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if cover:
        lines.append(f"Dialogue: 1,{ass_time(0.2)},{ass_time(total - END_CARD)},Cover,,0,0,0,,{{\\fad(600,600)}}{esc(cover)}")
    chunks, cur = [], []
    for wd in words:
        cur.append(wd)
        w = wd[2].rstrip('"\'')
        if len(cur) >= 5 or w.endswith((".", "!", "?")) or (w.endswith((",", ";", ":")) and len(cur) >= 3):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    for i, ch in enumerate(chunks):
        a = lead + ch[0][0]
        b = lead + (chunks[i + 1][0][0] if i + 1 < len(chunks) else ch[-1][1] + 0.5)
        text = esc(" ".join(x[2] for x in ch))
        lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,,0,0,0,,{{\\fad(150,150)\\pos({SW // 2},{int(SH * 0.70)})}}{text}")
    # end card: subscribe line + the comment question (calls to action stay calm and short)
    lines.append(f"Dialogue: 0,{ass_time(total - END_CARD)},{ass_time(total)},End,,0,0,0,,"
                 f"{{\\fad(500,0)\\pos({SW // 2},{int(SH * 0.42)})}}Subscribe for a new\\Nsleep story every night")
    lines.append(f"Dialogue: 0,{ass_time(total - END_CARD + 0.6)},{ass_time(total)},Ask,,0,0,0,,"
                 f"{{\\fad(500,0)\\pos({SW // 2},{int(SH * 0.58)})}}"
                 + (esc(comment) + "\\NTell me in the comments" if comment else f"Full story on {CHANNEL_NAME}"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def calm_hook(img, spec, story, anim):
    """First seconds of a Short as real AI video (Kling via Higgsfield, prepaid credits).
    Any failure (no key, credits used up) returns False and the Short keeps the plain slow pan."""
    try:
        import hooks
        move = spec.get("hook_motion") or ("very slow gentle movement: soft light flickers, steam, snow or leaves "
                                           "drift, a slow calm camera push in")
        prompt = (f"{move}. {spec['image']}. Calm, cozy, peaceful bedtime atmosphere, soft light, slow and gentle, "
                  f"consistent with the first frame, nothing scary, no fast motion, no text, no captions, no cuts. "
                  f"{story.get('style', '')}")[:2000]
        return hooks.animate(img, prompt, anim, seconds=int(CONFIG.get("hook_seconds", 5)), force=True)
    except Exception as e:  # noqa: BLE001 - an animation failure must never cost the video
        log(f"sleep: animated hook skipped: {e}")
        return False


def build_short(story_dir, idx):
    story = json.loads((story_dir / "story.json").read_text())
    spec = story["shorts"][idx]
    name = f"short_{idx + 1}"
    work = story_dir / "out" / f"work_{name}"
    work.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(story["title"] + name)
    img = work / "img.jpg"
    fetch_image(f"{spec['image']}, vertical composition, {story['style']}", SW, SH, rnd.randint(1, 10_000), img)
    voice = dict(VOICE, rate=SHORT_VOICE_RATE, **{k: story[k] for k in ("voice", "pitch") if k in story})
    mp3, wj = work / "voice.mp3", work / "words.json"
    words = restore_punctuation(spec["text"], safe_tts(spec["text"], voice, mp3, wj))
    lead = 0.6
    total = lead + duration(mp3) + 0.8 + END_CARD

    sw, sh = int(SW * PAN) // 2 * 2, int(SH * PAN) // 2 * 2
    g = graded(img, sw, sh)
    clip = work / "clip.mp4"
    if not clip.exists():
        dy = sh - SH
        encode(g, f"crop={SW}:{SH}:x='{(sw - SW) // 2}':y='{dy}-{dy}*t/{total:.3f}',"
                  f"fade=t=in:st=0:d=0.8,fade=t=out:st={total - 0.8:.3f}:d=0.8", total, clip, fps=SFPS)
    anim = work / "anim.mp4"
    if CONFIG.get("moonlit_animated_hooks") and calm_hook(img, spec, story, anim):
        hooked = work / "clip_hook.mp4"
        if not hooked.exists():
            a = min(duration(anim), total - END_CARD)
            x = 0.8   # the AI clip dissolves into the slow pan, so the end frames don't have to match
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-i", str(anim), "-filter_complex",
                 f"[1:v]scale={SW}:{SH}:force_original_aspect_ratio=increase,crop={SW}:{SH},fps={SFPS},"
                 f"setpts=PTS-STARTPTS,trim=0:{a:.3f},{GRADE},format=yuva420p,"
                 f"fade=t=out:st={a - x:.3f}:d={x}:alpha=1[h];"
                 "[0:v][h]overlay=eof_action=pass,format=yuv420p[v]",
                 "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an",
                 "-t", f"{total:.3f}", str(hooked)])
        clip = hooked
    ass = work / "captions.ass"
    short_ass(words, lead, total, spec.get("cover_text", ""), ass, spec.get("comment_prompt", ""))

    lib = json.loads((ASSETS / "music" / "library.json").read_text()).get("calm", [])
    tr = rnd.choice(lib)
    off = rnd.uniform(0, max(duration(ASSETS / "music" / tr["file"]) - total - 2, 0))
    sfx = json.loads((ASSETS / "sfx" / "library.json").read_text())
    amb_opts = [o for o in (sfx.get(story.get("ambience", "rain")) or sfx["rain"]) if "Thunder" not in o["title"]]
    amb = rnd.choice(amb_opts)
    out = story_dir / "out" / f"{name}.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip.resolve()), "-i", str(mp3.resolve()),
           "-ss", f"{off:.2f}", "-i", str((ASSETS / "music" / tr["file"]).resolve()),
           "-stream_loop", "-1", "-i", str((ASSETS / amb["file"]).resolve()), "-filter_complex",
           f"[1:a]adelay={int(lead * 1000)}:all=1,highpass=f=80,acompressor=threshold=-22dB:ratio=2.5:makeup=2,"
           f"apad,atrim=0:{total:.2f}[v];"
           f"[2:a]atrim=0:{total:.2f},asetpts=PTS-STARTPTS,volume=0.20,afade=t=in:d=1.5,"
           f"afade=t=out:st={total - 2:.2f}:d=2[m];"
           f"[3:a]atrim=0:{total:.2f},asetpts=PTS-STARTPTS,volume=0.16,afade=t=in:d=1,"
           f"afade=t=out:st={total - 2:.2f}:d=2[b];"
           "[v][m][b]amix=inputs=3:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=9[a];"
           f"[0:v]ass=captions.ass:fontsdir={FONT_DIR.resolve()}[vv]",
           "-map", "[vv]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{total:.2f}",
           "-movflags", "+faststart", str(out.resolve())]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        raise RuntimeError("short render failed")
    (story_dir / "out" / f"credits_{name}.txt").write_text(MUSIC_CREDIT.format(title=tr["title"]))
    log(f"sleep: {name} done -> {out} ({total:.0f} s)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story_dir")
    ap.add_argument("--only", help="long, short_1 ... (default: everything the story defines)")
    a = ap.parse_args()
    sd = Path(a.story_dir)
    names = [a.only] if a.only else targets(json.loads((sd / "story.json").read_text()))
    up = sd / "out" / "uploaded.json"
    done = json.loads(up.read_text()) if up.exists() else {}
    for n in sorted(names, key=lambda n: n == "long"):   # Shorts first, they are quick
        if n in done and not a.only:
            log(f"sleep: {n} already uploaded (https://youtu.be/{done[n]}), not rebuilding")
            continue
        if n == "long":
            build(sd)
        else:
            build_short(sd, int(n.split("_")[1]) - 1)


if __name__ == "__main__":
    main()
