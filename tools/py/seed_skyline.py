"""One-off: writes the district "skyline" from the saved map: every tall building beyond the walk, plus the civic buildings around the Padang.
Never touches objects that already exist. Heights: the table below, then the map's height tag, then its number of floors, then nothing (left out)."""
import sys, os, re, math, hashlib, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from osm import Osm
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
from shapely.strtree import STRtree
num = lambda v: float(re.findall(r'[\d.]+', v)[0]) if v and re.findall(r'[\d.]+', v) else 0.0
polys = lambda g: [] if g is None or g.is_empty else [g] if g.geom_type == 'Polygon' else [p for q in getattr(g, 'geoms', []) for p in polys(q)]
R1 = lambda pts: [[round(float(x), 1), round(float(y), 1)] for x, y in pts]
# published heights for buildings whose map entry has none or a wrong one: name -> (metres, source)
KNOWN = {'Swissôtel The Stamford': (226, 'published'), 'Millenia Tower': (218, 'published'), 'South Beach Tower': (187, 'published floors'), 'South Beach Residences': (154, 'published floors'), 'Conrad Centennial': (110, 'published floors'), 'Mandarin Oriental Hotel': (77, 'map floors'), 'Pan Pacific': (131, 'map floors'), 'Parkroyal Collection Marina Bay': (72, 'map floors'), 'Peninsula Plaza': (111, 'map parts'), "Saint Andrew's Cathedral": (24, 'estimate'), 'Carlton Hotel Singapore': (88, 'map parts'), 'Shaw Towers': (0, 'demolished'), 'NS Square': (0, 'later'), 'Singtel Waterfront Theatre': (0, 'later')}
SKIP = re.compile(r'old city hall|old supreme court|supreme court of singapore|saint andrew.s cathedral|parliament house$|sky ?park|esplanade|singapore flyer|marina bay sands|artscience|merlion|helix|gardens by the bay|cloud forest|flower dome', re.I)
OFFICE = ['aluminium curtain', 'blue curtain', 'silver fins', 'pale stone bands', 'dark curtain', 'white grid', 'triangle aluminium']; HOME = ['flats', 'hotel balconies', 'concrete bands', 'white grid']; LOW = ['pale stone bands', 'concrete bands', 'white grid', 'flats']
def foot(o):
    if 'parts' in o: return unary_union([Polygon(p['outline']).buffer(0) for p in o['parts']])
    if 'outline' in o: return Polygon(o['outline']).buffer(0)
    if 'front' in o: a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]); return Polygon([a, b, b + n * o['depth'], a + n * o['depth']])
