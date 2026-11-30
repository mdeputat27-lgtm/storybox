#!/usr/bin/env python3
"""Cut a story's long video into vertical TikTok parts ("PART 1/4" ...), each 1.5-3 minutes,
split on scene boundaries. TikTok pays creators only for videos over 1 minute, and part series
send viewers to the profile for the next part.

    python3 tiktok_parts.py stories/021-slug        # writes out/tiktok_part_N.mp4 + out/tiktok_parts.json
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build import FONT_DIR, duration  # noqa: E402

MIN_PART, TARGET = 75.0, 150.0


def boundaries(work):
    """Start times of every scene in the long video."""
    t, out = 0.0, []
    for c in sorted(work.glob("clip_[0-9][0-9].mp4")):
        out.append(t)
        t += duration(c)
    return out, t


def plan(starts, total):
    parts, cur = [], 0.0
    for s in starts[1:]:
        if s - cur >= TARGET:
            parts.append((cur, s))
            cur = s
    parts.append((cur, total))
    if len(parts) > 1 and parts[-1][1] - parts[-1][0] < MIN_PART:   # merge a short tail
        a, _ = parts[-2]
        parts[-2:] = [(a, total)]
    return parts


def esc(t):
    return t.replace("\\", "").replace("'", "’").replace(":", "\\:").replace(",", "\\,")


def main(sd):
    sd = Path(sd)
    out, work = sd / "out", sd / "out" / "work_long"
    long_mp4 = out / "long.mp4"
    if not long_mp4.exists():
        print("no long video, no TikTok parts")
        return
    story = json.loads((sd / "story.json").read_text())
    title = story["title"].split("|")[0].strip()
    starts, total = boundaries(work)
    total = min(total, duration(long_mp4))
    parts = plan(starts or [0.0], total)
    n = len(parts)
    font = (FONT_DIR / "Inter-Black.otf").resolve()
    meta = []
    for i, (a, b) in enumerate(parts, 1):
        dst = out / f"tiktok_part_{i}.mp4"
        top = esc(f"PART {i}/{n}")
        bottom = esc("FOLLOW FOR PART %d" % (i + 1) if i < n else "THE END. FOLLOW FOR MORE")
        vf = ("[0:v]split=2[bg][fg];"
              "[bg]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=8:2,eq=brightness=-0.25,scale=1080:1920[bgb];"
              "[fg]scale=1080:-2[fgs];[bgb][fgs]overlay=0:(H-h)/2,"
              f"drawtext=fontfile={font}:text='{top}':fontsize=96:fontcolor=0xFFD700:borderw=6:x=(w-tw)/2:y=330,"
              f"drawtext=fontfile={font}:text='{bottom}':fontsize=58:fontcolor=white:borderw=5:x=(w-tw)/2:y=h-430,"
              "format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{a:.2f}", "-to", f"{b:.2f}", "-i", str(long_mp4),
                        "-filter_complex", vf, "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dst)], check=True)
        meta.append({"file": dst.name, "part": i, "of": n, "seconds": round(b - a),
                     "caption": f"{title.title()} — Part {i}/{n} 👀 "
                                + ("Part %d is on my profile. " % (i + 1) if i < n else "Did you see the ending coming? ")
                                + "#horrortok #scarystories #storytime #creepy #fyp",
                     "cover": f"PART {i}"})
        print(f"part {i}/{n}: {a:.0f}-{b:.0f}s -> {dst.name}")
    (out / "tiktok_parts.json").write_text(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
