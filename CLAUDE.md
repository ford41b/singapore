# Working on the city

A first-person walk through Singapore in the browser. The city is **plain text files** in `city/world`. Commands turn them into what the browser loads. To change the city you edit a text file and run one command. You never edit `city/build` or the viewer for that.

## Where things are

| Path | What it is |
|---|---|
| `city/world/districts/*.json` | Every object: buildings, streets, trees, lamps. **This is what you edit.** |
| `city/world/lighting/*.json` | One file per lighting state: `blue-hour` (default), `afternoon`, `night` |
| `city/world/materials/*.json` | `colours` (names you can use), `surfaces`, `facades`, `rooms` (seen behind windows), `props` |
| `city/world/schema/objects.json` | What each type may contain, with a short explanation of every property. **Read the entry of a type before writing one.** |
| `city/world/viewpoints.json` | The 12 fixed views used to judge the look |
| `city/world/terrain.json`, `traffic.json` | Ground heights, roads with moving car lights |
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
| `npm run world:build -- --draft` | Rebuilds what changed, rough light. **Use this while working** |
| `npm run world:build -- --final` | The same with clean light. Use before committing a finished change |
| `npm run world:look -- --at merlion --state blue-hour` | Takes a picture (path is printed). `--object <id>` frames one object, `--before` puts the last commit next to it |
| `npm run world:check` | Finds overlaps, floating objects, gaps, blocked paths, missing materials |
| `npm run world:probes -- --district boat-quay --state blue-hour` | Takes reflections again after big changes, then run `world:build` |
| `npm run world:export -- --district boat-quay` | GLB files for other programs |
| `npm run world:new-district -- --id clarke-quay --name "Clarke Quay" --box=-900,300,-650,520 --buildings` | Starts a district from the saved map |

Useful build options: `--district boat-quay --area south` (only this part), `--state blue-hour` (only this light), `--no-light` (shape only, seconds instead of minutes).

**How long it takes.** Shape and colour: seconds. Light: about 1 to 5 minutes for each area and state on 4 cores. A change also re-lights the neighbouring areas, because light bounces. When you only want to see a shape, use `--no-light` with `--district` and `--area`.

## Rules

1. An ID like `boat-quay/shophouse-14` never changes and is never reused. Adding or removing objects does not renumber others.
2. Positions are metres: `[east, north]` from Merlion Park. Heights are metres above the river. Headings are compass degrees (0 north, 90 east).
3. Leave `ground` out and an object stands on the terrain.
4. `area` decides which download an object belongs to. Copy it from a neighbour.
5. Colours are names from `colours.json` or `#rrggbb`.
6. A mistake in a file stops the build and says what is wrong and where. Fix the file, not the check.
7. Traffic keeps left. Shop names are invented. No company logos. No data from Google or OneMap 3D, nothing limited to non-commercial use.
8. After every change: `world:build -- --draft`, then `world:look`, and **look at the picture**. Then `world:check`.

## Worked examples

### Recolour a building
```bash
npm run world:find "shophouse 14 boat quay"
```
In `city/world/districts/boat-quay.json` find that `id` and change plain words:
```json
"colour": "sage", "shutters": { "colour": "oxblood", ... }, "wear": 0.6
```
Also update its `description`, because `world:find` searches it.
```bash
npm run world:build -- --draft
npm run world:look -- --object boat-quay/shophouse-14 --before
```

### Remove a building
Add `"hidden": true` to it. It leaves the city but the record stays, so it can come back. Delete the whole entry only if it should be gone for good.

### Add a building
Copy the entry of a similar one, give it a new ID that was never used, change `front` (the two ends of the street front; the house is on the **left** when walking from the first point to the second) and `depth`. Then build, look and check. `world:check` tells you if it overlaps something.

### Move a row of street lamps
```bash
npm run world:find "lamp boat quay south"
```
Change each `"at"`. Lamps give real light, so build before judging. For many objects at once write a few lines of Python that load the JSON, change the numbers and save it again with `tools/py/worldio.py` (`read`, `write`).

### Change the weather or the time
Edit `city/world/lighting/<state>.json`:

| Want | Change | Needs new light? |
|---|---|---|
| Dry ground | `"wetness": 0, "puddles": 0` | no |
| Fog | `"haze": {"visibility_m": 900}` | no |
| Wind in the trees | `"wind"` 0 to 1 | no |
| Brighter or darker picture | `"exposure": {"ev"}` lower = brighter | no |
| Other sky, sun position, lamp strength | `sky`, `sun`, `glow` | yes |

Changes that need no new light are ready after `npm run world:build -- --draft --no-light`. A new state is a new file in that folder with its own `id`; it then appears in the viewer under `T`.

### Add a street
In the district file add, along the same path: one `paving` with `"surface": "asphalt", "raised": -0.13` (the road), `kerb` on each side, `lines` (`"kind": "double yellow"`), `paving` for the footpaths, then `lamp post`, `tree`, `street sign`. Paving pieces must meet without overlapping. `world:check` reports gaps.

### Add a district
```bash
npm run world:new-district -- --id clarke-quay --name "Clarke Quay" --box=-900,300,-650,520 --buildings
```
The box is west,south,east,north in metres. It writes roads, kerbs, paving, trees, lamps and plain buildings from the saved map. Replace the plain buildings that matter with better types, add a `places` entry so it shows in the `M` menu, then build. For streets of shophouses see `lay_rows` in `tools/py/rows.py`, and `tools/py/seed_chinatown.py` as an example.

### Start another project from the city
Copy `starter/`. `loadCity( { renderer, districts, state } )` returns the city:
`group` (add it to your scene), `stream( position )`, `update( camera, dt )` (called for you by `Look`), `setState( id )`, `places`, `colliders`, `walkable`, `groundHeight( east, north )`, `pick( raycaster )`.
In the scene x is east, y is up and z is **minus** north.

### Add a new kind of thing
Write a function in a file in `city/kit` that fills a `Builder` (see `street.py` for short ones), add the type to `TYPES` in `tools/py/compile.py` and describe its properties in `city/world/schema/objects.json`.

## Good to know

- Pictures from `world:look` use a slow software renderer when there is no graphics card. They show how it looks, **never how fast it runs**. Speed: open `/?benchmark` on a real computer.
- Fine detail (`detail` 2 and 3) only loads within about 60 m, so far views do not need it.
- `P` in the viewer copies the position, direction and name of the object in the middle of the screen. Paste that into a request like "make this one green".
- Commit `city/build` together with `city/world`, so the viewer works without a build.
