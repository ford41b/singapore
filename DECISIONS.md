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
- **Lamps are lit exactly, not by chance.** Cycles picks lamps at random for each ray, and in a street full of small rooms most of the lamps it picks are behind a wall. At 24 samples the typical error was 73%, seen as pale blotches on walls. Cycles still does the sky, sun, lit windows and every bounce. What a lamp sends straight to a point is now worked out in `tools/py/lamps.py` with one shadow ray per nearby lamp. Checked against a 512-sample Cycles bake of the same street: median light 2.45 against 2.44, typical difference 5%, in 93 seconds instead of 457.
- **A build only touches areas whose text changed.** Each area remembers the text of its objects, the generators they use and the light around them. The memory is part of `city/build`, so it also holds on another computer.
- **Draft and final light.** `--draft` lights only what changed. `--final` also lights the neighbours. Light that is already final is never replaced by a draft unless the object itself changed.

- **Blotches on plain walls.** Few light rays leave soft clouds in the baked sky and bounce light. After noise removal, `calm()` in `bake.py` averages points on the same flat wall only, stops at real shadow edges, and smooths the colour more than the strength. The light of lamps is computed exactly and added afterwards, so lamp shadows are not touched.
- **Window panes** are measured further in from their frame and 16 cm in front of it. The corners sit in the shadow of the frame, which made every unlit room black.
- **Colour per lighting state.** Each state has a small `"grade"` (contrast, saturation, tint) after the film curve. Blue hour uses none.
- **Late afternoon** is 5.30 pm in July: sun in the west-north-west, 24 degrees up. Boat Quay gets no direct sun then, at this or any other late hour, because the towers stand west of it. That is true of the real place.

## Browser
- **three.js r188 `WebGPURenderer`**, exact version pinned.
- **One surface shader.** All solid surfaces share one shader and two texture arrays, so an area is one or two draw calls.
- **Wet ground.** Reflections of what is on screen are marched against the previous frame inside the ground shader and cleaned up by the temporal upscaler. Local probes fill in where that misses. This is cheaper than a separate reflection pass.
- **Water.** One mirrored view at half size, pulled apart by ripples.
- **Upscaling.** three's `TAAUNode` with automatic resolution between 42% and 80% while moving, 100% when standing still. New frames are averaged evenly after a jump and the noise pattern moves in steps that fill the gaps between earlier ones (0.5698 per frame). Before that, distant tree crowns kept a visible dot pattern for more than a second. The factor 1.6 was found by simulating the upscaler's filter in numbers, then checked in pictures.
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
- **The Merlion's water jet is drawn moving**, as thousands of short streaks on one arc, worked out on the graphics card. A modelled jet looked like threads.
- **The Float at Marina Bay is shown with its stage and grandstand**, as it stood until 2022. The setting is the early 2020s.
- **Surfaces keep their number for good** (`city/build/surface-order.json`), so a new surface never forces a rebuild of the city.
- **Floodlights are real lamps** standing on the ground or on a ledge. The Merlion's positions are written in its world entry, because the deck around it is narrow.
- **Waterfronts load from far away** (`seen_from`), so the Marina Bay Sands shore is there when seen from Merlion Park without making the first download at Boat Quay bigger.

