#!/usr/bin/env python3
"""Collect performance stats for every uploaded StoryBox video (YouTube Data API + YouTube Analytics API).

Writes stats/videos.json (latest snapshot) and appends to stats/history.jsonl.
Basic numbers (views, likes, comments) come from the YouTube Data API.
Deeper numbers (watch time, average % watched, impressions CTR, subscribers gained)
come from the YouTube Analytics API when the refresh token includes the
yt-analytics.readonly scope; otherwise they are skipped.
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build as gbuild

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from build import spec_for  # noqa: E402


def creds():
    return Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                       token_uri="https://oauth2.googleapis.com/token",
                       client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"])


def catalogue():
    """Every uploaded video with the story metadata that produced it."""
    rows = []
    for up in sorted(ROOT.glob("stories/*/out/uploaded.json")):
        sd = up.parent.parent
        story = json.loads((sd / "story.json").read_text())
        for name, vid in json.loads(up.read_text()).items():
            sp = spec_for(story, name)
            rows.append({
                "video_id": vid, "story": sd.name, "kind": "long" if name == "long" else "short", "slot": name,
                "title": sp["title"], "thumbnail_text": sp.get("thumbnail_text") if name == "long" else None,
                "hook": sp["scenes"][0]["text"][:220], "moods": sorted({s.get("mood", "") for s in sp["scenes"]}),
                "words": sum(len(s["text"].split()) for s in sp["scenes"]),
            })
    return rows


def main():
    rows = catalogue()
    if not rows:
        print("no uploaded videos yet")
        return
    c = creds()
    yt = gbuild("youtube", "v3", credentials=c, cache_discovery=False)
    by_id = {r["video_id"]: r for r in rows}
    ids = list(by_id)
    for i in range(0, len(ids), 50):
        res = yt.videos().list(part="statistics,status,contentDetails,snippet", id=",".join(ids[i:i + 50])).execute()
        for it in res.get("items", []):
            r = by_id[it["id"]]
            st = it.get("statistics", {})
            r.update(views=int(st.get("viewCount", 0)), likes=int(st.get("likeCount", 0)),
                     comments=int(st.get("commentCount", 0)), privacy=it["status"]["privacyStatus"],
                     publish_at=it["status"].get("publishAt"), published=it["snippet"].get("publishedAt"),
                     duration=it["contentDetails"]["duration"])

    # deeper metrics, only if the token was granted yt-analytics.readonly
    try:
        ya = gbuild("youtubeAnalytics", "v2", credentials=c, cache_discovery=False)
        end = dt.date.today().isoformat()
        metrics = ("views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                   "subscribersGained,likes,shares")
        res = ya.reports().query(ids="channel==MINE", startDate="2026-01-01", endDate=end, metrics=metrics,
                                 dimensions="video", filters="video==" + ",".join(ids[:200]),
                                 sort="-views", maxResults=200).execute()
        cols = [h["name"] for h in res.get("columnHeaders", [])]
        for row in res.get("rows", []):
            d = dict(zip(cols, row))
            if d["video"] in by_id:
                by_id[d["video"]].update({k: d[k] for k in cols if k not in ("video", "views", "likes")})
        try:
            res = ya.reports().query(ids="channel==MINE", startDate="2026-01-01", endDate=end,
                                     metrics="videoThumbnailImpressions,videoThumbnailImpressionsClickRate",
                                     dimensions="video", filters="video==" + ",".join(ids[:200]),
                                     maxResults=200).execute()
            cols = [h["name"] for h in res.get("columnHeaders", [])]
            for row in res.get("rows", []):
                d = dict(zip(cols, row))
                if d["video"] in by_id:
                    by_id[d["video"]].update({k: d[k] for k in cols if k != "video"})
        except Exception as e:  # noqa: BLE001
            print("impressions/CTR not available:", str(e)[:200])
        print("analytics: deep metrics included")
    except Exception as e:  # noqa: BLE001
        print("analytics: only basic stats (grant yt-analytics.readonly for retention/CTR):", str(e)[:200])

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    out = ROOT / "stats"
    out.mkdir(exist_ok=True)
    snap = {"collected_at": now, "videos": sorted(rows, key=lambda r: -r.get("views", 0))}
    (out / "videos.json").write_text(json.dumps(snap, indent=1, ensure_ascii=False))
    with open(out / "history.jsonl", "a") as f:
        for r in rows:
            f.write(json.dumps({"t": now, "id": r["video_id"], "views": r.get("views", 0),
                                "avg_pct": r.get("averageViewPercentage"), "ctr": r.get("videoThumbnailImpressionsClickRate")}) + "\n")
    for r in snap["videos"][:10]:
        print(f'{r.get("views", 0):>6}  {r["kind"]:5}  {r["title"][:70]}')


if __name__ == "__main__":
    main()
