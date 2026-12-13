# Open-source visual research for ATLAS

Reviewed on 2026-12-13.

## TripTrail — implementation ideas
Source: https://github.com/Fangyuan025/triptrail  
License: MIT (copyright and license notice must accompany copied substantial portions).

Useful ideas for geography explainers:
- Globe projection and satellite basemap as a strong opening/transition.
- Camera look-ahead and eased zoom/pitch arcs rather than abrupt static cuts.
- Deterministic timeline rendering so motion is reproducible.
- A clear separation between map animation and editorial overlays.

ATLAS adaptation:
- Keep the map as the main visual and use the globe-to-region-to-comparison progression.
- Prefer deliberate camera movement between geographic scales.
- Keep title/fact overlays short and reserve the lower third for captions.
- If TripTrail source is ever vendored, preserve its MIT copyright and license notice. No TripTrail source has been copied into this project as part of this review.

## MapMotion Studio — visual workflow ideas
Source: https://github.com/ThanbirTamim/map_motion_studio  
License: no license file was found at the repository root during review.

Useful ideas as a feature reference:
- Keyframed camera views with easing.
- Highlighted polygons and route/area layers.
- Time-synced text overlays and a single timeline for map motion and titles.

ATLAS adaptation:
- Use scene-by-scene camera intent (globe, push-in, comparison) and keep titles synchronized with each scene.
- Keep labels sparse: only place names, essential measurements and the narrated captions.
- Do not copy or vendor MapMotion source unless its author supplies a clear license.

## Current technical boundary
The production workflow still renders map scenes with Mapcast, then adds ATLAS graphics, Gemini narration and ASS subtitles using FFmpeg. The two repositories above are references for visual direction and future renderer work; neither is currently the engine that renders ATLAS scenes.
