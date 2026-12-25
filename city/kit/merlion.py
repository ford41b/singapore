"""The Merlion: lion head, fish body, standing on waves. Modelled as a solid field, then turned into a mesh."""
import math, os, hashlib
import numpy as np
from mesh import Builder
from world import colour, CITY
import terrain
H = .025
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
ZS = np.linspace(.6, 6.4, 59); AS = np.linspace(0, 2 * math.pi, 65)
def _skin(f):
    """distance from the middle line to the smooth body, by height and direction (0 = belly, faces -y)"""
    G = np.zeros((len(ZS), len(AS))); rr = np.arange(.5, 1.5, .01); from scipy.ndimage import map_coordinates
    for i, z in enumerate(ZS):
        for j, a in enumerate(AS):
            p = np.column_stack([np.sin(a) * rr, _mid(z) - np.cos(a) * rr, np.full_like(rr, z)]); d = map_coordinates(f.d, ((p - f.lo) / f.h).T, order=1); k = np.argmax(d > 0); G[i, j] = rr[k] if d[k] > 0 else rr[-1]
    return G
def _mid(z): return np.interp(z, [.7, 1.5, 2.4, 3.3, 4.2, 5.0, 5.8, 6.5], [.52, .42, .22, .02, -.08, -.05, 0, .02])
def scales(G, free, r):
    """rows of overlapping scales, each a small curved shell with a rounded lower lip"""
    from scipy.interpolate import RegularGridInterpolator; rad = RegularGridInterpolator((ZS, AS), G, bounds_error=False, fill_value=None); P, N, F = [], [], []; n = 20; rows = 25; hh = .205; L = .40; U = np.linspace(-1, 1, 9); V = np.array([0, .3, .5, .66, .8, .9, .965, 1.0])
    for i in range(rows):
        ztop = 6.05 - i * hh
        for k in range(n):
            a0 = 2 * math.pi * (k + .5 * (i % 2)) / n; w = math.pi / n * 1.06; q = np.array([math.sin(a0), -math.cos(a0)]); m = rad((min(max(ztop - L * .7, ZS[0]), ZS[-1]), a0 % (2 * math.pi))); c = np.array([q[0] * m, _mid(ztop - L * .7) + q[1] * m, ztop - L * .7])
            if not free(c): continue
            u, v = np.meshgrid(U, V); round_ = np.where(v < .42, 1.0, np.sqrt(np.clip(1 - ((v - .42) / .58) ** 2, 0, 1))); a = a0 + u * w * np.maximum(round_, .03); z = ztop - v * L; lift = .004 + .060 * v ** 1.2 + .026 * (1 - (u * round_) ** 2) * np.clip(v * 3, 0, 1) - .012 * np.exp(-((np.abs(u) - .80) / .07) ** 2) * (v > .3); R = rad(np.stack([np.clip(z, ZS[0], ZS[-1]), a % (2 * math.pi)], -1)) + lift
            X = np.stack([np.sin(a) * R, _mid(z) - np.cos(a) * R, z], -1); du, dv = np.gradient(X, axis=1), np.gradient(X, axis=0); nn = np.cross(dv, du); nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9); out = np.stack([np.sin(a), -np.cos(a), np.zeros_like(a)], -1); nn = np.where((nn * out).sum(-1, keepdims=True) < 0, -nn, nn); nn[-1] = nn[-2]; h, wd = v.shape; b0 = sum(len(p) for p in P); idx = b0 + np.arange(h * wd).reshape(h, wd); quad = [idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]]; P.append(X.reshape(-1, 3)); N.append(nn.reshape(-1, 3)); F += [np.stack([quad[0], quad[1], quad[2]], -1).reshape(-1, 3), np.stack([quad[0], quad[2], quad[3]], -1).reshape(-1, 3)]
            # the lip: from the edge back to the body
            rim = np.concatenate([X[2:, 0], X[-1, 1:-1], X[2:, -1][::-1]]); rn = np.concatenate([out[2:, 0], out[-1, 1:-1], out[2:, -1][::-1]]); back = rim - rn * .075; side = rim - rim.mean(0); side -= rn * (side * rn).sum(1, keepdims=True); side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9); b0 = sum(len(p) for p in P); m2 = len(rim); P += [rim, back]; N += [side, side]; t = np.arange(m2 - 1); F += [np.stack([b0 + t, b0 + m2 + t, b0 + m2 + t + 1], -1), np.stack([b0 + t, b0 + m2 + t + 1, b0 + t + 1], -1)]
    P, N, F = np.vstack(P), np.vstack(N), np.vstack(F); g = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); ok = np.linalg.norm(g, axis=1) > 1e-9; F, g = F[ok], g[ok]; turn = (g * N[F].mean(1)).sum(1) < 0; F[turn] = F[turn][:, ::-1]; return P, N, F
