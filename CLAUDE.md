# Working on the city

A first-person walk through Singapore in the browser. The city is **plain text files** in `city/world`. Commands turn them into what the browser loads. To change the city you edit a text file and run one command. You never edit `city/build` or the viewer for that.

## Where things are

| Path | What it is |
|---|---|
| `city/world/districts/*.json` | Every object: buildings, streets, trees, lamps. **This is what you edit.** |
| `city/world/lighting/*.json` | One file per lighting state: `blue-hour` (default), `afternoon`, `night` |
| `city/world/materials/*.json` | `colours` (names you can use), `surfaces`, `facades`, `rooms` (seen behind windows), `props` |
| `city/world/schema/objects.json`, `files.json` | What each type of object, and every other world file, may contain, with a short explanation of every property. **Read the entry of a type before writing one.** |
| `city/world/viewpoints.json` | The 12 fixed views used to judge the look |
| `city/world/terrain.json`, `traffic.json` | Ground heights (`"level"` makes the ground flat under a large building), roads with moving car lights |
| `city/kit/*.py` | Generators: turn a type into shapes. Edit to change how *all* shophouses, lamps etc. look |
| `city/runtime/` | The city in the browser. `loadCity()` in `city.js` is the only entry point |
| `city/source/` | Downloaded map data, textures, skies. Never edited |
| `city/build/` | Generated. **Never edited by hand** |
| `viewer/` | The walking viewer. Knows nothing about particular districts |
| `starter/` | The smallest project that uses the city |
| `tools/` | The commands |

Decisions and why: `DECISIONS.md`. Licences: `CREDITS.md`.

## First time on a computer

```bash
npm install
npm run setup     # only needed to change the city: private Python with Blender, and the texture packer
```

## Commands

| Command | Does |
|---|---|
| `npm start` | Open the viewer. Address is printed |
| `npm run world:find "teal shophouse near the bridge"` | Lists matching object IDs |
| `npm run world:build -- --draft` | Rebuilds what changed, rough light. **Use this while working**. It tells you which neighbours it did not relight |
| `npm run world:build -- --final` | The same with clean light. Use before committing a finished change |
| `npm run world:look -- --at merlion --state blue-hour` | Takes a picture (path is printed). `--object <id>` frames one object, `--before` puts the last commit next to it |
| `npm run world:check` | Finds overlaps, floating objects, gaps, blocked paths, missing materials, covered floodlights |
| `npm run world:try` | Walks through the viewer by itself and tests keys, movement, places and errors. Run it after changing `viewer/` or `city/runtime/` |
| `npm run world:probes -- --district boat-quay --state blue-hour` | Takes reflections again after big changes, then run `world:build` |
| `npm run world:export -- --district boat-quay` | GLB files for other programs |
| `npm run world:new-district -- --id clarke-quay --name "Clarke Quay" --box=-900,300,-650,520 --buildings` | Starts a district from the saved map |

**The quickest way to try something:** `npm run world:build -- --draft --state blue-hour --district boat-quay`, then `world:look` in the same state. The other two lighting states of a reshaped area stay dark until they are built, and the build says so. Finish with `npm run world:build -- --final --district boat-quay`, which does all three.

Useful build options: `--district boat-quay --area south` (only this part), `--state blue-hour` (only this light), `--no-light` (shape only, seconds instead of minutes), `--list` (only say what would be rebuilt).

Useful picture options: `--at all` (every fixed view) or `--at merlion,bay`, `--eye x,y,z --look x,y,z`, `--views "a:x,y,z:x,y,z:60; b:..."` (several free views at once: name, eye, target, lens angle), `--show light` / `reflections` / `colour` (only that part, to find where a fault comes from).

**How long it takes.** Areas whose text did not change are skipped. Shape and colour: seconds. Light: about 1 to 3 minutes for each changed area and state as a draft on 4 cores, 5 to 15 as final light. After someone changed `city/kit`, the first build measures every area once and says so. `--final` also re-lights the neighbours, because light bounces. When you only want to see a shape, use `--no-light`.

## Rules

1. An ID like `boat-quay/shophouse-44` never changes and is never reused. Adding or removing objects does not renumber others.
2. Positions are metres: `[east, north]` from Merlion Park. Heights are metres above the river. Headings are compass degrees (0 north, 90 east).
3. Leave `ground` out and an object stands on the terrain.
4. `area` decides which download an object belongs to. Copy it from a neighbour.
5. Colours are names from `colours.json` or `#rrggbb`. A new surface goes into `surfaces.json` like any other entry; built areas keep working.
6. A mistake in a file stops the build and says what is wrong and where. Fix the file, not the check.
7. Traffic keeps left. Shop names are invented. No company logos. No data from Google or OneMap 3D, nothing limited to non-commercial use.
8. After every change: `world:build -- --draft`, then `world:look`, and **look at the picture**. Then `world:check`.

