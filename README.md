# Singapore on foot

A first-person walk through Singapore in the browser, at true scale, built from open map data and code. No game engine, no paid assets.

```bash
git clone --depth 1 https://github.com/ford41b/singapore.git
```

```bash
cd singapore
```

```bash
npm install && npm start
```

`--depth 1` matters: the finished light is part of the repository, and without it every earlier version of the light is downloaded too.

Open the address it prints in Chrome, Edge or Safari 26+. The built city is in the repository, so nothing else is needed to walk.

| Key | |
|---|---|
| W A S D, mouse | walk and look. Shift walks faster |
| T | change the light: blue hour after rain, late afternoon, night |
| M | places |
| N | sound on or off |
| P | copy where you are and what you are looking at |
| H | hide everything on screen |

Stand still for a second and the picture refines to full quality.

**Speed test.** Open the same address with `?benchmark` at the end. It walks a fixed route in all three lighting states (about four minutes) and saves the results as a file. `?benchmark=long` walks it three times, which shows what happens once a computer without a fan is warm.

**Change the city.** Everything is in readable text files under `city/world`. Run `npm run setup` once, then see [CLAUDE.md](CLAUDE.md) for the commands and worked examples. You can also open this folder in Claude Code and simply ask.

**Use the city elsewhere.** `npm run starter` shows the smallest project that loads a district. The code is in `starter/main.js`.

**Put it online.** `npm run build` writes the finished site, city included, to `dist` (about 1.3 GB). Any host for plain files can serve it. On Vercel, import the GitHub repository; `vercel.json` holds the settings. It is one static site: `tools/py` builds the city on your own computer and does not run online.

**Pictures.** `pictures/viewpoints` holds the 12 fixed viewpoints in all three lighting states, taken without a graphics card.

Why things are the way they are: [DECISIONS.md](DECISIONS.md). Sources and licences: [CREDITS.md](CREDITS.md). Map data © OpenStreetMap contributors.