def sculpt():
    """faces -y, stands on z = 0"""
    f = Field((-2.3, -2.5, -.1), (2.3, 3.7, 8.75), H); r = np.random.default_rng(5)
    # body: a fish standing upright, belly forward, tail curling up behind
    C = [(0, .52, .7), (0, .42, 1.5), (0, .22, 2.4), (0, .02, 3.3), (0, -.08, 4.2), (0, -.05, 5.0), (0, .0, 5.8), (0, .02, 6.5)]; R = [.90, 1.03, 1.14, 1.17, 1.09, .96, .87, .84]; f.path(C, R, .35); f.skin = _skin(f)
    T = [(0, .80, .72), (0, 1.55, .62), (0, 2.12, .92), (0, 2.38, 1.50), (0, 2.34, 2.15), (0, 2.10, 2.72)]; f.path(T, [.78, .62, .50, .38, .28, .20], .18)       # the tail leaves the body low down and curls up behind it
    for q in range(9):                                                     # ridges across the tail
        t = 1.0 + q * .42; j = min(int(t), 4); c = np.array(T[j]) * (1 - t + j) + np.array(T[j + 1]) * (t - j); w = np.interp(t, range(6), [.78, .62, .50, .38, .28, .20]); d = np.array(T[j + 1]) - np.array(T[j]); d = d / np.linalg.norm(d); side = np.array([0, -d[2], d[1]])
        A = [c + np.array([math.sin(a), 0, 0]) * w * .97 + side * -math.cos(a) * w * .97 for a in np.linspace(-2.2, 2.2, 9)]; f.path(A, [.02, .035, .045, .05, .05, .05, .045, .035, .02], .03)
    for sx in (-1, 1):                                                     # tail fin
        for i, (a, l) in enumerate(((.10, 1.35), (.34, 1.50), (.60, 1.48), (.88, 1.30), (1.18, 1.05))): u = np.array([sx * math.sin(a), .10 - .10 * math.cos(a), math.cos(a)]); o = np.array([.02 * sx, 2.10, 2.66]); f.path([o, o + u * l * .5 + [0, .05, 0], o + u * l * .85 + [0, .16, 0], o + u * l + [sx * .05, .30, -.03]], [.14, .13, .085, .02], .055)
    # waves at the foot
    for tier, (rr, m, h, w, z0) in enumerate(((1.42, 9, 1.05, .20, .10), (1.72, 11, .74, .19, .04), (1.98, 14, .46, .17, 0))):       # three rings of rolling waves, each crest curling over the next
        for k in range(m):
            a0 = 2 * math.pi * (k + .37 * tier) / m; span = 2 * math.pi / m * 1.25; hh = h * (1 + .13 * math.sin(k * 2.3 + tier)); at = lambda s, z, push=0: np.array([math.sin(a0 + span * s) * (rr + push), .74 - math.cos(a0 + span * s) * (rr + push) * 1.13, z0 + z])
            P = [at(0, 0), at(.22, hh * .16), at(.44, hh * .42), at(.62, hh * .74), at(.80, hh * .97, .03), at(.98, hh * 1.0, .07), at(1.10, hh * .86, .10), at(1.09, hh * .69, .11), at(.98, hh * .64, .10), at(.93, hh * .73, .09)]; f.path(P, [w, w * 1.05, w * 1.0, w * .86, w * .68, w * .52, w * .40, w * .30, w * .22, w * .13], .025)
            f.path([at(.1, -.02), at(.55, hh * .30), at(.86, hh * .52)], [w, w * 1.1, w * .7], .08)
    f.ball((0, .74, .0), (1.62, 1.86, .62), .12)
    # head: the skull carries the mane; the face is built in its own frame q( x, y, z ), a third larger and in front of it
    hc = np.array([0, -.12, 7.18]); f.ball(hc, (.80, .86, .84), .2); fc = hc + [0, -.20, -.06]; fs = 1.30; q = lambda x, y, z: fc + np.array([x, y, z], float) * fs
    ball = lambda c, r, k=.05, cut=False: f.ball(q(*c), np.array(r, float) * fs, k, cut); path = lambda P, R, k=.05, cut=False: f.path([q(*c) for c in P], [r * fs for r in R], k, cut)
    ball((0, -.42, .20), (.60, .52, .46), .15); ball((0, -.62, -.10), (.56, .46, .42), .15)                                          # forehead, middle of the face
    ball((0, -.92, -.04), (.40, .50, .30), .10); path([(0, -.62, .42), (0, -.98, .24), (0, -1.26, .14)], [.20, .17, .165], .07); ball((0, -1.30, -.02), (.31, .17, .20), .06)       # muzzle, straight bridge, blunt end
    ball((0, -1.44, .10), (.21, .085, .105), .025); ball((0, -1.50, -.04), (.018, .06, .10), .02, True)                              # broad nose and the groove below it
    for sx in (-1, 1):
        ball((sx * .20, -1.24, -.14), (.235, .28, .17), .04); ball((sx * .105, -1.51, .075), (.055, .05, .04), .015, True)            # upper lips, nostrils
        for w in range(3): ball((sx * (.20 + .07 * w), -1.47 + .055 * w, -.10 - .035 * (w % 2)), (.012, .03, .012), .01, True)        # whisker pits
        path([(sx * .07, -.98, .40), (sx * .28, -.90, .50), (sx * .50, -.66, .42), (sx * .60, -.46, .24)], [.10, .135, .10, .05], .035)   # brow
        ball((sx * .29, -.99, .245), (.20, .15, .125), .025, True); ball((sx * .285, -.845, .255), .125, .008); ball((sx * .275, -.968, .262), .036, .006, True)     # deep socket, eyeball, pupil
        path([(sx * .11, -1.02, .19), (sx * .30, -.99, .125), (sx * .49, -.78, .20)], [.035, .05, .03], .02); path([(sx * .12, -1.0, .31), (sx * .30, -.985, .385), (sx * .48, -.80, .30)], [.03, .045, .03], .02)      # lids
        ball((sx * .50, -.62, -.06), (.24, .34, .27), .10); path([(sx * .34, -1.06, .06), (sx * .50, -.86, -.14), (sx * .47, -.70, -.36), (sx * .36, -.78, -.60)], [.05, .085, .12, .10], .08)     # cheek, fold beside the mouth
        path([(sx * .60, .02, .60), (sx * .74, -.04, .84)], [.20, .10], .06); ball((sx * .72, -.17, .72), (.09, .09, .14), .03, True)                              # ears
    # the open mouth
    ball((0, -.74, -.66), (.40, .46, .17), .07); ball((0, -1.10, -.70), (.29, .22, .125), .05); path([(-.27, -.92, -.60), (-.21, -1.18, -.60), (0, -1.30, -.60), (.21, -1.18, -.60), (.27, -.92, -.60)], [.05] * 5, .03)    # lower jaw and lip
    ball((0, -1.06, -.40), (.30, .52, .225), .025, True); f.cone(q(0, -.45, -.40), q(0, -1.05, -.40), .22 * fs, .17 * fs, .02, True)
    ball((0, -.94, -.585), (.17, .30, .055), .03)                                                                                    # tongue
    for sx in (-1, 1): f.cone(q(sx * .20, -1.33, -.22), q(sx * .19, -1.34, -.41), .058, .012, .012); f.cone(q(sx * .185, -1.20, -.62), q(sx * .185, -1.23, -.43), .052, .010, .012)
    for x in (-.12, -.06, 0, .06, .12): f.cone(q(x, -1.43 + abs(x) * .3, -.21), q(x, -1.43 + abs(x) * .3, -.285), .036, .024, .008); f.cone(q(x, -1.29 + abs(x) * .4, -.60), q(x, -1.29 + abs(x) * .4, -.535), .032, .02, .008)
    for x, l in ((-.12, .24), (0, .34), (.12, .24)): path([(x, -1.18 + abs(x), -.80), (x * 1.1, -1.17, -.80 - l * .6), (x * .8, -1.02, -.80 - l)], [.085, .06, .02], .03)       # beard
    # mane: layered flame-like locks all round, open only for the face
    for ring, (z0, R0, gap, L, w) in enumerate(((8.08, .42, 50, .62, .09), (7.92, .70, 60, .76, .105), (7.66, .90, 62, .86, .12), (7.38, 1.02, 60, .92, .13), (7.08, 1.07, 57, .96, .135), (6.78, 1.09, 53, .98, .135), (6.48, 1.08, 44, .96, .135), (6.18, 1.04, 27, .90, .135), (5.90, 1.00, 6, .76, .12))):
        m = max(9, round(2 * math.pi * R0 / .215))
        for k in range(m):
            th = 360 * (k + .5 * (ring % 2)) / m + r.normal(0, 2.5); th = (th + 180) % 360 - 180
            if abs(th) < gap: continue
            c, sn = math.cos(math.radians(th)), math.sin(math.radians(th)); out = np.array([sn, -c, 0]); back = np.array([np.sign(sn) * c * -.0 + sn * .1, .8 * abs(sn) + .1, 0]) * (1 if abs(th) > 12 else .1); top = np.clip((z0 - 7.2) / .8, 0, 1); root = np.array([sn * R0 * .93, .02 - c * R0 * .93, z0]); j = r.normal(0, .08, 3); lock(f, root, out * (.95 + .2 * top) + [0, 0, .55 * top + .05] + back * .5 + j, out * .22 + back * .55 + [0, 0, -1.0] + j, L * r.uniform(1.05, 1.4), w * r.uniform(.74, .92), k=.012); tip = np.array([0, 0, 0])
    for sx in (-1, 1):                                                     # the ruff: a row of locks that frames the face from the ear to the chin
        for k in range(9): u = k / 8; an = math.radians(38 - 118 * u); lock(f, hc + [sx * (.56 + .20 * math.cos(an)), -.40 - .10 * math.sin(math.pi * u), .02 + .84 * math.sin(an)], (sx * (.75 + .3 * math.cos(an)), -.55, .30 * math.sin(an) + .15), (sx * .45, .55, -.75), .74 + .16 * math.sin(math.pi * u), .105, k=.02)
    for row, (y, z, m) in enumerate(((-.62, .74, 9), (-.40, .92, 9), (-.12, .98, 9))):     # forelock: swept up and back from the forehead
        for k in range(m): x = (k - (m - 1) / 2) * .17; lock(f, hc + [x, y + .035 * abs(k - 4), z - .035 * abs(k - 4)], (x * .9, -.45, .95), (x * 2.4, .9, .25), .66 + .06 * row, .10, k=.018)
    for sx in (-1, 1):                                                     # breast fins
        for i in range(5): a = -.35 + i * .26; f.path([(sx * .98, -.05, 4.35 - .1 * i), (sx * 1.22, .22 + .05 * i, 4.35 + math.sin(a) * .4 - .12 * i), (sx * 1.34, .52 + .06 * i, 4.35 + math.sin(a) * .95 - .16 * i)], [.11, .085, .025], .05)
    return f
