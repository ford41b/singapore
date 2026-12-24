"""What is at this pixel? Works on the built geometry, so it needs no browser.
   python tools/py/pick.py --eye x,y,z --look x,y,z [--fov 62] [--size 1280x720] px,py [px,py ...]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
def rays(eye, look, fov, W, H, pts):
    e = np.array(eye, float); f = np.array(look, float) - e; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); t = math.tan(math.radians(fov) / 2)
    return e, [f + r * ((2 * (x + .5) / W - 1) * t * W / H) + u * ((1 - 2 * (y + .5) / H) * t) for x, y in pts]
def hit(e, d, A, B, C, best=1e9, both=False):
    p = np.cross(d, C); det = np.einsum('ij,ij->i', B, p); ok = np.abs(det) > 1e-12 if both else det > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0); s = e - A; u = np.einsum('ij,ij->i', s, p) * inv; q = np.cross(s, B); v = q @ d * inv; t = np.einsum('ij,ij->i', C, q) * inv
    ok &= (u >= 0) & (v >= 0) & (u + v <= 1) & (t > .02) & (t < best)
    if not ok.any(): return None
    i = np.where(ok)[0][np.argmin(t[ok])]; return t[i], i
def main():
    import worldio, compile as c; from world import surfaces
    a = sys.argv[1:]; opt = {}; pts = []
    while a:
        if a[0].startswith('--'): opt[a[0][2:]] = a[1]; a = a[2:]
        else: pts.append([float(v) for v in a[0].split(',')]); a = a[1:]
    v3 = lambda s: [float(x) for x in s.split(',')]; W, H = map(int, opt.get('size', '1280x720').split('x')); e, ds = rays(v3(opt['eye']), v3(opt['look']), float(opt.get('fov', 62)), W, H, pts); names = list(surfaces()); found = [[] for _ in pts]
    for d in worldio.districts():
        obs = [o for o in worldio.read(d)['objects'] if not o.get('hidden')]
        for r in c.build_all(obs):
            g = r['geo']
            if g is None: continue
            lo, hi = g['P'].min(0), g['P'].max(0)
            for k, dr in enumerate(ds):
                with np.errstate(divide='ignore', invalid='ignore'): t0 = (lo - e) / dr; t1 = (hi - e) / dr
                if np.nanmax(np.minimum(t0, t1)) > np.nanmin(np.maximum(t0, t1)): continue
                P = g['P'].astype(float); F = g['F']; q = hit(e, dr, P[F[:, 0]], P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
                if q: i = F[q[1], 0]; found[k].append((round(float(q[0]), 2), r['id'], names[g['M'][i]], 'colour', [round(float(x), 2) for x in g['T'][i]], 'normal', [round(float(x), 2) for x in g['N'][i]], 'at', [round(float(x), 2) for x in e + dr * q[0]], 'sheet' if g['C'][i] >= 0 else 'vertex', 'detail', int(g['D'][i])))
    for p, f in zip(pts, found): print(p, *sorted(f, key=lambda x: x[0])[:int(opt.get('n', 3))], sep='\n   ')
if __name__ == '__main__': main()