- **The city behind the walk is mapped, not painted.** About 1,250 buildings from the saved map stand around the walk as very plain towers with few triangles, split by compass quarter so that what is behind you is not drawn. Heights: published figures for the well-known ones, then map heights, then floors. Buildings finished after the early 2020s are kept in the file but hidden.
- **The Padang side has its own hand-made buildings:** the two halves of the National Gallery, the Supreme Court with its disc and Saint Andrew's Cathedral. The dome, disc and spire heights are estimates.
- **Rain trees are pads of fine leaves on long ribs with sky between them.** The first version was a closed dome that went black from below. The leaf picture is drawn leaflet by leaflet.
- **Far leaves let light through.** Beyond a few metres a leaf card is drawn as see-through as it really is, instead of as a solid shape with a hard outline.
- **Grass is strewn at run time** over the lawn's own triangles within 13 m. It costs no download and borrows the lawn's baked light.
- **Reflection points stream in near the walker.** There are more than 400, each with its own picture. 64 at a time are kept on the graphics card.
- **The market goods are one drawn sheet** of invented fruit, boxes and cloth, so the stalls hold no brands.
- **The Esplanade foyer is a glazed drum with a lit hall behind it,** because the domes stand on a dark plinth otherwise.
- **The Merlion's scales are real overlapping shells**, not a picture. They disappear beyond 110 m, where they would only shimmer.
- **Light under overlapping parts is borrowed.** A sample point that lies beneath another part (a scale under its neighbour) takes light from the open points around it, a little darker. Otherwise such points come out black and show as dirt.
- **Back streets are real shophouses too.** 253 houses stand on the mapped plots behind Boat Quay and around Chinatown. Those nobody can walk up to use `"detail": "far"`: the same house without rooms and small fittings, about a tenth of the triangles.
- **Hidden because they were built later than the early 2020s:** Guoco Midtown, IOI Central Boulevard Towers and Keppel South Central. They stay in the files with `"hidden": true`.
- **Streets that cannot be seen are not drawn.** A table made after a full build (`tools/py/visible.py`) lists, for every 8 m of walkway, which areas can be seen from eye height, directly or in the water. From an average spot that is 37 of 120. Hidden areas also download last. After an edit the viewer notices that the table is older than the city and draws everything there, so nothing can go missing.
- **The speed test walks a fixed route** written in `city/world/viewpoints.json`, so results from different days can be compared.

- **Houses follow the terrain.** Houses without `"ground"` once stood at height 0, about 2 m too low. They now take the height of the pavement at their front, and `world:check` compares explicit heights with the terrain.
- **Side and back walls.** A row house has blank party walls and a back lane. Where nothing covers a side wall it gets shuttered windows, pipes, vents and aircon units (`open_side`); where people can walk behind a house the back gets a door, barred window, kitchen duct, pipes and units (`back`). `world:check` finds walls that came into view.
- **Colour textures and transparency.** Height is stored in the fourth channel of the colour pictures. Shrinking them as pictures with transparency turned timber black. Channels are now shrunk one by one, and the build stops if a colour picture comes out black.
- **Sound** is made in the browser from noise and tones, no recordings: traffic, water against the quay, insects, drips, the Merlion's jet. Each follows the nearest source.

