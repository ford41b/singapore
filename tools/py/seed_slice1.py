"""One-off: lays out the riverside and the towers from the saved map. Never touches objects that already exist."""
import sys, os, re, math, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio, numpy as np
from osm import Osm
from shapely.geometry import Polygon, LineString, Point, MultiPoint, box
from shapely.ops import unary_union, voronoi_diagram, linemerge
R2 = lambda q: [[round(x, 2), round(y, 2)] for x, y in q]
def polys(g): return [] if g.is_empty else [g] if g.geom_type == 'Polygon' else [p for q in getattr(g, 'geoms', []) for p in polys(q)]
def lines_of(g): return [] if g.is_empty else [g] if g.geom_type == 'LineString' else [p for q in getattr(g, 'geoms', []) for p in lines_of(q)]
def shape(p, tol=.05):
    """outline and holes of a polygon, rounded to centimetres, never crossing itself"""
    out = lambda q: dict(outline=R2(list(q.exterior.coords)[:-1]), **({'holes': [R2(list(r.coords)[:-1]) for r in q.interiors]} if q.interiors else {}))
    for t in (tol, tol / 3, 0):
        d = out(p.simplify(t) if t else p)
        if Polygon(d['outline'], d.get('holes', [])).is_valid: return d
    q = Polygon(d['outline'], d.get('holes', [])).buffer(0).buffer(-.02, join_style=2).buffer(.02, join_style=2); return out(max(q.geoms, key=lambda g: g.area) if q.geom_type != 'Polygon' else q)
class Seeder:
    def __init__(self, d, name, about): self.d = d; self.data = worldio.read(d) if os.path.exists(worldio.path(d)) else dict(district=d, name=name, description=about, objects=[]); self.have = {o['id'] for o in self.data['objects']}; self.n = 0
    def add(self, i, **k):
        i = f'{self.d}/{i}'
        if i in self.have: return
        self.have.add(i); self.data['objects'].append(dict(id=i, **k)); self.n += 1
    def save(self): worldio.write(self.d, self.data); print(self.d, '+', self.n, 'objects, now', len(self.data['objects']))
core = Osm('core'); WATER = unary_union([g.buffer(0) for k, i, t, g in core.areas(lambda t: t.get('natural') == 'water' or t.get('waterway') == 'riverbank')])
BUILD = [(i, t, g.buffer(0)) for k, i, t, g in core.areas(lambda t: 'building' in t and t.get('building') != 'bridge')]
def side(line, water):
    """turn a line so that the water is on the right"""
    c = np.array(line.coords); m = len(c) // 2; a, b = c[max(0, m - 1)], c[min(len(c) - 1, m)] if m else c[1]; d = (b - a) / np.linalg.norm(b - a); q = (a + b) / 2 + np.array([d[1], -d[0]]) * .6; return line if water.contains(Point(q)) else LineString(c[::-1])
