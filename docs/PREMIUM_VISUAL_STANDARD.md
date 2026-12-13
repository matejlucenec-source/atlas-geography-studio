# ATLAS — premium visual standard

Status: production direction, 13 December 2026.

## Creative target

ATLAS should feel like a premium geography documentary: restrained editorial typography, beautiful Earth imagery, deliberate camera choreography, accurate cartography and a confident sound mix. It must not look like a reusable social-media infographic template.

The owner-selected reference is documented in `kreslene-videa/VIDEO_MAKER.md` under “Satellite-map comparison Short”. Preserve its core grammar—satellite Earth, smooth flyovers, crisp country outlines, true-scale comparisons, flags and compact data—without copying its branding, exact graphics or shot sequence.

## Art direction

- Palette: deep ink / midnight blue, warm ivory, muted brass-gold accent. Avoid saturated yellow slabs, thick black outlines, neon green/red verdicts and generic rounded UI cards.
- Typography: editorial serif for the principal geographic headline; clean sans for labels, counters and measurements. Use restrained tracking and strong size hierarchy.
- Composition: the Earth is the hero. Keep overlays sparse, transparent and anchored to safe areas. Use one primary editorial message at a time.
- Data panels: compact, translucent, finely ruled panels with generous negative space. Numbers are prominent but not oversized to the point of obscuring the map.
- Motion: no abrupt camera snaps. Camera transitions are deterministic functions of timeline time, with eased center/zoom/pitch/bearing interpolation. Every move must have a geographic reason.
- Scene rhythm: vary the visual instrument—globe reveal, satellite flyover, true-area comparison, terrain/profile, thematic map, before/after—not one repeated card layout.

## Cartographic integrity

1. Country borders and geometry must come from a versioned, attributable dataset (Natural Earth is public domain).
2. Area comparisons must use an equal-area projection or geodesic area calculation. Never resize longitude/latitude coordinates directly and call the result “true scale”.
3. When a country polygon is translated to another location, preserve its area and disclose any projection/shape caveat where needed.
4. Flags, labels and values must match the underlying feature and the approved episode data.
5. Never silently omit geometry (e.g. islands) merely to make the visual cleaner.
6. Imagery providers must be checked for commercial/publishing terms and required on-screen or description attribution before each provider is adopted.

## Rendering architecture

- Keep the episode data separate from presentation: facts/source records → script → scene plan → deterministic render timeline → narration/captions → mix/master → QA.
- Current prototype implementation: MapLibre GL JS 6.22.0, globe projection, Esri World Imagery, Mapterhorn Terrarium elevation, subtle hillshade, 1.12× terrain exaggeration, Natural Earth country outlines, eased deterministic camera interpolation and Lambert azimuthal equal-area country-shape translation. This is an initial implementation, not yet a quality-approved release.
- Terrain attribution currently rendered by the map style: “Terrain © Mapterhorn”; verify provider attribution/terms for the final publishing context. Imagery attribution: “Imagery © Esri, Maxar, Earthstar Geographics”.
- Keep evaluating CesiumJS as the candidate when true 3D terrain, camera flights and streamed 3D content are central; do not migrate until a rendered side-by-side test proves a meaningful improvement.
- Do not add a paid imagery or terrain dependency without the owner's approval. Do not add new secrets or request API keys in chat.
- Reuse licensed components only after checking the exact repository license and preserving notices. The TripTrail reference is MIT and may be adapted with attribution; MapMotion Studio had no root license in the reviewed snapshot and is reference-only unless its author provides permission.

## Sound and finishing

- Narration remains clear and intimate; music supports rather than competes.
- Duck music 12–15 dB under speech; target approximately -14 LUFS integrated and -1 dBTP true peak.
- Use restrained, motivated sound design for camera arrivals, reveals and transitions; no constant whoosh clutter.
- Captions are timed to speech, short, readable and inside vertical safe areas.

## Release gate

A render is not “finished” just because FFmpeg produced an MP4. Check:
- full-length playback and frame sampling at opening, each transition, midpoint and ending; the workflow now emits a 3-second review contact sheet;
- camera continuity, imagery sharpness, tile seams, labels, border geometry and safe areas;
- factual values, units, area calculations, flags and attribution;
- caption synchronization and intelligibility of the voice/music mix;
- codec, resolution, frame rate, duration, loudness and true peak; final audio is loudness-normalized toward -16 LUFS / -1 dBTP;
- a human visual score for composition, map quality, motion, typography and overall finish. Any critical cartographic error or obvious visual defect blocks release.

## External technical references reviewed

- TripTrail (MIT): deterministic frame-by-frame map-video export, look-ahead camera, eased zoom/pitch arcs, globe and satellite imagery: https://github.com/Fangyuan025/triptrail
- MapLibre globe projection and camera behavior: https://maplibre.org/maplibre-gl-js/docs/examples/
- MapLibre 3D terrain example: https://maplibre.org/maplibre-gl-js/docs/examples/3d-terrain/
- CesiumJS terrain streaming: https://cesium.com/learn/cesiumjs-learn/cesiumjs-terrain/
- CesiumJS camera flights: https://cesium.com/learn/cesiumjs-learn/cesiumjs-camera
- Natural Earth public-domain terms: https://www.naturalearthdata.com/about/terms-of-use/

These references inform the engineering roadmap; they do not mean those engines, datasets or services are already integrated into ATLAS.
