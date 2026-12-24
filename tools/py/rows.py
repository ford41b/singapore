"""Turns mapped building footprints into editable shophouses, with the front on the street side.
   lay_rows(district, region, streets, names, ...) is used by the seed_*.py files; it never overwrites an object that exists."""
import sys, os, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio
from osm import Osm
from mesh import rng_of
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import STRtree
REACH = 17                                  # how far a front may be from the middle of its street
core = Osm("core"); SKIP = ('roof', 'canopy', 'train_station', 'temple', 'mosque', 'construction')
COL = ['cream', 'pale mint', 'white', 'pale yellow', 'blush pink', 'pale blue', 'ivory', 'apricot', 'sage', 'butter yellow', 'off white', 'sky blue', 'peach', 'stone', 'rose', 'pale grey', 'ochre', 'lavender', 'terracotta', 'faded teal', 'coral', 'mustard', 'sage', 'pale blue']
SH = ['dark green', 'teal', 'white', 'chocolate', 'faded teal', 'bottle green', 'slate blue', 'oxblood', 'jade', 'navy', 'grey', 'teak', 'olive', 'cream', 'brick red', 'dark brown']
ST = ['late', 'second transitional', 'first transitional', 'late', 'second transitional', 'art deco', 'first transitional', 'late', 'early', 'second transitional']; TL = ['terracotta floor', 'star tiles', 'concrete floor', 'flower tiles', 'terracotta floor', 'terrazzo', 'clay pavers', 'star tiles']
FONT = ['serif', 'condensed', 'script', 'roman', 'round', 'clean', 'deco', 'brush']; GR = [('charcoal', 'cream'), ('bottle green', 'gold'), ('oxblood', 'cream'), ('cream', 'oxblood'), ('navy', 'white'), ('black', 'mustard'), ('teal', 'ivory'), ('teak', 'cream'), ('white', 'navy'), ('chinese red', 'gold'), ('mustard', 'black')]
def corners(g, tol=4.0):
    """outline with nearly straight corners removed, counter-clockwise"""
    p = np.array(Polygon(g.exterior).simplify(.35).exterior.coords)[:-1]; p = p if Polygon(p).exterior.is_ccw else p[::-1]
    while len(p) > 4:
        a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p; t = np.degrees(np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)))); i = int(np.argmin(t))
        if t[i] > tol: break
        p = np.delete(p, i, 0)
    return p
def fronts_of(region, streets, max_area=520, min_area=28):
    """[(osm id, tags, front (left, right as seen from inside), depth, street)]"""
    B = [(i, t, g if g.geom_type == 'Polygon' else max(g.geoms, key=lambda q: q.area)) for k, i, t, g in core.areas(lambda t: 'building' in t) if t.get('building') not in SKIP and g.centroid.within(region) and min_area < g.area < max_area and not (t.get('layer') or '0').startswith('-')]
    allb = [g for k, i, t, g in core.areas(lambda t: 'building' in t) if g.intersects(region) and t.get('building') not in ('roof', 'canopy')]; tree = STRtree(allb); W = [(t['name'], LineString(p)) for i, t, p in core.lines(lambda t: t.get('highway') and t.get('name') in streets)]; out = []
    for i, t, g in B:
        p = corners(g); best = None
        for a, b in zip(p, np.roll(p, -1, 0)):
            L = float(np.linalg.norm(b - a))
            if L < 3.2: continue
            d = (b - a) / L; n = np.array([d[1], -d[0]]); m = (a + b) / 2                      # n points out of the building
            for nm, l in W:
                q = np.array(l.interpolate(l.project(Point(m))).coords[0]); v = q - m; dist = float(np.linalg.norm(v))
                if dist > REACH or dist < .5 or v @ n / dist < .8: continue
                ray = LineString([m + n * .4, m + n * (dist - .3)]); hit = any(allb[j].intersects(ray) and allb[j].intersection(ray).length > .5 for j in tree.query(ray))
                if hit: continue
                s = dist + (0 if L < 9 else (L - 9) * .25) + (4 if not 3.8 < L < 9.5 else 0)
                if best is None or s < best[0]: best = (s, a, b, n, L, nm)
        if best is None: continue
        s, a, b, n, L, nm = best; depth = min(24.0, max(6.0, float(max(-(p - a) @ n)))); k = max(1, round(L / 5.6)) if L > 9.2 else 1
        for j in range(k): out.append((f'{i}' + (f'{"abcdefgh"[j % 8]}' if k > 1 else ''), t, (a + (b - a) * j / k, a + (b - a) * (j + 1) / k), depth, nm))
    return out
