"""How the Chinatown district was first laid out from the saved map: South Bridge Road, Pagoda, Temple, Trengganu, Smith and Sago Streets.
Kept as an example for further districts. Running it again only adds what is missing; objects that exist are never touched."""
import sys, os, math, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio, rows, layout
from layout import R2, polys, lines_of, shape, core
from seed_slice1 import Seeder
from mesh import rng_of
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union, linemerge
import terrain
D = 'chinatown'; MAIN = ['South Bridge Road', 'Pagoda Street', 'Temple Street', 'Trengganu Street', 'Smith Street', 'Sago Street']; ALL = MAIN + ['Mosque Street', 'Upper Circular Road', 'Circular Road', 'Hongkong Street', 'Carpenter Street', 'Sago Lane']
LIM = box(-1200, -660, -603, 176)
WAYS = [(i, t['name'], LineString(p), t) for i, t, p in core.lines(lambda t: t.get('highway') and t.get('name') in ALL)]
line = lambda n: unary_union([l.intersection(LIM) for i, m, l, t in WAYS if m == n])
AXIS = LineString([(-600, 176), (-745, -45), (-960, -410), (-1130, -650)])      # along South Bridge Road
REGION = unary_union([line(n).buffer(27 if n == 'South Bridge Road' else 24) for n in MAIN]).buffer(6).buffer(-6).intersection(LIM)
def area_of(p):
    """loads in pieces of about 12 houses: road-1 ... road-17 from the river end, then the side streets as a grid, a1 in the north-west"""
    q = Point(p); s = AXIS.project(q)
    if q.distance(AXIS) < 34: return f'road-{1 + int(s // 59)}'
    v = np.array(p, float) - (-1200, -330); a = float(v @ (.866, -.5)); d = float(v @ (-.5, -.866)); return f'{"abcde"[int(np.clip((a + 60) // 62, 0, 4))]}{1 + int(np.clip((d + 40) // 62, 0, 5))}'
