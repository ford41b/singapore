"""Works out which areas can be seen from where, so the viewer does not draw streets that are hidden behind buildings.
Every 8 m of ground people can walk on gets a list of the areas that rays from eye height reach, straight and mirrored in the water.
npm run world:build -- --final keeps it up to date. An area that changed afterwards is noticed by the viewer, which then hides nothing there."""
import os, sys, json, math, base64, time
import multiprocessing as mp
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'city', 'kit')]
CELL, EYE, RAYS, SPOTS = 8.0, 1.65, 9000, 5
G = {}
def directions(n, r):
    """evenly spread over what a standing person sees; half of the rays stay close to the horizon, where distant things are small"""
    a = r.random(n) * 2 * math.pi; z = np.where(np.arange(n) % 2 == 0, np.sin(np.radians(r.uniform(-4, 22, n))), r.uniform(-.55, .985, n)); c = np.sqrt(1 - z * z); return np.stack([np.cos(a) * c, np.sin(a) * c, z], 1).astype(np.float32)
def hits(o, d):
    s = G['solid'].run(o, d, query='INTERSECT', output=1); t = np.where(s['primID'] >= 0, s['tfar'], 1e9); out = [G['solid_area'][s['primID'][s['primID'] >= 0]]]
    if G['leaf'] is not None: q = G['leaf'].run(o, d, query='INTERSECT', output=1); k = (q['primID'] >= 0) & (q['tfar'] < t); out.append(G['leaf_area'][q['primID'][k]])
    return np.unique(np.concatenate(out))
