# StoryBox house style (used when writing new stories)

Channel: English horror / mystery / folk-legend stories. Titles: "THE <NOUN PHRASE> | A <Place/Genre> Horror Story".

## Thumbnails (chosen style: variant C)
- Dedicated Flux image (`thumbnail_image`), not a video frame.
- Subject on the RIGHT side: a sinister figure (hooded / faceless) with glowing pale eyes,
  plus one story object held toward the viewer (hand, box, key, doll...).
- Pitch black / misty background on the left, dramatic RED rim light, horror movie poster look.
- `thumbnail_text`: 2-4 words, a question or a threat ("WHAT WILL YOU PAY?", "DON'T LOOK BACK").

## Shorts
- 3 Shorts per day (from 2026-12-01), stored as the `shorts` list in story.json. See "Shorts format v2" below.
- Each Short is its own self-contained micro story of 95-120 words (35-45 s) with a twist in the last line.
  They must run OVER 60 seconds so the same file also qualifies for TikTok Creator Rewards.
  Use 4 scenes per Short (about 25-30 words each).
  All 5 must differ from each other and from the long story: different setting, era, threat and kind of twist.
- One word per caption, placed automatically away from faces.

## Hooks (most important for growth)
- Long video, scene 1: the first 1-2 sentences must hook instantly - a disturbing fact, a rule, a question or a flash-forward
  to the scariest moment ("By the time the police found the radio, it had been talking for forty years."). No slow scenery intro.
- End of scene 1 or 2: a promise of what is coming ("What he found in the box would cost him more than money.").
- Shorts: first line is the hook, last line is the twist. No greetings, no "this story is about".

## Long videos
- Target 10-12 minutes (~1600-1800 words, 16-20 scenes) so mid-roll ads are allowed.
- Every scene: `mood` (eerie | suspense | somber | mystery), optional `ambience`, `sfx` cues anchored to words.

## Publishing (overrides older instructions)
- Uploads are now SCHEDULED automatically, not left private: long video at the next 03:00 Kyiv,
  Shorts at the next of 20:00, 01:00, 04:00 Kyiv. Each Short's description links to the long video.
- In the daily summary tell the user the videos are already scheduled (they can still review or cancel
  in YouTube Studio -> Content) instead of asking them to schedule manually.
- If a build fails, read `ci/last_run.txt` on origin/main for the error and quote it.

## TikTok (posted manually by the owner from the daily release page)
- Every Short in `shorts` also gets a `tiktok_caption` field (max ~300 characters):
  line 1 = a scroll-stopping hook (not the same as the YouTube title), line 2 = a question that invites comments
  ("Would you have opened the door?"), then 4-6 hashtags mixing broad and niche:
  #horrortok #scarystories #creepy #storytime #fyp plus 1-2 specific to the story (#folklore, #truecrimetok ...).
- Every Short also gets `tiktok_cover_text`: 2-4 words to type on the TikTok cover.
- The workflow publishes a GitHub Release `story-NNN` with the Short files and a TIKTOK.md of captions.
  In the daily summary give the release link plus, for each Short: download link, cover text and caption, ready to copy.

## Cost control (overrides older instructions, including the daily task prompt)
- Scene images use FLUX.2 klein (cheap); only the thumbnail uses FLUX.2 dev.
- Shorts mix: see "Variety" below (it overrides the older 2026-11-22 mix).
- Long video: 16-20 scenes (about 90-110 words each). Shorts: 4 scenes each.
- Generated images are cached in CI, so re-running a build does not pay for images again.

## Learning loop (do this BEFORE writing every new story - overrides older instructions)
0. Read `stats/competitors.json`: the most-viewed horror stories and Shorts from OTHER channels in the last 14 days,
   sorted by views per day. Note their topics, title patterns, lengths and hooks. Learn the pattern - never copy a plot or title.
1. Read `stats/videos.json` (refreshed daily at 15:37 Kyiv by the "Collect channel stats" workflow).
   Fields: views, likes, comments, and when available averageViewPercentage, averageViewDuration,
   videoThumbnailImpressionsClickRate (CTR), subscribersGained, plus title, hook, thumbnail_text, moods.
