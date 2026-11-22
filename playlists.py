#!/usr/bin/env python3
"""Put StoryBox videos into themed playlists (creates the playlists on first run).

Runs after the daily upload, so it never eats the quota that uploads need.
Each playlist insert costs 50 quota units, so it adds at most --max videos per run
and stops quietly on quotaExceeded; the rest are added on the next run.
State (playlist IDs + videos already added) lives in stats/playlists.json.

    python3 playlists.py            # add up to 20 videos
    python3 playlists.py --dry-run  # only show the classification
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
STATE = ROOT / "stats" / "playlists.json"

PLAYLISTS = {
    "pets": ("🐾 Pet Horror Shorts | When Your Pet Knows Something Is Wrong",
             "Scary short stories where the dog or cat notices what we don't. New Shorts every day."),
    "warnings": ("🚪 If You... DON'T | Horror Warning Shorts",
                 "Short horror warnings: if this ever happens to you, don't do it. New Shorts every day."),
    "impossible": ("😨 Impossible Horror Shorts | That Shouldn't Be Possible",
                   "One-minute horror stories with an impossible twist. New Shorts every day."),
    "rules": ("📜 Creepy RULES Horror Shorts",
              "Strange jobs and houses that come with rules you must never break."),
    "long": ("🎧 Full Horror Stories | Late Night Scary Stories",
             "Full-length narrated horror stories for late nights. A new story every night."),
}


def category(kind, title):
    if kind == "long":
        return "long"
    t = title.split("#")[0]
    if re.search(r"\b(dogs?|cats?|puppy|kitten|pets?|parrot|hamster|bird|horse)\b", t, re.I):
        return "pets"
    if re.match(r"\s*if\b", t, re.I) and "DON'T" in t.upper():
        return "warnings"
    if re.search(r"\brules?\b", t, re.I):
        return "rules"
    return "impossible"


def videos():
    from build import spec_for  # noqa: E402
    out = []
    for sd in sorted((ROOT / "stories").iterdir()):
        up = sd / "out" / "uploaded.json"
        if not up.exists():
            continue
        story = json.loads((sd / "story.json").read_text())
        if story.get("channel", "storybox") != "storybox":
            continue
        for name, vid in json.loads(up.read_text()).items():
            kind = "long" if name == "long" else "short"
            out.append((vid, kind, spec_for(story, name)["title"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=20)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    state = json.loads(STATE.read_text()) if STATE.exists() else {"playlists": {}, "added": {}}
    todo = [(v, category(k, t), t) for v, k, t in videos() if v not in state["added"]]
    if a.dry_run:
        for v, c, t in todo:
            print(f"{c:10} {v}  {t[:80]}")
        return
    if not todo:
        print("playlists: nothing new")
        return
    from upload import youtube
    yt = youtube("storybox")
    n = 0
    try:
        for vid, cat, title in todo:
            if n >= a.max:
                break
            if cat not in state["playlists"]:
                name, desc = PLAYLISTS[cat]
                pl = yt.playlists().insert(part="snippet,status", body={
                    "snippet": {"title": name, "description": desc, "defaultLanguage": "en"},
                    "status": {"privacyStatus": "public"}}).execute()
                state["playlists"][cat] = pl["id"]
                print(f"created playlist {name} -> {pl['id']}")
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": state["playlists"][cat],
                "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            state["added"][vid] = cat
            n += 1
            print(f"  + {cat:10} {title[:70]}")
    except Exception as e:  # noqa: BLE001
        if "quotaExceeded" not in str(e):
            STATE.write_text(json.dumps(state, indent=1))
            raise
        print("playlists: daily quota reached, the rest will be added on the next run")
    STATE.write_text(json.dumps(state, indent=1))
    print(f"playlists: added {n}, {len(todo) - n} left")


if __name__ == "__main__":
    main()
