"""Lays a flush granite edging where pavement meets the asphalt of a back lane without a kerb. Run once for a district: seed_edges.py chinatown"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union, linemerge
def poly(o):
    p = Polygon(o['outline'], [h for h in o.get('holes', []) if len(h) > 3]); return p if p.is_valid else p.buffer(0)
def main(d):
    near = [o for k in worldio.districts() for o in worldio.read(k)['objects'] if not o.get('hidden')]; doc = worldio.read(d); mine = [o for o in doc['objects'] if not o.get('hidden')]
    lane = unary_union([poly(o) for o in near if o['type'] == 'paving' and o.get('surface') == 'asphalt' and 'fill' in o['id']]); kerb = unary_union([LineString(o['path']).buffer(.4) for o in near if o['type'] == 'kerb'])
    house = unary_union([Polygon(o['outline']).buffer(.05) for o in near if o.get('outline') and o['type'] in ('shophouse', 'classical')]); n = 0
    for o in [o for o in mine if o['type'] == 'paving' and o.get('surface') not in ('asphalt', 'distant ground', 'lawn')]:
        e = poly(o).boundary.intersection(lane.buffer(.1)).difference(kerb).difference(house); e = linemerge([g for g in getattr(e, 'geoms', [e]) if g.geom_type == 'LineString']) if not e.is_empty else e
        for g in getattr(e, 'geoms', [e]):
            if g.geom_type != 'LineString' or g.length < .8: continue
            n += 1; doc['objects'].append(dict(id=f'{d}/lane-edge-{n}', type='kerb', flush=True, area=o['area'], description='flush granite edging at the mouth of a back lane', path=[[round(c, 2) for c in p[:2]] for p in g.simplify(.04).coords]))
    worldio.write(d, doc); print(n, 'edgings')
if __name__ == '__main__': main(sys.argv[1])