def cell(job):
    k, spots, wet = job; r = np.random.default_rng(abs(hash(k)) % 2 ** 32); seen = set()
    for p in spots:
        d = directions(RAYS, r); seen.update(hits(np.broadcast_to(np.array(p, np.float32), d.shape).copy(), d).tolist())
        if wet:                                                              # what the water shows: the same view from below, starting at the surface
            d = d[d[:, 2] > .02][:RAYS // 2]; t = p[2] / d[:, 2]; ok = t < 400; o = np.array([p[0], p[1], 0], np.float32) + d * [1, 1, 0] * t[:, None]; o[:, 2] = .03; o = o[ok].astype(np.float32); d = d[ok]
            if len(o): seen.update(hits(o, d).tolist())
    return k, seen, min(p[2] for p in spots), max(p[2] for p in spots)
def geometry():
    import worldio, build, compile as comp; from world import surfaces; from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
    cards = np.array([bool(s.get('cards')) for s in surfaces().values()]); clear = np.array([n in ('glass', 'clear glass') or bool(s.get('clear')) for n, s in surfaces().items()]); ids, S, SA, L, LA = [], [], [], [], []
    for d in worldio.districts():
        for cid, obs in build.chunks_of(d).items():
            if '/moving-' in cid: continue
            n = len(ids); ids.append(cid)
            for r in comp.build_all(obs):
                g = r['geo']
                if g is None: continue
                F = g['F'][np.isin(g['D'][g['F'][:, 0]], (0, 1))]; m = g['M'][F[:, 0]]; leaf = cards[m] | clear[m]; T = g['P'][F].astype(np.float32); S.append(T[~leaf]); SA.append(np.full((~leaf).sum(), n, np.int16)); L.append(T[leaf]); LA.append(np.full(leaf.sum(), n, np.int16))
    S, L = np.concatenate(S), np.concatenate(L); G.update(solid=rs.EmbreeScene(), solid_area=np.concatenate(SA), leaf=rs.EmbreeScene() if len(L) else None, leaf_area=np.concatenate(LA)); G['hold'] = [TriangleMesh(G['solid'], S)] + ([TriangleMesh(G['leaf'], L)] if len(L) else [])
    for s in (G['solid'], G['leaf']): s is not None and s.run(np.zeros((1, 3), np.float32), np.ones((1, 3), np.float32))                     # builds the search trees before the work is shared out
    return ids, len(S), len(L)
def places():
    import worldio, terrain, walkable as walk; from shapely.geometry import Point, Polygon, box; from shapely import STRtree
    W = [(walk.shape(w), w) for d in worldio.districts() if d not in ('surroundings', 'skyline', 'water') for o in worldio.read(d)['objects'] if not o.get('hidden') for w in walk.areas_of(o)]; W = [(g, w) for g, w in W if g.area > .2]; T = STRtree([g for g, _ in W]); wet = [Polygon(o['outline']) for o in worldio.read('water')['objects'] if 'outline' in o]; r = np.random.default_rng(4); cells = {}
    for g, _ in W:
        x0, y0, x1, y1 = g.bounds
        for i in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
            for j in range(math.floor(y0 / CELL), math.floor(y1 / CELL) + 1): cells.setdefault((i, j), [])
    for (i, j), out in cells.items():
        B = box(i * CELL, j * CELL, (i + 1) * CELL, (j + 1) * CELL); near = [W[k] for k in T.query(B)]
        for n in range(60):
            p = r.uniform(0, CELL, 2) + (i * CELL, j * CELL); q = Point(*p); on = [w for g, w in near if g.contains(q)]
            for w in on:
                z = w['z'] if 'z' in w else float(terrain.height(*p)) + w.get('raised', 0)
                if not any(abs(z + EYE - s[2]) < .5 and math.hypot(s[0] - p[0], s[1] - p[1]) < 1.2 for s in out): out.append((float(p[0]), float(p[1]), z + EYE))
            if len(out) >= SPOTS: break
    return [(k, v, any(w.distance(Point(v[0][:2])) < 90 for w in wet)) for k, v in sorted(cells.items()) if v]
def current(man, path):
    """the areas whose shape changed since the table was made"""
    if not os.path.exists(path): return None
    v = json.load(open(path)); now = {k: c.get('shape') for k, c in man['chunks'].items() if '/moving-' not in k}; return sorted(k for k in set(now) | set(v['areas']) if now.get(k) != v['areas'].get(k))
def main():
    from world import CITY; B = os.path.join(CITY, 'build'); t0 = time.time(); man = json.load(open(B + '/manifest.json')); path = B + '/visible.json'
    if '--force' not in sys.argv and current(man, path) == []: print('what can be seen from where: up to date'); return
    jobs = places(); ids, ns, nl = geometry(); print(f'{len(jobs)} places, {len(ids)} areas, {ns / 1e6:.1f} M solid and {nl / 1e6:.1f} M leaf triangles, {time.time() - t0:.0f} s', flush=True)
    with mp.get_context('fork').Pool(os.cpu_count()) as pool: found = {k: (s, lo, hi) for k, s, lo, hi in pool.imap_unordered(cell, jobs, chunksize=8)}
    out = {}; n = (len(ids) + 7) // 8; share = []
    for (i, j), (s, lo, hi) in found.items():                                # with everything the eight neighbours see, so nothing turns up late at a corner
        s = set(s)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1): q = found.get((i + a, j + b)); q and s.update(q[0])
        bits = np.zeros(n * 8, np.uint8); bits[list(s)] = 1; share.append(len(s)); out[f'{i},{j}'] = [base64.b64encode(np.packbits(bits, bitorder='little').tobytes()).decode(), round(lo, 2), round(hi, 2)]
    json.dump(dict(cell=CELL, order=ids, areas={k: man['chunks'].get(k, {}).get('shape') for k in ids if k in man['chunks']}, places=out), open(path + '.new', 'w'), separators=(',', ':')); os.replace(path + '.new', path)
    print(f'from an average spot {np.mean(share):.0f} of {len(ids)} areas can be seen, {os.path.getsize(path) / 1e6:.2f} MB, {time.time() - t0:.0f} s')
if __name__ == '__main__': main()
