#!/usr/bin/env python3
"""Put Moonlit Tales videos into playlists (creates the playlists on first run).

- every long sleep story goes into "Full Sleep Stories" AND the playlist for its ambience
  (rain / fire / river / wind / forest_night);
- every Short goes into "One-Minute Sleep Shorts".

Runs after the daily upload (so it never takes the quota uploads need). Each insert costs
50 quota units; it adds at most --max items per run and stops quietly on quotaExceeded,
the rest are added on the next run. State lives in stats/moonlit_playlists.json.

    python3 sleep_playlists.py            # add up to 60 items
    python3 sleep_playlists.py --dry-run  # only show what would be added
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
STATE = ROOT / "stats" / "moonlit_playlists.json"
SUB = "\n\nNew sleep story every night on Moonlit Tales. Subscribe so tonight's story is easy to find. 🌙"

PLAYLISTS = {
    "long": ("🌙 Full Sleep Stories (2 Hours) | Moonlit Tales",
             "Every 2-hour Moonlit Tales sleep story in one place: calm bedtime stories for grown-ups, "
             "read slowly in a soft voice, followed by gentle nature sounds to keep you asleep." + SUB),
    "rain": ("🌧️ Sleep Stories with Rain Sounds",
             "Cozy bedtime stories for grown-ups with soft rain in the background: rainy villages, night trains "
             "and glasshouses. Each story is followed by an hour and a half of gentle rain." + SUB),
    "fire": ("🔥 Cozy Fireside Sleep Stories",
             "Snowy inns, winter bookshops and crackling fires. Warm, slow bedtime stories with fireplace sounds "
             "to help you drift off." + SUB),
    "river": ("🌊 Sleep Stories with River & Water Sounds",
              "Slow boats, mountain streams and quiet rivers. Calm bedtime stories with the soothing sound of "
              "running water." + SUB),
    "wind": ("🍃 Sleep Stories with Soft Wind Sounds",
             "Lighthouses, windmills and hilltops. Gentle bedtime stories with a soft wind to carry you to sleep." + SUB),
    "forest_night": ("✨ Starry Summer Night Sleep Stories",
                     "Warm summer nights under the stars, with crickets singing in the grass. Peaceful bedtime "
                     "stories with night sounds." + SUB),
    "shorts": ("🌙 One-Minute Sleep Shorts | Can't Sleep? Start Here",
               "One calm minute at a time: little moments from our full sleep stories. If one helps you relax, "
               "the full 2-hour story is waiting on the channel." + SUB),
}


def call(req, tries=6):
    """YouTube often answers 409 SERVICE_UNAVAILABLE / 5xx for playlist writes in quick succession: retry."""
    for i in range(tries):
        try:
            return req.execute()
        except Exception as e:  # noqa: BLE001
            if "quotaExceeded" in str(e) or i == tries - 1 or not any(
                    c in str(e) for c in ("409", "SERVICE_UNAVAILABLE", "500", "503", "backendError")):
                raise
            time.sleep(5 * (i + 1))


def items():
    """(state_key, playlist_key, video_id, title) for every uploaded Moonlit video, oldest story first."""
    from build import spec_for  # noqa: E402
    out = []
    for sd in sorted((ROOT / "sleep").iterdir()):
        up = sd / "out" / "uploaded.json"
        if not (sd / "story.json").exists() or not up.exists():
            continue
        story = json.loads((sd / "story.json").read_text())
        if story.get("channel") != "moonlit":
            continue
        done = json.loads(up.read_text())
        title = lambda n: spec_for(story, n)["title"].replace("({length})", "").strip()
        if "long" in done:
            for pl in ("long", story.get("ambience", "rain")):
                if pl in PLAYLISTS:
                    out.append((f"{pl}:{done['long']}", pl, done["long"], title("long")))
        for n, vid in done.items():
            if n != "long":
                out.append((f"shorts:{vid}", "shorts", vid, title(n)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=60)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    state = json.loads(STATE.read_text()) if STATE.exists() else {"playlists": {}, "added": []}
    added = set(state["added"])
    todo = [x for x in items() if x[0] not in added]
    if a.dry_run:
        for key, pl, vid, t in todo:
            print(f"{pl:13} {vid}  {t[:70]}")
        print(len(todo), "to add")
        return
    if not todo:
        print("moonlit playlists: nothing new")
        return
    from upload import youtube
    yt = youtube("moonlit")
    n = 0
    try:
        for key, pl, vid, title in todo:
            if n >= a.max:
                break
            if pl not in state["playlists"]:
                name, desc = PLAYLISTS[pl]
                res = call(yt.playlists().insert(part="snippet,status", body={
                    "snippet": {"title": name, "description": desc, "defaultLanguage": "en"},
                    "status": {"privacyStatus": "public"}}))
                state["playlists"][pl] = res["id"]
                print(f"created playlist {name} -> https://www.youtube.com/playlist?list={res['id']}")
                time.sleep(5)   # a brand new playlist needs a moment before items can be added
            call(yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": state["playlists"][pl],
                "resourceId": {"kind": "youtube#video", "videoId": vid}}}))
            time.sleep(1.5)
            state["added"].append(key)
            n += 1
            print(f"  + {pl:13} {title[:70]}")
    except Exception as e:  # noqa: BLE001
        STATE.write_text(json.dumps(state, indent=1))
        if "quotaExceeded" not in str(e):
            raise
        print("moonlit playlists: daily quota reached, the rest will be added on the next run")
    STATE.write_text(json.dumps(state, indent=1))
    print(f"moonlit playlists: added {n}, {len(todo) - n} left")


if __name__ == "__main__":
    main()
