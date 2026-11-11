# Moonlit Tales house style (second channel: calm sleep stories)

Channel: **Moonlit Tales** - calm bedtime stories for grown-ups, in English.
Stories live in `sleep/NNN-slug/story.json` (separate numbering from StoryBox `stories/`).
`"channel": "moonlit"` makes the workflow build with `sleep_build.py` and upload with the `YT2_*` secrets.
Nothing here is horror: StoryBox rules (hooks, twists, red thumbnails, Shorts, TikTok) do NOT apply.

## What a sleep story is
- Gentle, low-stakes, cozy. Nothing bad happens; no danger, no cliffhangers, no twists, no loud moments,
  no sudden dialogue. Mild, warm feelings only: comfort, nostalgia, small kindnesses, quiet routine.
- Slow and sensory: what things look, sound, smell and feel like (rain on the roof, warm bread, lamplight,
  wool blankets, the tick of a clock). Long, flowing sentences; repetition is welcome.
- A simple journey or routine is ideal: a night-train ride, a lighthouse keeper's evening, a walk through a
  snowy village, closing up a bookshop, a slow boat down a river, a tea house in the mountains.
- Third person, past tense, one gentle main character (often unnamed or with a soft name), maybe an animal companion.
- In scene 1, two or three sentences inviting the listener to settle in ("Find a comfortable position...
  let your breathing slow..."), then the story begins. No "like and subscribe" in the narration.
- The story becomes calmer, slower and sleepier towards the end; the last scene is about rest and stillness.
- Fiction only, no real people. Never copy plots or titles from other channels.

## Length and structure (story.json)
- 28-34 scenes of 150-180 words each, about 4,800-5,500 words total = ~30-35 minutes of narration (Sonia reads ~160 words/min).
- `outro_minutes`: 90 (ambience only over the dimmed last picture, so the video runs ~2 hours).
- `ambience`: one of rain | fire | river | forest_night | wind - must match the setting
  (rain: rainy town / cottage; fire: snowy cabin / inn; river: boat / mill; forest_night: summer countryside).
- `voice` (optional): default en-GB-SoniaNeural; alternatives en-US-AvaNeural, en-GB-RyanNeural, en-US-AndrewNeural.
- Each scene: `text` (narration) and `image` (what is in the frame: concrete place or object, light source,
  time of day). Mostly places, rooms, objects, landscapes, animals; people small, from behind, or in silhouette.
  Consecutive images must differ (wide place / cozy interior / object close-up / landscape / sky).
- `style`: keep the channel look, e.g.
  "soft painterly storybook illustration, warm lamplight against deep blue night, muted gentle colours,
  cozy and peaceful atmosphere, no text, no lettering".

## Title, description, thumbnail
- `title`: "<Gentle Story Name> | Cozy Sleep Story with <Ambience> Sounds ({length})", max 100 characters.
  `{length}` is replaced with the real length (e.g. "2 Hours") at upload.
- `description`: 2-3 calm sentences about the story, then:
  "The story lasts about 30 minutes, then gentle <rain> continues for an hour and a half so you can stay asleep."
  then "New sleep story every night on Moonlit Tales. Sleep well. 💤" and 3-5 hashtags
  (#sleepstory #bedtimestories #sleepstories #relaxing #asmr). Use `{length}` where the length is mentioned.
- `tags`: 10-15 search phrases (sleep story, bedtime stories for adults, stories to fall asleep, cozy story,
  rain sounds for sleeping, ...).
- `thumbnail_image`: one beautiful, simple, glowing cozy scene with space on the LEFT for text
  (subject on the right). `thumbnail_text`: the story name, 2-5 words.
  The thumbnail adds a gold "2 HOURS · SLEEP STORY" badge and the cat-on-the-moon channel mark automatically.

## Learning loop (once the channel has data)
- Before writing, read `stats/moonlit_videos.json` if it exists (same fields as StoryBox stats) and
  `stats/moonlit_insights.md`; prefer the settings, ambience and title patterns with the best average view
  duration and views per day. Update `stats/moonlit_insights.md` with what you learned.
