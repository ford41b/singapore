"""Lays out the ground of a new district from the saved map: roads with markings and kerbs, footpaths, grass,
river walls and railings, trees and lamp posts. It only writes a world file; everything in it can be edited afterwards.
Objects that already exist are never touched.

  npm run world:new-district -- --id clarke-quay --name "Clarke Quay" --box -900,300,-650,520
  (box = west,south,east,north in metres from the Merlion; add --buildings to also place plain buildings)"""
import sys, os, math, hashlib, argparse, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio
from seed_slice1 import Seeder, core, WATER, BUILD, polys, lines_of, shape, side, R2
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union, linemerge
ROADS = {'trunk': 3.4, 'primary': 3.4, 'secondary': 3.3, 'tertiary': 3.2, 'residential': 3.1, 'unclassified': 3.1, 'trunk_link': 3.4, 'primary_link': 3.4, 'secondary_link': 3.3, 'tertiary_link': 3.2, 'living_street': 3.0, 'service': 2.4}
H = lambda s: int(hashlib.sha1(s.encode()).hexdigest(), 16)
def road_ways(region):
    for i, t, p in core.lines(lambda t: t.get('highway') in ROADS and not t.get('tunnel') and t.get('covered') != 'yes' and t.get('indoor') != 'yes' and int(float(t.get('layer', 0) or 0)) == 0 and not t.get('bridge') and t.get('service') not in ('parking_aisle', 'drive-through')):
        l = LineString(p)
        if not l.intersects(region): continue
        n = int(t.get('lanes', 0) or 0) or (1 if t['highway'] == 'service' else 2); n = max(n, 2) if t['highway'] == 'service' else n; yield i, t, l, n, n * ROADS[t['highway']] + .5
def tiles(region, size=95):
    x0, y0, x1, y1 = region.bounds; nx, ny = max(1, round((x1 - x0) / size)), max(1, round((y1 - y0) / size)); X, Y = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
    names = {1: [''], 2: [('west', 'east'), ('south', 'north')], 3: [('west', '', 'east'), ('south', '', 'north')]}
    def nm(i, j):
        if nx <= 3 and ny <= 3: a = names[ny][1][j] if ny > 1 else ''; b = names[nx][0][i] if nx > 1 else ''; return '-'.join(q for q in (a, b) if q) or 'middle'
        return f'{"abcdefghijkl"[i]}{j + 1}'
    return [(nm(i, j), box(X[i], Y[j], X[i + 1], Y[j + 1])) for i in range(nx) for j in range(ny)]