2. Compare long videos with long videos and Shorts with Shorts. Only judge videos that have been public
   for at least 48 hours; normalise by days since publishing. With small numbers (< 300 views total)
   treat differences as weak signals, not rules.
3. Update `stats/insights.md`: date, what is trending for other channels, what our best performers share (topic, setting, title pattern,
   hook type, thumbnail text, length), what the weakest share, and 3 concrete changes for today's story.
   Keep a running list; remove conclusions that later data contradicts.
4. Apply those changes in the new story (e.g. reuse the winning title pattern or theme, never copy a plot),
   and keep about 1 Short in 5 as a deliberate experiment with something new.
5. Commit `stats/insights.md` together with the new story.json, and mention the top 2 insights in the daily summary.

## Visual variety (overrides older instructions)
- Consecutive scenes must NOT show the same subject from the same angle. Alternate between:
  the place (wide, no people), an object (close-up), hands or feet doing something, the character
  (medium / profile / silhouette), and a point-of-view shot.
- Show a character's face in at most 1 of every 3 scenes. Prefer objects, places, light and shadow.
- `image` describes WHAT is in the frame (concrete subject, action, light source, time of day);
  each scene may add an optional `shot` field with the framing. If `shot` is missing, build.py
  rotates framings automatically and re-rolls a frame that is >80% similar to the previous one.
- Vary the light between scenes too: candle, moonlight through a window, flashlight beam, grey dawn, TV glow.

## Saturday compilation (every Saturday, Kyiv date - overrides the normal long-video length)
- The long video is a compilation of 3 different, unrelated stories:
  title "3 <Adjective> <Theme> Horror Stories | <hook phrase>", e.g. "3 Creepy Late Night Horror Stories | Don't Watch Alone".
  Never use the word "TRUE" - our stories are fiction.
- Each story 1300-1500 words, about 10-12 scenes; total 36-40 scenes, 28-32 minutes.
- The first scene of each story has a "chapter" field with its title ("Story 1: The Night Nurse");
  build.py turns these into YouTube chapters (timestamps) in the description.
- Short intro line in scene 1 before story 1 ("Three stories tonight. The last one still keeps me up.").
- The 5 Shorts stay as usual. Thumbnail: one figure from the scariest of the three stories, thumbnail_text like "3 NIGHTS. 3 VISITORS."
- On other days a long story may also use "chapter" fields for its acts (e.g. "Part 1: The Call") - optional.

## Calls to action (likes, comments, subscribes) - overrides older instructions
Never open with "like and subscribe" - the first 30 seconds are only the hook.
Long videos:
- After the hook and the first act (end of scene 2 or 3, about 1-1.5 min in), ONE short, in-voice line, e.g.
  "If you're still here with the lights off, subscribe - there's a new story every night." Never more than one sentence.
- Final scene ends with a SPECIFIC question that is easy to answer in one word or one sentence and invites debate,
  e.g. "Would you have picked up the phone? Tell me in the comments." Then one line teasing tomorrow
  ("Tomorrow's story starts with a knock that comes from inside the wall.").
- Description: start the second paragraph with the same question; ask viewers to share their own creepy experience.
- Saturday compilation: one CTA after story 1, the comment question after story 3 ("Which of the three would you survive?").
Shorts:
- No spoken CTA before the twist; the twist must stay the last thing heard (it makes people re-watch).
- Put the question in the title or in the first line of the description ("Would you open the door? 👇").
- TikTok captions keep their comment question.
Likes:
- Never beg. At most once, combined with the end question: "If this one got to you, a like helps more people find it."

## Playlists
- playlists.py runs after each upload and files every StoryBox video into a themed playlist
  (pets / "If ... DON'T" warnings / impossible / rules / full stories). Titles decide the playlist, so keep pet Shorts
  naming the animal and warnings starting with "If ... DON'T".