def riverside():
    s = Seeder('boat-quay', 'Boat Quay', ''); sh = [o for o in s.data['objects'] if o['type'] == 'shophouse']; mids = {tuple(np.mean(o['front'], 0)): o['area'] for o in sh}; reg = Polygon([(-483, -118), (-470, -92), (-500, -40), (-540, 60), (-545, 232), (-640, 236), (-640, 60), (-600, -20), (-548, -46), (-520, -90), (-505, -118)]); foot = unary_union([Polygon(o.get('footprint') or _foot(o)) for o in sh]).buffer(.02)
    land = reg.difference(WATER).difference(foot.buffer(.0)); fronts = MultiPoint(list(mids)); vor = voronoi_diagram(fronts, envelope=box(-700, -200, -400, 300)); cells = {}
    for c in vor.geoms:
        for m, a in mids.items():
            if c.contains(Point(m)): cells.setdefault(a, []).append(c)
    near = unary_union([LineString(o['front']) for o in sh]).buffer(26); land = land.intersection(near)
    # keep only the river side of the row
    river = [p for p in polys(land) if p.distance(WATER) < .5 and p.area > 60]; land = unary_union(river); W = WATER
    zones = [('quay-street', land.difference(W.buffer(7.0)), 'grey setts', dict(description='the paved street in front of the shophouses, closed to cars')), ('quay-band', land.intersection(W.buffer(7.0)).difference(W.buffer(6.4)), 'granite slabs', dict(description='pale granite line between the street and the terraces')), ('terrace-floor', land.intersection(W.buffer(6.4)).difference(W.buffer(.44)), 'pale granite', dict(description='floor of the riverside dining terraces'))]
    for a, cs in cells.items():
        cell = unary_union(cs).buffer(.001)
        for nm, z, surf, k in zones:
            for j, p in enumerate(sorted(polys(z.intersection(cell)), key=lambda p: -p.area)):
                if p.area > 1.5: s.add(f'{nm}-{a}' + (f'-{j + 1}' if j else ''), type='paving', area=a, surface=surf, **k, **shape(p))
        edge = [side(l, W) for l in lines_of(linemerge(lines_of(W.boundary.intersection(land.buffer(.05)).intersection(cell)))) if l.length > 2]
        for j, l in enumerate(sorted(edge, key=lambda l: -l.length)):
            q = '' if not j else f'-{j + 1}'; l = l.simplify(.12); s.add(f'river-wall-{a}{q}', type='river wall', area=a, description='stone river wall with a pale coping', path=R2(l.coords), solid=False)
            r = l.parallel_offset(.3, 'left', join_style=2); r = r if side(r, W.buffer(1)) else r
            for rr in lines_of(r):
                rr = LineString(rr.coords); rr = side(LineString(rr.coords), W.buffer(.7)); s.add(f'railing-{a}{q}', type='railing', area=a, kind='rails', colour='lamp black', height=1.0, raised=.08, description='black river railing', path=R2(rr.simplify(.05).coords))
        t = [l for l in lines_of(linemerge(lines_of(W.buffer(3.6).boundary.intersection(land).intersection(cell)))) if l.length > 6]
        for j, l in enumerate(sorted(t, key=lambda l: -l.length)):
            # break the terrace into restaurants of about 14 m with a way through to the water between them
            l = l.simplify(.1); n = max(1, round(l.length / 15.5)); pal = [['cream'], ['oxblood'], ['off white', 'cream'], ['dark green'], ['terracotta'], ['navy'], ['charcoal']]; ch = ['dining_chair_02', 'outdoor_chair', 'dining_chair_02', 'plastic_monobloc_chair_01']
            for k in range(n):
                a0, a1 = l.length * k / n + 1.1, l.length * (k + 1) / n - 1.1; pts = [l.interpolate(v) for v in np.linspace(a0, a1, max(2, int((a1 - a0) / 3)))]; h = int(hashlib.sha1(f'{a}{j}{k}'.encode()).hexdigest(), 16); s.add(f'terrace-{a}-{j * 10 + k + 1}', type='terrace', area=a, description='riverside restaurant terrace under parasols', path=R2([p.coords[0] for p in pts]), width=4.6, colours=pal[h % 7], chairs=ch[h // 7 % 4], spacing=2.9)
        band = [l for l in lines_of(linemerge(lines_of(W.buffer(6.7).boundary.intersection(land).intersection(cell)))) if l.length > 6]
        for j, l in enumerate(sorted(band, key=lambda l: -l.length)):
            n = max(1, round(l.length / 17))
            for k in range(n): p = l.interpolate((k + .5) / n * l.length); s.add(f'lamp-{a}-{j * 10 + k + 1}', type='lamp post', area=a, kind='heritage', description='black cast-iron lamp post', at=R2([p.coords[0]])[0])
        d = [l for l in lines_of(linemerge(lines_of(foot.buffer(1.15).boundary.intersection(land).intersection(cell)))) if l.length > 5]
        for j, l in enumerate(sorted(d, key=lambda l: -l.length)[:3]): s.add(f'drain-{a}' + (f'-{j + 1}' if j else ''), type='drain', area=a, description='drain with steel grating in front of the shophouses', path=R2(l.simplify(.15).coords))
    s.data.setdefault('places', [dict(id='boat-quay', name='Boat Quay', at=[-492.5, -93.5], heading=322), dict(id='boat-quay-bend', name='Boat Quay, the bend', at=[-545, -22], heading=150)])
    s.save()
def _foot(o):
    a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]); return [a, b, b + n * o['depth'], a + n * o['depth']]
