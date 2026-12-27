"""Prepares every surface texture and encodes it to KTX2.

  <layer>.c  colour (rgb) + height (a)           <layer>.n  normal x, normal y, roughness, occlusion
Painted surfaces keep only the brightness pattern so the object's own colour can be laid over it."""
import sys, os, json, subprocess, hashlib, math
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from world import CITY, ROOT, surfaces
SRC = os.path.join(CITY, 'source/textures'); TMP = os.path.join(CITY, 'build/cache/tex'); OUT = os.path.join(CITY, 'build/textures'); BASISU = next((p for p in [os.path.join(ROOT, 'tools/bin', f'basisu-{ {"win32": "win32", "darwin": "darwin"}.get(sys.platform, "linux") }-{ {"x86_64": "x64", "AMD64": "x64", "aarch64": "arm64"}.get(__import__("platform").machine(), "arm64") }' + ('.exe' if sys.platform == 'win32' else '')), os.path.join(ROOT, 'tools/bin/basisu')] if os.path.exists(p)), None)
lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
srgb = lambda a: np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 0) ** (1 / 2.4) - .055)
def im(p, mode='RGB', size=2048): return np.asarray(Image.open(p).convert(mode).resize((size, size), Image.LANCZOS), np.float32) / 255
MORE = ('foliage', 'palm_frond', 'drain_grate', 'tactile', 'tactile_bars')
def layers():
    """texture name -> layer number, in the order surfaces first use them"""
    out = {}
    for s in surfaces().values(): out.setdefault(s['texture'], len(out))
    return out
def normal_from_height(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; n = np.dstack([-dx, dy, np.ones_like(h)]); return n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5
def noise(size, scale, seed, octaves=4):
    from scipy.ndimage import zoom; r = np.random.default_rng(seed); o = np.zeros((size, size), np.float32); a = 1
    for i in range(octaves):
        n = scale * 2 ** i; g = r.normal(size=(n, n)).astype(np.float32); g = np.pad(g, 3, mode='wrap'); f = size / n; z = zoom(g, f, order=3, prefilter=False)[int(3 * f):int(3 * f) + size, int(3 * f):int(3 * f) + size]; o += a * z; a *= .5
    return (o - o.min()) / np.ptp(o)
def made(name, S=2048):
    """encaustic and majolica tiles drawn from scratch"""
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S; N = {'star_tiles': 6, 'flower_tiles': 6, 'glazed_tiles': 4}[name]; u, v = x * N, y * N; iu, iv = np.floor(u), np.floor(v); fu, fv = u - iu, v - iv; cx, cy = fu - .5, fv - .5; r = np.hypot(cx, cy); a = np.arctan2(cy, cx); r1 = np.random.default_rng(3).random((N, N))[iv.astype(int), iu.astype(int)]
    hexc = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32); C = np.zeros((S, S, 3), np.float32)
    def lay(mask, col): C[mask] = hexc(col)
    if name == 'star_tiles':
        lay(np.ones((S, S), bool), '#d9ccb0'); star = r < .30 + .13 * np.cos(4 * a); lay(np.maximum(abs(cx), abs(cy)) > .43, '#5d2620'); lay(star, '#7b2f28'); lay(r < .17 + .05 * np.cos(4 * a + math.pi), '#d9ccb0'); lay(r < .085, '#3f5f58'); c2 = np.hypot(.5 - abs(cx), .5 - abs(cy)); lay(c2 < .21, '#3f5f58'); lay(c2 < .13, '#c9a24c')
    elif name == 'flower_tiles':
        lay(np.ones((S, S), bool), '#3e6f6b'); pet = r < .25 + .14 * np.abs(np.cos(4 * a)); lay(pet, '#dccfae'); lay(r < .16 + .06 * np.abs(np.cos(4 * a)), '#b9873d'); lay(r < .075, '#6a2b25'); d = abs(cx) + abs(cy); lay(d > .80, '#b9873d'); lay(d > .88, '#dccfae'); lay((d > .72) & (d < .75), '#dccfae')
    else:
        lay(np.ones((S, S), bool), '#cfe0c8'); lay(r < .36 + .06 * np.cos(8 * a), '#e8dcc4'); lay(r < .27 + .10 * np.cos(5 * a), '#c8687a'); lay(r < .15 + .05 * np.cos(5 * a + math.pi), '#e6a3a8'); lay(r < .07, '#d8b24a'); c2 = np.hypot(.5 - abs(cx), .5 - abs(cy)); lay(c2 < .24, '#3f8f6b'); lay(c2 < .13, '#e8dcc4')
    e = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)) * S / N; grout = np.clip((e - 2.5) / 2.5, 0, 1); fbm = noise(S, 6, 7, 6); fine = noise(S, 90, 9, 4); wear = np.clip((fbm - .52) * 3.2, 0, 1) if name != 'glazed_tiles' else 0 * fbm
    C = C * (1 - .10 * (r1[..., None] - .5)); g = C.mean(2, keepdims=True); C = C + ((g * .55 + .28) - C) * wear[..., None] * .5; C *= (.88 + .24 * fine[..., None]); C = C * grout[..., None] + np.array([.30, .27, .23]) * (1 - grout[..., None]); h = grout * .8 + r1 * .1 + fine * .06 - wear * .05
    if name == 'glazed_tiles': h = h + .25 * np.exp(-((r - .3) / .03) ** 2)
    from scipy.ndimage import gaussian_filter; h = gaussian_filter(h, 1.2, mode='wrap'); rough = np.clip(.35 + .4 * wear + .25 * (1 - grout) + .2 * (fine - .5), 0, 1); return np.clip(C, 0, 1), h, normal_from_height(h, 2.2), rough, .55 + .45 * grout
