"""How the Esplanade waterfront (slice 3) and the Marina Bay Sands waterfront (slice 4) were laid out from the saved map. Objects that exist are never touched."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio, layout, terrain
from layout import R2, polys, lines_of, shape, core, WATER, BUILD
from seed_slice1 import Seeder
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union, linemerge
A = {(k, i): g for k, i, t, g in core.areas(lambda t: 1)}
def by_x(region, step=60, names='abcdefghijkl'):
    x0, y0, x1, y1 = region.bounds; n = max(1, round((x1 - x0) / step)); X = np.linspace(x0, x1, n + 1); return [(f'shore-{names[i]}', box(X[i], y0, X[i + 1], y1)) for i in range(n)]
def shore(s, region, areas, every_palm=11, inland=6.2, lamp_every=22, kind='promenade', bench_every=22, palms=True):
    """palms, lamps and benches in a line along the water"""
    edge = [l for l in lines_of(linemerge(lines_of(WATER.boundary.intersection(region)))) if l.length > 12]; where = lambda p: next((a for a, c in areas if c.buffer(.1).contains(Point(p))), None); solid = unary_union([g for i, t, g in BUILD if g.intersects(region) and t.get('building') not in ('roof', 'canopy')]).buffer(1.5); pav = unary_union([Polygon(o['outline'], o.get('holes', [])).buffer(0) for o in s.data['objects'] if o['type'] == 'paving']); taken = [o['at'][:2] for o in s.data['objects'] if o['type'] in ('tree', 'lamp post', 'bench', 'market stall')]
    k = dict(palm=0, lamp=0, bench=0); ok = lambda p, r: where(p) and pav.buffer(-.6).contains(Point(p)) and not solid.contains(Point(p)) and all(math.hypot(p[0] - q[0], p[1] - q[1]) > r for q in taken)
    for l in sorted(edge, key=lambda l: -l.length):
        for step, off, nm in ((every_palm, inland, 'palm'), (lamp_every, 3.2, 'lamp'), (bench_every, 2.4, 'bench')):
            if nm == 'palm' and not palms: continue
            for u in np.arange(6 if nm != 'bench' else 14, l.length - 3, step):
                p, q = np.array(l.interpolate(u).coords[0]), np.array(l.interpolate(u + .5).coords[0]); d = (q - p) / np.linalg.norm(q - p); nn = np.array([-d[1], d[0]]); nn = -nn if WATER.buffer(-.01).contains(Point(*(p + nn * 1.0))) else nn; c = p + nn * off
                if not ok(c, 2.0): continue
                k[nm] += 1; taken.append(list(c)); h = round(math.degrees(math.atan2(-nn[0], -nn[1])) % 360, 1); a = where(c); at = R2([c])[0]
                if nm == 'palm': s.add(f'palm-{k[nm]}', type='tree', species='palm', area=a, at=at, height=round(8.5 + (hash((round(c[0]), round(c[1]))) % 30) / 10, 1), grate=True, description='palm along the water')
                elif nm == 'lamp': s.add(f'lamp-{k[nm]}', type='lamp post', kind=kind, area=a, at=at, heading=h, description='promenade lamp')
                else: s.add(f'bench-{k[nm]}', type='bench', kind='plain', area=a, at=at, heading=h, length=2.4, description='timber bench facing the bay')
def esplanade():
    s = Seeder('esplanade', '', ''); first = not any(o['id'].endswith('jubilee-bridge') for o in s.data['objects']); s.data.pop('places', None)
    s.data['places'] = [dict(id='esplanade', name='Esplanade promenade', at=[60, 236], heading=20), dict(id='jubilee-bridge', name='Jubilee Bridge', at=[-7.5, 60.0], heading=20)]
    s.add('jubilee-bridge', type='footbridge', area='bridge', name='Jubilee Bridge', description='Jubilee Bridge, a slender white footbridge from Merlion Park to the Esplanade', path=[[-8, 16.5], [-9.5, 60], [-8.5, 120], [-2, 176], [14, 206], [30, 227]], width=6.4, deck=[2.75, 4.7, 2.95], piers=[.27, .5, .74], source='osm way 315739150, 688879267, 688879268')
    for i, nm, d, k in ((97582570, 'foyer', 'glass foyer between the two domes of the Esplanade', dict(type='pavilion', floors=3, floor_height=4.3, band='pale grey', rooms=['lobby', 'concert foyer', 'concert foyer'], lit=.8, bay=2.4)), (325895782, 'annexe', 'low annexe behind the promenade', dict(type='pavilion', floors=3, floor_height=3.4, band='off white', rooms=['shop interior', 'office', 'office'], lit=.5, bay=3)), (692103122, 'waterfront-theatre', 'Waterfront theatre, a plain dark box with a glass front', dict(type='pavilion', floors=3, floor_height=4.6, band='charcoal', rooms=['lobby', 'dark office', 'dark office'], lit=.6, bay=3.2))):
        g = A[('way', i)] if ('way', i) in A else None
        if g is None: print('no outline', i); continue
        for q in ((256163011, 256163012) if nm == 'foyer' else ()): g = g.difference(A[('way', q)].buffer(.6))
        g = max(polys(g.buffer(-.8).buffer(.8)), key=lambda p: p.area); s.add(nm, area='inland', description=d, outline=R2(g.simplify(.6).exterior.coords)[:-1], source=f'osm way {i}', **k)
    s.save(); R = box(-60, 196, 356, 262).union(box(-60, 196, 30, 300)).difference(unary_union([A[('way', i)].buffer(.5) for i in (256163011, 97582570, 325895782, 692103122)])); areas = by_x(R, 70)
    if first: layout.lay_out('esplanade', 'Esplanade', '', R, areas=areas, paving='granite slabs', species=('rain tree', 'broadleaf', 'broadleaf'), service=False, wall=True, rail='bars', rail_colour='steel')
    s = Seeder('esplanade', '', ''); first and shore(s, R, areas, every_palm=14, inland=7.5); first and s.save()
def sands():
    s = Seeder('marina-bay-sands', '', ''); first = not any(o['id'].endswith('the-shoppes') for o in s.data['objects'])
    s.data['places'] = [dict(id='helix-bridge', name='Helix Bridge', at=[644.5, -51], heading=20), dict(id='event-plaza', name='Marina Bay Sands event plaza', at=[426.5, -269.2], heading=60), dict(id='artscience', name='ArtScience Museum', at=[478.1, -48.1], heading=122)]
    shop = max(polys(next(g for (k, i), g in A.items() if i == 2298319)), key=lambda p: p.area)
    s.add('the-shoppes', type='pavilion', area='mall', name='The Shoppes', description='The long glass shopping hall along the waterfront', outline=R2(shop.simplify(.8).exterior.coords)[:-1], floors=3, floor_height=5.2, setback=1.6, band='silver' if 'silver' in open(worldio.WORLD + '/materials/colours.json').read() else 'pale grey', rooms=['shop interior', 'concert foyer', 'lobby'], lit=.85, bay=3.0, source='osm 2298319')
    for i, nm, h, f in ((172014438, 'theatres', 22, 'plain stone'), (172014442, 'casino-roof', 20, 'plain stone')):
        g = max(polys(next(v for (k, j), v in A.items() if j == i).difference(shop.buffer(.5))), key=lambda p: p.area); g = g.buffer(-1).buffer(1); g = max(polys(g), key=lambda p: p.area); s.add(nm, type='tower', area='mall', description=f'{nm.replace("-", " ")} behind the shopping hall', height=h, height_source='estimate', parts=[{'from': 0, 'to': h, 'facade': f, 'outline': R2(g.simplify(.8).exterior.coords)[:-1]}], detail='far', source=f'osm {i}')
    g = next(v for (k, j), v in A.items() if j == 172013197); s.add('crystal-pavilion', type='pavilion', area='mall', name='Crystal Pavilion North', description='faceted glass pavilion standing in the bay', outline=R2(g.simplify(.5).exterior.coords)[:-1], floors=2, floor_height=6.5, setback=2.2, band='pale grey', rooms=['shop interior', 'lobby'], lit=.95, bay=2.2, source='osm 172013197')
    s.save(); solid = unary_union([v.buffer(.5) for (k, j), v in A.items() if j in (2298319, 172013197, 172014438, 172014442)]); walk = LineString([(300, -520), (400, -330), (437, -290), (486, -209), (504, -164), (514, -140), (560, -60), (600, -58), (660, -72)]); R = walk.buffer(48, cap_style=2).union(box(470, -150, 690, -5)).difference(solid); R = max(polys(R.intersection(box(330, -440, 692, 10))), key=lambda p: p.area); areas = []
    x0, y0, x1, y1 = R.bounds; Y = np.linspace(y0, y1, 6); areas = [(f'shore-{"abcde"[j]}', box(x0, Y[j], x1, Y[j + 1])) for j in range(5)]
    if first: layout.lay_out('marina-bay-sands', 'Marina Bay Sands', '', R, areas=areas, paving='granite slabs', paving_colour='#d9d2c4', species=('palm', 'palm', 'broadleaf'), service=False, wall=True, rail='glass', rail_colour='steel', keep_out=[Point(528, -82).buffer(15)])
    s = Seeder('marina-bay-sands', '', '')
    if first:
        shore(s, R, areas, every_palm=8, inland=6.5, lamp_every=24); a = np.array([645.8, -48.4]); f = np.array([641, -58]) - np.array([652, -36]); f = f / np.linalg.norm(f)
        n = 32; g0 = float(terrain.height(638, -66)); rise = round((7.5 - g0) / n, 4); top = np.array([641, -58.0]) + f * .2; foot = top + f * n * .32; h = math.degrees(math.atan2(-f[0], -f[1])) % 360; r = np.array([math.cos(math.radians(h)), -math.sin(math.radians(h))]); c = foot - r * 3.0; s.add('helix-steps', type='steps', area='shore-e', description='broad steps from the promenade up to the Helix Bridge', at=[round(float(c[0]), 2), round(float(c[1]), 2)], heading=round(h, 1), count=n, width=6.0, rise=rise, tread=.32, surface='granite slabs'); s.save()
def platform():
    """The Float@Marina Bay stood here until 2022: a floating stage and a grandstand. The later building on the map is left out."""
    bay = Polygon([(372, 238), (384, 214), (481, 213), (575, 174), (597, 96), (629, 98), (612, 161), (628, 190), (628, 238), (500, 240)])
    for d in ('surroundings', 'water'):
        D = worldio.read(d)
        for o in D['objects']:
            if o['type'] != 'paving' or 'outline' not in o: continue
            g = Polygon(o['outline'], o.get('holes', [])).buffer(0)
            if g.intersection(bay).area > 1: q = max(polys(g.difference(bay)), key=lambda p: p.area); o.pop('holes', None); o.update(shape(q))
        worldio.write(d, D)
    s = Seeder('water', '', ''); w = next(o for o in s.data['objects'] if o['type'] == 'water'); s.add('bay-north', **{k: v for k, v in w.items() if k not in ('id', 'outline', 'holes', 'description', 'source')}, description='the bay around the floating stage', **shape(bay.buffer(.5))); s.save()
    s = Seeder('marina-bay-sands', '', ''); s.add('floating-stage', type='floating stage', area='landmarks', name='The Float', description='The Float at Marina Bay: floating stage and grandstand, as it was until 2022', at=[503, 176], heading=177, stage=[120, 78], stand=196, height=21, height_source='estimate'); s.save()
if __name__ == '__main__':
    for f in (sys.argv[1:] or ['esplanade', 'sands', 'platform']): globals()[f]()