## Worked examples

### Recolour a building
```bash
npm run world:find "shophouse 44 boat quay"
```
In `city/world/districts/boat-quay.json` find that `id` and change plain words:
```json
"colour": "sage", "shutters": { "colour": "oxblood", ... }, "wear": 0.6
```
Also update its `description`, because `world:find` searches it.
```bash
npm run world:build -- --draft
npm run world:look -- --object boat-quay/shophouse-44 --before
```

### Remove a building
Add `"hidden": true` to it. It leaves the city but the record stays, so it can come back. Delete the whole entry only if it should be gone for good. Then `npm run world:build -- --draft`. If you forget, `world:check` says that the building still stands in the built city.
The neighbours' side walls are now in view and blank. `npm run world:check` names them; `npm run world:check -- --dress` gives them windows, pipes and aircon units (`"open_side"`, `"back"`).

### Add a building
Copy the entry of a similar one, give it a new ID that was never used, change `front` (the two ends of the street front; the house is on the **left** when walking from the first point to the second) and `depth`. Then build, look and check. `world:check` tells you if it overlaps something. Leave `ground` out: the house then stands on the terrain. At a street corner add `"open_side": "left"` or `"right"` (as seen from the street), and `"back": "lane"` if people can walk behind it.

### Move a row of street lamps
```bash
npm run world:find "lamp boat quay south"
```
Change each `"at"`. Lamps give real light, so build before judging. For many objects at once write a few lines of Python that load the JSON, change the numbers and save it again with `tools/py/worldio.py` (`read`, `write`).

### Change the weather or the time
Edit `city/world/lighting/<state>.json`:

| Want | Change | Needs new light? |
|---|---|---|
| Dry ground | `"wetness": 0, "puddles": 0` | looks right without; light bouncing off dry ground is a little brighter, which the next full build puts right |
| Fog | `"haze": {"visibility_m": 900}` | no |
| Wind in the trees | `"wind"` 0 to 1 | no |
| Brighter or darker picture | `"exposure": {"ev"}` lower = brighter | no |
| Punchier or softer colours | `"grade": {"contrast": 1.5, "saturation": 1.1, "tint": [1.03, 1, 0.96]}` (1 = neutral, tint is red, green, blue) | no |
| Other sky, sun position, lamp strength | `sky`, `sun`, `glow` | yes |

Changes that need no new light are ready after `npm run world:build -- --draft --no-light`. A new state is a new file in that folder with its own `id`; it then appears in the viewer under `T`.

