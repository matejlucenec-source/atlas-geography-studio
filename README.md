# ATLAS Geography Studio

Cloud-first production for original geography explainers. First proof of concept: **Why does Greenland look so big on maps?**

## Production
- Map animation: [Mapcast](https://github.com/21prnv/mapcast), installed from npm at workflow runtime.
- Narration: Gemini TTS using the repository secret `GEMINI_API_KEY`.
- Assembly: FFmpeg; vertical 1080x1920 MP4.
- Captions: timed ASS subtitles, rendered with DejaVu Sans for consistent typography.
- Research: every factual statement has a source recorded in `episodes/greenland/facts.md`.

## Visual direction and open-source references
ATLAS studies and adapts production ideas from these public projects:
- [TripTrail](https://github.com/Fangyuan025/triptrail) (MIT): MapLibre globe/satellite presentation, cinematic camera tracking and eased zoom transitions, deterministic frame-by-frame video export. Its MIT license permits reuse with attribution; ATLAS currently uses these as design/engineering references and does not vendor TripTrail code.
- [MapMotion Studio](https://github.com/ThanbirTamim/map_motion_studio): timeline-based camera moves, keyframed views, highlighted map geometry and timed text overlays. No license file was present in the repository when reviewed, so ATLAS uses it only as a non-code feature reference and does not copy its source.

The current renderer remains Mapcast. The TripTrail/MapMotion references inform the visual roadmap; they are not represented as already-integrated rendering engines. See `docs/OPEN_SOURCE_VISUAL_RESEARCH.md` for the concrete adaptation plan.

## Run the first test
1. In GitHub, open **Actions → ATLAS – Greenland Short → Run workflow**.
2. Keep the default episode `greenland`.
3. Start the run and wait for the artifact named `atlas-greenland-short`.
4. Download the artifact and review the MP4.

The workflow does not publish anything. It only creates a review render.

## Secrets
Set repository secret `GEMINI_API_KEY`. The workflow checks only whether it is present and never prints its value. No key belongs in the repository.

## Attribution and licenses
Mapcast is MIT-licensed. Mapcast's own output prints required imagery attribution; retain it in published video descriptions. Mapcast uses third-party basemaps and Natural Earth boundaries; their separate terms and attributions apply. We do not copy any other channel's finished video or script.

## Weekly long video (16:9, 5-8 min)
- Episodes live in `episodes/long/<date>_<slug>.json` (reviewed, fact-checked; notes with sources in `<date>_<slug>_facts.md`).
  Format = Short scenes (`say`, `show`, `view`, `fx`, `stat`...) plus `hook` (scenes before chapter 1), `chapters`
  (`[{"title", "scenes"}]`), `subscribe` (one line, placed automatically at the chapter break nearest the middle),
  `question` (last scene + `card`), `yt_title`, `hook_line`, `sources`, `yt_hashtags` (3-5), `social` + `social_tags` (max 5),
  `thumb.words` ("LINE1|LINE2"; mark the thumbnail scene with `"thumb": true`).
- `.github/workflows/atlas-long.yml` runs every **Monday ~08:30 Zurich time**: picks the oldest episode whose `date` is due and
  not in `episodes/long/done.json`, renders it, shrinks it under 48 MB (two-pass, 1280x720) and sends thumbnail, video,
  title, description (with chapters) and the Instagram/TikTok text to Telegram as separate messages. Only after a successful
  send is the episode recorded in `done.json`.
- Manual run: Actions -> ATLAS weekly long video -> `file` (optional), `send: no` for a silent test, `preview_seconds` (e.g. 40),
  `stills` (e.g. `2,s5,c1,sub,end`, pushed as JPGs to the `preview-long` branch).
- Local layout test without internet: `DEMO=1 DEBUG_T=2,c1,sub,end python3 scripts/atlas_story.py long episodes/long/<file>.json`.

## Hypothetical "What if...?" episodes: never copy (owner 2026-12-23)
The owner's reference videos (e.g. the German channel Der Erklärer, "What If Switzerland Joined the EU Tomorrow?") show only the
FORMAT: a hypothetical question, one or two invented everyday people, concrete sourced consequences. Never take a reference
video's topic, people, places, numbers or order of scenes. Every hypothetical episode has its OWN topic (from today's trends),
its own invented people and its own facts. The Switzerland/EU episode (made 2026-12-23) copied the reference and was rejected.