def mesh():
    c = os.path.join(CITY, 'build/cache', 'merlion.' + hashlib.sha1(open(__file__, 'rb').read()).hexdigest()[:10] + '.npz')
    if os.path.exists(c): d = np.load(c); return [d[k] for k in ('P', 'F', 'SP', 'SN', 'SF', 'dirt')]
    from skimage.measure import marching_cubes; from scipy.ndimage import gaussian_filter; import fast_simplification
    f = sculpt(); d = gaussian_filter(np.pad(f.d, 1, constant_values=9), .55); P, F, _, _ = marching_cubes(np.minimum(d, 1), 0.0, step_size=1); P = (P - 1) * H + f.lo; big = 1 + .17 * np.clip((P[:, 2] - 5.3) / 1.3, 0, 1) ** 2 * (3 - 2 * np.clip((P[:, 2] - 5.3) / 1.3, 0, 1)); P[:, :2] = (P[:, :2] - [0, -.05]) * big[:, None] + [0, -.05]; P, F = fast_simplification.simplify(P.astype(np.float32), F.astype(np.int32), target_count=64000); F = F[:, ::1]; os.makedirs(os.path.dirname(c), exist_ok=True); 
    from scipy.ndimage import map_coordinates; SP, SN, SF = scales(f.skin, lambda q: map_coordinates(f.d, ((q * [1.06, 1.06, 1] - f.lo) / f.h)[:, None], order=1)[0] > -.05, np.random.default_rng(3)); 
    # dirt settles where the surface is hollow: share of solid stone within some 10 cm of each point
    solid = np.pad((f.d < 0).astype(np.float32), 1); w = 1 + .17 * np.clip((P[:, 2] - 5.3) / 1.3, 0, 1) ** 2 * (3 - 2 * np.clip((P[:, 2] - 5.3) / 1.3, 0, 1)); Q = P.astype(float).copy(); Q[:, :2] = (Q[:, :2] - [0, -.05]) / w[:, None] + [0, -.05]; at = ((Q - f.lo) / H + 1).T; hollow = lambda s: map_coordinates(gaussian_filter(solid, s), at, order=1); dirt = np.clip((hollow(3.0) - .50) / .22, 0, 1) * .6 + np.clip((hollow(7.0) - .50) / .25, 0, 1) * .6
    np.savez(c, P=P, F=F, SP=SP, SN=SN, SF=SF, dirt=np.clip(dirt, 0, 1)); return P, F, SP, SN, SF, np.clip(dirt, 0, 1)
