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
