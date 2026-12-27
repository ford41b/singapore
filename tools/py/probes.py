"""Reflection probes: a square ("octahedral") picture of the surroundings with blurrier copies beside it.
Probe 0 is the open sky. Local probes are captured in the browser by tools/probes.mjs and filtered here."""
import sys, os, json, glob, hashlib, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TILES = [(0, 0, 256), (256, 0, 128), (256, 128, 64), (320, 128, 32), (320, 160, 16), (320, 176, 8)]; W, H = 384, 256; LUMA = np.array([.2126, .7152, .0722], np.float32)
def octa_dirs(n, pad=2):
    """scene directions (x east, y up, z south) for the texels of an n-pixel tile, border included"""
    c = ((np.arange(n) + .5) - pad) / (n - 2 * pad) * 2 - 1; x, z = np.meshgrid(c, c); ax, az = np.abs(x), np.abs(z); y = 1 - ax - az; ox = np.where(y < 0, (1 - az) * np.where(x >= 0, 1, -1), x); oz = np.where(y < 0, (1 - ax) * np.where(z >= 0, 1, -1), z); d = np.stack([ox, y, oz], -1); return (d / np.linalg.norm(d, axis=-1, keepdims=True)).astype(np.float32)
def octa_uv(d):
    n = d / np.abs(d).sum(-1, keepdims=True); s = np.where(n >= 0, 1, -1); x = np.where(n[..., 1] < 0, (1 - np.abs(n[..., 2])) * s[..., 0], n[..., 0]); z = np.where(n[..., 1] < 0, (1 - np.abs(n[..., 0])) * s[..., 2], n[..., 2]); return np.stack([x, z], -1) * .5 + .5
def lookup(img, uv):
    n = img.shape[0]; p = uv * n - .5; i = np.floor(p).astype(int); f = (p - i).astype(np.float32); a = np.clip(i, 0, n - 1); b = np.clip(i + 1, 0, n - 1); g = lambda y, x: img[y, x]; fx, fy = f[..., :1], f[..., 1:]; return (g(a[..., 1], a[..., 0]) * (1 - fx) + g(a[..., 1], b[..., 0]) * fx) * (1 - fy) + (g(b[..., 1], a[..., 0]) * (1 - fx) + g(b[..., 1], b[..., 0]) * fx) * fy
def halton(n, b): 
    o = np.zeros(n)
    for i in range(n):
        f, k = 1.0, i + 1
        while k: f /= b; o[i] += f * (k % b); k //= b
    return o