TABLE = {'UOB Plaza Tower 1': 280, 'One Raffles Place': 278, 'Republic Plaza': 276, 'CapitaSpring': 280, 'OCBC Centre': 198, 'Singapore Land Tower': 190}
def skyline(name='core', maxd=1e9, lo=24):
    o = core if name == 'core' else Osm(name); s = Seeder('raffles-place', 'Raffles Place', 'The bank towers behind Boat Quay and around Raffles Place.') if name == 'core' else Seeder('skyline', 'Skyline', 'Towers beyond the walk, seen only from afar.'); parts = [(t, g.buffer(0)) for k, i, t, g in o.areas(lambda t: 'building:part' in t)]; num = lambda v: float(re.findall(r'[\d.]+', v)[0]) if v and re.findall(r'[\d.]+', v) else None
    F = ['pale stone bands', 'aluminium curtain', 'blue curtain', 'concrete bands', 'white grid', 'dark curtain', 'silver fins']; done = []
    for k, i, t, g in o.areas(lambda t: 'building' in t and t.get('building') not in ('bridge', 'roof')):
        g = g.buffer(0); g = max(polys(g), key=lambda p: p.area) if polys(g) else None
        if g is None or g.area < 60: continue
        c = g.centroid; H = num(t.get('height')); src = 'osm height'; lv = num(t.get('building:levels'))
        if not H and lv: H = lv * 3.9; src = 'osm levels x 3.9 m'
        pp = [(pt, pg) for pt, pg in parts if pg.intersection(g).area > .6 * pg.area]; ph = max([num(pt.get('height')) or (num(pt.get('building:levels')) or 0) * 3.9 for pt, _ in pp] or [0]); H = max(H or 0, ph)
        if H < lo: continue
        nm = t.get('name') or t.get('addr:housename'); yield s, i, t, g, c, H, src, pp, nm, F, num
    s.save()
def towers():
    seen = set(); keep = []
    for s, i, t, g, c, H, src, pp, nm, F, num in skyline('core', lo=26):
        if c.y > 60 and c.x < 100: continue
        slug = re.sub(r'[^a-z0-9]+', '-', (nm or f'block {i}').lower()).strip('-'); h = int(hashlib.sha1(str(i).encode()).hexdigest(), 16); fac = F[h % len(F)]; out = []
        if len(pp) >= 2:
            for pt, pg in sorted(pp, key=lambda q: num(q[0].get('min_height')) or 0):
                b = max(polys(pg), key=lambda p: p.area); z1 = num(pt.get('height')) or (num(pt.get('building:levels')) or 0) * 3.9
                if z1 < 4 or b.area < 25: continue
                out.append({'from': num(pt.get('min_height')) or 0, 'to': z1, 'facade': fac, 'outline': R2(list(b.simplify(.25).exterior.coords)[:-1])})
        if not out: out = [{'from': 0, 'to': round(H, 1), 'facade': fac, 'outline': R2(list(g.simplify(.3).exterior.coords)[:-1])}]
        if 200 < c.x: continue
        s.add(slug, type='tower', area=f'{int(math.floor(c.x / 200))}.{int(math.floor(c.y / 200))}'.replace('-', 'm'), name=nm or 'office block', description=f'{round(H)} m tower', height=round(H, 1), height_source=src, parts=out, source=f'osm/{i}')
def water():
    s = Seeder('water', 'Water', 'The Singapore River and Marina Bay, one level since the Marina Barrage.'); s.data['always'] = True
    far = Osm('skyline'); w = unary_union([g.buffer(0) for o in (core, far) for k, i, t, g in o.areas(lambda t: t.get('natural') == 'water' or t.get('waterway') == 'riverbank') if g.area > 4000]).buffer(.12).simplify(.1)
    river = box(-1200, -600, -30, 900); bay = box(-30, -1500, 1800, 1200)
    for n, b, a in (('singapore-river', river, 'the river from Boat Quay to the bay'), ('marina-bay', bay, 'the bay in front of the Merlion')):
        for j, p in enumerate(sorted(polys(w.intersection(b)), key=lambda p: -p.area)[:6]):
            if p.area > 3000: s.add(n + (f'-{j + 1}' if j else ''), type='water', area='surface', description=a, **shape(p, .1))
    land = box(-1200, -1500, 1500, 1200).difference(w.buffer(-.2)); s2 = Seeder('surroundings', 'Surroundings', 'Plain ground under the distant city.'); s2.data['always'] = True
    for j, p in enumerate(sorted(polys(land), key=lambda p: -p.area)[:8]): s2.add(f'ground-{j + 1}', type='paving', area='ground', surface='concrete floor', colour='warm grey', raised=-.35, light_density=.12, piece=60, description='plain ground below the distant city', **shape(p, .5))
    s.save(); s2.save()
