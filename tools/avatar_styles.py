#!/usr/bin/env python3
"""Generate stylized narrator-avatar options from a reference photo (Cloudflare FLUX.2 dev, reference image).
Photo comes base64 in env AVATAR_PHOTO_B64 (never stored in the repo). Writes avatar_out/*.png."""
import base64, json, os, sys, urllib.request, urllib.error, uuid
from pathlib import Path

acc = json.loads(Path("config.json").read_text())["cloudflare_account_id"]
tok = os.environ["CF_API_TOKEN"].strip()
ref = base64.b64decode(os.environ["AVATAR_PHOTO_B64"])
out = Path("avatar_out"); out.mkdir(exist_ok=True)


def gen(prompt, name, seed=7, w=768, h=1024, model="@cf/black-forest-labs/flux-2-dev"):
    b = uuid.uuid4().hex
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in {"prompt": prompt, "width": w, "height": h, "seed": seed}.items())
    body += (f'--{b}\r\nContent-Disposition: form-data; name="input_image_0"; filename="ref.jpg"\r\n'
             f'Content-Type: image/jpeg\r\n\r\n').encode() + ref + f"\r\n--{b}--\r\n".encode()
    r = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}", data=body,
                               headers={"Content-Type": f"multipart/form-data; boundary={b}",
                                        "Authorization": "Bearer " + tok, "User-Agent": "StoryBoxBuilder/1.0"})
    try:
        d = json.loads(urllib.request.urlopen(r, timeout=240).read())
        img = (d.get("result") or {}).get("image")
        if img:
            (out / name).write_bytes(base64.b64decode(img)); print("ok", name)
        else:
            print("no image", name, str(d)[:300])
    except urllib.error.HTTPError as e:
        print("error", name, e, e.read()[:400])


OUTFIT = os.environ.get("AVATAR_OUTFIT") or "a dark charcoal hoodie"
base = ("Turn the man from the reference photo into {style} Keep his exact face: same face shape, same short brown hair "
        "with receding hairline, same green eyes, same light stubble, same calm slight smile. He wears {outfit}. "
        "Upper body from the waist up, both hands visible in front of his chest in a relaxed storytelling gesture, facing the viewer. "
        "Plain flat pure green background (#00FF00) for chroma key, no shadows on the background, no text.").replace("{outfit}", OUTFIT)
ONLY = os.environ.get("AVATAR_ONLY", "")
if not ONLY or "1" in ONLY:
    gen(base.format(style="a detailed 16-bit pixel art character, cozy retro video game style, crisp pixels."), "1_pixel.png")
if not ONLY or "2" in ONLY:
    gen(base.format(style="a semi-realistic digital painting, graphic novel style, moody cinematic lighting."), "2_painted.png")
if not ONLY or "3" in ONLY:
    gen(base.format(style="a stylized 3D animated movie character, soft studio lighting."), "3_3d.png")
if not ONLY or "4" in ONLY:
    gen(base.format(style="a dark comic book illustration with bold ink lines, horror comic style."), "4_comic.png")
