#!/usr/bin/env python3
"""What is working for OTHER channels in the horror-story niche right now.

Searches YouTube for recent popular horror stories (long and Shorts), pulls their stats and writes
stats/competitors.json sorted by views per day. Uses ~3 search calls (100 quota units each).
"""
import datetime as dt
import json
import os
import re
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build as gbuild

ROOT = Path(__file__).parent
QUERIES = [
    ("long", "true scary stories narrated", "long"),
    ("long", "creepy horror stories for sleep rain", "medium"),
    ("short", "scary story shorts creepy", "short"),
]
NON_EN = re.compile(r"hindi|bhoot|bhut|bangla|pinoy|tagalog|urdu|tamil|telugu|español|français|deutsch|"
                    r"indonesia|kahani|kahaniya|free fire|shinchan|anime|cartoon|funny|comedy|😂", re.I)


def english(title):
    letters = [ch for ch in title if ch.isalpha()]
    latin = sum(ch.isascii() for ch in letters)
    return letters and latin / len(letters) > 0.95 and not NON_EN.search(title)


def iso_dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    return sum(int(v or 0) * k for v, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def main():
    c = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token",
                    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"])
    yt = gbuild("youtube", "v3", credentials=c, cache_discovery=False)
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {}
    for kind, q, dur in QUERIES:
        res = yt.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=since,
                               videoDuration=dur, relevanceLanguage="en", regionCode="US",
                               maxResults=50).execute()
        for it in res.get("items", []):
            found[it["id"]["videoId"]] = kind
    ids = list(found)
    rows, now = [], dt.datetime.now(dt.timezone.utc)
    for i in range(0, len(ids), 50):
        res = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()
        for v in res.get("items", []):
            sn, st = v["snippet"], v.get("statistics", {})
            pub = dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
            days = max((now - pub).total_seconds() / 86400, 0.5)
            views = int(st.get("viewCount", 0))
            if not english(sn["title"]) or sn.get("defaultAudioLanguage", "en")[:2] not in ("en", ""):
                continue
            rows.append({
                "kind": found[v["id"]], "title": sn["title"], "channel": sn["channelTitle"],
                "views": views, "views_per_day": round(views / days), "likes": int(st.get("likeCount", 0)),
                "comments": int(st.get("commentCount", 0)), "duration_s": iso_dur(v["contentDetails"]["duration"]),
                "published": sn["publishedAt"][:10], "tags": sn.get("tags", [])[:12],
                "description_start": sn.get("description", "")[:200], "url": f"https://youtu.be/{v['id']}",
            })
    rows.sort(key=lambda r: -r["views_per_day"])
    out = ROOT / "stats"
    out.mkdir(exist_ok=True)
    (out / "competitors.json").write_text(json.dumps({"collected_at": now.strftime("%Y-%m-%dT%H:%MZ"),
                                                      "window_days": 14, "videos": rows}, indent=1, ensure_ascii=False))
    for kind in ("long", "short"):
        print(f"--- top {kind}")
        for r in [r for r in rows if r["kind"] == kind][:8]:
            print(f'{r["views_per_day"]:>8}/day {r["duration_s"] // 60:>3}m  {r["channel"][:20]:20}  {r["title"][:70]}')


if __name__ == "__main__":
    main()
