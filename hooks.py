#!/usr/bin/env python3
"""Animated hooks: turn the first image of a Short into a few seconds of real AI video (Higgsfield API).

Credentials (GitHub secrets): HF_API_KEY_ID, HF_API_KEY_SECRET. Without them animate() returns False
and the build simply keeps the free code-only motion.

    python3 hooks.py test IMAGE OUTDIR      # one clip per model in config.json "hook_test_models"
"""
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path

API = "https://api.higgsfield.ai"
CONFIG = json.loads((Path(__file__).parent / "config.json").read_text())


def creds():
    k, s = os.environ.get("HF_API_KEY_ID", "").strip(), os.environ.get("HF_API_KEY_SECRET", "").strip()
    if k and not s and ":" in k:      # the whole "id:secret" pasted into one secret
        k, s = k.split(":", 1)
    return f"{k}:{s}" if k and s else None


def _req(method, url, body=None, headers=None, auth=True, timeout=120):
    h = dict(headers or {})
    if auth:
        h["Authorization"] = "Key " + creds()
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)):
            data = body
        else:
            data = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
    r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=timeout)
    raw = r.read()
    return json.loads(raw) if raw and r.headers.get("Content-Type", "").startswith("application/json") else raw


def upload(path):
    up = _req("POST", f"{API}/files/generate-upload-url", {"content_type": "image/jpeg"})
    _req("PUT", up["upload_url"], Path(path).read_bytes(), headers=up.get("upload_headers", {}), auth=False)
    return up["public_url"]


def generate(model, image_url, prompt, seconds=5, extra=None, wait=900):
    body = {"prompt": prompt, "image_url": image_url, "duration": seconds, **(extra or {})}
    sub = _req("POST", f"{API}/{model}", body, headers={"Idempotency-Key": str(uuid.uuid4())})
    url = sub.get("status_url") or f"{API}/requests/{sub['request_id']}/status"
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(6)
        st = _req("GET", url)
        s = st.get("status")
        if s == "completed":
            return st["video"]["url"]
        if s in ("failed", "nsfw", "canceled", "cancelled"):
            raise RuntimeError(f"higgsfield {model}: {s} {st}")
    raise TimeoutError(f"higgsfield {model}: still {s} after {wait}s")


def model_extra(model):
    if model.startswith("minimax/"):
        return {"aspect_ratio": "9:16"}
    if model.startswith("kling-video/"):
        return {"resolution": "720p"}
    return {}


def animate(img, prompt, out, seconds=5, model=None, force=False):
    """Write an animated clip for `img` to `out`. Returns True on success, False if disabled/unavailable."""
    out = Path(out)
    if out.exists():
        return True
    if not creds() or not (force or CONFIG.get("animated_hooks")):
        return False
    model = model or CONFIG.get("hook_model", "minimax/h3/image-to-video")
    vurl = generate(model, upload(img), prompt, seconds, model_extra(model))
    tmp = out.with_suffix(".part")
    tmp.write_bytes(_req("GET", vurl, auth=False, timeout=300))
    tmp.rename(out)
    return True


def hook_prompt(sc, style=""):
    move = sc.get("hook_motion") or "subtle realistic movement in the scene, slow cinematic push in"
    return (f"{move}. {sc.get('image', '')}. Horror film, tense and quiet, realistic, consistent with the first frame, "
            f"no text, no captions, no sudden cuts. {style}")[:2000]


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "test":
    img, outdir = Path(sys.argv[2]), Path(sys.argv[3])
    outdir.mkdir(parents=True, exist_ok=True)
    sc = {"image": "old woman with stern face in a dark cottage kitchen lit by a single candle",
          "hook_motion": "the old woman slowly raises her eyes to the camera, the candle flame flickers"}
    for m in CONFIG.get("hook_test_models", [CONFIG.get("hook_model")]):
        t = time.time()
        try:
            animate(img, hook_prompt(sc), outdir / (m.replace("/", "_") + ".mp4"), 5, m, force=True)
            print(f"OK   {m}  {time.time() - t:.0f}s")
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {m}: {e}")
