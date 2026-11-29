#!/usr/bin/env python3
"""Upload a built story (long video + Short) to YouTube as PRIVATE.

Credentials come from environment variables (e.g. GitHub Actions secrets):
    YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN

Usage:
    python3 upload.py stories/001-blackwater-bridge            # both
    python3 upload.py stories/001-blackwater-bridge --only short
    python3 upload.py stories/001-blackwater-bridge --privacy public

Writes <story>/out/uploaded.json with the resulting video IDs.
"""
import argparse
import datetime as dt
from zoneinfo import ZoneInfo
import json
import os
import sys
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

sys.path.insert(0, str(Path(__file__).parent))
from build import spec_for, targets  # noqa: E402

SCOPES = ["https://www.googleapis.com/auth/youtube"]  # must match the scope granted in OAuth Playground

TIKTOK = json.loads((Path(__file__).parent / "config.json").read_text()).get("tiktok_handle", "")

KYIV = ZoneInfo("Europe/Kyiv")
LONG_HOUR = 3                      # 03:00 Kyiv = 20:00 New York
SHORT_HOURS = [20, 23, 2, 5, 8]    # spread the Shorts across the US day


def upcoming_slots(hours, count, lead_minutes=30):
    """Next `count` Kyiv-time slots at the given hours, at least `lead_minutes` from now (UTC ISO strings)."""
    now = dt.datetime.now(KYIV) + dt.timedelta(minutes=lead_minutes)
    slots = []
    for day in range(4):
        base = (now + dt.timedelta(days=day)).date()
        for h in hours:
            t = dt.datetime(base.year, base.month, base.day, h, tzinfo=KYIV)
            if t > now:
                slots.append(t)
    slots = sorted(set(slots))[:count]
    return [t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") for t in slots]


# Second channel: Moonlit Tales (sleep stories). Each channel has its own Google Cloud project,
# so its own credentials (YT2_*) and its own daily upload quota.
CHANNELS = {
    "storybox": dict(env="YT_", long_hour=LONG_HOUR, short_hours=SHORT_HOURS, tiktok=True),
    # 01:00 Kyiv = 18:00 New York, before bedtime; Shorts after it at 02:00, 04:00, 06:00 Kyiv = 19:00, 21:00, 23:00 NY
    "moonlit": dict(env="YT2_", long_hour=1, short_hours=[2, 4, 6], tiktok=False),
}


def youtube(channel="storybox"):
    p = CHANNELS[channel]["env"]
    missing = [p + k for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN") if not os.environ.get(p + k)]
    if missing:
        sys.exit("missing environment variables: " + ", ".join(missing))
    creds = Credentials(None, refresh_token=os.environ[p + "REFRESH_TOKEN"],
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=os.environ[p + "CLIENT_ID"],
                        client_secret=os.environ[p + "CLIENT_SECRET"])
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(yt, video, meta, privacy, thumb=None, publish_at=None):
    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta["description"][:5000],
            "tags": meta.get("tags", [])[:30],
            "categoryId": "24",  # Entertainment
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            # a scheduled video must be private until YouTube publishes it at publishAt
            "privacyStatus": "private" if publish_at else privacy,
            **({"publishAt": publish_at} if publish_at else {}),
            "selfDeclaredMadeForKids": False,
            # YouTube requires disclosure of realistic AI-generated content
            "containsSyntheticMedia": True,
        },
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"  {video.name}: {int(status.progress() * 100)}%", flush=True)
    vid = resp["id"]
    if thumb and thumb.exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb))).execute()
        except Exception as e:  # custom thumbnails need a verified channel
            print("  thumbnail not set:", e)
    print(f"  uploaded {video.name} -> https://youtu.be/{vid} "
          f"({'scheduled for ' + publish_at + ' UTC' if publish_at else privacy})")
    return vid


def latest_long(sd, story, done):
    """(title, id) of this story's long video, or on Shorts-only days the newest long video of the channel."""
    if done.get("long"):
        return story["title"].split("|")[0].strip().title(), done["long"]
    for other in sorted(sd.parent.glob("*/out/uploaded.json"), reverse=True):
        st = json.loads((other.parent.parent / "story.json").read_text())
        vid = json.loads(other.read_text()).get("long")
        if vid and st.get("channel", "storybox") == story.get("channel", "storybox"):
            return st["title"].split("|")[0].strip().title(), vid
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story_dir")
    ap.add_argument("--only", help="long, short_1 ...")
    ap.add_argument("--privacy", default="scheduled", choices=["scheduled", "private", "unlisted", "public"],
                    help="scheduled = auto-publish at the best time (long 03:00 Kyiv, Shorts spread over the day)")
    a = ap.parse_args()
    sd = Path(a.story_dir)
    story = json.loads((sd / "story.json").read_text())
    out = sd / "out"
    done_path = out / "uploaded.json"
    done = json.loads(done_path.read_text()) if done_path.exists() else {}
    channel = story.get("channel", "storybox")
    ch = CHANNELS[channel]
    print(f"channel: {channel}")
    yt = youtube(channel)
    length = (out / "length.txt").read_text().strip() if (out / "length.txt").exists() else ""
    names = [a.only] if a.only else targets(story)
    n_shorts = sum(1 for n in names if n != "long")
    short_slots = iter(upcoming_slots(ch['short_hours'], n_shorts)) if a.privacy == "scheduled" else iter(())
    long_slot = upcoming_slots([ch['long_hour']], 1)[0] if a.privacy == "scheduled" else None
    for fmt in names:
        if fmt in done:
            print(f"{fmt} already uploaded: https://youtu.be/{done[fmt]}")
            continue
        meta = dict(spec_for(story, fmt))
        for k in ("title", "description"):   # sleep stories: "{length}" -> real video length, e.g. "2 Hours"
            meta[k] = meta[k].replace("{length}", length or "Long")
        if TIKTOK and ch["tiktok"]:
            meta["description"] += f"\n\n🎬 Also on TikTok: @{TIKTOK} → https://www.tiktok.com/@{TIKTOK}"
        chapters = out / f"chapters_{fmt}.txt"
        if chapters.exists() and chapters.read_text().strip():
            meta["description"] += "\n\nChapters:\n" + chapters.read_text().strip()
        credits = out / f"credits_{fmt}.txt"
        if credits.exists() and credits.read_text().strip():
            meta["description"] += "\n\n———\n" + credits.read_text().strip()
        link = latest_long(sd, story, done) if fmt != "long" else None
        if link:
            meta["description"] = f"▶ Full story: {link[0]}\nhttps://youtu.be/{link[1]}\n\n" + meta["description"]
        thumb = out / "long_thumb.jpg" if fmt == "long" else None
        try:
            when = long_slot if fmt == "long" else next(short_slots, None)
            done[fmt] = upload(yt, out / f"{fmt}.mp4", meta, a.privacy, thumb, publish_at=when)
        except Exception as e:  # noqa: BLE001
            if "quotaExceeded" in str(e) or "uploadLimitExceeded" in str(e):
                print(f"YouTube daily upload quota reached - {fmt} and later videos were not uploaded today")
                break
            raise
        done_path.write_text(json.dumps(done, indent=2))
    print(json.dumps(done))


if __name__ == "__main__":
    main()
