# StoryBox animated horror cartoons: daily rules

One new episode every day, published as a vertical Short (1080x1920, 1:30 to 2:15) on StoryBox at 23:00 Kyiv.

## Files
- `cartoon/engine.py`: the shared engine. It handles TTS narration (Edge TTS), captions, the intro, night cards, the end card, the drone, the voice ducking and the render.
- `cartoons/NNN-slug/episode.py`: the episode. It defines `TITLE` (2 lines), `END` (2 lines, a question), `SEGS`, `plan(sg, lt, d)`, and optionally `draw_world(...)` and `sounds(sg, t0, d, A)`.
- `cartoons/NNN-slug/meta.json`: channel `storybox`, title (`... 😱 Animated Horror Story #shorts #scarystories`, max 100 chars), description (hook, the comment question with 👇, follow line, hashtags), tags, `"privacy": "scheduled"`, `"hour": 23`.
- Pushing `episode.py` or `meta.json` makes GitHub Actions (`cartoon-upload.yml`) render and upload it. The video id is written to `out/uploaded.json`. Do not commit `video.mp4` or `build/`.

## Story
- The story must be original. Do not retell creepypastas or any other known story.
- 8 to 11 narrated segments, about 230 to 300 words in all, told in the first person, in simple and spoken English.
- Use the night (or day) cards `NIGHT 1`, `NIGHT 2` and so on to show the escalation.
- Structure: a rule or a setup, then escalation in three or four steps, then a false relief, then a twist in the last line.
- The creature's last line uses `voice=THING`; its captions are shown in red.
- No gore. The fear comes from tension, darkness and implication.
- The `END` lines ask the viewer a question, such as "Would YOU have ...?".

## Motion (the user wants lots of movement)
- Every scene must move.
  - The man walks, sits up, turns his head, trembles or reaches.
  - The creature sways, tilts its head, steps closer or reaches.
  - The camera pushes in, pans or shakes.
  - Props move: doors rattle, lights flicker, curtains sway.
- Use `kf()` keyframes for the camera and positions, `walkpose()` for walking, `flick()` for flickering lights, and `shake` for impacts.
- Vary the setting from episode to episode: bedroom, hallway, basement, car at night, forest cabin, attic, bathroom mirror, kitchen, elevator, campsite, and so on. The default `draw_world` is the cabin bedroom. Draw new places in the episode's own `draw_world`, reusing `man`, `creature`, `lamp`, `room` and the other parts of the engine.

## Checks before pushing
1. `python3 cartoons/NNN-slug/episode.py /tmp/x.mp4 <t1> <t2> ...` renders preview PNGs into `cartoons/NNN-slug/build/`. Look at 10 to 16 frames, one per scene, and fix anything off-screen, hidden or wrong.
2. Make sure the total runtime printed is under 2:50 (YouTube Shorts allow up to 3 minutes).
3. Commit only `episode.py` and `meta.json`, with the author `mdeputat27-lgtm <mdeputat27-lgtm@users.noreply.github.com>`.

## Quota note
The StoryBox Cloud project also uploads 1 long video and 3 Shorts a day (4 × 1,600 units). One cartoon adds 1,600, about 8,000 of the 10,000 daily units. Do not upload anything else to StoryBox on the same day.
