"""Where people can walk, worked out from the objects themselves, so moving or removing something keeps it right."""
import math
import numpy as np
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
r2 = lambda q: [[round(float(x), 2), round(float(y), 2)] for x, y in q]
def areas_of(o):
    """list of {id, poly, holes, raised} (follows the terrain) or {id, poly, z} (flat or sloped)"""
    t = o['type']; i = o['id']
    if t == 'paving':
        if o.get('walk') in (False, 'edge'): return []
        q = dict(id=i, poly=r2(p[:2] for p in o['outline']), raised=o.get('raised', 0));
        if o.get('holes'): q['holes'] = [r2(h) for h in o['holes']]
        if 'ground' in o: q['z'] = o['ground'] + q.pop('raised')
        return [q]
    if t == 'road': return [dict(id=i, poly=r2(p.exterior.coords[:-1]), raised=-.13) for p in [LineString(o['path']).buffer(o['width'] / 2, cap_style=2)]]
    if t == 'shophouse':
        a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]); w = o.get('five_foot_way', {}).get('depth', 2.3); return [dict(id=i, poly=r2([a - n * .1, b - n * .1, b + n * w, a + n * w]), z=round(__import__('shophouse').ground_of(o) + .16, 2))]
    if t == 'chain bridge':
        a, b = np.array(o['path'][0], float), np.array(o['path'][-1], float); L = np.linalg.norm(b - a); d = (b - a) / L; n = np.array([-d[1], d[0]]); w = o.get('width', 9.5) / 2; z = o.get('deck', 3.4); c = o.get('camber', .55); out = []; e = 1.0
        for k in range(8):
            s0, s1 = L * k / 8, L * (k + 1) / 8; h = lambda s: z + c * (1 - (2 * s / L - 1) ** 2); p0 = a + d * (s0 - (e if k == 0 else .02)); p1 = a + d * (s1 + (e if k == 7 else .02)); sl = (h(s1) - h(s0)) / (s1 - s0); out.append(dict(id=i, poly=r2([p0 - n * w, p1 - n * w, p1 + n * w, p0 + n * w]), z=round(h(s0), 3), slope=[round(d[0] * sl, 5), round(d[1] * sl, 5), round(float((a + d * s0)[0]), 2), round(float((a + d * s0)[1]), 2)]))
        return out
    if t in ('footbridge', 'helix bridge'):
        import bridge; return [dict(id=i, poly=r2(p), z=round(z, 3), slope=s) for p, z, s in bridge.foot_walk(o)]
    if t == 'road bridge':
        import bridge; return [dict(id=i, poly=r2(p), z=round(z, 3), slope=s) for p, z, s in bridge.road_walk(o)]
    if t == 'steps':
        import terrain; h = math.radians(o.get('heading', 0)); f = np.array([math.sin(h), math.cos(h)]); r = np.array([f[1], -f[0]]); a = np.array(o['at'], float); run = o['count'] * o.get('tread', .32); z = o.get('ground', float(terrain.height(*o['at']))); sl = o.get('rise', .16) / o.get('tread', .32); return [dict(id=i, poly=r2([a, a + r * o['width'], a + r * o['width'] + f * run, a + f * run]), z=round(z, 3), slope=[round(f[0] * sl, 5), round(f[1] * sl, 5), float(a[0]), float(a[1])])]
    if 'deck_walk' in o: return [dict(id=i, **w) for w in o['deck_walk']]
    return []
def edges(objects, width=1.5, tile=24.0):
    """plain background ground ("walk": "edge") carries people only right beside real paving, so small gaps never stop them and nobody strays into the backdrop"""
    from shapely import box
    real = unary_union([shape(w).buffer(.01) for o in objects for w in areas_of(o) if 'z' not in w or w.get('raised') is not None]); ground = unary_union([Polygon(o['outline'], o.get('holes', [])).buffer(0) for o in objects if o.get('walk') == 'edge'])
    if ground.is_empty or real.is_empty: return []
    g = real.buffer(width, quad_segs=3).intersection(ground).difference(real).simplify(.05); out = []; x0, y0, x1, y1 = g.bounds
    for i in range(math.floor(x0 / tile), math.ceil(x1 / tile)):
        for j in range(math.floor(y0 / tile), math.ceil(y1 / tile)):
            p = g.intersection(box(i * tile, j * tile, (i + 1) * tile, (j + 1) * tile))
            for q in getattr(p, 'geoms', [p]):
                if q.geom_type == 'Polygon' and q.area > .01: out.append(dict(id='edge', poly=r2(q.exterior.coords[:-1]), raised=-.05, **(dict(holes=[r2(h.coords[:-1]) for h in q.interiors]) if q.interiors else {})))
    return out
def shape(w): return Polygon(w['poly'], w.get('holes', [])).buffer(0)
