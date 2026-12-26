"""How the stretch between the Esplanade and the Helix Bridge was laid out: the promenade before The Float, Raffles Avenue, the park at the foot of the Helix and Bayfront Bridge.
Today's map shows a building site here. The water edge follows the map from before 2022. Objects that exist are never touched, so running it again changes nothing."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio, terrain, layout
from layout import R2, polys, shape, core
from seed_slice1 import Seeder
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
SHORE = [(330.14, 204.79), (338, 214), (350, 229), (366, 237.5), (628, 238.5), (636.5, 226), (639.1, 202.3)]
CUT = Polygon(SHORE + [(645, 80), (322, 80), (322, 200)]); STAND = box(404, 250, 602, 285.4)
def big(g): return max(polys(g), key=lambda p: p.area)
def water():
    """the building site becomes open water again"""
    G = worldio.read('surroundings'); W = worldio.read('water'); g = next(o for o in G['objects'] if o['id'] == 'surroundings/ground-2'); b = next(o for o in W['objects'] if o['id'] == 'water/bay-north'); P = Polygon(g['outline'], g.get('holes', [])).buffer(0); wet = P.intersection(CUT)
    if wet.area < 50: return
    g.pop('holes', None); g.update(shape(big(P.difference(CUT)))); b.pop('holes', None); b.update(shape(big(unary_union([Polygon(b['outline']).buffer(0), wet]).buffer(.4).buffer(-.05)))); worldio.write('surroundings', G); worldio.write('water', W)
def corner():
    """the last bit of the Esplanade promenade follows the new edge"""
    D = worldio.read('esplanade'); E = {o['id'].split('/')[1]: o for o in D['objects']}; f = E['paving-shore-f']; P = Polygon(f['outline'], f.get('holes', [])).buffer(0)
    if P.intersection(CUT).area < 1: return
    f.pop('holes', None); f.update(shape(big(P.difference(CUT)))); E['river-wall-shore-f-1']['path'] = [[286.67, 217.68], [312.98, 216.39], [330.14, 204.79], [338, 214], [350, 229], [356, 232.2]]; E['railing-shore-f-1']['path'] = [[286.68, 217.98], [313.08, 216.68], [330.1, 205.2], [337.77, 214.2], [349.8, 229.25], [355.9, 232.5]]
    E['palm-23'].update(at=[334.4, 217.2]); E['lamp-20'].update(at=[332.4, 210.6], heading=130); E['promenade-planter-31'].update(at=[340.2, 223.6], heading=128); worldio.write('esplanade', D)
def ground():
    S = worldio.read('skyline'); R = box(356, 196, 690, 322).difference(CUT)
    if any(o['id'] == 'skyline/park-15' for o in S['objects']):       # the park is modelled in full now
        S['objects'] = [o for o in S['objects'] if o['id'] != 'skyline/park-15' and not (o['type'] == 'tree' and R.buffer(6).contains(Point(o['at'][:2])))]; worldio.write('skyline', S)
    layout.BUILD[:] = [b for b in layout.BUILD if b[1].get('name') != 'NS Square']; layout.WATER = unary_union([layout.WATER.buffer(0), CUT.buffer(0)])
    X = [356, 470, 585, 692]; A = [(f'shore-{n}', box(X[i], 196, X[i + 1], 288)) for i, n in enumerate('ghi')] + [(f'avenue-{n}', box(X[i], 288, X[i + 1], 323)) for i, n in enumerate(('west', 'middle', 'east'))]
    # lawns: the garden beside the stand and the park at the foot of the bridge, with its real paths
    park = next(g for k, i, t, g in core.areas(lambda t: 'Youth Olympic Park' in t.get('name', ''))).buffer(0); paths = unary_union([LineString(p).buffer(1.5) for i, t, p in core.lines(lambda t: t.get('highway') in ('footway', 'pedestrian', 'path', 'cycleway') and not t.get('bridge')) if LineString(p).intersects(box(600, 200, 700, 300))])
    foot = box(648, 200, 668, 222); lawn_e = unary_union([park.intersection(box(604, 215, 688, 292)), box(612, 254, 645, 288)]).difference(paths).difference(foot).difference(CUT.buffer(9)); way_w = LineString([(352, 236), (354, 262), (344, 288), (328, 306)]).buffer(2.0); lawn_w = box(360, 252, 400, 287).difference(way_w).buffer(-3).buffer(3)
    s = Seeder('esplanade', '', ''); lawns = []
    for nm, g, a in (('lawn-float', lawn_w, 'shore-g'), ('lawn-youth-park', lawn_e, 'shore-i')):
        for j, p in enumerate(q for q in polys(g.buffer(-.4).buffer(.4)) if q.area > 12): s.add(nm + (f'-{j + 1}' if j else ''), type='paving', surface='lawn', raised=.03, area=a, description='park lawn', **shape(p, .08)); lawns.append(p)
    s.save(); layout.lay_out('esplanade', 'Esplanade', '', R, areas=A, paving='granite slabs', species=('rain tree', 'rain tree', 'broadleaf'), service=False, wall=True, rail='bars', rail_colour='steel', keep_out=[STAND] + lawns)
    s = Seeder('esplanade', '', '')
    # furniture along the promenade: a lamp, a bench, a palm, in turn
    for i, x in enumerate(np.arange(368, 636, 9.2)):
        y = 238.4 + .004 * (x - 366); a = 'shore-g' if x < 470 else 'shore-h' if x < 585 else 'shore-i'; x = round(float(x), 2)
        if i % 3 == 0: s.add(f'lamp-float-{i // 3 + 1}', type='lamp post', kind='promenade', area=a, at=[x, round(y + 2.0, 2)], heading=180, description='promenade lamp before The Float')
        if i % 3 == 1: s.add(f'bench-float-{i // 3 + 1}', type='bench', kind='plain', area=a, at=[x, round(y + 2.3, 2)], heading=180, length=2.4, description='timber bench facing the floating stage')
        if i % 3 == 2 and i % 2: s.add(f'bin-float-{i // 6 + 1}', type='bin', area=a, at=[x, round(y + 1.6, 2)], heading=180, colour='charcoal', description='litter bin')
    k = 0
    for g, a, n in ((lawn_w, 'shore-g', 7), (lawn_e, 'shore-i', 15)):
        r = np.random.default_rng(n); taken = [o['at'][:2] for o in s.data['objects'] if o['type'] == 'tree' and o['area'] == a]
        for t in range(400):
            if n <= 0: break
            x0, y0, x1, y1 = g.bounds; p = r.uniform((x0, y0), (x1, y1))
            if g.buffer(-2.2).contains(Point(p)) and all(math.hypot(*(p - q)) > 7.5 for q in taken): k += 1; n -= 1; taken.append(p); sp = ('rain tree', 'broadleaf', 'palm')[k % 3]; s.add(f'tree-float-{k}', type='tree', species=sp, area=a, at=R2([p])[0], height=round({'rain tree': 12.5, 'broadleaf': 8, 'palm': 9.5}[sp] * r.uniform(.85, 1.15), 1), description=f'{sp} on the lawn')
    for j, (x, y, h, a) in enumerate(((364, 249.6, 0, 'shore-g'), (376, 249.6, 0, 'shore-g'), (388, 249.6, 0, 'shore-g'), (612, 251.5, 0, 'shore-i'), (624, 251.5, 0, 'shore-i'))): s.add(f'planter-float-{j + 1}', type='planter', kind='stone', area=a, at=[x, y], heading=h, size=[4.2, 1.0], plants=('hedge', 'fern_02', 'anthurium_botany_01')[j % 3], growth=.75, description='long stone planter at the edge of the lawn')
    s.save()
def bridges():
    s = Seeder('marina-bay-sands', '', ''); a, d = np.array([660., 204.]), np.array([-12., 39.]); d /= np.linalg.norm(d); n = 32; g = float(terrain.height(656, 214)); top = a + d * .2; low = top + d * n * .32; h = math.degrees(math.atan2(-d[0], -d[1])) % 360; r = np.array([math.cos(math.radians(h)), -math.sin(math.radians(h))])
    s.add('helix-steps-north', type='steps', area='float', description='broad steps from the park up to the north end of the Helix Bridge', at=R2([low - r * 3.0])[0], heading=round(h, 1), width=6.0, count=n, rise=round((7.5 - g) / n, 4), tread=.32, surface='granite slabs')
    s.add('bayfront-bridge', type='road bridge', area='float', name='Bayfront Bridge', description='Bayfront Bridge, the road bridge beside the Helix', path=[[712.5, 303], [712, 262], [706.5, 28], [702.5, -47], [702, -149], [699, -212]], width=39, deck=[2.4, 5.2, 5.2, 5.2, 5.2, 2.5], piers=[[711.5, 180], [710, 130], [708.4, 80], [706.7, 30], [704.4, -18], [702.4, -66]], colour='pale grey', source='osm way 1160851851')
    s.save(); D = worldio.read('marina-bay-sands')
    for o in D['objects']:
        if o['id'].endswith('/floating-stage'): o.update(area='float', heading=180, gap=35)
    D['always_areas'] = sorted({*D.get('always_areas', []), 'float'}); worldio.write('marina-bay-sands', D)
    D = worldio.read('esplanade')
    for o in D['objects']:
        if o['id'].endswith('/jubilee-bridge'): z = lambda p: round(float(terrain.height(*p)) + .03, 2); o['deck'] = [z((-8, 15.5)), 4.7, z((30.5, 228))]; print('jubilee', o['deck'])
    worldio.write('esplanade', D)
if __name__ == '__main__': water(); corner(); ground(); bridges()
