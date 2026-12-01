#!/usr/bin/env python3
"""Generate the narrator avatar's poses from assets/avatar/base.png (Cloudflare FLUX.2 dev with a reference image).
Each pose gets a closed mouth plus 5 talking mouth shapes. Writes assets/avatar/<pose>_<shape>.png."""
import base64, json, os, urllib.request, urllib.error, uuid
from pathlib import Path

acc = json.loads(Path("config.json").read_text())["cloudflare_account_id"]
tok = os.environ["CF_API_TOKEN"].strip()
D = Path("assets/avatar")
KEEP = ("Same man, same 3D animated movie style, same face, same black button-up shirt, same framing from the waist up, "
        "same size and position in the frame, plain flat pure green background (#00FF00), no text. ")
POSES = {
    "idle": "Hands relaxed in front of his chest in a calm storytelling gesture.",
    "point": "He points his right index finger straight at the viewer, serious expression.",
    "finger": "He raises his right index finger up next to his face as if saying 'listen', eyebrows slightly raised.",
    "shock": "Both hands raised near his face, palms open, eyes wide, shocked and scared expression.",
    "lean": "He leans slightly toward the viewer with a mysterious half smile, one hand near his mouth as if telling a secret.",
}
MOUTH = {"closed": "His mouth is closed, lips relaxed."}
# talking mouth shapes (visemes), each made by editing the closed version of the same pose
SHAPES = {
    "slight": "his lips are slightly parted as in the middle of a soft word, teeth barely visible",
    "ah": "his mouth is open in a natural 'ah' sound while talking, jaw dropped a little, upper teeth visible",
    "ee": "his mouth is wide and slightly open saying 'ee', both rows of teeth visible, like a talking smile",
    "oo": "his lips are rounded and pushed forward saying 'oo', small round opening",
    "fv": "his upper teeth rest lightly on his lower lip saying 'f'",
}


def gen(prompt, ref, dest, seed):
    b = uuid.uuid4().hex
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in {"prompt": prompt, "width": 768, "height": 1024, "seed": seed}.items())
    body += (f'--{b}\r\nContent-Disposition: form-data; name="input_image_0"; filename="ref.png"\r\n'
             f'Content-Type: image/png\r\n\r\n').encode() + ref.read_bytes() + f"\r\n--{b}--\r\n".encode()
    r = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-2-dev",
                               data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}",
                                                   "Authorization": "Bearer " + tok, "User-Agent": "StoryBoxBuilder/1.0"})
    for attempt in range(3):
        try:
            d = json.loads(urllib.request.urlopen(r, timeout=240).read())
            if (d.get("result") or {}).get("image"):
                dest.write_bytes(base64.b64decode(d["result"]["image"])); print("ok", dest.name); return
        except urllib.error.HTTPError as e:
            print("error", dest.name, e, e.read()[:300])
    raise SystemExit("failed " + dest.name)


for i, (pose, desc) in enumerate(POSES.items()):
    closed = D / f"{pose}_closed.png"
    if not closed.exists():
        gen(KEEP + desc + " " + MOUTH["closed"], D / "base.png", closed, 100 + i)
    for j, (shape, desc_m) in enumerate(SHAPES.items()):
        dest = D / f"{pose}_{shape}.png"
        if not dest.exists():   # edit the closed version, so only the mouth should change
            gen(f"Change only his mouth: {desc_m}. Keep his eyes, eyebrows, head, hands, shirt and everything else exactly "
                f"the same. " + KEEP, closed, dest, 200 + i * 10 + j)


# extra hand positions per pose (mouth closed); the animation blends between them so the hands move
HANDS = {
    "idle": ["his right hand opens toward the viewer, palm up, left hand relaxed at his chest",
             "both palms turned up and spread a little wider apart, as if explaining",
             "his hands come together in front of his chest, fingertips touching"],
    "point": ["the same pointing hand moved a little higher and to the left",
              "his pointing hand pulled slightly back toward his chest, still pointing at the viewer"],
    "finger": ["his raised index finger moved a little to the right, closer to his face",
               "his raised finger slightly lower, hand turned toward the viewer"],
    "shock": ["both hands raised a little higher, fingers spread wider",
              "his hands slightly closer to his cheeks, palms toward the viewer"],
}
for i, (pose, variants) in enumerate(HANDS.items()):
    for k, hand in enumerate(variants, 1):
        dest = D / f"{pose}_v{k}.png"
        if not dest.exists():
            gen(f"Change only his hands and arms: {hand}. Keep his head, face, mouth, expression, shirt and position "
                f"exactly the same. " + KEEP + MOUTH["closed"], D / f"{pose}_closed.png", dest, 400 + i * 10 + k)
