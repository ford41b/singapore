"""Reads the plain-text world files (materials, colours) for the generators."""
import json, os, functools, difflib
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CITY = os.path.join(ROOT, 'city'); WORLD = os.path.join(CITY, 'world')
@functools.lru_cache(None)
def load(rel): return json.load(open(os.path.join(WORLD, rel)))
@functools.lru_cache(None)
def surfaces():
    """surfaces.json plus one entry for each packed prop sheet"""
    d = dict(load('materials/surfaces.json')['surfaces']); p = os.path.join(CITY, 'build/cache/sheets/sheets.json')
    n = json.load(open(p)) if os.path.exists(p) else dict(props=0, leaves=0)
    for i in range(8):
        if i < n['props']: d[f'propsheet {i}'] = dict(texture=f'sheet:props_{i}', tile=1, paint=False, roughness=[0, 1], bump=1, grime=.35, streaks=.3, variation=.1, wet=.2, atlas=True)
    for i in range(8):
        if i < n['leaves']: d[f'leafsheet {i}'] = dict(texture=f'sheet:leaves_{i}', tile=1, paint=False, roughness=[0, 1], bump=1, grime=0, streaks=0, variation=.2, wet=.1, atlas=True, leaf=True)
    p = os.path.join(CITY, 'build/cache/sheets/signs_count.json'); n = int(open(p).read()) if os.path.exists(p) else 1
    for k in ('signs', 'lit sign'):
        t = d.pop(k)
        for i in range(n): d[f'{k} {i}'] = dict(t, texture=f'sheet:signs_{i}')
    # built areas refer to surfaces by number, so a surface keeps its number for good; new ones go to the end, wherever they stand in the file
    p = os.path.join(CITY, 'build/surface-order.json'); old = json.load(open(p)) if os.path.exists(p) else []; return {**{k: d.get(k, d['plaster']) for k in old}, **{k: v for k, v in d.items() if k not in old}}
def surface_index(): return {k: i for i, k in enumerate(surfaces())}
def colour(name, fallback=None):
    """plain colour name or #hex -> sRGB 0..1"""
    if name is None: name = fallback
    if isinstance(name, (list, tuple)): return tuple(name)
    h = name if name.startswith('#') else load('materials/colours.json')['colours'].get(name)
    if h is None:
        near = difflib.get_close_matches(name, load('materials/colours.json')['colours'], 3)
        raise ValueError(f'unknown colour "{name}"' + (f'; did you mean {", ".join(near)}?' if near else ''))
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
def shade(c, f): return tuple(min(1, max(0, v * f)) for v in c)
def mix(a, b, t): return tuple(x * (1 - t) + y * t for x, y in zip(a, b))
def to_linear(c): return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
@functools.lru_cache(None)
def room_index(): return {k: i for i, k in enumerate(load('materials/rooms.json')['rooms'])}
def room(kind, lit, seed):
    """window tint: which room is behind the glass (rooms.json), lit 0 off / 0.5 some rooms / 1 on, and a seed"""
    if kind not in room_index(): raise ValueError(f'unknown room "{kind}"; choose from {", ".join(room_index())}')
    return (lit, room_index()[kind] / 255, seed % 1)