### Light a building after dark
Give it `"floodlights": "#ffb84d"` and `"floodlight_strength": 0.75` (`world/schema/objects.json` lists which types take them; the Merlion's lamps are placed one by one in `floodlights_at`). The lamps are real objects that shine on whatever stands there, so build before judging. `world:check` reports lamps that something covers.

### Add a street
In the district file add, along the same path: one `paving` with `"surface": "asphalt", "raised": -0.13` (the road), `kerb` on each side, `lines` (`"kind": "double yellow"`), `paving` for the footpaths, then `lamp post`, `tree`, `street sign`. Paving pieces must meet without overlapping. `world:check` reports gaps. `"walk": false` on a `paving` keeps people out, for example of a pool or a lane whose houses are only `"detail": "far"`; `"walk": "edge"` allows a strip of 1.5 m beside finished paving. A way that climbs: put a sloping patch under `level` in `terrain.json` (`"slope": [[x, y, height], [x, y, height]]` instead of `"height"`), everything on it follows.

### Add or change a bridge
`road bridge` (see `merlion-park/esplanade-bridge`): `deck` and `width` take one number or one for each point of the `path`, so a deck can rise from street level. `banks` are outlines of solid ground under it, `passage` is the path of a walkway beneath (it gets ceiling lights; keep 1.9 m of headroom), `lanes`, `median`, `lamp_every` and `flowers` dress the deck. People can walk across it. `footbridge` is a slender one for walkers only. `world:check` walks the whole city in thought, over decks and steps, and names every place or area that is cut off.

### Add a district
```bash
npm run world:new-district -- --id clarke-quay --name "Clarke Quay" --box=-900,300,-650,520 --buildings
```
The box is west,south,east,north in metres. It writes roads, kerbs, paving, trees, lamps and plain buildings from the saved map. Replace the plain buildings that matter with better types, add a `places` entry so it shows in the `M` menu, then build. For streets of shophouses see `lay_rows` in `tools/py/rows.py`, and `tools/py/seed_chinatown.py` as an example.

### Start another project from the city
Copy `starter/`. `loadCity( { renderer, districts, state } )` returns the city:
`group` (add it to your scene), `stream( position )`, `update( camera, dt )` (called for you by `Look`), `setState( id )`, `places`, `colliders`, `walkable`, `groundHeight( east, north )`, `pick( raycaster )`, `material( look )`.
In the scene x is east, y is up and z is **minus** north.

There are no three.js lights in the city, so ordinary lit materials stay black. Give your own objects `city.material( { color, map, roughness, metalness } )`: it takes light and reflections from the nearest reflection point and follows `setState`. It does not get direct sun, and your objects throw no shadow on the city, because the city's light is calculated ahead of time.

### Add a new kind of thing
Write a function in a file in `city/kit` that fills a `Builder` (see `street.py` for short ones), add the type to `TYPES` in `tools/py/compile.py` and describe its properties in `city/world/schema/objects.json`.

## Good to know

- A district can say `"seen_from": 760`: its areas then load from that many metres away (260 if left out). Used for waterfronts seen across the bay. `"always_areas"` never unload. `"distant": true` marks a district nobody walks up to; its light takes a quarter of the time.
- Pictures from `world:look` use a slow software renderer when there is no graphics card. They show how it looks, **never how fast it runs**. Speed: open `/?benchmark` on a real computer (`?benchmark=long` for three rounds, which shows the effect of heat). Its route is in `city/world/viewpoints.json`.
- The city behind the walk (district `skyline`: towers, the civic buildings, parks and trees nobody walks up to) uses `"detail": "far"` or `"distant"`: few triangles, always loaded. When a new street brings walkers near one of them, take `detail` out and it becomes a full object.
- `shophouse` also takes `"detail": "far"` for streets nobody walks into. Take it out when a new street reaches them, and `"walk": false` out of the lane.
- A shop sign turns into neon with `"neon": "neon blue"` inside `shop.sign` (also neon red, pink, green, amber, white; `"neon_border"` adds a tube round the edge). `shop.kind` sets what the room behind looks like.
- A glass building (`pavilion`) becomes a mall or a row of restaurants with `"signs"` (one shopfront per entry, used in turn), `"sun_blades"`, and `masts` and `ribs` under `roof`.
- A palm's leaves use the surface `palm fronds`; the Merlion's dirt in its hollows is `"stain"` (0 to 1).
- Car lights on a bridge follow its deck: `height` in `traffic.json` can be a list, one for each point of the path.
- `rooms.json` says what is behind the glass and how many rooms are lit (`lit`). `strips` picks what the room looks like: hotel room, lived-in room, office, lobby or shop. Pictures follow at once with `--no-light`; the glow on neighbouring walls follows with the next new light.
- After adding streets from the map, `.venv/bin/python tools/py/seed_lanes.py` removes lane markings that lie over each other. `tools/py/seed_edges.py <district>` lays a flush edging stone where pavement meets the asphalt of a back lane.
- After a tiny change next to large finished areas, `world:build -- --final --keep-light` keeps the neighbours' light instead of making it again.
- **Undo everything since the last commit:** `git checkout -- city`. It brings back the text and the built city together, with no build. To take back one change among several, change the text back and build: replaced final light is kept in `city/build/cache/light` on this computer and returns when the same shape does.
- `npm run world:build -- --final` over the whole city also works out which areas can be seen from where, so hidden streets are not drawn. After a smaller build the viewer simply draws a little more until the next full one.
- `--before` unpacks the last commit to `/.before`. It can be deleted at any time.
- `"shade"` on a surface in `surfaces.json` darkens it where no `colour` is given (0.3 = much darker) without needing new light.
- Grass blades appear by themselves on any surface that has `"blades"` (height in metres) in `surfaces.json`.
- Reflections keep their old pictures until `world:probes` is run again for that district.
- Fine detail (`detail` 2 and 3) only loads within about 60 m, so far views do not need it.
- `P` in the viewer copies the position, direction and name of the object in the middle of the screen. Paste that into a request like "make this one green".
- Commit `city/build` together with `city/world`, so the viewer works without a build.