def prefilter(sample, n_samples=48):
    """sample(dirs) -> radiance. Returns the 384x256 sheet and mean brightness."""
    base = sample(octa_dirs(512, 0)); mips = [base]
    while mips[-1].shape[0] > 8: m = mips[-1]; mips.append(m.reshape(m.shape[0] // 2, 2, m.shape[1] // 2, 2, 3).mean((1, 3)))
    out = np.zeros((H, W, 3), np.float32)
    for k, (x, y, n) in enumerate(TILES):
        d = octa_dirs(n)
        if k == 0: out[y:y + n, x:x + n] = lookup(mips[1], octa_uv(d)); continue
        r = k / 5; a = r * r; N = 32 if n >= 128 else 96 if n >= 32 else 256; u, v = halton(N, 2), halton(N, 3); ct = np.sqrt((1 - u) / (1 + (a * a - 1) * u)); st = np.sqrt(1 - ct * ct); ph = 2 * math.pi * v; up = np.where(np.abs(d[..., 1:2]) < .95, np.array([0, 1, 0]), np.array([1, 0, 0])); t = np.cross(up, d); t /= np.linalg.norm(t, axis=-1, keepdims=True); b = np.cross(d, t); acc = np.zeros(d.shape); ws = np.zeros(d.shape[:2] + (1,)); D = a * a / (math.pi * ((ct * ct) * (a * a - 1) + 1) ** 2); pdf = D * ct / (4 * ct); sa = 1 / (N * np.maximum(pdf, 1e-6)); texel = 4 * math.pi / 512 ** 2; lod = np.clip(.5 * np.log2(np.maximum(sa / texel, 1)) + .5, 0, len(mips) - 1)
        for i in range(N):
            h = t * st[i] * math.cos(ph[i]) + b * st[i] * math.sin(ph[i]) + d * ct[i]; l = 2 * (d * h).sum(-1, keepdims=True) * h - d; w = np.maximum((d * l).sum(-1, keepdims=True), 0); m = mips[int(round(lod[i]))]; acc += lookup(m, octa_uv(l)) * w; ws += w
        out[y:y + n, x:x + n] = acc / np.maximum(ws, 1e-6)
    return out
def mean_light(sheet, up_only=False): x, y, n = TILES[3]; d = octa_dirs(n)[2:-2, 2:-2]; w = np.abs(d).sum(-1) ** 3; t = sheet[y + 2:y + n - 2, x + 2:x + n - 2] @ LUMA; m = d[..., 1] > 0 if up_only else np.ones(t.shape, bool); return float((t * w)[m].sum() / w[m].sum())
def sky_sampler(a):
    h, w = a.shape[:2]
    def f(d): e, n, u = d[..., 0], -d[..., 2], d[..., 1]; x = ((.5 - np.arctan2(n, e) / (2 * math.pi)) * w).astype(int) % w; y = np.clip(((.5 - np.arcsin(np.clip(u, -1, 1)) / math.pi) * h).astype(int), 0, h - 1); return s[y // 4, x // 4]
    s = a.reshape(h // 4, 4, w // 4, 4, 3).mean((1, 3)); return f
def cube_sampler(faces):
    """faces: (6, n, n, 3), rendered looking +x -x +y -y +z -z with the camera ups used in tools/probes.mjs"""
    n = faces.shape[1]; F = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float); U = np.array([[0, 1, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1], [0, 1, 0], [0, 1, 0]], float); R = np.cross(F, U)
    def f(d): k = np.argmax(d @ F.T, -1); z = (d * F[k]).sum(-1); x = (d * R[k]).sum(-1) / z; y = (d * U[k]).sum(-1) / z; px = np.clip(((x * .5 + .5) * n).astype(int), 0, n - 1); py = np.clip(((.5 - y * .5) * n).astype(int), 0, n - 1); return faces[k, py, px]
    return f
def sky_probe(state, out):
    import sky, export_bin as ex; key = os.path.basename(sky.prepare(state)) + hashlib.sha1(open(__file__).read().encode()).hexdigest()[:8]; mark = out + '.key'
    if os.path.exists(out) and os.path.exists(mark) and open(mark).read().split()[0] == key: return float(open(mark).read().split()[1])
    s = prefilter(sky_sampler(sky.load_array(state))); ex.ktx_hdr(s, out); m = mean_light(s, True); open(mark, 'w').write(f'{key} {m}'); return m
B = None
def positions():
    """points on walkable ground, about 12 m apart, plus any listed under "probes" in a district"""
    import worldio; from shapely.geometry import Polygon, Point; import terrain; out = []
    for d in worldio.districts():
        D = worldio.read(d)
        for p in D.get('probes', []): out.append((d, p['at'][0], p['at'][1], p['at'][2] if len(p['at']) > 2 else float(terrain.height(p['at'][0], p['at'][1])) + 2.2))
        import walkable as walk; from shapely.ops import unary_union
        if D.get('always') or D.get('probe_spacing') == 0: continue
        W = [w for o in D['objects'] if not o.get('hidden') for w in walk.areas_of(o)]; flat = unary_union([walk.shape(w) for w in W if 'z' not in w]).buffer(-1.0); decks = [w for w in W if 'slope' in w and len(w['poly']) == 4]; arcades = [w for w in W if 'z' in w and 'slope' not in w][::2]
        for w in decks[::2] + arcades: c = np.mean(w['poly'], 0); out.append((d, float(c[0]), float(c[1]), w['z'] + 1.9))
        for w in [dict(poly=list(p.exterior.coords), g=p) for p in ([] if flat.is_empty else [flat] if flat.geom_type == 'Polygon' else flat.geoms) if p.area > 25]:
            g = w['g']; s = D.get('probe_spacing', 24.0)
            x0, y0, x1, y1 = g.bounds
            for i, y in enumerate(np.arange(math.ceil(y0 / (s * .87)) * s * .87, y1, s * .87)):
                for x in np.arange(math.ceil(x0 / s) * s + (i % 2) * s / 2, x1, s):
                    if g.contains(Point(x, y)): out.append((d, float(x), float(y), float(terrain.height(x, y)) + 2.2))
    keep = []
    for q in out:
        if all((q[1] - k[1]) ** 2 + (q[2] - k[2]) ** 2 > 36 for k in keep): keep.append(q)
    return keep
def boxes(at, reach=70.0):
    """how far it is to the nearest wall east, west, up, down, south and north of each point: the middle one of five rays"""
    if not len(at): return []
    import worldio, build, compile as comp; from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
    X = np.array(at, float); s = rs.EmbreeScene(); hold = []; D = np.array([[1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1], [0, -1, 0], [0, 1, 0]], float); U = np.array([[0, 0, 1], [0, 0, 1], [0, -1, 0], [0, 1, 0], [0, 0, 1], [0, 0, 1]], float); S = np.cross(D, U)
    for d in worldio.districts():
        for cid, obs in build.chunks_of(d).items():
            if '/moving-' in cid: continue
            for r in comp.build_all(obs):
                g = r['geo']
                if g is None: continue
                lo, hi = g['P'].min(0)[:2] - reach, g['P'].max(0)[:2] + reach
                if ((X[:, :2] > lo) & (X[:, :2] < hi)).all(1).any(): hold.append(TriangleMesh(s, g['P'][g['F']].astype(np.float32)))
    R = np.stack([D + U * b + S * a for a, b in ((0, 0), (.3, .1), (-.3, .1), (.1, .3), (-.1, -.25))], 1); R /= np.linalg.norm(R, axis=-1, keepdims=True); V = np.broadcast_to(R[None], (len(X), 6, 5, 3)).reshape(-1, 3); O = np.repeat(X, 30, 0)
    h = np.minimum(s.run(O.astype(np.float32), V.astype(np.float32), query='DISTANCE'), 400).reshape(len(X), 6, 5); return np.round(np.sort(h, -1)[..., 2], 2).tolist()
def key(p, man, state): 
    c = [m['light'].get(state, {}).get('hash', '') for k, m in sorted(man['chunks'].items()) if m['lo'][0] - 25 < p[1] < m['hi'][0] + 25 and m['lo'][1] - 25 < p[2] < m['hi'][1] + 25]; sunny = ['exposed for the sun'] if man['states'][state]['probes']['sky_light'] > 80 else []; return hashlib.sha1(json.dumps([[round(v, 1) for v in p[1:]], c + sunny]).encode()).hexdigest()[:12]          # a new way of taking pictures needs a new name, or the old ones stay
def run(mode, state, only='', near=''):
    import export_bin as ex; from world import CITY; from bscene import light_state; B = os.path.join(CITY, 'build'); man = json.load(open(B + '/manifest.json')); C = f'{B}/cache/probes/{state}'; P = positions(); K = [key(p, man, state) for p in P]
    if mode == 'place':
        os.makedirs(C, exist_ok=True); T = [dict(key=k, at=list(p[1:])) for p, k in zip(P, K) if not os.path.exists(f'{C}/{k}.bin') and (not only or p[0] in only.split(',')) and (not near or np.hypot(p[1] - float(near.split(',')[0]), p[2] - float(near.split(',')[1])) < float(near.split(',')[2]))]
        for t, b in zip(T, boxes([t['at'] for t in T])): t['box'] = b
        json.dump(T, open(C + '/todo.json', 'w')); return
    # A point without a new picture keeps its old one, so a small change never leaves a hole in the reflections.
    os.makedirs(B + '/probes', exist_ok=True); f = f'{B}/probes/{state}.json'; old = json.load(open(f)).get('probes', []) if os.path.exists(f) else []; have = [(p, k) for p, k in zip(P, K) if os.path.exists(f'{C}/{k}.bin')]; new = {k: None for _, k in have}; listed = []
    from concurrent.futures import ProcessPoolExecutor
    todo = [k for k in new if not os.path.exists(f'{B}/probes/{state}.{k}.ktx2') or not any(q['file'].endswith(f'.{k}.ktx2') for q in old)]
    with ProcessPoolExecutor(4) as pool: made = dict(zip(todo, pool.map(_filter, [f'{C}/{k}' for k in todo])))
    for p, k in zip(P, K):
        name = f'probes/{state}.{k}.ktx2'; x, y, z = p[1:]
        if k in made: s, m, box = made[k]; ex.ktx_hdr(s, f'{B}/{name}'); e, w, u, dn, so, n = box; listed.append(dict(at=[round(v, 2) for v in (x, y, z)], lo=[round(v, 2) for v in (x - w, y - so, z - dn)], hi=[round(v, 2) for v in (x + e, y + n, z + u)], file=name, light=round(m, 4))); continue
        q = next((q for q in old if math.dist(q['at'], (x, y, z)) < .6 and os.path.exists(f'{B}/{q["file"]}')), None)
        if q: listed.append(q)
    keep = {q['file'] for q in listed}
    for g in glob.glob(f'{B}/probes/{state}.*.ktx2'):
        if 'probes/' + os.path.basename(g) not in keep and not g.endswith('.sky.ktx2'): os.remove(g)
    json.dump(dict(probes=listed), open(f, 'w'), separators=(',', ':')); print(f'{len(todo)} new, {len(listed)} of {len(P)} points for {state}')
def _filter(p):
    a = np.fromfile(p + '.bin', np.float16).reshape(6, 128, 128, 4)[..., :3].astype(np.float32); j = json.load(open(p + '.json')); a = np.nan_to_num(a) * j['scale']; j['box'] = [max(v, 2.0) for v in j['box']]; s = prefilter(cube_sampler(np.minimum(a, 90 * j['scale']))); return s, mean_light(s), j['box']
if __name__ == '__main__': run(*sys.argv[1:])
