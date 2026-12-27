"""Where the map splits a road into several lines, each one brought its own lane markings, and they lay over each other. This keeps the longest and cuts away every piece that
comes closer than a lane is wide. Run again after adding streets: python tools/py/seed_lanes.py"""
import sys, os, re; sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), '../../city/kit')]
import worldio
from shapely.geometry import LineString
from shapely.ops import unary_union, linemerge
WHITE = ('dashed white', 'white', 'solid white')
def way(o): m = re.search(r'lane-line-([\w]+?)-\d+-', o['id'] + '-'); return m.group(1) if m else o['id']
def main(room=2.1, least=5.0):
    D = {d: worldio.read(d) for d in worldio.districts()}; L = [(d, o, LineString([p[:2] for p in o['path']])) for d in D for o in D[d]['objects'] if o['type'] == 'lines' and o.get('kind') in WHITE and not o.get('hidden') and 'lane-line' in o['id']]
    size = {}
    for _, o, l in L: size[way(o)] = size.get(way(o), 0) + l.length
    kept, cut, gone = {}, 0, 0
    for d, o, l in sorted(L, key=lambda x: (-size[way(x[1])], x[1]['id'])):
        w = way(o); near = [k.buffer(room, cap_style='flat') for v, ks in kept.items() if v != w for k in ks if k.distance(l) < room]
        if near:
            r = l.difference(unary_union(near)); r = [g for g in getattr(linemerge(r) if r.geom_type == 'MultiLineString' else r, 'geoms', [r]) if g.length > least]
            if not r: D[d]['objects'].remove(o); gone += 1; continue
            g = max(r, key=lambda g: g.length)
            if g.length < l.length - .2: o['path'] = [[round(x, 2), round(y, 2)] for x, y in g.coords]; cut += 1; l = g
        kept.setdefault(w, []).append(l)
    for d in D: worldio.write(d, D[d])
    print(len(L), 'lane lines,', cut, 'shortened,', gone, 'removed')
if __name__ == '__main__': main()
