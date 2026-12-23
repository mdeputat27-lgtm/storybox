#!/usr/bin/env python3
"""Render (if needed) and upload a cartoon episode: cartoons/NNN-slug/{episode.py, meta.json}.

meta.json: channel, title, description, tags, and "privacy": public | private | unlisted | scheduled.
"scheduled" publishes at the next meta["hour"] o'clock Kyiv time (default 23).
Writes <folder>/out/uploaded.json; folders already uploaded are skipped.
"""
import json, subprocess, sys
from pathlib import Path
from upload import youtube, upload, upcoming_slots

if sys.argv[1:2] == ["--cancel"]:
    # keep a scheduled cartoon private: python3 cartoon_upload.py --cancel VIDEO_ID [channel]
    vid = sys.argv[2]; yt = youtube(sys.argv[3] if len(sys.argv) > 3 else "storybox")
    yt.videos().update(part="status", body={"id": vid, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}).execute()
    print("cancelled publication of", vid); sys.exit()

for arg in sys.argv[1:]:
    d = Path(arg); out = d / "out" / "uploaded.json"
    if out.exists():
        print("already uploaded:", d); continue
    meta = json.loads((d / "meta.json").read_text())
    video = d / "video.mp4"
    if not video.exists():
        subprocess.run([sys.executable, str(d / "episode.py"), str(video)], check=True)
    privacy = meta.get("privacy", "public"); when = None
    if privacy == "scheduled":
        when = upcoming_slots([meta.get("hour", 23)], 1)[0]
    yt = youtube(meta.get("channel", "storybox"))
    vid = upload(yt, video, meta, "private" if when else privacy, d / "thumb.jpg", publish_at=when)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"video": vid, "publish_at": when}, indent=2) + "\n")
