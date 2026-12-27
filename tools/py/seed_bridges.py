"""How the road bridges were joined to the streets: Esplanade Bridge, Elgin Bridge and Bayfront Bridge rise from street level on solid banks, and the river paths pass beneath them, as on the map.
Running it again changes nothing."""
import sys, os, math, json
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../city/kit')]
import numpy as np, worldio, bridge
from layout import shape, polys, lines_of, R2
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from world import WORLD
strip = lambda pts, r: [[round(x, 1), round(y, 1)] for x, y in LineString(pts).buffer(r, cap_style=2, join_style=2).simplify(.2).exterior.coords[:-1]]
def bank(o, cut):
    """the part of the deck on one side of a line, as an outline. cut: half plane polygon"""
    return [R2(p.simplify(.05).exterior.coords)[:-1] for p in polys(bridge.footprint(o, .1).buffer(.05).buffer(-.05).intersection(cut)) if p.area > 2]
def beyond(a, c, far=200):
    """everything to the left of the line from a to c"""
    a, c = np.array(a, float), np.array(c, float); d = (c - a) / np.linalg.norm(c - a); n = np.array([-d[1], d[0]]); return Polygon([a - d * far, c + d * far, c + d * far + n * far, a - d * far + n * far])
# --- the ground -------------------------------------------------------------------------------------
W0, W1 = (-115.0, -111.5, 3.2), (-85.0, -6.5, 4.85)
GROUND = [dict(about='Esplanade Drive rises to its bridge', outline=strip([(-117, -113), (-97, -54), (-93, -38), (-89.5, -25), (-85.5, -6)], 6), slope=[W0, W1], margin=30),
          dict(about='Esplanade Drive comes down from its bridge', outline=strip([(-22.8, 268), (-15.5, 312), (-9, 345)], 19), slope=[(-22.5, 268, 4.2), (-9, 345, 2.55)], margin=24),
          dict(about='The river path under Esplanade Bridge', outline=strip([(-91, 36.8), (-84.2, 31.7), (-42.2, 2.0), (-37, -1.7)], 4.5), height=2.05, margin=9),
          dict(about='The bay path under Esplanade Bridge', outline=strip([(-56, 242.6), (-50.7, 242.4), (-6, 235.4), (2, 234)], 4.5), height=2.1, margin=9),
          dict(about='The river path under Elgin Bridge', outline=strip([(-612, 239), (-605, 234.2), (-584.5, 219.4), (-581.5, 212)], 3.6), height=1.45, margin=9)]
def ground():
    p = os.path.join(WORLD, 'terrain.json'); s = open(p).read(); T = json.loads(s); have = {q.get('about') for q in T['level']}; new = [q for q in GROUND if q['about'] not in have]
    if new: i = s.index('"level": [') + len('"level": ['); s = s[:i] + '\n' + '\n'.join('  ' + json.dumps(q) + ',' for q in new) + s[i:]; json.loads(s); open(p, 'w').write(s)
    import terrain; terrain.grid.cache_clear(); return terrain
