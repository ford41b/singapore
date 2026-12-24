"""The Merlion: lion head, fish body, standing on waves. Modelled as a solid field, then turned into a mesh."""
import math, os, hashlib
import numpy as np
from mesh import Builder
from world import colour, CITY
import terrain
H = .03
class Field:
    def __init__(self, lo, hi, h): self.h = h; self.lo = np.array(lo, float); self.n = np.ceil((np.array(hi) - lo) / h).astype(int) + 1; self.d = np.full(self.n, 9.0, np.float32)
    def sub(self, c, r):
        a = np.clip(np.floor((np.min(np.atleast_2d(c), 0) - r - self.lo) / self.h).astype(int), 0, self.n - 1); b = np.clip(np.ceil((np.max(np.atleast_2d(c), 0) + r - self.lo) / self.h).astype(int) + 1, 1, self.n); s = tuple(slice(i, j) for i, j in zip(a, b)); g = np.meshgrid(*[(np.arange(i, j) * self.h + l).astype(np.float32) for i, j, l in zip(a, b, self.lo)], indexing='ij'); return s, g
    def join(self, s, v, k=0.0, cut=False):
        d = self.d[s]
        if cut: v = -v; q = np.clip(.5 - .5 * (d - v) / max(k, 1e-6), 0, 1); self.d[s] = d * (1 - q) + v * q + k * q * (1 - q)
        elif k <= 0: self.d[s] = np.minimum(d, v)
        else: q = np.clip(.5 + .5 * (d - v) / k, 0, 1); self.d[s] = d * (1 - q) + v * q - k * q * (1 - q)
    def ball(self, c, r, k=.05, cut=False, m=.35):
        r = np.broadcast_to(np.array(r, float), 3); s, (x, y, z) = self.sub(c, r.max() + m); q = np.sqrt(((x - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2); self.join(s, (q - 1) * r.min() if r.max() / r.min() < 1.01 else q * (q - 1) / np.maximum(np.sqrt(((x - c[0]) / r[0] ** 2) ** 2 + ((y - c[1]) / r[1] ** 2) ** 2 + ((z - c[2]) / r[2] ** 2) ** 2), 1e-5), k, cut)
    def cone(self, a, b, ra, rb, k=.05, cut=False, m=.3):
        a, b = np.array(a, float), np.array(b, float); s, (x, y, z) = self.sub([a, b], max(ra, rb) + m); d = b - a; L = d @ d; t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1] + (z - a[2]) * d[2]) / L, 0, 1); self.join(s, np.sqrt((x - a[0] - d[0] * t) ** 2 + (y - a[1] - d[1] * t) ** 2 + (z - a[2] - d[2] * t) ** 2) - (ra + (rb - ra) * t), k, cut)
    def path(self, P, R, k=.05, cut=False): [self.cone(P[i], P[i + 1], R[i], R[i + 1], k, cut) for i in range(len(P) - 1)]
def lock(f, root, d0, d1, L, w, k=.03, curl=.5, up=(0, 0, 1)):
    """one curved lock of mane"""
    p = np.array(root, float); d0, d1 = np.array(d0, float), np.array(d1, float); d0 /= np.linalg.norm(d0); d1 /= np.linalg.norm(d1); n = 6; P, R = [p], [w]
    for i in range(n): t = (i + 1) / n; d = d0 * (1 - t) + d1 * t; d /= np.linalg.norm(d); p = p + d * L / n; P.append(p); R.append(w * (1 - t) ** .6 * (1 + .25 * math.sin(math.pi * t)) + .018)
    f.path(P, R, k)
