"""Geometry builder used by every generator in the kit.

A Builder collects polygons in metres (x east, y north, z up) together with everything the
renderer and the light baker need for each vertex:

  mat     material name from city/world/materials
  tint    paint colour multiplied into the material (sRGB 0..1)
  detail  0 always drawn, 1 dropped past ~160 m, 2 past ~75 m, 3 past ~32 m
  grime   extra local dirt 0..1          streak  rain streaking 0..1
  light   'map'  -> gets its own lightmap patch (large flat faces)
          'vert' -> light is stored per vertex (small parts)
"""
import math, zlib, contextlib
import numpy as np
import mapbox_earcut as earcut
from shapely.geometry import Polygon

GLOWS = {'lamp', 'street lamp', 'neon', 'floodlight', 'lit sign 0', 'lit sign 1', 'lit sign 2', 'lit sign 3'}
MAP_MIN = 0.42            # faces whose smaller side is above this get lightmap texels
UP = np.array([0., 0., 1.])

def seed_of(text): return zlib.crc32(text.encode()) & 0xffffffff
def rng_of(*parts): return np.random.default_rng(seed_of('|'.join(map(str, parts))))
def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v); return v / n if n > 1e-12 else v

def translate(x, y, z): m = np.eye(4); m[:3, 3] = (x, y, z); return m
def rotate(axis, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a); m = np.eye(4)
    i, j = {'x': (1, 2), 'y': (2, 0), 'z': (0, 1)}[axis]
    m[i, i] = c; m[j, j] = c; m[i, j] = -s; m[j, i] = s; return m