def banks():
    from layout import lay_out, tiles
    d = worldio.read('raffles-place') if 0 else None; uob = Polygon([(-487, -122), (-470, -92), (-380, -70), (-270, -60), (-236, -74), (-226, -98), (-232, -168), (-300, -200), (-460, -200), (-500, -165)])
    lay_out('uob-riverside', 'UOB Plaza riverside', 'The open bank between Boat Quay and Cavenagh Bridge, under the towers.', uob, areas=[('west', box(-600, -300, -375, 0)), ('east', box(-375, -300, -200, 0))], paving='granite tiles' if 'granite tiles' in __import__('world').surfaces() else 'granite slabs', species=('broadleaf', 'broadleaf', 'rain tree'), species_near=('broadleaf',), rail='rails')
    emp = Polygon([(-515, 60), (-470, -40), (-380, -60), (-262, -25), (-245, 5), (-190, 60), (-190, 140), (-330, 190), (-470, 190), (-520, 150)])
    lay_out('empress-place', 'Empress Place', 'The north bank: lawns and rain trees around the Asian Civilisations Museum and the old Parliament.', emp, areas=[('west', box(-600, -100, -395, 300)), ('middle', box(-395, -100, -290, 300)), ('east', box(-290, -100, -100, 300))], paving='granite slabs', species=('rain tree', 'rain tree', 'broadleaf', 'palm'), species_near=('broadleaf', 'rain tree'), rail='rails')
