"""One-time helper: puts utility covers into the roads and pavements of every district that has none yet. python tools/py/seed_covers.py [district ...]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio
from mesh import rng_of
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
def seed(d):
    D = worldio.read(d); obs = D['objects']
    if any(o['type'] == 'cover' for o in obs) or D.get('always'): return
    busy = unary_union([Point(o['at'][:2]).buffer(1.1) for o in obs if np.ndim(o.get('at')) == 1] + [LineString(o['path']).buffer(.5) for o in obs if o['type'] in ('lines', 'drain', 'kerb', 'tactile', 'railing', 'bollards')] + [Polygon(o['outline']).buffer(.3) for o in obs if o['type'] in ('terrace', 'classical', 'pavilion', 'tower') and 'outline' in o]); n = 0; out = []
    for o in obs:
        if o['type'] != 'paving' or o.get('surface') == 'lawn' or 'outline' not in o: continue
        g = Polygon(o['outline'], o.get('holes', [])).buffer(0).buffer(-.9)
        if g.is_empty or g.area < 12: continue
        r = rng_of(d, 'cover', o['id']); x0, y0, x1, y1 = g.bounds; got = []; e = max((np.subtract(b, a) for a, b in zip(o['outline'], o['outline'][1:])), key=lambda v: float(np.hypot(*v))); h = float(np.degrees(np.arctan2(e[0], e[1]))) % 180; road = o.get('raised', 0) < -.05
        for _ in range(400):
            if len(got) >= g.area / (240 if road else 150): break
            p = Point(r.uniform(x0, x1), r.uniform(y0, y1))
            if g.contains(p) and not busy.buffer(.2).contains(p) and all(p.distance(q) > 7 for q in got): got.append(p)
        for p in got: n += 1; k = ('round' if r.random() < .75 else 'square') if road else ['square', 'double', 'round', 'square', 'hydrant'][int(r.integers(5))]; out.append(dict(id=f'{d}/cover-{n}', type='cover', kind=k, description=f'{k} utility cover in the {"road" if road else "paving"}', at=[round(p.x, 2), round(p.y, 2)], heading=round(h, 1), **({'raised': o['raised']} if o.get('raised') else {}), **({'area': o['area']} if o.get('area') else {})))
    D['objects'] += out; worldio.write(d, D); print(d, n)
if __name__ == '__main__': [seed(d) for d in (sys.argv[1:] or worldio.districts())]