A = ['Jin Lan 金兰', 'Fook Yuen 福源', 'Wan Ho 万和', 'Teck Soon 德顺', 'Chun Hua 春华', 'Ming Yue 明月', 'Sin Guan 新源', 'Kwong On 广安', 'Hock Seng 福成', 'Yi Xin 一心', 'Lian Fa 莲发', 'Hoe Peng 和平', 'Tai Hing 泰兴', 'Bao Zhu 宝珠', 'Nam Tin 南天', 'Swee Lai 瑞来']
B = ['Tea 茶庄', 'Herbs 药行', 'Bak Kwa 肉干', 'Gifts 礼品', 'Silk 绸庄', 'Noodles 面家', 'Desserts 甜品', 'Goldsmith 金饰', 'Clay Pot 煲仔饭', 'Brushes 文房', 'Antiques 古玩', 'Kopi 咖啡', 'Pastries 饼家', 'Dim Sum 点心', 'Tailor 裁缝', 'Frames 画框']
C = ['Tiger Lily Rooms', 'The Paper Crane', 'Five Foot Coffee', 'Nutmeg & Clove Bar', 'Lantern Hostel', 'Old Ledger Books', 'Monsoon Optics', 'Rattan House', 'Little Abacus', 'The Spice Drawer', 'Indigo Batik', 'Red Stool Bistro', 'Sampan Records', 'Kaya Corner', 'Second Storey Yoga', 'Jade Rabbit Cafe']
def names():
    out = []; r = rng_of(D, 'names')
    for a in A:
        for b in B: (x, zx), (y, zy) = a.rsplit(' ', 1), b.rsplit(' ', 1); out.append((f'{x} {y}', zx + zy))
    out = [out[i] for i in r.permutation(len(out))]; full = []
    for i, n in enumerate(out): full.append(n); i % 9 == 4 and full.append((C[(i // 9) % len(C)], ''))
    return full
def main():
    first = not os.path.exists(worldio.path(D)); s = Seeder(D, 'Chinatown', 'South Bridge Road and the old shophouse streets around Pagoda, Temple, Trengganu, Smith and Sago Street.'); s.data.setdefault('probe_spacing', 26)
    s.data['places'] = [dict(id='pagoda-street', name='Pagoda Street', at=[-1084.9, -412.9], heading=118), dict(id='temple-street', name='Temple Street', at=[-1101.9, -495.5], heading=118), dict(id='trengganu-street', name='Trengganu Street', at=[-1138.5, -418.6], heading=205), dict(id='sri-mariamman', name='Sri Mariamman Temple', at=[-993, -466], heading=292), dict(id='buddha-tooth', name='Buddha Tooth Relic Temple', at=[-1078, -620], heading=300), dict(id='south-bridge-road', name='South Bridge Road', at=[-690, 62], heading=212)]
    road = line('South Bridge Road')
    # ---- temples, front side found from the street they face
    if first:
        O = {i: g for k, i, t, g in core.areas(lambda t: 'building' in t)}
        s.add('sri-mariamman-temple', type='gopuram temple', name='Sri Mariamman Temple', description='Sri Mariamman Temple, the oldest Hindu temple in Singapore, with a gate tower crowded with painted statues', area=area_of((-1020, -462)), at=[-1013.6, -465.0], heading=116, height=15.3, height_source='estimate from photos', outline=R2(O[300380459].simplify(.8).exterior.coords)[:-1], gate=[8.6, 5.4], shrines=[[-1033, -458.5, 1.15], [-1044, -455, 1.35], [-1041, -464, 1.0]], source='osm 300380459')
        s.add('jamae-mosque', type='mosque', name='Masjid Jamae (Chulia)', description='Jamae Mosque with two pale green octagonal minarets', area=area_of((-985, -408)), at=[-978.8, -411.6], heading=118, height=15.5, height_source='estimate from photos', outline=R2(O[508994096].simplify(.8).exterior.coords)[:-1], front_width=6.4, source='osm 508994096')
        g = O[47298635]; c = np.array(g.centroid.coords[0]); q = np.array(g.minimum_rotated_rectangle.exterior.coords)[:4]; e = sorted([(float(np.linalg.norm(b - a)), b - a) for a, b in zip(q, np.roll(q, -1, 0))], key=lambda v: v[0]); h = 118.5
        s.add('buddha-tooth-relic-temple', type='tang temple', name='Buddha Tooth Relic Temple', description='Buddha Tooth Relic Temple, red and white halls in Tang style under wide curved roofs', area='temple', at=[round(float(v), 2) for v in c], heading=h, height=32.0, height_source='osm 30 m, checked against photos', size=[round(e[0][0] - 5.5, 1), round(e[-1][0] - 5.5, 1)], source='osm 47298635'); s.save()
        busy = [O[i].buffer(.4) for i in (300380459, 508994096, 47298635)]
        rows.lay_rows(D, REGION.buffer(13), ALL, names(), area_of, solid=busy, kinds=('shop', 'shop', 'restaurant', 'cafe'))
        dd = worldio.read(D); drop = [p for p in worldio.read('boat-quay')['objects'] if p['type'] == 'shophouse']; U = unary_union([rows_poly(p) for p in drop] + [Polygon(x['outline']).buffer(.2) for x in worldio.read('boat-quay')['objects'] if x['type'] == 'paving' and 'outline' in x]); dd['objects'] = [o for o in dd['objects'] if o['type'] != 'shophouse' or (rows_poly(o).intersection(U).area < 1 and LIM.contains(Point(o['front'][0])))]; worldio.write(D, dd)
    # ---- ground: paved pedestrian streets first, then roads and footpaths
    ped = unary_union([l.intersection(LIM).buffer(2.9, cap_style=2, join_style=1) for i, m, l, t in WAYS if t['highway'] == 'pedestrian' and m in MAIN]); solid = unary_union([g.buffer(0) for i, t, g in layout.BUILD if g.intersects(REGION) and t.get('building') not in ('roof', 'canopy')]); wayw = unary_union([l.buffer(w / 2 + .3) for i, t, l, n, w in layout.road_ways(REGION)]); ped = ped.difference(solid).difference(wayw).intersection(REGION)
    cells = {}; x0, y0, x1, y1 = REGION.bounds; step = 6
    for x in np.arange(x0, x1, step):
        for y in np.arange(y0, y1, step):
            c = box(x, y, x + step, y + step)
            if c.intersects(REGION): cells.setdefault(area_of((x + step / 2, y + step / 2)), []).append(c)
    areas = [(a, unary_union(c)) for a, c in sorted(cells.items())]; s = Seeder(D, 'Chinatown', '')
    if first:
        for a, c in areas:
            for j, p in enumerate(q for q in polys(ped.intersection(c)) if q.area > 1.5): s.add(f'street-paving-{a}' + (f'-{j + 1}' if j else ''), type='paving', area=a, surface='buff setts', description='paving of the pedestrian street', **shape(p, .04))
        s.save()
        layout.lay_out(D, 'Chinatown', '', REGION.difference(ped), areas=areas, paving='granite slabs', species=('broadleaf',), service=False, wall=False, grass=False)
    s = Seeder(D, 'Chinatown', '')
    if first: furnish(s, ped, solid, road); s.save()
def rows_poly(o): a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]) * o['depth']; return Polygon([a, b, b + n, a + n]).buffer(-.2)
def furnish(s, ped, solid, road):
    houses = [o for o in s.data['objects'] if o['type'] == 'shophouse']; F = [(np.mean(o['front'], 0), o) for o in houses]; H = lambda k: int(hashlib.sha1(k.encode()).hexdigest(), 16); taken = []
    free = lambda p, r=1.5: all(math.hypot(p[0] - q[0], p[1] - q[1]) > r + q[2] for q in taken) and not solid.contains(Point(p))
    for n in ('Pagoda Street', 'Temple Street', 'Trengganu Street', 'Smith Street', 'Sago Street'):
        k = n.split()[0].lower(); l = linemerge(lines_of(line(n))) if line(n).geom_type != 'LineString' else line(n); l = max(lines_of(l), key=lambda q: q.length); L = l.length
        for j, u in enumerate(np.arange(9, L - 6, 13.5)):                       # lanterns from house to house across the street
            p, q = np.array(l.interpolate(u).coords[0]), np.array(l.interpolate(u + .5).coords[0]); d = (q - p) / np.linalg.norm(q - p); nn = np.array([-d[1], d[0]]); reach = []
            for sd in (1, -1): t = next((t for t in np.arange(2, 11, .25) if solid.contains(Point(*(p + nn * sd * t)))), None); reach.append(t)
            if None in reach: continue
            z = float(terrain.height(*p)); e0, e1 = p + nn * (reach[0] - .05), p - nn * (reach[1] - .05); s.add(f'lanterns-{k}-{j + 1}', type='lantern string', area=area_of(p), description=f'red lanterns across {n}', path=[[round(float(e0[0]), 2), round(float(e0[1]), 2), round(z + 6.0 + (j % 3) * .25, 2)], [round(float(e1[0]), 2), round(float(e1[1]), 2), round(z + 6.1 + (j % 2) * .3, 2)]])
        if n in ('Pagoda Street', 'Trengganu Street', 'Temple Street', 'Sago Street'):
            m = 0
            for u in np.arange(6, L - 5, 3.35):                                 # stalls in two lines with gaps, facing the middle of the street
                for sd in (1, -1):
                    h = H(f'{n}{u:.1f}{sd}')
                    if h % 100 < (34 if n != 'Temple Street' else 78): continue
                    p, q = np.array(l.interpolate(u).coords[0]), np.array(l.interpolate(u + .5).coords[0]); d = (q - p) / np.linalg.norm(q - p); nn = np.array([-d[1], d[0]]) * sd; w = next((t for t in np.arange(2, 11, .25) if solid.contains(Point(*(p + nn * t)))), None)
                    if w is None or w < 4.6: continue
                    c = p + nn * min(w - 2.1, 3.6)
                    if not ped.buffer(1.2).contains(Point(*c)) or not free(c, 1.6): continue
                    m += 1; g = ['souvenirs', 'souvenirs', 'cloth', 'fruit', 'snacks', 'souvenirs'][h // 100 % 6]; col = ['chinese red', 'bottle green', 'royal blue', 'chinese red', 'oxblood', 'teal'][h // 1000 % 6]; taken.append((*c, 1.6)); s.add(f'stall-{k}-{m}', type='market stall', area=area_of(c), at=R2([c])[0], heading=round(math.degrees(math.atan2(-nn[0], -nn[1])) % 360, 1), length=2.6, goods=g, colour=col, stripe='cream', plain=bool(h // 7000 % 3 == 0), description=f'{g} stall with a {col} canvas roof on {n}')
        for u, w in ((4.5, 0), (L - 4.5, 180)):                                  # street names at both ends
            p, q = np.array(l.interpolate(u).coords[0]), np.array(l.interpolate(u + .5).coords[0]); d = (q - p) / np.linalg.norm(q - p); c = p + np.array([-d[1], d[0]]) * 3.4
            if not solid.buffer(.4).contains(Point(*c)) and free(c, .5): taken.append((*c, .5)); s.add(f'name-sign-{k}-{1 if w == 0 else 2}', type='street sign', area=area_of(c), name=n, at=R2([c])[0], heading=round(math.degrees(math.atan2(d[0], d[1])) % 360, 1), description=f'green street name sign, {n}')
    pave = unary_union([Polygon(o['outline'], o.get('holes', [])).buffer(0) for o in s.data['objects'] if o['type'] == 'paving' and o.get('raised', 0) > -.05]); r = rng_of(D, 'things')
    for i, (m, o) in enumerate(F):                                               # what stands in front of the houses
        a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([d[1], -d[0]]); v = r.random()
        if v > .42: continue
        c = m + n * .75 + d * float(r.uniform(-1.4, 1.4)); model = ['potted_plant_01', 'potted_plant_02', 'plastic_crate_01', 'standing_chalkboard_01', 'planter_box_01', 'metal_trash_can', 'potted_plant_04', 'plastic_monobloc_chair_01'][int(r.integers(8))]
        if pave.contains(Point(*c)) and free(c, .5): taken.append((*c, .5)); s.add(f'thing-{i + 1}', type='prop', model=model, area=o['area'], at=R2([c])[0], heading=round(float(r.uniform(0, 360))), description=model.replace('_', ' ').rstrip(' 0123456789') + f' in front of {o["shop"]["name"]}')
    P = max(lines_of(linemerge(lines_of(road)) if road.geom_type != 'LineString' else road), key=lambda q: q.length)
    for j, (u, sd) in enumerate(((150, 1), (330, -1), (560, 1), (760, -1))):     # bus stops on the kerb side
        if u > P.length: continue
        p, q = np.array(P.interpolate(u).coords[0]), np.array(P.interpolate(u + 1).coords[0]); d = (q - p) / np.linalg.norm(q - p); nn = np.array([-d[1], d[0]]) * sd
        for t in np.arange(5, 14, .25):
            c = p + nn * t; foot = Polygon([c + d * 4.6 + nn * 1.1, c - d * 4.6 + nn * 1.1, c - d * 4.6 - nn * .9, c + d * 4.6 - nn * .9])
            if pave.contains(foot) and free(c, 4.5): taken.append((*c, 4.8)); s.add(f'bus-stop-{j + 1}', type='bus stop', area=area_of(c), at=R2([c])[0], heading=round(math.degrees(math.atan2(-nn[0], -nn[1])) % 360, 1), length=8, name='South Bridge Road', number=f'0{5131 + j * 10}', description='covered bus stop on South Bridge Road'); break
if __name__ == '__main__': main()