def sculpt():
    """faces -y, stands on z = 0"""
    f = Field((-2.0, -2.5, -.1), (2.0, 2.3, 8.75), H); r = np.random.default_rng(5)
    # body: a fish standing upright, belly forward, tail curling up behind
    C = [(0, .30, .7), (0, .34, 1.5), (0, .22, 2.4), (0, .05, 3.3), (0, -.05, 4.2), (0, -.04, 5.0), (0, .0, 5.8), (0, .02, 6.5)]; R = [1.02, 1.08, 1.15, 1.16, 1.09, .98, .90, .86]; f.path(C, R, .35)
    T = [(0, .7, .75), (0, 1.35, .72), (0, 1.72, 1.25), (0, 1.72, 2.0), (0, 1.55, 2.65)]; f.path(T, [.75, .60, .44, .32, .22], .22)
    for sx in (-1, 1):                                                     # tail fin
        for i, (a, l) in enumerate(((.15, 1.05), (.42, 1.15), (.72, 1.05), (1.0, .85))): f.path([(0.02 * sx, 1.55, 2.6), (sx * math.sin(a) * l * .5, 1.5 + .04 * i, 2.6 + math.cos(a) * l * .55), (sx * math.sin(a) * l, 1.38 + .05 * i, 2.6 + math.cos(a) * l * .95)], [.13, .12, .03], .06)
    s, (x, y, z) = f.sub([(-1.6, -1.6, 1.1), (1.6, 2.1, 6.3)], 0)          # overlapping scales
    cy = np.interp(z, [c[2] for c in C], [c[1] for c in C]); a = np.arctan2(x, -(y - cy)); hh, per = .235, 2 * math.pi / 22; q = z / hh; i = np.floor(q); lift = np.full(z.shape, -.035, np.float32); open_ = np.ones(z.shape, bool)
    for k in (2, 1, 0):                                                    # upper rows lie over lower ones
        row = i + k; du = a / per + .5 * (row % 2); du = du - np.floor(du) - .5; dz = (row + .35) - q; r2 = np.sqrt((du / .56) ** 2 + (np.clip(dz, 0, None) / 1.75) ** 2); hit = open_ & (r2 < 1) & (dz > -.4); t = np.clip(dz / 1.75, 0, 1); lift[hit] = (.012 + .075 * t * (1 - .35 * (du / .56) ** 2))[hit]; open_ &= ~hit
    edge = np.clip((z - 1.0) / .4, 0, 1) * np.clip((6.2 - z) / .4, 0, 1); f.d[s] -= lift * edge
    # waves at the foot
    for k in range(15):
        an = 2 * math.pi * k / 15 + .1; rr = 1.42 + .10 * math.sin(k * 2.4); p = np.array([math.cos(an) * rr, .35 + math.sin(an) * rr * .98, 0]); t = np.array([-math.sin(an), math.cos(an), 0]); o = np.array([math.cos(an), math.sin(an), 0]); h = 1.05 + .35 * math.sin(k * 1.9 + 1); f.path([p - o * .1, p + o * .12 + [0, 0, h * .45], p + t * .12 + [0, 0, h * .82], p + t * .34 + o * .08 + [0, 0, h], p + t * .50 + o * .16 + [0, 0, h * .88], p + t * .46 + o * .2 + [0, 0, h * .74]], [.34, .28, .21, .15, .11, .05], .07)
    f.ball((0, .38, .05), (1.5, 1.45, .75), .15)
    # head
    hc = np.array([0, -.12, 7.18]); f.ball(hc, (.80, .86, .84), .2); f.ball(hc + [0, -.45, .22], (.60, .55, .46), .15)                  # skull, brow mass
    f.ball(hc + [0, -.98, -.06], (.42, .52, .30), .12); f.ball(hc + [0, -1.38, .02], (.30, .16, .19), .07)                              # muzzle, nose pad
    f.ball(hc + [0, -1.50, .10], (.17, .10, .10), .04)
    for sx in (-1, 1):
        f.ball(hc + [sx * .21, -1.26, -.16], (.23, .27, .18), .05); f.ball(hc + [sx * .10, -1.545, .07], (.045, .05, .045), .02, cut=True)        # lips, nostrils
        f.path([hc + [sx * .10, -.92, .47], hc + [sx * .32, -.84, .52], hc + [sx * .55, -.62, .42]], [.12, .16, .09], .04); f.ball(hc + [sx * .31, -.93, .30], (.17, .10, .115), .03, cut=True); f.ball(hc + [sx * .31, -.84, .30], .125, .01); f.path([hc + [sx * .15, -.98, .20], hc + [sx * .33, -.99, .17], hc + [sx * .48, -.84, .22]], [.035, .045, .03], .03)   # brow, eye, lower lid
        f.ball(hc + [sx * .54, -.62, -.10], (.24, .32, .28), .12); f.path([hc + [sx * .62, -.12, .72], hc + [sx * .74, -.16, .98]], [.20, .10], .06); f.ball(hc + [sx * .72, -.28, .86], (.09, .08, .13), .03, cut=True)       # cheeks, ears
    f.ball(hc + [0, -.80, -.62], (.38, .46, .17), .07); f.ball(hc + [0, -1.12, -.64], (.27, .20, .12), .05)                             # lower jaw
    f.ball(hc + [0, -1.10, -.38], (.29, .48, .20), .03, cut=True); f.cone(hc + [0, -.5, -.38], hc + [0, -1.05, -.38], .19, .15, .02, cut=True)
    f.ball(hc + [0, -.96, -.53], (.17, .27, .055), .03)                                                                                # tongue
    for sx in (-1, 1): f.cone(hc + [sx * .19, -1.33, -.22], hc + [sx * .18, -1.34, -.36], .045, .012, .015); f.cone(hc + [sx * .17, -1.20, -.58], hc + [sx * .17, -1.23, -.42], .04, .01, .015)
    for x in (-.10, -.035, .035, .10): f.cone(hc + [x, -1.42, -.24], hc + [x, -1.42, -.30], .03, .018, .01)
    f.path([hc + [0, -1.24, -.74], hc + [0, -1.26, -.92], hc + [0, -1.14, -1.10]], [.13, .11, .04], .06)                                 # chin tuft
    # mane: layered flame-like locks all round, open only for the face
    for ring, (z0, R0, gap, L, w) in enumerate(((8.02, .40, 40, .55, .085), (7.86, .66, 62, .66, .10), (7.62, .84, 60, .74, .115), (7.34, .95, 56, .80, .125), (7.04, 1.00, 50, .84, .13), (6.74, 1.02, 40, .86, .13), (6.46, 1.03, 14, .88, .13), (6.18, 1.04, 0, .86, .13), (5.90, 1.05, 0, .72, .12))):
        m = max(9, round(2 * math.pi * R0 / .27))
        for k in range(m):
            th = 360 * (k + .5 * (ring % 2)) / m + r.normal(0, 2.5); th = (th + 180) % 360 - 180
            if abs(th) < gap: continue
            c, sn = math.cos(math.radians(th)), math.sin(math.radians(th)); out = np.array([sn, -c, 0]); back = np.array([np.sign(sn) * c * -.0 + sn * .1, .8 * abs(sn) + .1, 0]) * (1 if abs(th) > 12 else .1); top = np.clip((z0 - 7.2) / .8, 0, 1); root = np.array([sn * R0 * .93, .02 - c * R0 * .93, z0]); j = r.normal(0, .08, 3); lock(f, root, out * (.95 + .2 * top) + [0, 0, .55 * top + .05] + back * .5 + j, out * .22 + back * .55 + [0, 0, -1.0] + j, L * r.uniform(.88, 1.12), w * r.uniform(.9, 1.1), k=.022); tip = np.array([0, 0, 0])
    for k in range(9): x = (k - 4) * .15; lock(f, hc + [x, -.56 + .03 * abs(k - 4), .70 - .02 * abs(k - 4)], (x * .8, -.45, .9), (x * 1.8, .8, .75), .55, .088, k=.02)
    for sx in (-1, 1):                                                     # breast fins
        for i in range(5): a = -.35 + i * .26; f.path([(sx * .98, -.05, 4.35 - .1 * i), (sx * 1.22, .22 + .05 * i, 4.35 + math.sin(a) * .4 - .12 * i), (sx * 1.34, .52 + .06 * i, 4.35 + math.sin(a) * .95 - .16 * i)], [.11, .085, .025], .05)
    return f