# --- the bridges ------------------------------------------------------------------------------------
def objects(terrain):
    z = lambda x, y: round(float(terrain.height(x, y)), 2); up = lambda x, y: round(W0[2] + (W1[2] - W0[2]) * float(np.clip(((x - W0[0]) * (W1[0] - W0[0]) + (y - W0[1]) * (W1[1] - W0[1])) / ((W1[0] - W0[0]) ** 2 + (W1[1] - W0[1]) ** 2), 0, 1)), 2)
    left = [(-114.2, -110.6), (-104.2, -80.1), (-95.0, -52.1), (-91.7, -36.5), (-88.3, -25.1), (-84.9, -6.4)]; right = [(-78.2, -121.3), (-68.2, -91.0), (-60.2, -62.0), (-57.6, -46.0), (-55.4, -32.0), (-50.7, -12.1)]; mid = [((a[0] + c[0]) / 2, (a[1] + c[1]) / 2) for a, c in zip(left, right)]
    rise = dict(id='merlion-park/esplanade-drive', type='road bridge', area='north', name='Esplanade Drive', description='Esplanade Drive rising from the Fullerton Hotel to its bridge, with a stone wall towards One Fullerton', path=R2(mid), width=[round(math.dist(a, c), 2) for a, c in zip(left, right)], deck=[up(*a) for a in left], thickness=.8, footways=[0, 3.5], parapets=[False, True], lanes=[4, 4], median=3.8, lamp_every=27, flowers=True, colour='pale grey')
    rise['banks'] = [[list(map(lambda v: round(float(v), 2), q)) for q in p.simplify(.05).exterior.coords[:-1]] for p in polys(bridge.footprint(rise, .1))]
    M = worldio.read('merlion-park'); E = {o['id']: o for o in M['objects']}; e = E['merlion-park/esplanade-bridge']
    e.update(path=[[-69.5, -9.0], [-44.6, 129.0], [-24.2, 241.8], [-18.6, 272.9]], width=38.2, deck=[4.85, 5.7, 4.98, 4.2], thickness=.8, footways=[3.5, 3.5], lanes=[4, 4], median=3.8, lamp_every=30, flowers=True, piers=[[-59.2, 48], [-52.0, 88], [-44.8, 128], [-37.6, 168], [-30.3, 208]], passage=[[-90.4, 36.5], [-84.2, 31.7], [-42.2, 2.0], [-40, .4]]); e.pop('banks', None)
    n = np.array([-.584, -.812]); face = np.array([-88, 40.]) + np.array([-.597, -.802]) * 8.3; along = np.array([.802, -.597]); e['banks'] = bank(e, beyond(face + along * 100, face)) ; north = (np.array([-50., 247.2]), np.array([2., 239.0])); e['banks'] += bank(e, beyond(*north))
    if rise['id'] not in E: M['objects'].append(rise)
    else: E[rise['id']].update(rise)
    worldio.write('merlion-park', M)
    B = worldio.read('boat-quay'); E = {o['id']: o for o in B['objects']}; g = E['boat-quay/elgin-bridge']
    path = [[-620, 176.4], [-614.6, 191], [-608.4, 204.5], [-596.2, 216.6], [-559.3, 274.4], [-545.5, 296], [-529, 321.5]]; wide = [15, 15, 16, 22.5, 22.5, 19, 16]; g.update(path=path, width=wide, deck=[z(-620, 176.4), 2.75, 3.45, 4.15, 4.15, 3.2, z(-529, 321.5)], thickness=.7, footways=[2.2, 2.2], lanes=[2, 2], lamp_every=26, passage=[[-606, 234.9], [-584.5, 219.4], [-582, 214]]); g.pop('piers', None); g.pop('banks', None)
    f = np.array([-591., 232]) + n * 7.0; a = np.array([.811, -.584]); g['banks'] = bank(g, beyond(f + a * 100, f)) + bank(g, beyond((-600, 285.6), (-500, 215.5))); worldio.write('boat-quay', B)
    S = worldio.read('marina-bay-sands'); b = next(o for o in S['objects'] if o['id'].endswith('/bayfront-bridge')); b.update(path=[[712.5, 303], [712, 262], [710.8, 205], [706.5, 28], [702.5, -47], [702, -149], [699, -212]], deck=[z(712, 300), 4.4, 6.8, 6.8, 6.8, 5.6, z(699, -212)], thickness=1.1, footways=[3, 3], lanes=[3, 3], median=2.4, lamp_every=32, flowers=True, piers=[[710, 160], [709, 112], [707.7, 64], [706, 16], [703.5, -30], [702.3, -80], [702, -128]]); b.pop('banks', None)
    b['banks'] = bank(b, box(600, 216, 800, 400)) + bank(b, box(600, -400, 800, -158)); worldio.write('marina-bay-sands', S)