def settle(F, solid=()):
    """no two fronts may share ground: shorten the later one, or drop it when little is left"""
    done = []; keep = []
    for f in sorted(F, key=lambda f: -np.linalg.norm(f[2][1] - f[2][0]) * f[3]):
        a, b = f[2]; d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]); dep = f[3]
        while dep > 5.5:
            g = Polygon([a, b, b + n * dep, a + n * dep]).buffer(-.25)
            if all(g.intersection(h).area < 1.2 for h in done) and all(g.intersection(h).area < 1.2 for h in solid): break
            dep -= 1.0
        if dep > 5.5: done.append(Polygon([a, b, b + n * dep, a + n * dep]).buffer(-.05)); keep.append((f[0], f[1], f[2], dep, f[4]))
    return keep
def shophouse(id, front, depth, street, r, name, last, floors=3, ground=None, area=None, kinds=('restaurant', 'shop'), source=None):
    W = float(np.linalg.norm(np.array(front[1]) - front[0])); pick = lambda L, no=None: next(x for x in iter(lambda: L[int(r.integers(len(L)))], object()) if x != no); c, s = pick(COL, last[0]), pick(SH, last[1]); last[:] = [c, s]; st = pick(ST); g, ink = pick(GR); nm, zh = name; kind = pick(list(kinds))
    nb = 3 if W > 4.4 else 2; lit = [[a, i] for a in range(floors - 1) for i in range(nb) if r.random() < .3]; state = {f'{a}-{i}': pick(['ajar', 'open', 'half', 'open']) for a in range(floors - 1) for i in range(nb) if r.random() < .4 or [a, i] in lit}; closed = r.random() < .22
    o = dict(id=id, type='shophouse', description=f'{floors}-storey {c} shophouse with {s} shutters on {street}, ' + (f'{nm} on the ground floor' if not closed else 'closed for the day'), front=[[round(float(v), 2) for v in p] for p in front], depth=round(depth, 1), floors=floors, style=st, colour=c, trim=pick(['white', 'cream', 'white', 'ivory', 'off white']), wear=round(float(r.uniform(.2, .75)), 2),
        shutters=dict(colour=s, kind='louvred' if r.random() < .8 else 'panelled', default='closed', state=state), windows=dict(bays=nb, lit=lit, balustrade=pick(['ceramic', 'iron', 'plaster', 'ceramic']), baluster_colour=pick(['jade', 'teal', 'white', 'bottle green'])), five_foot_way=dict(depth=2.3, tiles=pick(TL), light=pick(['lantern', 'downlights', 'lantern', 'tube'])),
        shop=dict(name=nm, kind=kind, front='traditional' if closed else pick(['open bar', 'folding doors', 'glazed', 'folding doors', 'traditional', 'glazed']), walls=pick(['oxblood', 'dark green', 'warm grey', 'cream', 'slate blue', 'terracotta', 'charcoal', 'cream']), ceiling=pick(['dark grey', 'charcoal', 'cream', 'teak']), accent=pick(['teak', 'dark brown', 'bottle green', 'black']), sign=dict(ground=g, ink=ink, font=pick(FONT), lit=bool(r.random() < .45), place='beam' if r.random() < .75 else 'inner', aspect=.2, width=round(min(W - 1.2, float(r.uniform(2.2, 3.4))), 1), **(dict(chinese=zh, chinese_font='chinese brush' if r.random() < .4 else 'chinese') if zh else {}))),
        roof=dict(type='parapet' if st == 'art deco' else 'pitched', **(dict(year=str(int(r.integers(1924, 1938))), steps=2, height=.9) if st == 'art deco' else {}), **(dict(jack=True) if r.random() < .25 and st != 'art deco' else {})),
        extras=['downpipe'] + (['wall lamps'] if r.random() < .3 else []) + ([dict(kind='aircon', x=round(float(r.uniform(.8, max(.9, W - .8))), 2), z=.3)] if r.random() < .4 else []) + ([dict(kind='cables', count=int(r.integers(2, 5)))] if r.random() < .6 else []))
    if ground is not None: o['ground'] = ground
    if area: o['area'] = area
    if source: o['source'] = source
    return o
def lay_rows(d, region, streets, names, area_of, floors=None, solid=(), kinds=('restaurant', 'shop')):
    D = worldio.read(d); have = {o['id'] for o in D['objects']}; F = settle(fronts_of(region, streets), solid); F.sort(key=lambda f: (f[4], round(LineString(max((p for i, t, p in core.lines(lambda t: t.get('name') == f[4])), key=len)).project(Point(*np.mean(f[2], 0))), 1))); last = ['', '']; count = {}
    for i, t, fr, dep, nm in F:
        s = re.sub(r'[^a-z0-9]+', '-', nm.lower()).strip('-'); count[s] = count.get(s, 0) + 1; id = f'{d}/{s}-{count[s]}'; r = rng_of(d, id); lv = int(float(str(t.get('building:levels') or 0).split(';')[0] or 0)); fl = max(2, min(4, lv)) if lv else (3 if r.random() < .75 else 2)
        if id not in have: D['objects'].append(shophouse(id, fr, dep, nm, r, names[sum(count.values()) % len(names)], last, floors or fl, area=area_of(np.mean(fr, 0)), kinds=kinds, source=f'osm {i}'))
    worldio.write(d, D); print(d, count); return D