def lay_out(d, name, about, region, areas=None, paving='granite slabs', paving_colour=None, species=('broadleaf',), species_near=(), service=True, lamps='road', skip_trees=False, wall=True, rail='rails', roads=True, grass=True, buildings=False, keep_out=(), rail_colour='lamp black', clear=()):
    s = Seeder(d, name, about); region = region.buffer(0); used = [Polygon(o['outline'], o.get('holes', [])).buffer(0) for q in worldio.districts() if q not in ('surroundings', 'water') for o in worldio.read(q)['objects'] if o['type'] in ('paving',) and 'outline' in o]; used = unary_union([u for u in used if u.intersects(region)] + list(keep_out)).buffer(.01)
    solid = unary_union([g for i, t, g in BUILD if g.intersects(region) and t.get('building') not in ('roof', 'canopy') and not (t.get('layer') or '0').startswith('-')]); land = region.difference(WATER).difference(solid).difference(used).buffer(0); land = unary_union([p for p in polys(land) if p.area > 1]); areas = areas or tiles(region)
    ways = [w for w in road_ways(region) if service or w[1]['highway'] != 'service'] if roads else []; road = unary_union([l.buffer(w / 2, cap_style=2, join_style=1) for i, t, l, n, w in ways]); road = road.buffer(4.0).buffer(-4.0).buffer(-.6).buffer(.6).intersection(land) if ways else Polygon(); rest = land.difference(road)
    foot = unary_union([LineString(p).buffer(max(1.3, float(str(t.get('width', 2.6)).split()[0].replace('m', '') or 2.6) / 2)) for i, t, p in core.lines(lambda t: t.get('highway') in ('footway', 'pedestrian', 'path', 'cycleway', 'steps') and not t.get('tunnel') and not t.get('bridge')) if LineString(p).intersects(region)] or [Polygon()])
    green = unary_union([g.buffer(0) for k, i, t, g in core.areas(lambda t: t.get('landuse') in ('grass', 'meadow', 'flowerbed') or t.get('natural') in ('scrub', 'wood', 'grassland') or t.get('leisure') == 'garden') if g.intersects(region)] or [Polygon()]).difference(foot).intersection(rest).buffer(-.25).buffer(.25) if grass else Polygon(); walk = rest.difference(green)
    for a, cell in areas:
        for nm, z, k in (('road', road, dict(surface='asphalt', raised=-.13, description='road surface', light_density=5)), ('grass', green, dict(surface='lawn', raised=.03, description='grass')), ('paving', walk, dict(surface=paving, description='footpath paving', **({'colour': paving_colour} if paving_colour else {})))):
            ps = [p for p in sorted(polys(z.intersection(cell)), key=lambda p: -p.area) if p.area > (2 if nm != 'grass' else 5)]
            for j, p in enumerate(ps): s.add(f'{nm}-{a}' + (f'-{j + 1}' if j else ''), type='paving', area=a, **k, **shape(p, .04))
        kb = [l for l in lines_of(linemerge(lines_of(road.boundary.intersection(walk.buffer(.05).union(green.buffer(.05))).intersection(cell)))) if l.length > 1.2] if not road.is_empty else []
        for j, l in enumerate(sorted(kb, key=lambda l: -l.length)): s.add(f'kerb-{a}-{j + 1}', type='kerb', area=a, description='granite kerb', path=R2(side(l.simplify(.05), road).coords))
        yl = [l for l in lines_of(linemerge(lines_of(road.buffer(-.38).boundary.intersection(land.buffer(-.45)).intersection(cell)))) if l.length > 4] if not road.is_empty else []
        for j, l in enumerate(sorted(yl, key=lambda l: -l.length)): s.add(f'double-yellow-{a}-{j + 1}', type='lines', kind='double yellow', smooth=False, area=a, description='double yellow line, no parking', path=R2(l.simplify(.06).coords))
        if wall:
            edge = [side(l, WATER) for l in lines_of(linemerge(lines_of(WATER.boundary.intersection(land.buffer(.05)).intersection(cell)))) if l.length > 2]
            for j, l in enumerate(sorted(edge, key=lambda l: -l.length)):
                l = l.simplify(.12); s.add(f'river-wall-{a}-{j + 1}', type='river wall', area=a, description='stone wall down to the water with a pale coping', path=R2(l.coords), solid=False)
                if rail: r = lines_of(l.parallel_offset(.3, 'left', join_style=2)); [s.add(f'railing-{a}-{j + 1}' + (f'-{m + 1}' if m else ''), type='railing', area=a, kind=rail, colour=rail_colour, height=1.05, raised=.08, description='railing along the water', path=R2(side(LineString(q.coords), WATER.buffer(.7)).simplify(.05).coords)) for m, q in enumerate(r) if q.length > 1.5]
    where = lambda p: next((a for a, c in areas if c.buffer(.1).contains(Point(p))), None)
    for i, t, l, n, w in ways:
        if t['highway'] == 'service' or n < 2: continue
        others = unary_union([m.buffer(v / 2 + 1.5, cap_style=2) for q, u, m, _, v in ways if q != i and u['highway'] != 'service' and (u.get('name') != t.get('name') or u.get('name') is None)] or [Polygon()])
        for k in range(1, n):
            off = (k - n / 2) * ROADS[t['highway']]; m = l if abs(off) < .01 else l.parallel_offset(abs(off), 'left' if off > 0 else 'right')
            for a, c in areas:
                for j, q in enumerate(x for x in lines_of(m.intersection(c).intersection(land).difference(others)) if x.length > 7): s.add(f'lane-line-{i}-{k}-{a}' + (f'-{j + 1}' if j else ''), type='lines', kind='dashed white' if t.get('oneway') == 'yes' or n == 2 else 'solid white', smooth=False, area=a, description='lane marking' + (f' on {t["name"]}' if t.get('name') else ''), path=R2(q.simplify(.05).coords))
    if not skip_trees:
        for i, t, p in core.points(lambda t: t.get('natural') == 'tree'):
            q = Point(p); a = where(p)
            if a is None or not rest.buffer(-.4).contains(q) or any(c.contains(q) for c in clear): continue
            h = H(str(i)); near = species_near and q.distance(WATER) < 12; sp = (species_near if near else species); sp = sp[h % len(sp)]; hh = {'rain tree': 13, 'broadleaf': 8, 'palm': 9}[sp] * (.85 + .35 * (h % 97) / 97); s.add(f'tree-{i}', type='tree', species=sp, area=a, at=R2([p])[0], height=round(hh, 1), description=f'{sp}{" by the water" if near else ""}')
    if lamps and not road.is_empty:
        for a, cell in areas:
            j = 0
            for l in lines_of(linemerge(lines_of(road.buffer(.75).boundary.intersection(walk.buffer(-.1)).intersection(cell)))):
                for v in np.arange(9, l.length - 4, 28): p = l.interpolate(v); j += 1; q = road.exterior.interpolate(road.exterior.project(p)) if road.geom_type == 'Polygon' else min((g.exterior for g in polys(road)), key=lambda e: e.distance(p)); q = q if hasattr(q, 'x') else q.interpolate(q.project(p)); s.add(f'street-lamp-{a}-{j}', type='lamp post', kind='road', area=a, at=R2([p.coords[0]])[0], heading=round(math.degrees(math.atan2(q.x - p.x, q.y - p.y)) % 360), description='street lamp')
    if buildings:
        for i, t, g in BUILD:
            a = where(g.representative_point().coords[0])
            if a is None or not region.contains(g.centroid): continue
            for j, p in enumerate(polys(g)): h = float(str(t.get('height', 0)).split()[0] or 0) or 3.6 * int(float(t.get('building:levels', 4) or 4)); s.add((t.get('name') or f'building-{i}').lower().replace(' ', '-').replace("'", '') + (f'-{j + 1}' if j else ''), type='tower', area=a, facade='concrete grid', height=round(h, 1), height_source='osm' if t.get('height') else 'osm levels' if t.get('building:levels') else 'guess', description=t.get('name') or 'building', **shape(p, .1))
    s.save(); return s
if __name__ == '__main__':
    A = argparse.ArgumentParser(); A.add_argument('--id', required=True); A.add_argument('--name', required=True); A.add_argument('--box', required=True); A.add_argument('--about', default=''); A.add_argument('--buildings', action='store_true'); a = A.parse_args(); lay_out(a.id, a.name, a.about or a.name, box(*map(float, a.box.split(','))), buildings=a.buildings); print(f'wrote city/world/districts/{a.id}.json. Next: npm run world:build -- --district {a.id} --draft')