def mesh():
    c = os.path.join(CITY, 'build/cache', 'merlion.' + hashlib.sha1(open(__file__, 'rb').read()).hexdigest()[:10] + '.npz')
    if os.path.exists(c): d = np.load(c); return d['P'], d['F']
    from skimage.measure import marching_cubes; from scipy.ndimage import gaussian_filter; import fast_simplification
    f = sculpt(); d = gaussian_filter(np.pad(f.d, 1, constant_values=9), .6); P, F, _, _ = marching_cubes(np.minimum(d, 1), 0.0, step_size=1); P = (P - 1) * H + f.lo; P, F = fast_simplification.simplify(P.astype(np.float32), F.astype(np.int32), target_count=64000); F = F[:, ::1]; os.makedirs(os.path.dirname(c), exist_ok=True); np.savez(c, P=P, F=F); return P, F
def build(o, ctx=None):
    b = Builder(o['id'], 12.0); P, F = mesh(); P = P.astype(float); n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); vol = (P[F[:, 0]] * n).sum()
    if vol < 0: F = F[:, ::-1]; n = -n
    N = np.zeros_like(P); [np.add.at(N, F[:, k], n) for k in range(3)]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); a = np.arctan2(P[:, 0], P[:, 1]); s = o.get('scale', 1.0); x, y = o['at']; z = o.get('ground', float(terrain.height(x, y))); col = np.array(colour(o.get('colour'), '#ece9e1'))
    with b.at(x, y, z, rz=180 - o.get('heading', 0)):
        b.add(P * s, N, np.column_stack([a * 1.1, P[:, 2]]), F, light='vert', mat='smooth plaster', tint=col, grime=.35, streak=.45, uvoff=False, base=-100)
        if o.get('fountain', True): _jet(b, np.array([0, -1.25, 6.85]) * s, o.get('reach', 9.0), z)
    if o.get('floodlights'):
        for a, rr, k in ((-38, 4.6, 1.0), (38, 4.6, 1.0), (118, 4.2, .6), (-118, 4.2, .6)): t = math.radians(a + 180 - o.get('heading', 0) - 90); X, Y = x + rr * math.cos(t), y + rr * math.sin(t); _flood(b, X, Y, z, math.degrees(math.atan2(y - Y, x - X)), colour(o['floodlights'], 'cool white'), o.get('floodlight_strength', 1.0) * k)
    b.colliders.append(('poly', [(x + 1.8 * math.cos(t), y + 1.8 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 9)[:-1]], z - 1, z + 8)); return b
def _flood(b, x, y, z, to, tint, glow):
    import props
    with b.at(x, y, z, rz=to - 90): props.uplight(b, 0, 0, 0, tint, glow, (.5, .36), 42)
def _jet(b, p, reach, ground):
    """the water jet: a bundle of streams that breaks up as it falls"""
    v = 5.6; T = (math.sqrt(2 * 9.8 * (p[2] + ground))) / 9.8; r = np.random.default_rng(3)
    for i in range(22):
        s = r.normal(0, 1, 3) * [.10, .10, .05]; vy = -reach / T * r.uniform(.93, 1.05); t = np.linspace(0, T * 1.02, 16)[:, None]; off = np.array([s[0] * .5, 0, s[2]]); q = p + off + np.column_stack([s[0] * 2.2 * t[:, 0], vy * t[:, 0], .35 * t[:, 0] - 4.9 * t[:, 0] ** 2]); b.tube(q, np.linspace(.028, .012, 16) * r.uniform(.7, 1.3), 5, mat='water jet', tint=(.86, .92, .95), base=-100, uvoff=False)
