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
        W = [w for o in D['objects'] for w in walk.areas_of(o)]; flat = unary_union([walk.shape(w) for w in W if 'z' not in w]).buffer(-1.0); decks = [w for w in W if 'slope' in w and len(w['poly']) == 4]; arcades = [w for w in W if 'z' in w and 'slope' not in w][::2]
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
    return keep[:254]
def key(p, man, state): 
    c = [m['light'].get(state, {}).get('hash', '') for k, m in sorted(man['chunks'].items()) if m['lo'][0] - 25 < p[1] < m['hi'][0] + 25 and m['lo'][1] - 25 < p[2] < m['hi'][1] + 25]; return hashlib.sha1(json.dumps([[round(v, 1) for v in p[1:]], c]).encode()).hexdigest()[:12]
def run(mode, state, only='', near=''):
    import export_bin as ex; from world import CITY; from bscene import light_state; B = os.path.join(CITY, 'build'); man = json.load(open(B + '/manifest.json')); C = f'{B}/cache/probes/{state}'; P = positions(); K = [key(p, man, state) for p in P]
    if mode == 'place': os.makedirs(C, exist_ok=True); json.dump([dict(key=k, at=list(p[1:])) for p, k in zip(P, K) if not os.path.exists(f'{C}/{k}.bin') and (not only or p[0] == only) and (not near or np.hypot(p[1] - float(near.split(',')[0]), p[2] - float(near.split(',')[1])) < float(near.split(',')[2]))], open(C + '/todo.json', 'w')); return
    os.makedirs(B + '/probes', exist_ok=True); files, light, listed = [], [], []; have = [(p, k) for p, k in zip(P, K) if os.path.exists(f'{C}/{k}.bin')]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as pool: sheets = list(pool.map(_filter, [f'{C}/{k}' for _, k in have]))
    for (p, k), (s, m, box) in zip(have, sheets):
        f = f'probes/{state}.{k}.ktx2'; full = f'{B}/{f}'; os.path.exists(full) or ex.ktx_hdr(s, full); files.append(f); light.append(round(m, 4)); x, y, z = p[1:]; e, w, u, dn, so, n = box; listed.append(dict(at=[x, y, z], lo=[x - w, y - so, z - dn], hi=[x + e, y + n, z + u]))
    for f in glob.glob(f'{B}/probes/{state}.*.ktx2'):
        if 'probes/' + os.path.basename(f) not in files and not f.endswith('.sky.ktx2'): os.remove(f)
    json.dump(dict(files=files, light=light), open(f'{B}/probes/{state}.json', 'w')); json.dump(dict(list=[{a: [round(v, 2) for v in b] for a, b in q.items()} for q in listed], grid=grid(listed)), open(f'{B}/probes/layout.json', 'w')); print(len(files), 'probes for', state)
def _filter(p):
    a = np.fromfile(p + '.bin', np.float16).reshape(6, 128, 128, 4)[..., :3].astype(np.float32); j = json.load(open(p + '.json')); a = np.nan_to_num(a) * j['scale']; j['box'] = [max(v, 2.0) for v in j['box']]; s = prefilter(cube_sampler(np.minimum(a, 3000))); return s, mean_light(s), j['box']
def grid(L, cell=2.0):
    import base64
    from scipy.spatial import cKDTree
    if not L: return None
    P = np.array([q['at'] for q in L]); x0, y0 = P[:, :2].min(0) - 16; x1, y1 = P[:, :2].max(0) + 16; w, h = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1; X, Y = np.meshgrid(x0 + (np.arange(w) + .5) * cell, y0 + (np.arange(h) + .5) * cell); t = cKDTree(P[:, :2]); d, i = t.query(np.stack([X, Y], -1).reshape(-1, 2), k=min(2, len(P))); d, i = d.reshape(len(X.ravel()), -1), i.reshape(len(X.ravel()), -1)
    if i.shape[1] == 1: d, i = np.hstack([d, d * 9]), np.hstack([i, i])
    a, b = i[:, 0] + 1, i[:, 1] + 1; f = np.clip(d[:, 0] ** 2 / np.maximum(d[:, 0] ** 2 + d[:, 1] ** 2, 1e-6), 0, .5); out = d[:, 0] > 22; E = np.ones((h, w), bool); E[1:-1, 1:-1] = False; out |= E.ravel(); a[out] = b[out] = 0                                                        # the rim stays 'sky': lookups outside the grid read the rim
    q = np.stack([a, b, f * 255], 1).astype(np.uint8).reshape(h, w, 3)[::-1]; return dict(x=float(x0), y=float(y0), w=w, h=h, cell=cell, data=base64.b64encode(q.tobytes()).decode())
if __name__ == '__main__': run(*sys.argv[1:])