- **Level ground under large buildings.** Terrain is blended from points, so a wide building could stand on a slope with its doors buried on one side and hanging on the other. `terrain.json` now has `level` areas (One Fullerton, the Fullerton Hotel, the Asian Civilisations Museum, Victoria Theatre).
- **No holes between pavement and walls.** Some courtyards and back lanes showed only the lowered background ground. They are now real paving (`paving-fill-*`, `back-lane-fill-*`): the stone of the neighbouring pavement, worn concrete in lanes, asphalt where a lane is as wide as a street. Lanes whose houses are simplified have `"walk": false`.
- **Plain blocks beside the walk were remodelled.** Twelve buildings from the background district touched pavement people walk on (temple and mosque wings, a corner hotel, Parliament's halls, the Hong Lim podium). They are full buildings in their own district now; the old entries stay hidden with a note. Their storeys follow the map, their facades are invented in the style of the street.
- **Buildings mapped twice.** Four towers existed both on their own and as part of a larger entry, which flickers on a graphics card. The doubles are hidden, and `world:check` now finds this.
- **The Merlion** was modelled from its published height and general knowledge of its shape, not from measurements. The tail, waves and snout were reshaped once because they read wrongly in profile.
- **The Shoppes** has a simplified front: leaning masts, ribbed eave, sun blades and framed shops, not a copy of the real roof structure.
- **Afternoon haze and exposure.** At 6.5 km visibility the skyline washed out and the picture looked flat. Now 17 km and a slightly shorter exposure: still humid, but the towers hold their edges.
- **Every world file has a schema**, not only the districts (`schema/files.json`). A misspelt property in a lighting or terrain file is reported like any other.
- **Light depends only on surfaces an area uses.** Before, adding one new surface would have re-lit the whole city.
- **Undo is quick.** Final light that gets replaced is kept (60 newest). When the same shape comes back, its light comes back too.

- **One walk from Chinatown to Marina Bay Sands.** A test that knows heights (`tools/py/reach.py`, part of `world:check`) walks every spot in thought with the rules of the viewer. It found that Jubilee Bridge began 70 cm above the ground, the Helix ended in the air, and nothing had been built between the Esplanade and the Helix. All of it is one connected area now.
- **Road bridges start at street level.** They used to be flat slabs beginning above a kerb, too low to pass under. The map shows Esplanade Drive meeting its side street on the level and the river path as an underpass, so the street now climbs to 4.85 m on a stone bank and the paths run beneath with about 2 m of headroom. The same goes for Elgin Bridge and Bayfront Bridge. The heights are chosen to fit, not measured.
- **The shore before The Float follows the map from before 2022.** The current map shows the building site of NS Square there. The promenade, its lawns and planting are laid out by me between the mapped shore, roads and paths; the grandstand has separate seats up close.
- **Only 1.5 m of rough ground beside finished paving can be walked on** (`"walk": "edge"`), so nobody strays into the plain background.
- **Trees that would grow through a bridge or a wide eave are hidden** with a note, and `world:check` looks for new ones.
- **Palms have drawn fronds** with separate leaflets and gaps; the first version looked like solid blades. The Merlion's head was modelled a second time, larger and with an open mouth, teeth and curls, and its water jet is nine ropes of water that break up as they fall.
- **Photo mode: tried and removed.** A path-traced still with `C` was built on `three-gpu-pathtracer` 0.0.31 (its WebGPU version) using the real materials. It drew a correct but noisy picture. Reasons to drop it: it needed a patched copy of the library to accept the compressed texture arrays; it kept a second copy of the city in memory (3.5 million triangles, 446 MB for a radius of 90 m, before its search tree); about one pixel in eight never finished, so a picture never completed; and it could not be shown to look clearly better than standing still for a second, which already refines the normal picture to full resolution. The test ran on a software renderer only, so its speed on a real graphics card is unknown.

## Comparing with photos
- Wikimedia Commons and Openverse both limited the shared address this was built from, so apart from a few pictures of Cavenagh Bridge no reference photos could be downloaded. Realism was judged by looking at the pictures critically and from general knowledge of the places, **not side by side with real photos**. That comparison is still worth doing.

## Look test
- The 60 m of Boat Quay passed in blue hour: the brick paving, shop rooms and wet reflections hold up. Main faults found and fixed on the way: blotchy lamp light, pale stone too dark, reflections of lamps too soft.
- **Neon signs are bent tubes, not pictures.** A shop sign with `"neon": "neon red"` gets letters of thin glass tube that follow the outlines of its font, on a dark board, and a flat strip version for the distance. Their light is part of the bake, so the wall around them turns red or blue. About a third of them flicker now and then, and about one light box in thirty has a failing tube. Fourteen shops have neon; more would turn a restored conservation street into a cliche.
- **Shop interiors follow the name.** The first layout gave tailors and frame shops a cafe interior. `kind` now matches the trade in the name.

## Editing, tried with only CLAUDE.md and the commands
Tried in a fresh checkout: recolour a shophouse, remove one, add one, move a row of lamps, change the weather, undo. What was wrong, and is fixed:
- **`"hidden": true` did nothing.** Search and check skipped hidden objects, the build did not, so 34 of them stood in the city, among them towers finished after the early 2020s. All tools now ask one function, `worldio.shown`, and `world:check` says which changes are not built yet.
- **A fresh checkout wanted to relight the city**, because the average colours of the shop sign sheets were measured again and came out differently. They are now measured once and kept in `city/build/albedo.json`.
- **Drafts were slow.** They now take sky light in one pass instead of four, share light samples more widely and ignore very faint lamps. Final light is made exactly as before.
- `world:find` accepts IDs, and a number means that number: "shophouse 44" no longer lists others first.
- `world:look` repeats errors from the browser at the end, because a broken shader shows as black windows, not as a failed command.

## Second look at slice 1
- **Trees far away had bare crowns.** Beyond 110 m only a third of the leaf sprays are drawn, and they shared one random pattern, so ten half-open sprays covered no more than one. Each now draws its own, and those that remain close the gaps.
- **Lobbies looked like pale curtains.** They now have round columns, lift doors, a desk, one of three wall finishes and a floor that mirrors the wall.
- **Windows sparkled.** A pane's random number was read from an interpolated value, whose last digits differ from pixel to pixel. It is rounded first. Curtain folds and blinds finer than a pixel fade to their average.
- **Hairline cracks on plaster were tried and removed.** Lines taken from noise look like contours on a map.
- **Flickering neon now follows an integer hash.** The first version took the sine of a large number, which every graphics chip rounds differently. Checked at a calculated "off" moment: the left half of the "Seven Junks" sign dims, the right half does not.

## The first picture within 150 MB
It needed 236 MB at the starting point. Now 141 MB with `npm start`, about 10 MB less from a finished `npm run build`:
- Textures come at 512 pixels first; the 1024 ones replace them by themselves right after the first picture (`quick: false` in `loadCity` waits for the full ones, as the picture and benchmark pages do).
- Light per corner is stored in steps of 1.6 %, with an error below 0.8 %. A third smaller, no visible difference.
- Chairs, handles and leaves further than 25 m away do not hold up the first picture.
- The development server no longer adds debugging maps to three.js (24 to 11 MB).
- `npm run world:try` measures it each time and fails above 150 MB.

## Third look at slice 1, next to real photos

Two photos of Cavenagh Bridge (Wikimedia Commons, looked at for comparison only, nothing of them is in the repo) showed what someone who knows the place would have noticed at once:

- **Cavenagh Bridge** had lattice masts. The real ones are heavy granite piers with white iron caps, the railing is a row of cast-iron rings with crosses, the chains are pairs of round rods, and the girders are lit blue at night. Rebuilt that way (`chain bridge` in `city/kit/bridge.py`).
- **Fullerton Hotel** was too pale and ended too plainly. It is now grey granite with a sloping band of dark red tiles, a set-back top at the published 36.6 m, and golden light behind the giant columns.
- **UOB Plaza, Six Battery Road and the Bank of China** had long bands of glass. The real ones have separate windows in stone, so there are three new or changed patterns in `facades.json`.
- **Blue hour** was too pale. The sky is now 5 lux instead of 8.5 and the picture is exposed half a stop longer, so the lamps win.
- **Afternoon** had an empty sky. It now has piles of cumulus over a white horizon (Poly Haven, *sunflowers*, CC0), and the sun stands at 32 degrees, about 5 pm.
- **Night** clouds were too bright and had flat, clipped patches. They are softer now.

Two flaws of the renderer came up on the way:

- **Speckled river.** Ripples finer than a pixel made each pixel flip between sky and building. They are now filtered out and widen the blur of the reflection by the same amount. The ripple texture has 16 bits, because 8 bits left contour lines.
- **Blotches in dark corners.** A bake with 700 rays per point served as the truth. Against it the old smoothing made flat walls worse, not better (error of the worst 5 %: 12.6 % with it, 7.2 % without), and it left small patches grainy. The new one measures how grainy each spot is and smooths only that much: 5.5 % on lit walls, and a quarter less error in the darkest strips. Two further ideas (replacing stray points by their neighbours, plain averaging inside grain) measured worse and were dropped. What is left is a lack of rays, so the afternoon gets 40 per point instead of 24.

## Slice 2 in all three lighting states

- **Two builds side by side lost each other's work.** Each wrote the whole manifest from what it knew at its own start, so areas the other had just added dropped out: 24 finished Chinatown areas stood black or missing. A build now writes only what it made itself and takes the rest from the current file. Everything lost was recovered from disk and from the git history, without baking again, by comparing shapes and checksums.
- **Baking one state could throw away the others.** A state that was merely missing counted as "the shape changed". It no longer does.
- **Grass is recognised by its `blades`,** no longer by its roughness. The plain ground under the city has the same roughness as a lawn and shone green through the joints between paving. It also has a `shade` now, because the bottom of a joint is dark.
- **Exposure closes readily and opens reluctantly.** Bright rooms and market stalls are toned down almost fully, dark places are brightened only about half. Pictures from `world:look` measure each view for itself; before, a view could inherit the exposure of the one before it.
- **Less glare around lamps** and slightly more contrast in the blue hour. The meter showed that the pale market stall was not overexposed (its bright parts were no brighter than the lit Merlion). It was veiled by the glow of its own bulb.

## Slices 3 and 4 in all three lighting states
- **Judged from** Jubilee Bridge, the Esplanade promenade and terrace, the floating platform, the event plaza, the ArtScience Museum, the Helix Bridge and the shopfronts.
- **Handrail light on Jubilee Bridge** was five times too strong and veiled the whole picture with glare at night. It is now a thin warm line that lights the deck.
- **ArtScience Museum floodlights** burned out the foot of the petals. Strength 1.6 became 0.7.
- **Bridge rods looked black in sunlight.** Their light is stored at their two ends, and both ends were buried in the kerb and the handrail. The rods now stop just clear of both.
- **Leaves in deep shade had a grey sheen.** They mirrored the open sky even under other leaves. Their reflection is now weighed by how much of the sky's light reaches them.
- **Benches** were described as stone but built as timber slats, because the generator knew the word "granite" and the files said "stone". The generator now knows "stone", and the 95 benches are described as what they are: timber.
- **One test view was wrong, not the city:** it stood inside the mall, where nobody can walk. It was replaced by one in front of the shops.
- **Shops behind glass are shops now.** The room drawn behind a shop window used to be the same living room with a table lamp as in a flat. It is now a shop with lit shelves, a table of goods, a pendant lamp and a polished floor (`"strips": 3` in `rooms.json`). It is drawn by the shader, so it costs no download and no new light.
- **Rooms with their lamps on also get daylight.** Before, they got only lamp light, so shopfronts and glass lobbies looked like black or grey walls in the afternoon.
- **Reflections on wet ground** spread their blur over eight samples around each hit instead of four, and the rays themselves scatter less. Measured noise at night fell by about a fifth.
- **The two Esplanade domes stand in line from Merlion Park.** Seen from there the theatre hides behind the concert hall. That follows from the outlines in OpenStreetMap and is not a missing dome.

## Memory on long walks
- **Found:** the page kept every area ever visited, about 2.5 GB more for each round through Chinatown, until the browser gave up. three.js lists each drawn mesh with its material until the mesh reports that it is gone, and all areas share a few materials that live as long as the city does.
- **Fixed** by that one report when an area is dropped (`drop` in `city/runtime/city.js`, same for grass). Three identical rounds past 12 places now end at 1425, 1424 and 1425 MB; before, at 3775, 6257 and 8741 MB.
- **Guarded:** `npm run world:try` goes away, comes back and compares the memory.
- **Graphics memory** in Chinatown, the fullest part, stayed between 0.7 and 1.6 GB while reflections were taken at 128 pixels. The full-size picture adds its own buffers to that.

## Last look at the 12 viewpoints
- **Afternoon reflections were far too dark.** The Helix Bridge looked like painted iron. Surfaces are cut off at 90 after exposure, and the pictures for reflections were taken at a fixed exposure that suited the evening: everything brighter than 720 was cut off, while the afternoon sky averages 4,100. The capture now sets its exposure from the brightness of the sky (`viewer/probes.js`). All 696 afternoon points were taken again. Blue hour and night were not affected.
- **Pictures of sunny states carry a new name,** because the first test silently kept the old files: same place, same name, so nothing seemed to change.
- **Market stalls:** table cloths and hanging shirts were flat boards. They now fall in folds, and the print follows them.
- **Only the 11 areas with stalls got new light,** not the 57 around them (`--keep-light`). The folds move the cloth by two centimetres, which does not change the light next door.
- **Hairline letters on lit signs** ("Clay Pot" on Trengganu Street) drowned in the glow of the board. The two thinnest typefaces are drawn slightly bolder.
- **Unfinished frames piled up.** Where nothing slows the drawing down, frames were handed over faster than the chip could finish them: 1,332 were waiting after two minutes, and the graphics process grew to 10 GB and crashed. A window normally slows drawing by itself, but the page no longer relies on that: at most six frames may wait (`behind` in `city/runtime/look.js`). `world:try` checks it. Memory now stays level through the whole benchmark.
- **The benchmark counts only frames that were really drawn.** Before, it could have counted faster than the chip draws and shown numbers that were too good.
- **Things of your own can take the city's light.** Ordinary lit three.js materials stay black, because the city has no three.js lights. `city.material( { color, map, roughness, metalness } )` lights them from the nearest reflection point. It leaves out direct sun, and they throw no shadow on the city.

## Putting it online
- **One static site, not several services.** Vercel suggested running `tools/py` as a second service. Those scripts build the city with Blender on a computer; the page never calls them. So `vercel.json` describes one Vite site without services or bindings.
- **`npm run build` now copies the city into `dist`.** Before, the finished site held only the page, because the city was served by the development server alone.
- **No long caching.** Most city files keep their name when they are built again, so browsers ask each time whether a file changed.
