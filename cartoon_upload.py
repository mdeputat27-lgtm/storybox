#!/usr/bin/env python3
"""Upload a finished cartoon (cartoons/NNN-slug/video.mp4 + meta.json) to YouTube.

Usage: python3 cartoon_upload.py cartoons/001-dont-turn-off-the-lamp
Writes <folder>/out/uploaded.json with the video id; skips folders already uploaded.
"""
import json, sys
from pathlib import Path
from upload import youtube, upload

for arg in sys.argv[1:]:
    d = Path(arg); out = d / "out" / "uploaded.json"
    if out.exists():
        print("already uploaded:", d); continue
    meta = json.loads((d / "meta.json").read_text())
    yt = youtube(meta.get("channel", "storybox"))
    vid = upload(yt, d / "video.mp4", meta, meta.get("privacy", "public"), d / "thumb.jpg")
    out.parent.mkdir(exist_ok=True); out.write_text(json.dumps({"video": vid}, indent=2) + "\n")
