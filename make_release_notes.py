#!/usr/bin/env python3
"""Write TikTok posting notes (captions, cover text, best times) for a story's Shorts."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build import spec_for, targets  # noqa: E402

TIMES = ["18:52", "20:52", "22:52", "optional extra", "optional extra"]  # matches the phone reminders (Kyiv)

sd = Path(sys.argv[1])
repo, tag = sys.argv[2], sys.argv[3]
story = json.loads((sd / "story.json").read_text())
lines = [f"# TikTok — {story['title'].split('|')[0].strip().title()}", "",
         "Download each video on your phone, open TikTok → + → Upload, paste the caption, "
         "type the cover text, post at the suggested time (Kyiv).",
         "Tip: on a computer, tiktok.com/tiktokstudio/upload lets you SCHEDULE all 5 at once (Settings → Schedule).", ""]
for i, name in enumerate(n for n in targets(story) if n != "long"):
    sp = spec_for(story, name)
    cap = sp.get("tiktok_caption") or (sp["title"].split("#")[0].strip() + "\n\n#horrortok #scarystories #creepy #storytime #fyp")
    lines += [f"## {i + 1}. {sp['title'].split('#')[0].strip()}",
              f"⏰ Post at **{TIMES[i % len(TIMES)]}** (Kyiv)",
              f"🎬 Video: https://github.com/{repo}/releases/download/{tag}/{name}.mp4",
              *([f"🖼 Cover text: **{sp['tiktok_cover_text']}**"] if sp.get("tiktok_cover_text") else []),
              "", "Caption:", "```", cap, "```", ""]
parts_json = sd / "out" / "tiktok_parts.json"
if parts_json.exists():
    parts = json.loads(parts_json.read_text())
    lines += ["---", "", f"# Full story in {len(parts)} parts (over 1 minute each, eligible for TikTok Creator Rewards)",
              "Post them in order, ~1-2 hours apart, the next evening; pin Part 1 on the profile.", ""]
    for p in parts:
        lines += [f"## Part {p['part']}/{p['of']} ({p['seconds'] // 60}:{p['seconds'] % 60:02d})",
                  f"🎬 Video: https://github.com/{repo}/releases/download/{tag}/{p['file']}",
                  f"🖼 Cover text: **{p['cover']}**", "", "Caption:", "```", p["caption"], "```", ""]
(sd / "out" / "TIKTOK.md").write_text("\n".join(lines))
print("\n".join(lines))
