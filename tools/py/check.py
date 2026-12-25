"""npm run world:check   Looks for mistakes: invalid files, overlaps, floating objects, gaps in the ground, blocked paths, missing materials.
   --district boat-quay checks one district.  --dress fills in the suggested "open_side" and "back" of shophouses.  Exits with 1 when something is wrong. Accepted oddities go in city/world/check-ignore.json with a reason."""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from shapely.geometry import Polygon, Point, LineString, MultiPoint
from shapely.ops import unary_union
from shapely import STRtree
import worldio, schema, terrain, walkable as walk
from world import WORLD
BUILDING = ('shophouse', 'tower', 'classical', 'pavilion', 'sands tower', 'lotus museum', 'spiked dome', 'temple', 'house block'); PODIUM = ('tower', 'classical', 'pavilion'); GROUND = ('paving', 'road'); BRIDGE = ('road bridge', 'footbridge', 'chain bridge', 'arch bridge', 'helix bridge')
SMALL = ('lamp post', 'tree', 'bench', 'bin', 'planter', 'prop', 'street sign', 'traffic light', 'road sign', 'bus stop')
def poly(q, holes=()): return Polygon([p[:2] for p in q], [[p[:2] for p in h] for h in holes]).buffer(0)
def foot(o):
    t = o['type']
    if t == 'shophouse': a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]); return poly([a, b, b + n * o['depth'], a + n * o['depth']])
    if t == 'tower': return unary_union([poly(p['outline']) for p in o['parts'] if p.get('from', 0) == 0])
    if t == 'sands tower': h = math.radians(o['heading']); u = np.array([math.sin(h), math.cos(h)]); v = np.array([math.cos(h), -math.sin(h)]); c = np.array(o['at']); L = o.get('length', 60) / 2; return poly([c - u * L - v * 5, c + u * L - v * 5, c + u * L + v * (25 + o.get('splay', 26) * .8), c - u * L + v * (25 + o.get('splay', 26) * .8)])
    if t == 'lotus museum': return Point(o['at']).buffer(11.4)
    if 'outline' in o: return poly(o['outline'], o.get('holes', []))
    if t == 'road': return LineString(o['path']).buffer(o['width'] / 2, cap_style=2)
    return None
def free_spot(parts, at, room=.8):
    """closest walkable point with a bit of space around it"""
    from shapely.ops import nearest_points
    q = unary_union([p.buffer(-room) for p in parts[:3]]); n = nearest_points(q, Point(at))[0]; return [round(n.x, 1), round(n.y, 1)]
