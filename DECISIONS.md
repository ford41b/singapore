# Decisions

Written as they were made. Newest at the bottom of each section.

## Sources
- **OpenStreetMap through mirrors.** The main Overpass server and Geofabrik could not be reached from the build machine, so the extract came from two public Overpass mirrors. Files are kept unmodified in `city/source/osm`. Data timestamp: 24 December 2026.
- **Early 2020s.** The map is newer than the period shown, so the fourth Marina Bay Sands tower site is left out.
- **Heights.** Landmark table first, then OSM tags, then estimates. Each building records its source in the district file.
- **No photo textures.** Wikimedia photos are for looking only, and none are in the repo.
- **Two large tree models trimmed.** Only the CC0 bark and leaf pictures of `jacaranda_tree` and `island_tree_01` are kept. Their meshes (208 MB and 61 MB) were unused and over the 50 MB limit.

## World
- **Coordinates.** SVY21 (EPSG:3414) metres, origin at Merlion Park (103.854500, 1.286830). x east, y north, z up, z = 0 at the river surface. The browser uses x east, y up, z south.
- **One water level.** Marina Barrage has kept the river and bay at one steady level since 2008, so a single mirror plane is right.
- **Plain-text world.** District files hold objects with stable IDs and plain-meaning properties. Generators in `city/kit` turn each type into geometry. Nothing in `city/build` is edited by hand.

## Light
- **Baked per state with Cycles.** Lamps and sky use real units (cd/m2 and lux). Each state has its own bake, so indirect light is right in each.
- **Directional light.** Next to the light colour we store how it splits over three tilted directions, so bumps in plaster and stone still react to the light.
- **Two carriers.** Big faces use a lightmap, small parts store light per vertex. That keeps lightmaps small in spite of the modelled detail.
- **Denoised with OIDN**, as bundled with Blender.

## Browser
- **three.js r188 `WebGPURenderer`**, exact version pinned.
- **One surface shader.** All solid surfaces share one shader and two texture arrays, so an area is one or two draw calls.
- **Wet ground.** Reflections of what is on screen are marched against the previous frame inside the ground shader and cleaned up by the temporal upscaler. Local probes fill in where that misses. This is cheaper than a separate reflection pass.
- **Water.** One mirrored view at half size, pulled apart by ripples.
- **Upscaling.** three's `TAAUNode` with automatic resolution between 42% and 80% while moving, 100% when standing still.
- **Off-screen screenshots.** Software WebGPU in headless Chromium cannot draw to a window, so `world:look` renders to a texture and reads it back. Pictures only: speed is never measured there.

## Ground, towers, plants
- **Terrain is one 4 m grid** blended from hand-placed heights in `city/world/terrain.json`. The builder, the walker and every ground object read the same grid, so nothing floats when a height changes. The public elevation data I could reach was too coarse to use at street level.
- **Towers are glass sheets with piers and floor bands pulled forward.** Real depth where it catches light, a drawn room behind every pane, few triangles. Towers nobody can walk up to use a simpler version (`"detail": "far"`).
- **Leaves are cards** cut from one picture I drew in code: no photo licences to track. Leaf light is baked on small solid stand-ins, because the baker cannot see through the holes in a card.
- **Small parts share light samples.** Chairs, bulbs and mouldings within 11 cm that face the same way use one sample. This cut the light build for the busiest area from over 4 minutes to about 2.
- **Ground light is baked in street-aligned sheets**, not square tiles, because the noise filter left visible seams between tiles.
- **Walkable areas are worked out from the objects** (paving, bridges, five-foot ways) rather than drawn by hand, so they stay right after edits.
- **The blue-hour sky is turned so the last glow sits at 285 degrees (west-north-west)**, where the sun sets.