def bayfront():
    from layout import lay_out
    ful = Polygon([(-236, -74), (-262, -28), (-215, 40), (-128, 40), (-88, 45), (-86, -14), (-100, -60), (-118, -118), (-150, -205), (-225, -205), (-228, -168)]); s = lay_out('fullerton', 'The Fullerton', 'The Fullerton Hotel, Cavenagh Bridge and the old waterboat house.', ful, areas=[('west', box(-300, -300, -180, 60)), ('east', box(-180, -300, -80, 60))], species=('rain tree', 'broadleaf'), species_near=('broadleaf', 'palm'))
    F = dict((i, g) for i, t, g in BUILD); o = lambda i: R2(list(F[i].exterior.coords)[:-1])
    s.add('fullerton-hotel', type='classical', area='east', description='The Fullerton Hotel: grey granite, giant Doric columns, built 1928 as the General Post Office', outline=o(46595395), colour='#cfc9bd', surface='facade stone', frames='dark green', bay=4.4, lit=.55, light_density=5, height=25, height_source='OSM, checked against published 36.6 m for the tower', base_steps=True,
        bands=[dict(kind='base', height=6.6, opening='arch', width=2.3, sill=1.0, head=5.2, doors=3), dict(kind='cornice', height=.6, out=.45, dentils=False), dict(kind='columns', height=13.6, floors=3, width=1.75, recess=2.3, radius=.66, min_edge=17, rail=True, surround=True), dict(kind='cornice', height=1.5, out=1.25), dict(kind='wall', height=3.4, floors=1, width=1.6, pilasters=True), dict(kind='cornice', height=.6, out=.6), dict(kind='parapet', height=1.1, style='balustrade')],
        upper=[dict(outline=[[-159.7, -20.0], [-157.5, -108.6], [-177.8, -115.3], [-195.0, -76.9], [-195.0, -59.9], [-191.8, -48.1]], bands=[dict(kind='wall', height=3.6, floors=1, width=1.6), dict(kind='cornice', height=.6, out=.5), dict(kind='parapet', height=.9)], lift=-1.2), dict(outline=[[-159.6, -56.7], [-169.2, -56.8], [-169.1, -76.5], [-159.4, -76.5]], bands=[dict(kind='wall', height=5.2, floors=1, width=1.5), dict(kind='cornice', height=.7, out=.6), dict(kind='parapet', height=1.0)], lift=3.0)])
    s.add('waterboat-house', type='classical', area='east', description='The Fullerton Waterboat House, a rounded white 1941 building', outline=o(172931401), colour='#e9e6de', surface='smooth plaster', frames='charcoal', bay=2.6, lit=.8, rooms='shop interior', height=11, height_source='OSM', bands=[dict(kind='base', height=3.6, opening='flat', width=1.9, sill=.1, head=2.9, rooms='shop interior'), dict(kind='cornice', height=.25, out=.5, dentils=False), dict(kind='wall', height=6.4, floors=2, width=1.9, sill=.7, head=.6), dict(kind='cornice', height=.3, out=.6, dentils=False), dict(kind='parapet', height=.9)])
    s.add('cavenagh-bridge', type='chain bridge', area='west', description='Cavenagh Bridge, 1869: pale iron pylons, straight chains and lattice parapets, walkers only', path=[[-256.2, .4], [-222.8, -58.2]], width=9.5, deck=2.6, colour='off white')
    s.data.setdefault('places', [dict(id='cavenagh-bridge', name='Cavenagh Bridge', at=[-222, -68], heading=332), dict(id='fullerton', name='The Fullerton Hotel', at=[-208, -36], heading=125)]); s.save()
    mer = Polygon([(-86, -14), (-88, 45), (45, 45), (45, -230), (-150, -230), (-150, -205), (-118, -118), (-100, -60)]); s = lay_out('merlion-park', 'Merlion Park', 'The Merlion, its viewing deck and the One Fullerton restaurants along the bay.', mer, areas=[('north', box(-160, -52, 60, 60)), ('middle', box(-160, -130, 60, -52)), ('south', box(-160, -300, 60, -130))], species=('broadleaf', 'rain tree'), species_near=('palm',), rail=None)
    s.add('merlion', type='merlion', area='north', description='The Merlion, 8.6 m high, spouting water into Marina Bay', at=[0, 0], heading=98, height=8.6, height_source='published', ground=1.6)
    s.add('merlion-cub', type='merlion', area='north', description='the small Merlion cub behind the big one', at=[-22.1, -3.6], heading=278, scale=.23, fountain=False)
    s.add('one-fullerton-north', type='pavilion', area='north', description='One Fullerton, north wing: two glass floors under a rising roof', outline=o_part(407926390), floors=2, floor_height=4.4, roof=dict(overhang=2.6, rise=2.4, direction=70, colour='pale grey'), height=12, height_source='OSM')
    s.add('one-fullerton-middle', type='pavilion', area='middle', description='One Fullerton, middle wing', outline=o_part(407926356), floors=2, floor_height=4.4, roof=dict(overhang=2.2, rise=1.8, direction=70, colour='pale grey'), height=12, height_source='OSM')
    s.add('one-fullerton-link', type='pavilion', area='middle', description='One Fullerton, low link between the wings', outline=[[-67, -100.8], [-60.7, -83.9], [-42.5, -92.1], [-48.8, -109.6]], floors=1, floor_height=5.2, roof=dict(overhang=.6, thickness=.35, colour='pale grey'), height=6, height_source='photo estimate')
    s.add('one-fullerton-south', type='pavilion', area='south', description='One Fullerton, south wings', outline=[[-80.9, -135.9], [-89.1, -159.1], [-97.1, -181.5], [-96.6, -189.6], [-91.7, -194.5], [-85.1, -197.2], [-78.6, -196.8], [-72.1, -194.4], [-61.3, -164.6], [-50.7, -135.7], [-54.7, -141.7], [-58.4, -145.0], [-64.1, -146.0], [-70.5, -145.6], [-77.5, -140.4]], floors=2, floor_height=4.4, roof=dict(overhang=2.2, rise=2.0, waves=2, direction=20, colour='pale grey'), height=12, height_source='OSM')
    s.add('esplanade-bridge', type='road bridge', area='north', description='Esplanade Bridge, low and wide, carrying Esplanade Drive', path=[[-74, -14], [-53, 90], [-36, 180], [-21, 268]], width=41, deck=5.0, piers=[[-60.5, 52], [-52.5, 92], [-45, 132], [-37.5, 172], [-30, 212]], colour='pale grey')
    s.data.setdefault('places', [dict(id='merlion-front', name='Merlion Park', at=[14, -14], heading=318), dict(id='merlion-bay', name='The bay from the Merlion', at=[8, -18], heading=112)]); s.save()
def o_part(i): return R2(next(list(g.exterior.coords)[:-1] for k, j, t, g in core.areas(lambda t: 'building:part' in t) if j == i))
if __name__ == '__main__': {'riverside': riverside, 'towers': towers, 'water': water, 'banks': banks, 'bayfront': bayfront}[sys.argv[1]]()
