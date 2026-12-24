"""Finds the street-facing edge of each mapped shophouse. Prints and returns {housenumber: ...}."""
import sys, os, re, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from osm import Osm
from shapely.geometry import LineString, Point
def fronts(o, street, toward):
    """toward: shapely geometry the fronts face (river polygon or street line)"""
    out = {}
    for k, i, t, g in o.areas(lambda t: 'building' in t and t.get('addr:street') == street and 'addr:housenumber' in t):
        if g.geom_type != 'Polygon': continue
        p = np.array(g.exterior.simplify(.25).coords)[:-1]
        if not g.exterior.is_ccw: p = p[::-1]
        best = None
        for a, b in zip(p, np.roll(p, -1, 0)):
            L = np.linalg.norm(b - a)
            if L < 2.5: continue
            n = np.array([b[1] - a[1], -(b[0] - a[0])]) / L; m = (a + b) / 2; d = toward.distance(Point(m)); d2 = toward.distance(Point(m + n * 2)); s = d + (0 if d2 < d - .8 else 100)
            if best is None or s < best[0]: best = (s, a, b, L, n)
        if best is None: continue
        s, a, b, L, n = best; depth = max(-np.dot(q - a, n) for q in p)
        out[t['addr:housenumber']] = dict(osm=f'{k}/{i}', front=[a.round(2).tolist(), b.round(2).tolist()], width=round(L, 2), depth=round(depth, 1), levels=t.get('building:levels'), name=t.get('name'), n=n.round(2).tolist(), dist=round(s, 1))
    return out
if __name__ == '__main__':
    o = Osm('core'); from shapely.ops import unary_union
    w = [g for k, i, t, g in o.areas(lambda t: t.get('natural') == 'water') if g.area > 5000]; river = unary_union(w)
    f = fronts(o, 'Boat Quay', river)
    for k in sorted(f, key=lambda s: int(re.match(r'\d+', s).group())): v = f[k]; print(k, v['front'], v['width'], v['depth'], v['levels'], v['dist'], v['n'], v['name'] or '')
