# Decisions

Written as they were made. Newest at the bottom of each section.

## Sources
- **OpenStreetMap through mirrors.** The main Overpass server and Geofabrik could not be reached from the build machine, so the extract came from two public Overpass mirrors. Files are kept unmodified in `city/source/osm`. Data timestamp: 24 December 2026.
- **Early 2020s.** The map is newer than the period shown, so the fourth Marina Bay Sands tower site is left out.
- **Heights.** Landmark table first, then OSM tags, then estimates. Each building records its source in the district file.
- **No photo textures.** Wikimedia photos are for looking only, and none are in the repo.
- **Two large tree models trimmed.** Only the CC0 bark and leaf pictures of `jacaranda_tree` and `island_tree_01` are kept. Their meshes (208 MB and 61 MB) were unused and over the 50 MB limit.
- **Duplicate towers removed.** The map holds some buildings twice, as an outline and as parts (Fullerton Hotel, the Esplanade theatre and 12 blocks). One version of each is kept.
- **NS Square left out.** The map shows the building that replaced The Float at Marina Bay after 2022. The period here is before that.

## World
- **Coordinates.** SVY21 (EPSG:3414) metres, origin at Merlion Park (103.854500, 1.286830). x east, y north, z up, z = 0 at the river surface. The browser uses x east, y up, z south.
- **One water level.** Marina Barrage has kept the river and bay at one steady level since 2008, so a single mirror plane is right.
- **Plain-text world.** District files hold objects with stable IDs and plain-meaning properties. Generators in `city/kit` turn each type into geometry. Nothing in `city/build` is edited by hand.

## Light
- **Baked per state with Cycles.** Lamps and sky use real units (cd/m2 and lux). Each state has its own bake, so indirect light is right in each.
- **Directional light.** Next to the light colour we store how it splits over three tilted directions, so bumps in plaster and stone still react to the light.
- **Two carriers.** Big faces use a lightmap, small parts store light per vertex. That keeps lightmaps small in spite of the modelled detail.
- **Denoised with OIDN**, as bundled with Blender.
- **Bright specks are cut off.** Indirect light is limited to a value that follows the exposure of each lighting state. Without it, lamps reflected in polished stone left blotches on nearby walls.
- **Pale stone was measured too dark.** Several photographed textures were taken in shade, so their average brightness is corrected per surface (`brightness` in `surfaces.json`), and the baker uses the same value.
- **Draft and final light.** `--draft` lights only what changed. `--final` also lights the neighbours. Light that is already final is never replaced by a draft unless the object itself changed.

## Browser
- **three.js r188 `WebGPURenderer`**, exact version pinned.
- **One surface shader.** All solid surfaces share one shader and two texture arrays, so an area is one or two draw calls.
- **Wet ground.** Reflections of what is on screen are marched against the previous frame inside the ground shader and cleaned up by the temporal upscaler. Local probes fill in where that misses. This is cheaper than a separate reflection pass.
- **Water.** One mirrored view at half size, pulled apart by ripples.
- **Upscaling.** three's `TAAUNode` with automatic resolution between 42% and 80% while moving, 100% when standing still.
- **Off-screen screenshots.** Software WebGPU in headless Chromium cannot draw to a window, so `world:look` renders to a texture and reads it back. Pictures only: speed is never measured there.
- **Reflection probes are blended exactly.** The two nearest probes are mixed per pixel. Choosing one at random per pixel was cheaper but left a woven pattern in wet ground.
- **Fine detail is a separate download** that loads within about 60 m. More than half the triangles of a busy street are chairs, leaves and door handles that only show up close.
- **Areas fade in over 1.4 seconds** when they load while someone is walking. The see-through shader is only used during those 1.4 seconds, because it is slow on Apple graphics.

## Ground, towers, plants
- **Terrain is one 4 m grid** blended from hand-placed heights in `city/world/terrain.json`. The builder, the walker and every ground object read the same grid, so nothing floats when a height changes. The public elevation data I could reach was too coarse to use at street level.
- **Towers are glass sheets with piers and floor bands pulled forward.** Real depth where it catches light, a drawn room behind every pane, few triangles. Towers nobody can walk up to use a simpler version (`"detail": "far"`).
- **Leaves are cards** cut from one picture I drew in code: no photo licences to track. Leaf light is baked on small solid stand-ins, because the baker cannot see through the holes in a card.
- **Small parts share light samples.** Chairs, bulbs and mouldings within 11 cm that face the same way use one sample. This cut the light build for the busiest area from over 4 minutes to about 2.
- **Ground light is baked in street-aligned sheets**, not square tiles, because the noise filter left visible seams between tiles.
- **Walkable areas are worked out from the objects** (paving, bridges, five-foot ways) rather than drawn by hand, so they stay right after edits.
- **The blue-hour sky is turned so the last glow sits at 285 degrees (west-north-west)**, where the sun sets.
- **Light stand-ins for far detail.** Beyond 24 m, tables and shutters are replaced by simple shapes that keep the same outline and light.
- **ArtScience Museum.** The direction and reach of its ten fingers come from the map. The height of each finger is an estimate from photos.
- **Boats sail a loop.** Four bumboats follow one path in the middle of the river, at least 8.7 m from the banks. They load all the time, because they are visible from most of the walk.
- **Traffic is light only.** Distant cars are pairs of lamps moving on the mapped roads, on the left. There are no car models to look at up close.
- **Chinatown houses come from the map, their dress does not.** Position, width, depth and storeys follow the mapped outlines. Colours, shutters, wear and shop names are invented, drawn from lists so that neighbours never match.
- **Jubilee Bridge has its own type** (`footbridge`), because it is a thin curved deck that no road bridge generator could draw.
