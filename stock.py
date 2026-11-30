"""Free stock video (Pixabay) for scenes that set "stock": "<search words>".

Pixabay content is free for commercial use without attribution. Key: env PIXABAY_API_KEY (GitHub secret).
fetch() returns False when there is no key or no usable result, so the build falls back to the AI image.
"""
import json
import os
import random
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "storybox-video-builder/1.0"}


def fetch(query, dest, min_dur=4, seed=0, vertical=False):
    dest = Path(dest)
    if dest.exists():
        return True
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return False
    q = urllib.parse.urlencode({"key": key, "q": query[:100], "per_page": 30, "safesearch": "true",
                                "video_type": "film", "order": "popular"})
    with urllib.request.urlopen(urllib.request.Request(f"https://pixabay.com/api/videos/?{q}", headers=UA),
                                timeout=60) as r:
        hits = json.loads(r.read()).get("hits", [])
    cands = []
    words = {w for w in query.lower().split() if len(w) > 2}
    for h in hits:
        if h.get("duration", 0) < min_dur:
            continue
        tags = set(h.get("tags", "").lower().replace(",", " ").split())
        overlap = len(words & tags)
        if words and overlap < min(2, len(words)):   # must really match the query, not just be popular
            continue
        for size in ("large", "medium"):
            v = h.get("videos", {}).get(size) or {}
            if v.get("url") and v.get("height", 0) >= 720:
                ratio = v["height"] / max(v.get("width", 1), 1)
                score = overlap * 2 + (ratio if vertical else 0) + v["height"] / 4000
                cands.append((score, v["url"]))
                break
    if not cands:
        return False
    cands.sort(reverse=True)
    url = random.Random(seed).choice(cands[:4])[1]
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        tmp.write_bytes(r.read())
    tmp.rename(dest)
    return True