def main():
    import signs; signs.main()                                               # a shop that was just added may not have its sign yet
    t0 = time.time(); only = sys.argv[sys.argv.index('--district') + 1] if '--district' in sys.argv else None; out = [(m.split(', ')[1].split(':')[0] if ', ' in m else m, m) for m in schema.check()]
    if out: return report(out, t0)
    D = {d: worldio.read(d) for d in worldio.districts()}; obs = [o for d in D.values() for o in d['objects'] if not o.get('hidden')]; mine = lambda o: only is None or o['id'].startswith(only + '/'); add = lambda o, t: out.append((o['id'], f"{o['id']}: {t}")) if mine(o) else None
    B = [(o, foot(o)) for o in obs if o['type'] in BUILDING]; R = [(o, foot(o)) for o in obs if o['type'] == 'road']; tree = STRtree([g for _, g in B])
    for i, (o, g) in enumerate(B):                                          # buildings standing in each other
        for j in tree.query(g):
            if j <= i: continue
            p, h = B[j]; a = g.intersection(h).area
            if o['type'] == p['type'] == 'shophouse': a = _front(o).intersection(_front(p)).area * 9          # on a bend the backs of a row may cross, the fronts may not
            if 'tower' in (o['type'], p['type']) and o['type'] in PODIUM and p['type'] in PODIUM and abs(o.get('height', 0) - p.get('height', 0)) > 6 and (g if o.get('height', 0) < p.get('height', 0) else h).area > 1.3 * a: continue   # a tower rising out of a wider podium. The same footprint twice is a building mapped twice
            if a > max(3.0, .04 * min(g.area, h.area)): add(o, f'overlaps {p["id"]} by {a:.0f} m2. Move one of them or change its outline'); (mine(o) or add(p, f'overlaps {o["id"]} by {a:.0f} m2'))
    rt = STRtree([g for _, g in R]) if R else None; lv = {id(o): o for o in obs}
    for o in obs:                                                           # small things inside buildings or on a carriageway, or off the ground
        if o['type'] in SMALL and 'at' in o:
            p = Point(o['at'][:2])
            for j in tree.query(p):
                if B[j][1].buffer(-.15).contains(p) and not (B[j][0]['type'] == 'shophouse' and _in_walkway(B[j][0], o['at'])) and o.get('raised', 0) < 2: add(o, f'stands inside {B[j][0]["id"]}')
            if rt is not None and o['type'] != 'prop':
                for j in rt.query(p):
                    if R[j][1].buffer(-.5).contains(p): add(o, f'stands on the carriageway of {R[j][0]["id"]}'); break
        q = np.mean(np.array(o['front'], float)[:, :2], 0) if o['type'] == 'shophouse' else o.get('at') if np.ndim(o.get('at')) == 1 else None
        if q is not None and 'ground' in o and o['type'] not in ('sands tower', 'sky park'):
            z = float(terrain.height(*q[:2]))
            if abs(o['ground'] - z) > .3 and not any(foot(w) is not None and foot(w).contains(Point(q[:2])) for w in obs if w['type'] in GROUND and 'ground' in w): add(o, f'{"floats" if o["ground"] > z else "is sunk"} {abs(o["ground"] - z):.1f} m {"above" if o["ground"] > z else "below"} the ground there. Remove "ground" to let it follow the terrain')
    G = unary_union([foot(o).buffer(.02) for o in obs if o['type'] in GROUND + ('water',) + BUILDING and foot(o) is not None] + [LineString(o['path']).buffer(o.get('width', 9) / 2 + .1, cap_style=2) for o in obs if o['type'] in BRIDGE])
    for d in D:                                                             # holes in the ground inside each district
        if (only and d != only) or D[d].get('always'): continue
        mineg = unary_union([foot(o) for o in D[d]['objects'] if o['type'] in GROUND + BUILDING and foot(o) is not None])
        if mineg.is_empty: continue
        gap = mineg.buffer(1.6).buffer(-1.6).difference(G).buffer(-.06).buffer(.06)
        for p in (gap.geoms if hasattr(gap, 'geoms') else [gap]):
            if p.area > .6: c = p.representative_point(); out.append((d, f'{d}: hole in the ground of {p.area:.1f} m2 at [{c.x:.1f}, {c.y:.1f}]. Extend a "paving" object over it'))
    for o in obs:                                                           # a railing across the end of a bridge
        if o['type'] in BRIDGE and mine(o):
            P = np.array(o['path'], float)[:, :2]; u, v = P[0] - P[1], P[-1] - P[-2]; g = LineString([P[0] + u / np.linalg.norm(u) * 3, *P, P[-1] + v / np.linalg.norm(v) * 3]).buffer(o.get('width', 6) / 2 - .1, cap_style=2); low = np.min(o.get('deck', 3))
            for r in obs:
                if r['type'] == 'railing' and (c := LineString(np.array(r['path'])[:, :2]).intersection(g)).length > .4 and low - terrain_at([c.centroid.coords[0]]) < 1.6: add(r, f'crosses the way onto {o["id"]} for {c.length:.1f} m. Split its path so people can walk through')
    over = [(o, LineString(np.array(o['path'], float)[:, :2]).buffer(o.get('width', 9) / 2)) for o in obs if o['type'] in BRIDGE] + [(o, g.buffer(o.get('roof', {}).get('overhang', 2.2))) for o, g in B if o['type'] == 'pavilion']
    for o in obs:                                                           # trees that grow into something above them
        if o['type'] == 'tree' and mine(o) and o.get('height', 10) > 5:
            for q, g in over:
                if g.contains(Point(o['at'][:2])): add(o, f'grows into {q["id"]}. Move it or give it "hidden": true')
    covered(D, only, out); paths(D, obs, only, out); walls(D, obs, only); report(out, t0)