def prepare(tex, paint):
    import made_more
    if tex[5:] in made_more.MADE: C, h, n, r, ao = made_more.MADE[tex[5:]]()
    elif tex.startswith('made:') and tex != 'made:signs': C, h, n, r, ao = made(tex[5:])
    elif tex.startswith('sheet:'):
        b = os.path.join(CITY, 'build/cache/sheets', tex[6:]); q = im(b + '_color.png', 'RGBA'); C, h = q[..., :3], q[..., 3]
        if os.path.exists(b + '_normal.png'): n = im(b + '_normal.png'); o = im(b + '_orm.png'); ao, r = o[..., 0], o[..., 1]
        else: n = np.dstack([np.full(h.shape, .5)] * 2 + [np.ones(h.shape)]); r = np.full(h.shape, .5); ao = np.ones(h.shape)
    else:
        d = os.path.join(SRC, tex); C = im(d + '/color.jpg'); n = im(d + '/normal.jpg'); h = im(d + '/height.jpg', 'L') if os.path.exists(d + '/height.jpg') else np.full(C.shape[:2], .5, np.float32)
        if os.path.exists(d + '/arm.jpg'): o = im(d + '/arm.jpg'); ao, r = o[..., 0], o[..., 1]
        else: r = im(d + '/rough.jpg', 'L'); ao = im(d + '/ao.jpg', 'L') if os.path.exists(d + '/ao.jpg') else np.ones(r.shape)
        lo, hi = np.percentile(r, (1, 99)); r = np.clip((r - lo) / max(hi - lo, .08), 0, 1); lo, hi = np.percentile(h, (.5, 99.5)); h = np.clip((h - lo) / (hi - lo), 0, 1) if hi - lo > .02 else np.full_like(h, .5)
    if paint:
        L = lin(C); m = L.reshape(-1, 3).mean(0); g = L @ np.array([.2126, .7152, .0722]); q = L / m; k = (g / g.mean())[..., None]; C = srgb(np.clip((.75 * k + .25 * q) * .5, 0, 1))
    return np.dstack([C, h]), np.dstack([n[..., 0], n[..., 1], r, ao])
def encode(png, out, size, linear):
    a = Image.open(png); 
    if size != a.size[0]:
        # Shrunk channel by channel: the fourth channel holds height, and the image library would take it for transparency and blacken low places.
        q = png[:-4] + f'_{size}.png'; v = np.asarray(a, np.float32); k = a.size[0] // size; assert k * size == a.size[0]; v = v.reshape(size, k, size, k, -1).mean((1, 3)); a = Image.fromarray((v + .5).astype(np.uint8)); a.save(q, compress_level=1); png = q
    if not linear and np.asarray(a)[..., :3].mean() < 2: raise SystemExit(f'The colour picture {os.path.basename(png)} came out black. Look at its source in city/source/textures.')
    subprocess.run([BASISU, '-uastc', '-uastc_level', '1', '-uastc_rdo_l', '1.2', '-mipmap', '-linear' if linear else '-srgb', '-ktx2', '-file', png, '-output_file', out], check=True, stdout=subprocess.DEVNULL)
def main(sizes=(1024, 2048), only=None):
    os.makedirs(TMP, exist_ok=True); os.makedirs(OUT, exist_ok=True); L = layers(); paint = {}
    for s in surfaces().values(): paint[s['texture']] = bool(s.get('paint'))
    man = os.path.join(OUT, 'layers.json'); old = json.load(open(man)) if os.path.exists(man) else {}; new = {}; todo = []; code = open(__file__).read()
    def src_hash(t):
        fs = [os.path.join(SRC, t, f) for f in ('color.jpg', 'normal.jpg', 'arm.jpg')] if ':' not in t else [os.path.join(CITY, 'build/cache/sheets', t.split(':')[1] + '_color.png')]; return hashlib.sha1((t + str(paint[t]) + (open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'made_more.py')).read() if t[5:] in MORE else code[code.index('def made'):code.index('def main')] if t.startswith('made:') else 'v3')).encode() + b''.join(hashlib.sha1(open(f, 'rb').read()).digest() for f in fs if os.path.exists(f))).hexdigest()[:12]
    def job(t):
        h = src_hash(t); f = t.replace(':', '_'); done = old.get(t, {}).get('hash') == h and all(os.path.exists(f'{OUT}/{f}.{k}.{z}.ktx2') for k in 'cn' for z in sizes); new[t] = dict(layer=L[t], file=f, hash=h)
        if done or (only and t not in only): return
        c, n = prepare(t, paint[t]); p = f'{TMP}/{f}'; Image.fromarray((np.clip(c, 0, 1) * 255 + .5).astype(np.uint8)).save(p + '.c.png', compress_level=1); Image.fromarray((np.clip(n, 0, 1) * 255 + .5).astype(np.uint8)).save(p + '.n.png', compress_level=1)
        for z in sizes:
            if old.get(t, {}).get('hash') == h and all(os.path.exists(f'{OUT}/{f}.{k}.{z}.ktx2') for k in 'cn'): continue        # this size is up to date
            encode(p + '.c.png', f'{OUT}/{f}.c.{z}.ktx2', z, False); encode(p + '.n.png', f'{OUT}/{f}.n.{z}.ktx2', z, True)
        print('encoded', t, flush=True)
    with ThreadPoolExecutor(3) as ex: list(ex.map(job, L))
    json.dump(dict(sorted(new.items(), key=lambda e: (e[1]['layer'], e[0]))), open(man, 'w'), indent=0)       # always in the same order, so an edit does not touch this file
if __name__ == '__main__': main(tuple(int(x) for x in sys.argv[1].split(',')) if len(sys.argv) > 1 else (1024, 2048))