# --- what stood in the way ----------------------------------------------------------------------------
def clear():
    F = {}; over = []
    for d in ('merlion-park', 'boat-quay', 'marina-bay-sands'):
        for o in worldio.read(d)['objects']:
            if o['type'] == 'road bridge': F[o['id']] = bridge.footprint(o); over.append(unary_union([Polygon(q).buffer(0) for q in o['banks']]))
    solid = unary_union(over); rise = F['merlion-park/esplanade-drive']; inner = solid.buffer(-.35).union(rise.buffer(-.02)); gone = 0
    for d in worldio.districts():
        D = worldio.read(d); keep = []
        for o in D['objects']:
            t = o['type']
            if 'bridge' in t or d in ('water', 'surroundings'): keep.append(o); continue
            if t == 'paving' and 'outline' in o:
                g = Polygon(o['outline'], o.get('holes', [])).buffer(0)
                if g.intersection(inner).area > .5:
                    q = [p for p in polys(g.difference(inner)) if p.area > 1.5]; gone += 1
                    if not q: continue
                    q.sort(key=lambda p: -p.area); o.pop('holes', None); o.update(shape(q[0])); keep.append(o)
                    for k, p in enumerate(q[1:]): keep.append({**{a: v for a, v in o.items() if a not in ('outline', 'holes', 'id')}, 'id': f'{o["id"]}-part-{k + 2}', **shape(p)})
                    continue
            elif 'path' in o and t in ('kerb', 'lines', 'railing', 'drain', 'hedge', 'tactile'):
                l = LineString([p[:2] for p in o['path']]); block = inner.buffer(1.2) if t in ('kerb', 'lines') else inner
                if d == 'merlion-park' and t in ('kerb', 'lines'): block = rise.buffer(-.05).union(solid)
                if l.intersects(block):
                    q = sorted([m for m in lines_of(l.difference(block)) if m.length > 1.0], key=lambda m: -m.length); gone += 1
                    if not q: continue
                    for k, m in enumerate(q): keep.append({**o, 'id': o['id'] + (f'-part-{k + 1}' if k else ''), 'path': R2(m.coords)})
                    continue
            elif 'at' in o and not isinstance(o['at'][0], list) and solid.union(rise).buffer(.4).contains(Point(o['at'][:2])): gone += 1; continue
            keep.append(o)
        D['objects'] = keep; worldio.write(d, D)
    print('changed or removed', gone)
def railings():
    """the water's edge under the bridges had none"""
    for d, id, a, path in (('merlion-park', 'merlion-park/railing-passage', 'north', [(-87.92, 38.46), (-82.28, 34.17), (-42.69, 5.42), (-41.5, 5.85)]),):
        D = worldio.read(d)
        if not any(o['id'] == id for o in D['objects']): D['objects'].append(dict(id=id, type='railing', area=a, kind='rails', colour='steel', height=1.05, description='railing along the river under Esplanade Bridge', path=[list(p) for p in path])); worldio.write(d, D)
def cars():
    p = os.path.join(WORLD, 'traffic.json'); s = open(p).read(); T = json.loads(s); O = {o['id']: o for d in ('merlion-park', 'boat-quay', 'marina-bay-sands') for o in worldio.read(d)['objects'] if o['type'] == 'road bridge'}
    for r in T['roads']:
        for o in O.values():
            F = bridge.footprint(o, 2); l = LineString(r['path'])
            if l.intersection(F).length < l.length * .55: continue
            P, run, Z = bridge.deck_of(o)[:3]; c = LineString(P); n = max(2, round(l.length / 25)); pts = [l.interpolate(k / n, normalized=True) for k in range(n + 1)]; r['path'] = R2([(q.x, q.y) for q in pts]); r['height'] = [round(Z(c.project(q)) - .12, 2) for q in pts]; break
    open(p, 'w').write(json.dumps(T, indent=1, ensure_ascii=False) + '\n')
def junction():
    """where Raffles Avenue meets Bayfront Bridge"""
    D = worldio.read('esplanade'); have = {o['id'] for o in D['objects']}
    new = [dict(id='esplanade/road-junction-east', type='paving', area='avenue-east', surface='asphalt', raised=-.13, description='road surface where Raffles Avenue meets Bayfront Bridge', light_density=5, outline=[[690, 290.96], [692.9, 290.96], [692.95, 303.1], [732.0, 302.7], [748, 302.7], [748, 310.53], [690, 310.53]]),
           dict(id='esplanade/paving-junction-east', type='paving', area='avenue-east', surface='granite slabs', description='footpath paving', outline=[[690, 310.53], [748, 310.53], [748, 318], [690, 322]]),
           dict(id='esplanade/kerb-junction-east', type='kerb', area='avenue-east', description='granite kerb', path=[[690, 310.53], [748, 310.53]])]
    D['objects'] += [o for o in new if o['id'] not in have]; worldio.write('esplanade', D)
if __name__ == '__main__': t = ground(); objects(t); clear(); railings(); cars(); junction()