def covered(D, only, out):
    """floodlights that something lies on top of shine at nothing"""
    import compile as comp, build
    from world import surfaces
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    k = list(surfaces()).index('floodlight')
    for d in D:
        if only and d != only: continue
        for cid, obs in build.chunks_of(d).items():
            rs_ = comp.build_all(obs); L = [(r['id'], r['geo']) for r in rs_ if r['geo'] is not None and (r['geo']['M'] == k).any()]
            if not L: continue
            s = rs.EmbreeScene(); keep = [TriangleMesh(s, r['geo']['P'][r['geo']['F']].astype(np.float32)) for r in rs_ if r['geo'] is not None]
            for i, g in L:
                f = g['F'][g['M'][g['F'][:, 0]] == k][::2]; c = g['P'][f].mean(1); n = g['N'][f[:, 0]]; n = np.where(n[:, 2:] > .3, [[0, 0, 1.]], n); h = s.run((c + n * .01).astype(np.float32), n.astype(np.float32), dists=np.full(len(c), .35, np.float32), query='OCCLUDED') >= 0
                if h.mean() > .1: out.append((i, f'{i}: {int(h.sum())} of its {len(h)} floodlights are covered, the first near [{c[h][0][0]:.1f}, {c[h][0][1]:.1f}, {c[h][0][2]:.1f}]. Check the height of the building and of the ground there'))
def walls(D, obs, only):
    """suggestions, not mistakes: walls that came into view, for example after a neighbour was removed"""
    import sides; B = [(o, n) for o, n in sides.bare(obs, foot, BUILDING) if only is None or o['id'].startswith(only + '/')]; go = '--dress' in sys.argv
    if go:
        for o, n in B: o.update(n)
        for d in {o['id'].split('/')[0] for o, _ in B}: worldio.write(d, D[d])
    for o, n in B[:12]: print(f"{'set' if go else 'suggestion'}  {o['id']}: " + ' and '.join(f'"{k}": "{v}"' for k, v in n.items()) + ('' if go else f", because {'a side wall' if 'open_side' in n else 'the back wall'} can be seen and is blank"))
    if len(B) > 12: print(f'... and {len(B) - 12} more')
    if B and not go: print('npm run world:check -- --dress fills these in')
def _front(o): return foot(dict(o, depth=.35))
def _in_walkway(o, at): a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); y = np.array([-d[1], d[0]]) @ (np.array(at[:2]) - a); return y < o.get('five_foot_way', {}).get('depth', 2.3)
def paths(D, obs, only, out, cell=.4):
    """can someone 56 cm wide walk between all named places of a district?"""
    import compile as comp, build
    from scipy.ndimage import label
    import shapely
    W = [walk.shape(w) for o in obs for w in walk.areas_of(o)]; U = unary_union(W); col = []; comp.build_all(obs)
    for o in obs:
        if o['type'] in ('tree', 'lamp post') or 'path' in o and o['type'] not in BRIDGE and not o.get('solid', True): pass
        for c in comp.build_object(o)['colliders']:
            s = build.solid_shape(o['id'], c)
            if s['z1'] - s['z0'] > .3 and s['z0'] < terrain_at(s['poly']) + 1.6: col.append(poly(s['poly']))
    free = U.difference(unary_union(col).buffer(.27)); parts = sorted([p for p in (free.geoms if hasattr(free, 'geoms') else [free])], key=lambda p: -p.area); places = [(d, p) for d in D for p in D[d].get('places', [])]; home = [next((i for i, q in enumerate(parts) if q.distance(Point(p['at'][:2])) < .4), None) for _, p in places]
    main_part = max(set(h for h in home if h is not None), key=home.count, default=None)
    for (d, p), h in zip(places, home):
        if only and d != only: continue
        if h is None: near = free_spot(parts, p['at']); out.append((p['id'], f'{d}: the place "{p["id"]}" at {p["at"]} is not on walkable ground, or something stands on it. Nearest free spot: {near}'))
        elif h != main_part: out.append((p['id'], f'{d}: nobody can walk to the place "{p["id"]}" from the others. Look for a railing, wall or gap in between'))
def terrain_at(p): return float(terrain.height(*np.mean(p, 0)))
def report(out, t0):
    f = os.path.join(WORLD, 'check-ignore.json'); ig = json.load(open(f)) if os.path.exists(f) else {}; seen = [m for k, m in out if not any(i in m for i in ig.get('ignore', {}))]; print('\n'.join(seen) or 'The world is in order.'); print(f'{len(seen)} problem(s), {len(out) - len(seen)} accepted earlier, {time.time() - t0:.0f} s'); sys.exit(1 if seen else 0)
if __name__ == '__main__': main()