def quarter(c):
    """compass quarter seen from the middle of the walk, so that what is behind you is not drawn"""
    return ('east', 'north-east', 'north', 'north-west', 'west', 'south-west', 'south', 'south-east')[int(((math.degrees(math.atan2(c.y + 100, c.x + 350)) + 22.5) % 360) // 45)]
def main():
    have, walk = [], []
    for d in worldio.districts():
        if d == 'skyline': continue
        for o in worldio.read(d)['objects']:
            if o['type'] in ('tower', 'classical', 'shophouse', 'pavilion', 'spiked dome', 'mosque', 'gopuram temple', 'tang temple'): have.append(foot(o))
            if d not in ('surroundings', 'water', 'raffles-place') and o['type'] in ('paving', 'road') and 'outline' in o: walk.append(Polygon(o['outline']).buffer(0))
    have = [g for g in have if g is not None and not g.is_empty]; T = STRtree(have); W = unary_union(walk)
    B, P = {}, {}
    for f in ('core', 'skyline'):
        o = Osm(f)
        for k, i, t, g in o.areas(lambda t: 'building' in t or 'building:part' in t):
            g = max(polys(g.buffer(0)), key=lambda p: p.area, default=None)
            if g is None or g.area < 40: continue
            if 'building:part' in t: P[(k, i)] = (t, g)
            if 'building' in t and t['building'] not in ('roof', 'bridge', 'construction'): B[(k, i)] = (t, g)
    PL = list(P.values()); PT = STRtree([g for _, g in PL]); used = set(); out = []; ids = set()
    def height(t): return num(t.get('height')) or num(t.get('building:levels')) * (3.3 if t.get('building', '') in ('hotel', 'residential', 'apartments') else 3.8)
    todo = [(k, t, g, [j for j in PT.query(g) if PL[j][1].intersection(g).area > .6 * PL[j][1].area]) for k, (t, g) in B.items()]
    for _, _, _, q in todo: used.update(q)
    rest = [(k, t, g, []) for j, (k, (t, g)) in enumerate(P.items()) if j not in used]                       # towers drawn only as parts
    for k, t, g, parts in todo + rest:
        nm = t.get('name') or t.get('addr:housename') or ''; c = g.centroid; far = W.distance(c); H = height(t)
        if SKIP.search(nm): continue
        if any(have[j].intersection(g).area > .15 * g.area for j in T.query(g)): continue
        src = 'osm height' if num(t.get('height')) else 'osm floors'; ps = []
        for j in parts:
            pt, pg = PL[j]; z1 = height(pt); z0 = num(pt.get('min_height')) or num(pt.get('building:min_level')) * 3.8
            if z1 - z0 > 3 and pg.area > 40: ps.append((z0, z1, pg))
        top = max([z for _, z, _ in ps] + [H])
        if nm in KNOWN:
            K, src = KNOWN[nm]
            if not K: continue
            if ps and top > 0: ps = [(a * K / top if a > 30 else a, b * K / top if b > 30 else b, q) for a, b, q in ps]
            top = K
        if top < (9 if far < 130 else 16 if far < 350 else 20 if far < 800 else 28) or far > 2300: continue
        # stacked slivers of one shaft (stepped balconies) become one
        ps.sort(key=lambda q: (q[0], -q[1])); keep = []
        for a, b, q in ps:
            if any(abs(b - v) < max(4, .1 * b) and w.intersection(q).area > .8 * q.area for u, v, w in keep): continue
            keep.append((a, b, q))
        if not keep or max(b for _, b, _ in keep) < .8 * top: keep.append((0, top, g if not keep else g.buffer(-1.5) if g.area > 400 else g))
        kind = t.get('building', ''); home = kind in ('hotel', 'residential', 'apartments') or re.search(r'hotel|residen|suites|apart|condo', nm, re.I); h = int(hashlib.sha1(str(k).encode()).hexdigest(), 16); F = HOME if home else OFFICE if top > 45 else LOW; fac = F[h % len(F)]
        slug = re.sub(r'[^a-z0-9]+', '-', nm.lower().replace('ô', 'o')).strip('-') or f'block-{k[1]}'; slug = slug if slug not in ids else f'{slug}-{k[1]}'; ids.add(slug); L = []
        for a, b, q in keep[:14]:
            r = max(polys(q.simplify(1.2 if far > 500 else .5).buffer(0)), key=lambda p: p.area, default=None)
            if r is not None and r.area > 30: L.append({'from': round(a, 1), 'to': round(b, 1), 'facade': fac, 'outline': R1(list(r.exterior.coords)[:-1])})
        if L: out.append(dict(id=f'skyline/{slug}', type='tower', area=quarter(c), name=nm or ('flats' if home else 'office block'), description=f'{nm or ("Block of flats" if home else "Block")}, {round(top)} m, seen from afar', height=round(top, 1), height_source=src, detail='far' if far < 130 or (far < 300 and top > 30) else 'distant', parts=L, source=f'osm/{k[1]}'))
    out.sort(key=lambda o: -o['height']); taken, clear = [], []
    for o in out:                                                          # the map draws some buildings twice
        f = foot(o)
        if any(f.intersection(q).area > min(40, .3 * min(f.area, q.area)) for q in taken): continue
        taken.append(f); clear.append(o)
    known = {o['id'] for o in clear}; out = clear + civic() + parks(W); D = worldio.read('skyline') if os.path.exists(worldio.path('skyline')) else dict(district='skyline', name='Skyline', description='Buildings beyond the walk, seen only from afar: the civic district, Marina Centre, Bugis, Clarke Quay, Fort Canning and the south.', objects=[], always=True)
    old = {o['id'] for o in D['objects']}; new = [o for o in out if o['id'] not in old]; D['objects'] += new; worldio.write('skyline', D); print(len(new), 'added,', len(D['objects']), 'in all; parts', sum(len(o.get('parts', [])) for o in new), '; far', sum(o.get('detail') == 'far' for o in new))
def parks(walk):
    """lawns and trees that are seen from the walk but not part of it"""
    core = Osm('core'); r = np.random.default_rng(5); out, spots = [], []; clear = walk.buffer(1.5)
    water = unary_union([Polygon(o['outline'], o.get('holes') or []).buffer(0) for o in worldio.read('water')['objects'] if o['type'] == 'water']); near = Point(-250, 200).buffer(1150)
    green = [(i, t, g) for _, i, t, g in core.areas(lambda t: t.get('leisure') in ('park', 'pitch', 'garden') or t.get('landuse') in ('grass', 'recreation_ground', 'forest') or t.get('natural') in ('wood', 'scrub', 'grassland'))]; built = []
    for d in worldio.districts():
        for o in worldio.read(d)['objects']:
            if o['type'] in ('tower', 'classical', 'pavilion', 'spiked dome', 'shophouse'): f = foot(o); built.append(f) if f is not None and not f.is_empty else None
    B = unary_union(built).buffer(2); lawns = unary_union([g for _, t, g in green if g.area > 900 and g.intersects(near)]).difference(clear).difference(B).difference(water.buffer(3)); n = 0
    for g in sorted(polys(lawns), key=lambda g: -g.area):
        g = max(polys(g.simplify(1).buffer(-.5)), key=lambda p: p.area, default=None)
        if g is None or g.area < 700: continue
        n += 1; c = g.centroid; o = dict(id=f'skyline/park-{n}', type='paving', area='parks-' + quarter(c), surface='lawn', raised=.06, description='park lawn, seen from afar', outline=R1(list(g.exterior.coords)[:-1]), source='osm')
        h = [R1(list(q.coords)[:-1]) for q in g.interiors if Polygon(q).area > 60]
        if h: o['holes'] = h
        out.append(o)
    def plant(p, sp, H):
        q = Point(p)
        if clear.contains(q) or B.contains(q) or water.contains(q) or not near.contains(q) or any((p[0] - a) ** 2 + (p[1] - b) ** 2 < 36 for a, b in spots): return
        spots.append(p); out.append(dict(id=f'skyline/tree-{len(spots)}', type='tree', species=sp, detail='distant', area='parks-' + quarter(q), at=[round(p[0], 1), round(p[1], 1)], height=round(H, 1), description=f'{sp}, seen from afar'))
    pick = lambda: ('rain tree', r.uniform(11, 17)) if r.random() < .62 else ('broadleaf', r.uniform(8, 12))
    for _, t, p in core.points(lambda t: t.get('natural') == 'tree'): plant(p, *pick())
    for _, t, p in core.lines(lambda t: t.get('natural') == 'tree_row'):
        L = LineString(p)
        for s in np.arange(3, L.length, 11): plant(L.interpolate(s).coords[0], *pick())
    for i, t, g in green:                                                   # parks whose trees are not mapped one by one, never the playing field itself
        if t.get('leisure') == 'pitch' or g.area < 2000 or not g.intersects(near): continue
        x0, y0, x1, y1 = g.bounds; wood = t.get('name') == 'Fort Canning Park' or t.get('natural') == 'wood'
        for _ in range(int(min(g.area / (170 if wood else 330), 420))):
            p = (r.uniform(x0, x1), r.uniform(y0, y1)); plant(p, *pick()) if g.contains(Point(p)) else None
    for _, t, p in core.lines(lambda t: t.get('highway') in ('primary', 'secondary', 'tertiary')):         # street trees along the larger roads
        L = LineString(p)
        for s in np.arange(6, L.length, 15):
            q = L.interpolate(s); e = L.interpolate(min(s + 1, L.length)); d = np.array([e.x - q.x, e.y - q.y]); d = d / (np.linalg.norm(d) + 1e-9); k = 11 if t.get('highway') == 'primary' else 9
            if Point(-250, 250).distance(q) < 800 and r.random() < .7: plant((q.x - d[1] * k, q.y + d[0] * k), *pick())
    return out
def civic():
    """the buildings around the Padang that everyone knows, by hand on the mapped outlines"""
    core = Osm('core'); G = {}
    for _, _, t, g in core.areas(lambda t: t.get('name') in ('Old City Hall', 'Old Supreme Court', 'Supreme Court of Singapore', "Saint Andrew's Cathedral", 'Parliament House')):
        q = max(polys(g.buffer(0)), key=lambda p: p.area); n = t['name']
        if n not in G or q.area > G[n].area: G[n] = q
    line = lambda n, s=.6: R1(list(G[n].simplify(s).exterior.coords)[:-1]); mid = lambda n: [round(v, 1) for v in G[n].centroid.coords[0]]
    b = lambda kind, h, **k: dict(kind=kind, height=h, **k)
    return [dict(id='skyline/city-hall', type='classical', area='civic', name='National Gallery, former City Hall', description='The former City Hall: a long grey colonnade facing the Padang', outline=line('Old City Hall'), bands=[b('base', 5.5, opening='flat', width=1.6, sill=1.2, head=4.0), b('cornice', .8, out=.4), b('columns', 11.5, radius=.55, recess=1.8, min_edge=25, floors=3), b('cornice', 1.6, out=1.0), b('wall', 3.2, floors=1), b('parapet', 1.2, style='solid')], bay=4.6, colour='#c9c4b8', lit=.5, rooms='back office', height=25, height_source='osm height', source='osm Old City Hall', floodlights='#ffdcae', floodlight_strength=.45),
        dict(id='skyline/old-supreme-court', type='classical', area='civic', name='National Gallery, former Supreme Court', description='The former Supreme Court with its green copper dome', outline=line('Old Supreme Court'), bands=[b('base', 5.2, opening='flat', width=1.5, sill=1.2, head=3.8), b('cornice', .7, out=.4), b('columns', 11.0, radius=.6, recess=1.6, min_edge=20, floors=3), b('cornice', 1.5, out=1.0), b('wall', 2.8, floors=1), b('parapet', 1.2, style='solid')], bay=4.4, colour='#cfcabd', lit=.5, rooms='back office', height=45, height_source='estimate', source='osm Old Supreme Court', floodlights='#ffdcae', floodlight_strength=.45, crowns=[{'kind': 'dome', 'at': mid('Old Supreme Court'), 'from': 21.5, 'height': 21, 'radius': 9.5, 'drum': 7.5, 'colour': '#6f9483'}]),
        dict(id='skyline/supreme-court', type='tower', area='civic', name='Supreme Court', description='The Supreme Court of 2005: a glass block with a silver disc hovering above it', height=46, height_source='estimate', detail='far', parts=[{'from': 0, 'to': 34, 'facade': 'silver fins', 'outline': line('Supreme Court of Singapore', 1)}, {'from': 34, 'to': 38, 'facade': 'silver fins', 'outline': R1([(mid('Supreme Court of Singapore')[0] + 9 * math.cos(a), mid('Supreme Court of Singapore')[1] + 9 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]])}], crowns=[{'kind': 'disc', 'at': mid('Supreme Court of Singapore'), 'from': 37, 'height': 9, 'radius': 33, 'colour': 'aluminium'}], source='osm Supreme Court of Singapore'),
        dict(id='skyline/st-andrews-cathedral', type='tower', area='civic', name="Saint Andrew's Cathedral", description='White Gothic cathedral with a pointed spire, among trees', height=63, height_source='published', detail='far', parts=[{'from': 0, 'to': 17, 'facade': 'plain stone', 'colour': '#eeece4', 'outline': line("Saint Andrew's Cathedral", 1)}], crowns=[{'kind': 'spire', 'at': mid("Saint Andrew's Cathedral"), 'from': 17, 'height': 46, 'radius': 5.5, 'colour': '#eeece4'}], source="osm Saint Andrew's Cathedral")]
if __name__ == '__main__': main()