def scale(x, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z; return np.diag([x, y, z, 1.])
def frame(origin, xdir, zdir=(0, 0, 1)):
    """local x along xdir, z up, y = z cross x"""
    x = unit(xdir); z = unit(zdir); y = np.cross(z, x); m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, origin; return m

# --- chamfered box topology: vertex id = corner*3 + axis -------------------------------------
_SG = np.array([[(c & 1) * 2 - 1, ((c >> 1) & 1) * 2 - 1, ((c >> 2) & 1) * 2 - 1] for c in range(8)], float)
def _box_topology():
    faces, edges, corners = [], [], []
    def orient(tri_idx, pos, out):
        a, b, c = (pos[i] for i in tri_idx[:3])
        return tri_idx if np.dot(np.cross(b - a, c - a), out) > 0 else tri_idx[::-1]
    pos = np.array([_SG[c] * np.where(np.arange(3) == a, 1.0, 0.8) for c in range(8) for a in range(3)])
    for a in range(3):
        for s in (-1, 1):
            cs = [c for c in range(8) if _SG[c][a] == s]
            u, v = [k for k in range(3) if k != a]
            cs.sort(key=lambda c: math.atan2(_SG[c][v], _SG[c][u]))
            n = np.zeros(3); n[a] = s
            faces.append(orient([c * 3 + a for c in cs], pos, n))
    for a in range(3):
        for b in range(a + 1, 3):
            k = 3 - a - b
            for sa in (-1, 1):
                for sb in (-1, 1):
                    c0, c1 = [c for c in range(8) if _SG[c][a] == sa and _SG[c][b] == sb]
                    n = np.zeros(3); n[a] = sa; n[b] = sb
                    edges.append(orient([c0 * 3 + a, c1 * 3 + a, c1 * 3 + b, c0 * 3 + b], pos, n))
    for c in range(8): corners.append(orient([c * 3, c * 3 + 1, c * 3 + 2], pos, _SG[c]))
    q = lambda f: [[f[0], f[1], f[2]], [f[0], f[2], f[3]]]
    return (np.array(faces), np.array([t for f in faces for t in q(f)]),
            np.array([t for f in edges for t in q(f)] + corners))
_BF, _BFT, _BET = _box_topology()
_PLAIN = [f for f in _BF]

class Builder:
    def __init__(self, obj_id='?', density=20.0):
        self.obj = obj_id; self.rng = rng_of(obj_id)
        self.M = np.eye(4); self.density = density         # lightmap texels per metre
        self.mat, self.tint, self.detail = 'plaster', (1, 1, 1), 0
        self.grime, self.streak, self.base = 0.0, 0.0, 0.0
        self.uvoff = self.rng.uniform(0, 8, 2)
        self.parts, self.charts, self.nv = [], [], 0
        self.colliders, self.lamps, self.windows = [], [], []

    # --- state ------------------------------------------------------------------------------
    @contextlib.contextmanager
    def at(self, x=0, y=0, z=0, rz=0, rx=0, ry=0, m=None):
        old = self.M; t = translate(x, y, z)
        if rz: t = t @ rotate('z', rz)
        if rx: t = t @ rotate('x', rx)
        if ry: t = t @ rotate('y', ry)
        self.M = old @ (t if m is None else m)
        try: yield self
        finally: self.M = old
    @contextlib.contextmanager
    def using(self, **k):
        old = {a: getattr(self, a) for a in k}
        for a, v in k.items(): setattr(self, a, v)
        try: yield self
        finally:
            for a, v in old.items(): setattr(self, a, v)
    def world(self, p): return (self.M[:3, :3] @ np.asarray(p, float).reshape(-1, 3).T).T + self.M[:3, 3]

    # --- raw --------------------------------------------------------------------------------
    def add(self, P, N, UV, F, light='vert', mat=None, tint=None, detail=None, grime=None, streak=None,
            chart=None, world=False, uvoff=True, double=False, density=None, glow=1.0, base=None, sheet=None):
        if (mat or self.mat) in GLOWS: streak = glow; grime = 0.0          # for light sources the streak channel is brightness
        P = np.asarray(P, float); N = np.asarray(N, float); UV = np.asarray(UV, float); F = np.asarray(F, np.int64)
        if not world:
            R = self.M[:3, :3]; P = P @ R.T + self.M[:3, 3]; N = N @ np.linalg.inv(R)
            if np.linalg.det(R) < 0: F = F[:, ::-1]
        ln = np.linalg.norm(N, axis=1, keepdims=True); N = N / np.where(ln < 1e-12, 1, ln)
        n = len(P)
        if double:
            P = np.vstack([P + N * .0012, P - N * .0012]); N = np.vstack([N, -N]); UV = np.vstack([UV, UV]); F = np.vstack([F, F[:, ::-1] + n])
            if chart is not None: raise ValueError('double sided faces use vertex light')
            n *= 2
        def arr(v, d, w):
            v = d if v is None else v; v = np.asarray(v, float)
            if v.ndim and len(v) == n and (w == 1 or v.ndim == 2): return v.reshape(n, w)
            if double and v.ndim and len(v) * 2 == n and (w == 1 or v.ndim == 2): return np.vstack([v.reshape(-1, w)] * 2)
            return np.broadcast_to(v, (n, w) if w > 1 else (n, 1)).copy()
        L = np.zeros((n, 2)); cid = np.full(n, -1)
        if light == 'map':
            if chart is None: raise ValueError('map light needs chart coordinates')
            L = np.asarray(chart, float)
            if sheet:                                                        # neighbouring pieces share one light chart: sheet = (key, x0, y0, w, h)
                self.sheets = getattr(self, 'sheets', {}); L = L - sheet[1:3]; w, h = sheet[3:5]
                if sheet[0] not in self.sheets: self.sheets[sheet[0]] = len(self.charts); self.charts.append((w, h, density or self.density))
                cid[:] = self.sheets[sheet[0]]
            else:
                mn = L.min(0); L = L - mn; w, h = L.max(0); cid[:] = len(self.charts); self.charts.append((w, h, density or self.density))
        self.parts.append(dict(P=P, N=N, UV=UV + (self.uvoff if uvoff else 0), F=F + self.nv, T=arr(tint, self.tint, 3),
                               G=arr(grime, self.grime, 1), S=arr(streak, self.streak, 1), B=np.full((n, 1), self.base if base is None else base),
                               D=np.full(n, self.detail if detail is None else detail), L=L, C=cid,
                               mat=mat or self.mat, n=n))
        self.nv += n

    def keep(self, test):
        """throw away every part for which test(part) is false"""
        old, self.parts, self.nv, at, used = self.parts, [], 0, 0, {}; charts = self.charts; self.charts = []
        for q in old:
            if test(q):
                q['F'] = q['F'] - at + self.nv; self.parts.append(q); self.nv += q['n']
                for c in np.unique(q['C'][q['C'] >= 0]):
                    if c not in used: used[c] = len(self.charts); self.charts.append(charts[int(c)])
                q['C'] = np.array([used.get(c, -1) for c in q['C']]) if (q['C'] >= 0).any() else q['C']
            at += q['n']

    # --- flat faces -------------------------------------------------------------------------
    @staticmethod
    def axes(n):
        """texture axes for a face with this normal: u horizontal, v up the face"""
        n = unit(n)
        if abs(n[2]) > 0.92: u = np.array([1., 0, 0]) if n[2] > 0 else np.array([-1., 0, 0])
        else: u = unit(np.cross(UP, n))
        v = np.cross(n, u); return u, v

    def poly(self, pts, holes=(), light=None, uv=None, **k):
        """planar polygon, counter-clockwise seen from the front"""
        rings = [np.asarray(pts, float)] + [np.asarray(h, float) for h in holes]
        P = np.vstack(rings); a = rings[0]
        n = np.zeros(3)
        for i in range(len(a)): n += np.cross(a[i] - a[0], a[(i + 1) % len(a)] - a[0])
        n = unit(n); u, v = self.axes(n)
        Q = np.stack([P @ u, P @ v], 1)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        F = earcut.triangulate_float64(Q, ends).reshape(-1, 3).astype(int)
        if len(F) == 0: return
        c = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) @ n
        F[c < 0] = F[c < 0][:, ::-1]
        ext = Q.max(0) - Q.min(0)
        if light is None: light = 'map' if ext.min() > MAP_MIN else 'vert'
        self.add(P, np.broadcast_to(n, P.shape), Q if uv is None else uv, F, light=light, chart=Q if light == 'map' else None, **k)

    def quad(self, a, b, c, d, step=0.6, light=None, uv=None, normal=None, **k):
        """four corners counter-clockwise from the front; small ones are subdivided for vertex light"""
        a, b, c, d = (np.asarray(p, float) for p in (a, b, c, d))
        w = max(np.linalg.norm(b - a), np.linalg.norm(c - d)); h = max(np.linalg.norm(d - a), np.linalg.norm(c - b))
        n = unit(np.cross(b - a, d - a)) if normal is None else unit(normal)
        if np.linalg.norm(n) < .5: n = unit(np.cross(c - a, d - a))
        if light is None: light = 'map' if min(w, h) > MAP_MIN else 'vert'
        nu, nv = (1, 1) if light == 'map' else (max(1, math.ceil(w / step)), max(1, math.ceil(h / step)))
        s, t = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)); s = s.ravel()[:, None]; t = t.ravel()[:, None]
        P = a * (1 - s) * (1 - t) + b * s * (1 - t) + c * s * t + d * (1 - s) * t
        u, v = self.axes(n); Q = np.stack([P @ u, P @ v], 1)
        i = (np.arange(nv)[:, None] * (nu + 1) + np.arange(nu)).ravel()
        F = np.concatenate([np.stack([i, i + 1, i + nu + 2], 1), np.stack([i, i + nu + 2, i + nu + 1], 1)])
        for key in ('streak', 'grime'):                       # (bottom, top) pairs become gradients
            if isinstance(k.get(key), tuple): lo, hi = k[key]; k[key] = (lo + (hi - lo) * t).ravel()
        U = Q if uv is None else np.asarray(uv[0]) * (1 - s) * (1 - t) + np.asarray(uv[1]) * s * (1 - t) + np.asarray(uv[2]) * s * t + np.asarray(uv[3]) * (1 - s) * t
        self.add(P, np.broadcast_to(n, P.shape), U, F, light=light, chart=np.hstack([s * w, t * h]) if light == 'map' else None, **k)

    # --- boxes ------------------------------------------------------------------------------
    def box(self, x0, y0, z0, x1, y1, z1, bevel=0.006, skip='', **k):
        """axis aligned box between two corners, edges chamfered. skip: any of 'x-','x+','y-','y+','z-','z+' """
        lo = np.minimum((x0, y0, z0), (x1, y1, z1)).astype(float); hi = np.maximum((x0, y0, z0), (x1, y1, z1)).astype(float)
        self.boxes([(lo + hi) / 2], [hi - lo], bevel=bevel, skip=skip, **k)

    def boxes(self, centers, sizes, bevel=0.006, skip='', rot=None, light=None, **k):
        """many boxes at once. rot: (n,3,3) local rotations"""
        C = np.atleast_2d(np.asarray(centers, float)); S = np.broadcast_to(np.atleast_2d(np.asarray(sizes, float)), C.shape)
        big = np.sort(S, 1)[:, 1] > MAP_MIN
        if light == 'vert': big = np.zeros(len(C), bool)
        skips = {('xyz'.index(s[0]), 1 if s[1] == '+' else -1) for s in skip.split()}
        H = S / 2; b = np.minimum(0 if getattr(self, 'square', False) else bevel, S.min(1) * 0.35)[:, None]
        ax = np.tile(np.arange(3), 8); sg = np.repeat(_SG, 3, 0)
        L = sg[None] * (H[:, None, :] - np.where(np.arange(3)[None, None] == ax[None, :, None], 0, b[:, None, :]))   # n,24,3
        N = np.zeros((24, 3)); N[np.arange(24), ax] = sg[np.arange(24), ax]
        uvw = np.zeros((24, 2, 3))
        for i in range(24):
            u, v = self.axes(N[i]); uvw[i, 0], uvw[i, 1] = u, v
        # texture runs along the longest side for slender parts so wood grain follows the member
        faces = [f for f in range(6) if not ((f // 2, -1 if f % 2 == 0 else 1) in skips)]
        fidx = np.concatenate([[f * 2, f * 2 + 1] for f in faces]).astype(int) if faces else np.zeros(0, int)
        face_t = _BFT[fidx]
        def emit(sel, tris, lightmode):
            if not len(sel): return
            n = len(sel); Pl = L[sel]; Nn = np.broadcast_to(N, (n, 24, 3)); PC = Pl + C[sel][:, None]
            U = np.einsum('kij,nkj->nki', uvw, PC)
            if rot is not None:
                R = np.asarray(rot)[sel]; Pw = np.einsum('nij,nkj->nki', R, Pl) + C[sel][:, None]; Nn = np.einsum('nij,nkj->nki', R, Nn)
            else: Pw = PC
            F = (tris[None] + np.arange(n)[:, None, None] * 24).reshape(-1, 3)
            kk = {a: (np.repeat(np.asarray(v), 24, 0) if a in ('tint', 'grime', 'streak') and np.ndim(v) and len(np.asarray(v)) == len(C) and len(C) > 3 else v) for a, v in k.items()}
            self.add(Pw.reshape(-1, 3), Nn.reshape(-1, 3), U.reshape(-1, 2), F, light=lightmode, **kk)
        small = np.where(~big)[0]
        long = small[S[small].max(1) > 1.1] if len(small) else small          # long members need more light samples
        short = np.setdiff1d(small, long); square = b[:, 0] < 1e-6             # square-edged boxes need no bevel faces
        emit(short[~square[short]], np.vstack([face_t, _BET]), 'vert'); emit(short[square[short]], face_t, 'vert')
        for i in long: self._long_box(C[i], S[i], b[i, 0], None if rot is None else np.asarray(rot)[i], skips, k, i, len(C))
        for i in np.where(big)[0]:
            if not square[i]: emit(np.array([i]), _BET, 'vert')
            R = np.eye(3) if rot is None else np.asarray(rot)[i]
            for f in faces:
                ids = _BF[f]; Pq = L[i][ids]; W = Pq @ R.T + C[i]
                kk = {a: (v[i] if a in ('tint', 'grime', 'streak') and np.ndim(v) and len(C) > 3 and len(np.asarray(v)) == len(C) else v) for a, v in k.items()}
                self.quad(*W, **kk)

    def _long_box(self, c, s, b, R, skips, k, i, n):
        a = int(np.argmax(s)); m = max(2, int(math.ceil(s[a] / 0.7)))
        o = [x for x in range(3) if x != a]; hu, hv = s[o[0]] / 2, s[o[1]] / 2
        prof = np.array([[hu, -(hv - b)], [hu, hv - b], [hu - b, hv], [-(hu - b), hv], [-hu, hv - b], [-hu, -(hv - b)], [-(hu - b), -hv], [hu - b, -hv]])
        nor = np.array([[1, 0], [1, 0], [0, 1], [0, 1], [-1, 0], [-1, 0], [0, -1], [0, -1]], float)
        t = np.linspace(-s[a] / 2, s[a] / 2, m + 1)
        P = np.zeros((m + 1, 8, 3)); N = np.zeros((m + 1, 8, 3)); P[:, :, a] = t[:, None]
        P[:, :, o[0]] = prof[:, 0]; P[:, :, o[1]] = prof[:, 1]; N[:, :, o[0]] = nor[:, 0]; N[:, :, o[1]] = nor[:, 1]
        per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        U = np.stack([np.broadcast_to(per, (m + 1, 8)), np.broadcast_to(t[:, None], (m + 1, 8))], -1)
        F = []
        for r in range(m):
            for q in range(8):
                p0, p1 = r * 8 + q, r * 8 + (q + 1) % 8; F += [[p0, p1, p1 + 8], [p0, p1 + 8, p0 + 8]]
        F = np.array(F)
        flip = np.dot(np.cross(np.eye(3)[o[0]], np.eye(3)[o[1]]), np.eye(3)[a]) < 0
        if flip: F = F[:, ::-1]
        P2, N2, U2, F2 = P.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), [F]
        nb = len(P2); capP, capN, capU = [], [], []
        for e, sgn in ((0, -1), (m, 1)):
            if (a, sgn) in skips: continue
            ring = P[e]; nn = np.zeros(3); nn[a] = sgn; base = nb + len(capP)
            capP += list(ring); capN += [nn] * 8; capU += list(prof)
            tri = np.array([[base, base + j, base + j + 1] for j in range(1, 7)])
            v = np.cross(ring[1] - ring[0], ring[2] - ring[0])
            F2.append(tri if np.dot(v, nn) > 0 else tri[:, ::-1])
        if capP: P2 = np.vstack([P2, capP]); N2 = np.vstack([N2, capN]); U2 = np.vstack([U2, capU])
        if R is not None: P2 = P2 @ R.T; N2 = N2 @ R.T
        kk = {q: (v[i] if q in ('tint', 'grime', 'streak') and np.ndim(v) and n > 3 and len(np.asarray(v)) == n else v) for q, v in k.items()}
        F = np.vstack(F2)
        if b < 1e-6: F = F[np.linalg.norm(np.cross(P2[F[:, 1]] - P2[F[:, 0]], P2[F[:, 2]] - P2[F[:, 0]]), axis=1) > 1e-9]
        self.add(P2 + c, N2, U2, F, light='vert', **kk)

    # --- round things -----------------------------------------------------------------------
    def lathe(self, profile, seg=16, arc=(0, 360), crease=35, cap=False, **k):
        """profile: [(radius, z), ...] going up on the outside"""
        pr = np.asarray(profile, float); d = np.diff(pr, axis=0); segn = np.stack([d[:, 1], -d[:, 0]], 1)
        segn /= np.maximum(np.linalg.norm(segn, axis=1, keepdims=True), 1e-9)
        a = np.radians(np.linspace(arc[0], arc[1], seg + 1)); ca, sa = np.cos(a), np.sin(a)
        rows = []                                                            # split rows at creases
        for i in range(len(d)):
            n0 = segn[i]; n1 = segn[i]
            if i > 0 and np.dot(segn[i - 1], segn[i]) > math.cos(math.radians(crease)): n0 = unit(segn[i - 1] + segn[i])
            if i < len(d) - 1 and np.dot(segn[i + 1], segn[i]) > math.cos(math.radians(crease)): n1 = unit(segn[i + 1] + segn[i])
            rows.append((pr[i], n0, pr[i + 1], n1))
        ln = np.concatenate([[0], np.cumsum(np.linalg.norm(d, axis=1))]); rm = max(pr[:, 0].max(), 1e-3)
        P, N, U, F = [], [], [], []
        for r, (p0, n0, p1, n1) in enumerate(rows):
            for (p, n, l) in ((p0, n0, ln[r]), (p1, n1, ln[r + 1])):
                P.append(np.stack([p[0] * ca, p[0] * sa, np.full_like(ca, p[1])], 1)); N.append(np.stack([n[0] * ca, n[0] * sa, np.full_like(ca, n[1])], 1))
                U.append(np.stack([a * rm, np.full_like(a, l)], 1))
            b = r * 2 * (seg + 1); i = np.arange(seg)
            F.append(np.stack([b + i, b + i + 1, b + i + seg + 2], 1)); F.append(np.stack([b + i, b + i + seg + 2, b + i + seg + 1], 1))
        self.add(np.vstack(P), np.vstack(N), np.vstack(U), np.vstack(F), **k)

    def cylinder(self, r, z0, z1, seg=16, r2=None, rings=1, caps=True, **k):
        r2 = r if r2 is None else r2; t = np.linspace(0, 1, rings + 1)
        pr = [(r + (r2 - r) * q, z0 + (z1 - z0) * q) for q in t]
        if caps: b = min(0.004, r * .2); pr = [(0.0005, z0), (r - b, z0)] + [(pr[0][0], z0 + b)] + pr[1:-1] + [(pr[-1][0], z1 - b)] + [(r2 - b, z1), (0.0005, z1)]
        self.lathe(pr, seg, **k)

    def tube(self, path, r, seg=8, closed=False, **k):
        p = np.asarray(path, float); n = len(p)
        if closed: tan = np.roll(p, -1, 0) - np.roll(p, 1, 0)
        else: tan = np.gradient(p, axis=0) if n > 2 else np.repeat([p[1] - p[0]], 2, 0)
        tan = tan / np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
        nrm = unit(np.cross(tan[0], [0, 0, 1] if abs(tan[0][2]) < .9 else [1, 0, 0])); R = []
        for i in range(n):
            nrm = unit(nrm - tan[i] * np.dot(nrm, tan[i])); R.append((nrm, np.cross(tan[i], nrm)))
        r = np.broadcast_to(r, n); a = np.linspace(0, 2 * math.pi, seg + 1)
        ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        P, N, U = [], [], []
        for i in range(n):
            d = np.cos(a)[:, None] * R[i][0] + np.sin(a)[:, None] * R[i][1]; P.append(p[i] + d * r[i]); N.append(d); U.append(np.stack([a * r[i], np.full_like(a, ln[i])], 1))
        F = []; m = n if closed else n - 1
        for i in range(m):
            q = np.arange(seg); b0 = i * (seg + 1); b1 = ((i + 1) % n) * (seg + 1)
            F.append(np.stack([b0 + q, b0 + q + 1, b1 + q + 1], 1)); F.append(np.stack([b0 + q, b1 + q + 1, b1 + q], 1))
        self.add(np.vstack(P), np.vstack(N), np.vstack(U), np.vstack(F), **k)

    # --- mouldings and walls ----------------------------------------------------------------
    def moulding(self, profile, x0, x1, y=0.0, z=0.0, returns=True, step=0.7, **k):
        """profile [(out, up), ...] bottom to top, swept along local x on a wall facing -y (street side)"""
        pr = np.asarray(profile, float); n = max(1, math.ceil((x1 - x0) / step)); xs = np.linspace(x0, x1, n + 1)
        P, N, U, F = [], [], [], []; ln = 0
        for i in range(len(pr) - 1):
            a, b = pr[i], pr[i + 1]; d = b - a; L = np.linalg.norm(d)
            if L < 1e-6: continue
            nn = np.array([0., -d[1] / L, -d[0] / L])
            base = sum(len(q) for q in P)
            for q, l in ((a, ln), (b, ln + L)):
                P.append(np.stack([xs, np.full_like(xs, y - q[0]), np.full_like(xs, z + q[1])], 1)); U.append(np.stack([xs, np.full_like(xs, l)], 1)); N.append(np.broadcast_to(nn, (n + 1, 3)))
            j = np.arange(n)
            F.append(np.stack([base + j, base + j + 1, base + j + n + 2], 1)); F.append(np.stack([base + j, base + j + n + 2, base + j + n + 1], 1)); ln += L
        self.add(np.vstack(P), np.vstack(N), np.vstack(U), np.vstack(F), **k)
        if returns:
            ring = [(0., pr[0][1])] + [tuple(p) for p in pr] + [(0., pr[-1][1])]
            for x, s in ((x0, -1), (x1, 1)):
                pts = [(x, y - o, z + u) for o, u in ring]
                self.poly(pts if s < 0 else pts[::-1], light='vert', **k)

    def wall(self, x0, x1, z0, z1, openings=(), y=0.0, depth=0.18, reveal=None, back=False, reveal_tint=None, **k):
        """wall in the local xz plane facing -y (towards the street), with openings.

        opening: dict(x0,x1,z0,z1, arch='flat'|'segment'|'semi'). Returns the outlines for frames."""
        outline = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]; shape = Polygon(outline); loops = []
        for o in openings:
            loop = opening_outline(o); loops.append(loop); shape = shape.difference(Polygon(loop))
        for g in (shape.geoms if hasattr(shape, 'geoms') else [shape]):
            if g.is_empty or g.area < 1e-4: continue
            ring = lambda r: [(p[0], y, p[1]) for p in list(r.coords)[:-1]]
            ext = ring(g.exterior) if g.exterior.is_ccw else ring(g.exterior)[::-1]
            self.poly(ext, holes=[ring(h) for h in g.interiors], **k)
        k2 = dict(k); k2.pop('light', None)
        if reveal_tint is not None: k2['tint'] = reveal_tint
        for o, loop in zip(openings, loops):
            d = o.get('depth', depth); m = len(loop)
            for i in range(m):
                a, b = loop[i], loop[(i + 1) % m]
                if o.get('open_bottom') and abs(a[1] - o['z0']) < 1e-6 and abs(b[1] - o['z0']) < 1e-6: continue
                self.quad((b[0], y, b[1]), (a[0], y, a[1]), (a[0], y + d, a[1]), (b[0], y + d, b[1]), light='vert', **k2)
        return loops

    # --- results ----------------------------------------------------------------------------
    def merge(self, other):
        """append another builder's parts (already in world space)"""
        for p in other.parts:
            q = dict(p); q['F'] = p['F'] + self.nv - 0; q['C'] = np.where(p['C'] >= 0, p['C'] + len(self.charts), -1); self.parts.append(q)
        self.nv += other.nv; self.charts += other.charts; self.lamps += other.lamps; self.colliders += other.colliders

def opening_outline(o, seg=10):
    """counter-clockwise (x, z) outline of an opening"""
    x0, x1, z0, z1 = o['x0'], o['x1'], o['z0'], o['z1']; w = x1 - x0; arch = o.get('arch', 'flat')
    if arch == 'flat': return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    rise = w / 2 if arch == 'semi' else w * o.get('rise', 0.16); r = (w * w / 4 + rise * rise) / (2 * rise); cz = z1 - r; cx = (x0 + x1) / 2
    a0 = math.asin(min(1, (w / 2) / r)); pts = [(x0, z0), (x1, z0)]
    for t in np.linspace(a0, -a0, seg + 1): pts.append((cx + r * math.sin(t), cz + r * math.cos(t)))
    return pts