## Motion (free, code-only)
- Shorts scenes are rendered by motion.py: depth parallax camera moves + atmosphere picked from the image prompt
  (fog: fog/mist/forest/cemetery/road...; rain; snow; flicker: candle/lamp/fire/TV; otherwise slow dust).
  Impact/scream/glass sfx shake the camera, thunder adds a lightning flash. Force effects with "fx": ["fog","rain"].
- Write image prompts that name the light source and weather so the right effect is picked.
- config.json "motion": "shorts" (long videos keep Ken Burns to save build minutes); true = everything, false = off.

## Variety (from 2026-11-28 - overrides older Shorts-mix rules and the learning loop when they conflict)
Why: views fell after a week of near-identical Shorts, and YouTube can refuse or remove monetization for
"inauthentic" (mass-produced, template, repetitive) content. Every day must look made by a person, not a template.
- Title formats: AT MOST 1 "If ... DON'T ..." title per day. The other Shorts each use a DIFFERENT format, chosen from:
  first-person confession ("I Worked The Night Shift At A Gas Station. One Customer Paid In 1987 Coins"),
  a question ("Why Does My Neighbor Mow His Lawn At 3 AM?"), a quote/dialogue ("'Don't Look At The Third Car,' The Conductor Said"),
  a time/number hook ("Day 4 In The New House: The Kids' Drawings Changed"), a reveal statement ("The Babysitter Wasn't Talking To The Baby").
  Never two Shorts with the same title pattern on the same day. Do not reuse a title skeleton from the last 7 days.
- Pets: at most 2 pet stories per day (pets are a strength, not the only topic).
- Settings: each day covers at least 4 different worlds out of: home, work/night shift, road/car, school/college, hospital,
  camping/woods, small town, travel/hotel/airport, water/sea/lake, winter/mountains, city apartment, old family history.
- Twists: vary them. No more than 1 "impostor / it wasn't really X" twist per day. Others: protective ghost, time loop,
  the narrator is the danger, a helpful warning, an unanswered open ending, a sad/kind ending, a rational-looking ending with one wrong detail.
- Narrator: set "voice" on EVERY Short and on the long video, matching who tells the story; use at least 3 different voices per day:
  men: en-US-ChristopherNeural, en-US-AndrewNeural, en-US-BrianNeural, en-US-GuyNeural, en-GB-RyanNeural;
  women: en-US-AvaNeural, en-US-EmmaNeural, en-US-JennyNeural, en-GB-SoniaNeural. A woman narrator says "I" as a woman, etc.
- Look: each Short gets its own "style" string (vary palette/era: cold blue winter night, warm amber candlelight,
  grainy 1990s camcorder, foggy grey daylight, sodium-orange streetlight, green hospital fluorescent). Not the same style twice a day.