def build(o, ctx=None):
    b = Builder(o['id'], 12.0); P, F, SP, SN, SF, dirt = mesh(); P = P.astype(float); n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); vol = (P[F[:, 0]] * n).sum()
    if vol < 0: F = F[:, ::-1]; n = -n
    N = np.zeros_like(P); [np.add.at(N, F[:, k], n) for k in range(3)]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); a = np.arctan2(P[:, 0], P[:, 1]); s = o.get('scale', 1.0); x, y = o['at']; z = o.get('ground', float(terrain.height(x, y))); col = np.array(colour(o.get('colour'), '#ece9e1'))
    with b.at(x, y, z, rz=180 - o.get('heading', 0)):
        b.add(P * s, N, np.column_stack([a * 1.1, P[:, 2]]), F, light='vert', mat='smooth plaster', tint=col * (1 - dirt[:, None] * o.get('stain', .62) * np.array([.80, .86, 1.0])), grime=.35, streak=.45, uvoff=False, base=-100)
        b.add(SP * s, SN, np.column_stack([np.arctan2(SP[:, 0], SP[:, 1]) * 1.1, SP[:, 2]]), SF, light='vert', mat='smooth plaster', tint=col, grime=.35, streak=.45, uvoff=False, base=-100, detail=1)
        if o.get('fountain', True): _jet(b, np.array([0, -1.55, 6.60]) * s, o.get('reach', 9.0), z)
    if o.get('floodlights'):
        for X, Y, k in o.get('floodlights_at') or [[x + 4.2 * math.cos(t), y + 4.2 * math.sin(t), .3] for t in np.linspace(0, 2 * math.pi, 5)[:-1]]: _flood(b, X, Y, float(terrain.height(X, Y)) + .01, math.degrees(math.atan2(y - Y, x - X)), colour(o['floodlights'], 'cool white'), o.get('floodlight_strength', 1.0) * k)
    with b.at(x, y, z, rz=180 - o.get('heading', 0)): W = b.world([(2.15 * s * math.sin(t), s * (.74 - 2.4 * math.cos(t)), 0) for t in np.linspace(0, 2 * math.pi, 13)[:-1]])
    b.colliders.append(('poly', [(float(q[0]), float(q[1])) for q in W], z - 1, z + 8 * s)); return b
def _flood(b, x, y, z, to, tint, glow):
    import props
    with b.at(x, y, z, rz=to - 90): props.uplight(b, 0, 0, 0, tint, glow, (.5, .36), 42)
def _jet(b, p, reach, ground):
    """the water jet is drawn moving by the viewer (city/runtime/life.js); here only where it leaves the mouth, how fast, and where it lands"""
    up = .55; T = (up + math.sqrt(up * up + 2 * 9.8 * (p[2] + ground))) / 9.8; a, c = b.world([p, p + np.array([0, -1.0, 0])]); d = c - a; b.extra = dict(jets=[[round(float(v), 3) for v in (*a, d[0] * reach / T, d[1] * reach / T, up, T, .085)]])