- Titles: vary the emoji (😨 👀 😰 🕯️ 🚪 ❄️ or none) and the hashtags (3-4, rotate: #shorts plus some of #horror #scarystories
  #creepy #horrorstory #storytime #paranormal #creepypasta #fyp). Not identical title endings every day.
- Descriptions: write each one fresh (1-2 sentences of tease + the comment question); no copy-paste blocks between Shorts.
- Before committing, check the 5 new titles against the last 7 days of titles; rewrite any that share their first 3 words or their skeleton.

## Long video schedule (from 2026-11-30 - overrides the daily task prompt and older rules)
- Long videos ONLY on Wednesday and Saturday (Kyiv date of writing) - owner decision 2026-12-01 (was Mon/Wed/Fri):
  fewer, bigger long videos so each one is an event. Make them the strongest stories of the week.
- Monday, Tuesday, Thursday, Friday, Sunday: Shorts-only day. Write stories/NNN-slug/story.json with "title" (internal set name,
  e.g. "Shorts set: highway rest stop, hospital laundry..."), "long": false, NO "scenes"/thumbnail fields, and "shorts" (5, as usual).
  Validation on these days: build.targets(story) == ["short_1", ..., "short_5"]. Shorts descriptions then link to the newest long video automatically.
- A long video's closing tease promises the NEXT long video ("this Saturday" / "on Wednesday"), not "tomorrow night".
- The Saturday compilation is gone (dropped 2026-11-27).

## Shorts format v2 (from 2026-12-01 - overrides every older Shorts rule, including the Variety section's counts)
Data: only 54% of people shown a new Short chose to view it (45.8% swiped away), so YouTube stopped pushing them.
Everything below is about the FIRST SECOND and about finishing/looping.
- EXACTLY 3 Shorts per day, each a different title format, setting, twist and narrator voice (max 1 "If ... DON'T", max 1 pet story).
- 95-120 words, 4 scenes, 35-45 seconds.
- "hook_text" (required): 3-5 words shown huge for the first 1.7 s and used as the cover frame. The most shocking concrete fact of the
  story, not the title: "SHE'S BEEN DEAD 3 YEARS", "THE CAR FLASHED BACK", "25 DOORS. NOT 24.". No question marks, no "you won't believe".
- Line 1 = the scariest moment in one short sentence (start in the middle of the action, never with background).
- Scene 1 image = the most striking image of the story (a face, a figure, the impossible object), close and readable on a phone.
- Last line = the twist, written so it flows straight back into line 1 when the Short loops
  (e.g. ends "...and that's when I heard it knock." while line 1 is "Three knocks. From inside the closet.").
- No subscribe end card (removed from the build). Keep the comment question in the description only.
- Validation: build.targets(story) == ["long", "short_1", "short_2", "short_3"] on long days, ["short_1", "short_2", "short_3"] otherwise;
  every Short has hook_text and voice; 95-120 words.
- TikTok: Shorts are now under 60 s (TikTok's creator fund needs 60 s+); the owner accepted this trade-off for YouTube reach.

## Animated hooks (Higgsfield, from 2026-12)
- Every Short's scene 1 gets "hook_motion": ONE clear, physically simple movement that starts immediately and fits the image
  ("the old woman slowly raises her eyes to the camera", "the closet door creaks open two inches", "headlights flash three times").
  No camera tricks, no new characters, no text. When config.json "animated_hooks" is true, build.py turns scene 1 into ~5 s of
  real AI video (hooks.py, model config "hook_model"), then the free code motion continues from its last frame.

## Stock footage (Pixabay, free - from 2026-12-01)
- A scene may set "stock": "<2-4 precise English words>" to use real free footage instead of its AI image. Always keep "image"
  too: it is the fallback when nothing matches (a clip must share at least 2 query words with its Pixabay tags).
- Only for scenes WITHOUT story characters: weather, exteriors, roads, forests, water, empty rooms, light sources.
  Good queries: "rain window night", "foggy forest night", "empty road night", "candle flame dark", "snow falling night",
  "dark corridor flashlight", "storm lightning sky". Always include a darkness word (night/dark/storm/fog).
- Shorts: at most 1 stock scene out of 4, never scene 1 (scene 1 is the animated hook).
- Long videos: 4-6 stock scenes out of 16-20 (establishing shots, transitions, chapter openings). Never two stock scenes in a row.

## TikTok parts (from 2026-12-01)
- On long-video days the build also cuts the long video into vertical "PART 1/N" clips (1.5-3 min, split at scene ends) for TikTok,
  published in the same story-NNN release with captions in TIKTOK.md. Shorts are under 60 s now; the parts are the TikTok videos
  that qualify for Creator Rewards (over 1 minute). End every long-video chapter on a small cliffhanger so each part ends strong.

## Narrator avatar (owner's 3D character, white shirt)
- avatar.py composites the owner's avatar at the bottom of the frame (Shorts bottom-left, long videos bottom-right):
  mouth follows the narration, pose per sentence (question -> raised finger, scary words -> shock, "you" -> pointing,
  secret/quiet -> leaning in, else calm). Enabled by config.json "avatar": {"short": true, "long": true}.
- The avatar is the male owner, so it appears ONLY when the narrator voice is male (build.py MALE_VOICES): stories told by a man,
  or about a guy or animals. Stories told by a woman/girl must use a female voice and get no avatar. "avatar": false hides it.
- With the avatar on, the narration is the owner telling the story: write in first person as a storyteller when it fits
  ("Let me tell you what happened to my neighbor..."), but keep line 1 the scariest moment.
