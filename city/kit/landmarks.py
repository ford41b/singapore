"""Landmarks around Marina Bay. type 'sands tower', 'sky park', 'lotus museum', 'observation wheel', 'spiked dome', 'helix bridge', 'arch bridge'.
Sizes come from the map outline plus published heights; the curves are drawn from the way the buildings are described and photographed."""
import math
import numpy as np
from mesh import Builder, unit, rng_of
from world import colour, room, shade
import terrain
def frame(p, heading): return dict(x=p[0], y=p[1], z=0, rz=90 - heading)
def ringed(b, rings, mat, tint, close=True, step=12, flip=False, light='vert', **k):
    """skin between stacked outlines that have the same number of points"""
    for R0, R1 in zip(rings, rings[1:]):
        n = len(R0)
        for i in range(n if close else n - 1):
            j = (i + 1) % n; q = [R0[i], R0[j], R1[j], R1[i]]; b.quad(*(q[::-1] if flip else q), mat=mat, tint=tint, light=light, step=step, **k)
def resample(ring, n):
    q = np.array(ring, float); q = q[:-1] if np.allclose(q[0], q[-1]) else q; c = np.vstack([q, q[:1]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; t = np.linspace(0, s[-1], n + 1)[:-1]; return np.column_stack([np.interp(t, s, c[:, 0]), np.interp(t, s, c[:, 1])])
def ccw(q): q = np.asarray(q, float); return q if np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) > 0 else q[::-1]
def inward(q): d = np.roll(q, -1, 0) - np.roll(q, 1, 0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; return np.column_stack([-d[:, 1], d[:, 0]])

# ---- Marina Bay Sands ------------------------------------------------------------------------------
def sands_tower(b, o, r):
    """two slabs of hotel rooms leaning on each other; the eastern one kicks out at the foot"""
    L, H, S, T = o.get('length', 60.0), o.get('height', 193.0), o.get('splay', 26.0), 12.0; g = o.get('ground', 3.0); nf = 52; h = o['heading']; pod = o.get('podium', 14.0); zs = np.linspace(pod, H - g, nf + 1); u = np.clip(zs / (H * .60), 0, 1); wf = -(S * .16) * (1 - zs / H) ** 1.5; ef = 2 * T + .8 + S * .84 * (1 - u) ** 1.55 + 1.4 * (1 - zs / H); wb = wf + T; ei = np.maximum(ef - T, wb + .02); white = colour(o.get('colour'), 'off white'); s = r.random()
    with b.at(o['at'][0], o['at'][1], g, rz=-90 - h), b.using(base=-100, grime=.12, streak=.15, density=1.5):
        X = np.linspace(-L / 2, L / 2, 6); n = 18; xf = np.linspace(-L / 2, L / 2, n + 1); uvw = lambda a, c, z0, z1: [(a, z0), (c, z0), (c, z1), (a, z1)]
        for j in range(nf):
            z0, z1 = zs[j], zs[j + 1]; m = z0 + .72 * (z1 - z0); lerp = lambda q, z: q[j] + (q[j + 1] - q[j]) * (z - z0) / (z1 - z0)
            for a, c in zip(X, X[1:]):
                # west: a calm sheet of glass with white slab edges
                b.quad((a, wf[j], z0), (c, wf[j], z0), (c, lerp(wf, z1), z1), (a, lerp(wf, z1), z1), mat='window', tint=room('sands room', .5, s), light='vert', step=40, uvoff=False, uv=uvw(a + 99, c + 99, z0, z1), grime=.2)
                b.quad((a, wf[j] - .22, z0 - .18), (c, wf[j] - .22, z0 - .18), (c, wf[j] - .22, z0 + .42), (a, wf[j] - .22, z0 + .42), mat='facade metal', tint=white, light='vert', step=40); b.quad((a, wf[j] - .22, z0 + .42), (c, wf[j] - .22, z0 + .42), (c, wf[j], z0 + .42), (a, wf[j], z0 + .42), mat='facade metal', tint=white, light='vert', step=40)
                # east: balconies with planting
                e0, e1 = ef[j], lerp(ef, m); b.quad((c, e0 - 1.3, z0), (a, e0 - 1.3, z0), (a, ef[j + 1] - 1.3, z1), (c, ef[j + 1] - 1.3, z1), mat='window', tint=room('sands room', .5, 1 - s), light='vert', step=40, uvoff=False, uv=uvw(a + 7, c + 7, z0, z1))
                b.quad((c, e0, z0), (a, e0, z0), (a, e0, z0 + 1.15), (c, e0, z0 + 1.15), mat='facade metal', tint=white if j % 3 else shade((.34, .42, .24), 1), light='vert', step=40); b.quad((c, e0 - 1.3, z0 + .1), (a, e0 - 1.3, z0 + .1), (a, e0, z0 + .1), (c, e0, z0 + .1), mat='facade metal', tint=white, light='vert', step=40); b.quad((a, e0 - 1.3, z0), (c, e0 - 1.3, z0), (c, e0, z0), (a, e0, z0), mat='facade metal', tint=white, light='vert', step=40)
            # the two ends: a white slab edge each side of a glass slot
            for sx in (-1, 1):
                x = sx * L / 2; F = lambda q: b.quad(*(q if sx < 0 else q[::-1]), mat='smooth plaster', tint=white, light='vert', step=40)
                for lo, hi in ((wf - .22, wb), (ei, ef)):
                    k0, k1 = lo[j] + .36 * (hi[j] - lo[j]), lo[j + 1] + .36 * (hi[j + 1] - lo[j + 1]); q0, q1 = lo[j] + .64 * (hi[j] - lo[j]), lo[j + 1] + .64 * (hi[j + 1] - lo[j + 1])
                    F([(x, k0, z0), (x, lo[j], z0), (x, lo[j + 1], z1), (x, k1, z1)]); F([(x, hi[j], z0), (x, q0, z0), (x, q1, z1), (x, hi[j + 1], z1)]); w = [(x - sx * .5, q0, z0), (x - sx * .5, k0, z0), (x - sx * .5, k1, z1), (x - sx * .5, q1, z1)]; b.quad(*(w if sx < 0 else w[::-1]), mat='window', tint=room('hotel room', .5, .3), light='vert', step=40, uvoff=False, uv=uvw(0, 3.4, z0, z1))
                if ei[j] - wb[j] > .3:                                      # glass between the legs
                    xi = x - sx * 2.5; w = [(xi, ei[j], z0), (xi, wb[j], z0), (xi, wb[j + 1], z1), (xi, max(ei[j + 1], wb[j + 1]), z1)]; b.quad(*(w if sx < 0 else w[::-1]), mat='window', tint=room('lobby', 1, .2), light='vert', step=40, uvoff=False, uv=uvw(0, ei[j] - wb[j], z0, z1))
                    for q0, q1, fl in ((wb[j], wb[j + 1], 1), (ei[j], ei[j + 1], -1)): w = [(x, q0, z0), (xi, q0, z0), (xi, q1, z1), (x, q1, z1)]; b.quad(*(w if sx * fl > 0 else w[::-1]), mat='smooth plaster', tint=shade(white, .8), light='vert', step=40)
        for x in xf:                                                        # fins that catch the evening light
            for j in range(0, nf, 4):
                k = min(j + 4, nf); y0, y1 = wf[j], wf[k]; q = [(x - .05, y0 - .75, zs[j]), (x + .05, y0 - .75, zs[j]), (x + .05, y1 - .75, zs[k]), (x - .05, y1 - .75, zs[k])]; kw = dict(mat='facade metal', tint=white, light='vert', step=60); b.quad(*q, **kw); b.quad((x - .05, y0, zs[j]), q[0], q[3], (x - .05, y1, zs[k]), **kw); b.quad(q[1], (x + .05, y0, zs[j]), (x + .05, y1, zs[k]), q[2], **kw)
        b.quad((-L / 2, wf[-1], zs[-1]), (L / 2, wf[-1], zs[-1]), (L / 2, ef[-1], zs[-1]), (-L / 2, ef[-1], zs[-1]), mat='concrete floor', light='vert', step=30)
        # glass hall at the foot
        y0, y1 = wf[0] - 2, ef[0] + 2; P = [(-L / 2 - 2, y0), (L / 2 + 2, y0), (L / 2 + 2, y1), (-L / 2 - 2, y1)]
        for (ax, ay), (cx, cy) in zip(P, P[1:] + P[:1]):
            W = math.hypot(cx - ax, cy - ay); b.quad((ax, ay, 0), (cx, cy, 0), (cx, cy, pod - 1), (ax, ay, pod - 1), mat='window', tint=room('lobby', 1, .4), light='vert', step=30, uvoff=False, uv=[(0, 0), (W, 0), (W, 7.4), (0, 7.4)]); m = max(2, round(W / 3.5))
            for i in range(m + 1): t = i / m; px, py = ax + (cx - ax) * t, ay + (cy - ay) * t; b.box(px - .08, py - .08, 0, px + .08, py + .08, pod - 1, bevel=0, light='vert', mat='facade metal', tint=white, skip='z- z+')
        b.box(P[0][0] - .8, y0 - .8, pod - 1, P[1][0] + .8, y1 + .8, pod, bevel=.05, mat='smooth plaster', tint=white, light='vert')
def sky_park(b, o, r):
    """the long garden deck across the three towers: a hull like a boat, 340 m from tip to tip"""
    q = ccw(resample(o['outline'], 132)); n = inward(q); c = q.mean(0); zt = o.get('height', 207.0) - 6.5; steel = colour(o.get('colour'), 'aluminium'); prof = ((0, 0), (.9, -1.4), (3.2, -3.4), (7.0, -5.2), (12.0, -6.4))
    for _ in range(6): n = n * .5 + .25 * (np.roll(n, 1, 0) + np.roll(n, -1, 0))
    with b.using(base=-100, grime=.1, streak=.1, density=1):
        rings = [np.column_stack([q + n * d, np.full(len(q), zt + dz)]) for d, dz in prof]; ringed(b, rings[::-1], 'facade metal', steel, step=8); b.poly(rings[-1][::-1], mat='facade metal', tint=steel, light='vert'); b.poly(np.column_stack([q + n * .6, np.full(len(q), zt + .1)]), mat='timber boards', tint=(.8, .74, .62), light='vert')
        w = np.column_stack([q + n * .5, np.full(len(q), zt + .1)]); ringed(b, [w, w + [0, 0, 1.2]], 'window', room('hotel room', 0, .1), step=20); ringed(b, [w + [0, 0, 1.18], w + [0, 0, 1.24]], 'facade metal', steel, step=20)
        lit = np.column_stack([q - n * .02, np.full(len(q), zt - .32)]); ringed(b, [lit, lit + [0, 0, .16]], 'lamp', colour(o.get('light'), '#cfe2ff'), step=20, glow=o.get('glow', .5))
        # gardens, pavilions and the pool edge
        ax = unit(q[np.argmax((q - c) @ [math.sin(math.radians(25)), math.cos(math.radians(25))])] - c); nr = np.array([ax[1], -ax[0]]); from shapely.geometry import Polygon, Point; P = Polygon(q).buffer(-4)
        import tree
        along, across = (q - c) @ ax, (q - c) @ nr; mid = lambda t: (lambda k: (across[k].max() + across[k].min()) / 2)(np.abs(along - t) < 9)      # the deck curves: keep to its middle
        C = []
        for t in np.arange(-150, 160, 3.1):
            for s in (-13, -9, 6, 10, 14):
                p = c + ax * t + nr * (mid(t) + s + r.uniform(-1.6, 1.6))
                if r.random() < .6 and P.contains(Point(p)): C.append([p[0], p[1], zt + r.uniform(1.0, 3.8)])
        C = np.repeat(np.array(C), 5, 0) + r.normal(0, [.9, .9, .7], (len(C) * 5, 3)); N = r.normal(0, 1, C.shape) + [0, 0, .6]; N /= np.linalg.norm(N, axis=1, keepdims=True); tree.cards(b, C, N, r.normal(0, .6, C.shape) + [0, 0, 1], r.uniform(1.6, 2.8, len(C)), 'broad', r, np.zeros(len(C), int), (.44, .5, .32))
        for t, wd, ln, ht in o.get('pavilions', [(-112, 13, 24, 5), (-40, 11, 18, 4.5), (38, 12, 22, 5), (96, 14, 16, 5.5)]):
            m = c + ax * t + nr * mid(t); a = [m + ax * ln / 2 * i + nr * wd / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; a = ccw(a)
            if not all(P.contains(Point(p)) for p in a): continue
            for p, s in zip(a, np.roll(a, -1, 0)): W = np.linalg.norm(s - p); b.quad((*p, zt), (*s, zt), (*s, zt + ht), (*p, zt + ht), mat='window', tint=room('shop interior', 1, .3), light='vert', step=20, uvoff=False, uv=[(0, 0), (W, 0), (W, 3.4), (0, 3.4)])
            e = [m + ax * (ln / 2 + 1.5) * i + nr * (wd / 2 + 1.5) * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; e = ccw(e); lo, hi = np.column_stack([e, np.full(4, zt + ht)]), np.column_stack([e, np.full(4, zt + ht + .5)]); ringed(b, [lo, hi], 'facade metal', steel, step=30); b.poly(hi, mat='facade metal', tint=steel, light='vert'); b.poly(lo[::-1], mat='facade metal', tint=steel, light='vert')

# ---- ArtScience Museum -----------------------------------------------------------------------------
def grid_normals(G, out):
    """smooth normals of a grid of points; out[i] says which side is outside for row i"""
    n = np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9); mid = n.shape[1] // 2; return n * np.where((n[:, mid] * out).sum(1) < 0, -1, 1)[:, None, None]
def skin(b, G, out, mat, tint):
    """one smooth surface through a grid of points"""
    m, k = G.shape[:2]; n = grid_normals(G, out); u = np.cumsum(np.r_[0, np.linalg.norm(np.diff(G[m // 2], axis=0), axis=1)]); v = np.cumsum(np.r_[0, np.linalg.norm(np.diff(G[:, k // 2], axis=0), axis=1)]); U, W = np.meshgrid(u, v); i = (np.arange(m - 1)[:, None] * k + np.arange(k - 1)).ravel(); F = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)]); P = G.reshape(-1, 3); N = n.reshape(-1, 3); flip = (np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) * N[F[:, 0]]).sum(1) < 0; F[flip] = F[flip][:, ::-1]
    b.add(P, N, np.column_stack([U.ravel(), W.ravel()]), F, light='vert', mat=mat, tint=tint)
def _under(b, x, y, z, turn, tint, glow, size=(1.3, .7), lean=14):
    import props
    with b.at(x, y, z, rz=turn): props.uplight(b, 0, 0, 0, tint, glow, size, lean)
def lotus(b, o, r):
    """ten curved fingers around a bowl, each cut off by a skylight"""
    c = np.array(o['at'], float); g = o.get('ground', 2.6); white = colour(o.get('colour'), 'white'); F = o.get('fingers')
    with b.at(c[0], c[1], g), b.using(base=-100, grime=.15, streak=.25, density=2):
        for az, R, H, w in F:
            a = math.radians(90 - az); d = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-d[1], d[0], 0]); m = 57; k = 37; t = np.linspace(0, 1, m); rad = 5 + (R - 5) * np.sin(t * math.pi / 2) ** .85; zc = 5.5 + H * (1 - np.cos(t * math.pi / 2)) ** 1.15; hw = w * (.42 + .58 * np.sin(np.clip(t * 1.25, 0, 1) * math.pi / 2)) * (1 - .22 * np.clip((t - .7) / .3, 0, 1)); dep = 1.6 + 5.6 * np.sin(t * math.pi) ** .8 + 1.6 * t
            cen = d * rad[:, None] + np.array([0, 0, 1]) * zc[:, None]; tan = np.gradient(cen, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True); up = np.cross(s, tan) * -1; up = np.where((up @ np.array([0, 0, 1]))[:, None] < 0, -up, up); th = np.linspace(-1, 1, k); G = np.zeros((m, k, 3))
            for j, q in enumerate(th): G[:, j] = cen + s * (hw * math.sin(q * math.pi / 2))[:, None] - up * (dep * math.cos(q * math.pi / 2) ** .75)[:, None]
            G[-1] += tan[-1] * 0
            skin(b, G, -up, 'white shell', white); inner = np.stack([G[:, 0] * (1 - q) + G[:, -1] * q for q in np.linspace(0, 1, 7)], 1); skin(b, inner, up, 'white shell', white)
            seam = dict(mat='painted metal', tint=(.55, .56, .57), light='vert', grime=.4, detail=1)                                   # joints between the panels
            n = grid_normals(G, -up)
            for i in range(4, m - 1, 4): L0, L1 = (G[i] + G[i + 1]) / 2 + n[i] * .022, (G[i] + G[i + 1]) / 2 + n[i] * .022 + tan[i] * .05; [b.quad(*(q if np.dot(np.cross(q[1] - q[0], q[3] - q[0]), n[i, e]) > 0 else q[::-1]), **seam) for e in range(k - 1) for q in [[L0[e], L0[e + 1], L1[e + 1], L1[e]]]]
            for e in (6, 12, 18, 24, 30): L0, L1 = (G[:, e] + G[:, e + 1]) / 2 + n[:, e] * .03 - s * .025, (G[:, e] + G[:, e + 1]) / 2 + n[:, e] * .03 + s * .025; [b.quad(*(q if np.dot(np.cross(q[1] - q[0], q[3] - q[0]), n[i, e]) > 0 else q[::-1]), **seam) for i in range(m - 1) for q in [[L0[i], L0[i + 1], L1[i + 1], L1[i]]]]
            tip = [G[-1, j] for j in range(k)]; nrm = np.cross(np.array(tip[k // 3]) - tip[0], np.array(tip[-1]) - tip[0]); tip = tip if np.dot(nrm, tan[-1]) > 0 else tip[::-1]; b.poly([p + tan[-1] * .02 for p in tip], mat='window', tint=room('lobby', 1, .3), light='vert')
            for j in (0, k - 1): b.tube(G[:, j], .16, 5, mat='white shell', tint=white)
        for i in range(10): a = 2 * math.pi * i / 10; b.tube([(11 * math.cos(a), 11 * math.sin(a), -.5), (7 * math.cos(a + .32), 7 * math.sin(a + .32), 7.5)], .32, 8, mat='white shell', tint=white); b.tube([(11 * math.cos(a), 11 * math.sin(a), -.5), (7 * math.cos(a - .32), 7 * math.sin(a - .32), 7.5)], .32, 8, mat='white shell', tint=white)
        if o.get('floodlights'):
            for i in range(10): a = 2 * math.pi * (i + .5) / 10; _under(b, 32 * math.cos(a), 32 * math.sin(a), .06, math.degrees(a) + 90, colour(o['floodlights']), o.get('floodlight_strength', 1.0), (1.9, 1.0), 30)
        b.lathe([(9.2, 0), (9.2, 5.2)], 40, mat='window', tint=room('lobby', 1, .6)); b.lathe([(0.01, 5.2), (13, 5.4), (15, 7.5)], 40, mat='white shell', tint=white); b.lathe([(24, -.35), (24, .3), (24.6, .3), (24.6, -.6)], 60, mat='pale granite')
    b.colliders.append(('poly', [(c[0] + 11.4 * math.cos(a), c[1] + 11.4 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]], g - 1, g + 5))

# ---- Singapore Flyer -------------------------------------------------------------------------------
def wheel(b, o, r):
    """a 150 m rim on cables between two legs, 28 capsules"""
    c = np.array(o['at'], float); H = o.get('height', 165.0); R = o.get('radius', 74.0); zc = H - R - 1.5; h = o['heading']; white = colour(o.get('colour'), 'off white'); light = colour(o.get('light'), '#6f8cff'); n = 112
    with b.at(c[0], c[1], 0, rz=90 - h), b.using(base=-100, mat='facade metal', tint=white, grime=.1):
        a = np.linspace(0, 2 * math.pi, n + 1); P = lambda rr, y: np.column_stack([rr * np.cos(a), np.full(n + 1, y), zc + rr * np.sin(a)])
        for rr, y in ((R, -1.6), (R, 1.6), (R - 3.2, 0)): b.tube(P(rr, y), .36, 6)
        A, B, C = P(R, -1.6), P(R, 1.6), P(R - 3.2, 0)
        for i in range(0, n, 2): b.tube([A[i], C[i + 1], B[i]], .16, 4); b.tube([A[i], B[i]], .16, 4); b.tube([C[i + 1], A[i + 2]], .14, 4); b.tube([C[i + 1], B[i + 2]], .14, 4)
        for i in range(0, n, 2): s = 5.2 if (i // 2) % 2 else -5.2; b.tube([(0, s, zc), C[i]], .07, 4)
        for i in range(28):
            t = 2 * math.pi * (i + .5) / 28; p = np.array([(R + 3.0) * math.cos(t), 0, zc + (R + 3.0) * math.sin(t)])
            with b.at(p[0], p[1], p[2], rz=90): _capsule(b, i)
        b.tube([(0, -9, zc), (0, 9, zc)], 1.6, 14); [b.tube([(0, s * 6.4, zc), (0, s * 7.6, zc)], 3.0, 18) for s in (-1, 1)]
        for s in (-1, 1): b.tube([(-26 * 1.0, s * 9.5, 12), (0, s * 7.5, zc)], np.array([1.5, 1.2]), 14); b.tube([(26, s * 9.5, 12), (0, s * 7.5, zc)], np.array([1.5, 1.2]), 14); b.tube([(0, s * 7.5, zc), (0, s * 62, 3)], .16, 5); b.tube([(0, s * 7.5, zc), (-22, s * 60, 3)], .16, 5); b.tube([(0, s * 7.5, zc), (22, s * 60, 3)], .16, 5)
        for y in (-.9, .9): b.tube(P(R - 1.0, y), .10, 4, mat='lamp', tint=light, glow=o.get('glow', .8))
        # the terminal building under the wheel
        b.lathe([(52, 3), (52, 14)], 48, mat='window', tint=room('shop interior', .5, .3)); b.lathe([(52.6, 7.4), (52.6, 8.6)], 48); b.lathe([(53, 13.4), (53.4, 14.6), (0.1, 15)], 48)
def _capsule(b, i):
    b.tube([(-3.3, 0, 0), (-2.8, 0, 0), (-1.5, 0, 0), (1.5, 0, 0), (2.8, 0, 0), (3.3, 0, 0)], np.array([.9, 1.6, 2.0, 2.0, 1.6, .9]), 12, mat='window', tint=room('shop interior', .5, i / 28)); [b.tube([(x - .06, 0, 0), (x + .06, 0, 0)], 2.06, 12) for x in (-1.5, 0, 1.5)]

# ---- Esplanade -------------------------------------------------------------------------------------
def unit_rows(v): return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
def spiked_dome(b, o, r):
    """a glass shell under thousands of folded aluminium sunshades"""
    q = ccw(resample(o['outline'], 200)); c = q.mean(0); g = o.get('ground', float(terrain.height(*c)) + .35); H = o.get('height', 35.0) - g; base = o.get('base', 6.5); alu = colour(o.get('colour'), 'aluminium'); U = o.get('around', 64); V = o.get('up', 15); q = ccw(resample(q, U)); push = o.get('lean', [0, 0])
    def at(u, v): a = v * math.pi / 2 * .97; e = u % U; i = int(e); f = e - i; p = q[i] * (1 - f) + q[(i + 1) % U] * f; k = math.cos(a) ** .72; return np.array([*(c + (p - c) * k + np.array(push) * math.sin(a)), g + base + (H - base) * math.sin(a) ** .92])
    with b.using(base=-100, grime=.15, streak=.1, density=2):
        low = np.column_stack([c + (q - c) * .985, np.full(U, g)]); top = np.column_stack([c + (q - c) * .985, np.full(U, g + base)])
        for i in range(U): j = (i + 1) % U; W = np.linalg.norm(q[j] - q[i]); b.quad(low[i], low[j], top[j], top[i], mat='window', tint=room('lobby', 1, .5), light='vert', step=20, uvoff=False, uv=[(i * W, 0), ((i + 1) * W, 0), ((i + 1) * W, 7.4), (i * W, 7.4)])
        cx = lambda k, z: np.column_stack([c + (q - c) * k, np.full(U, z)]); dark = dict(mat='painted metal', tint=(.13, .13, .14), light='vert', base=-100)      # glazed foyer: plinth, mullions, transoms and a deep canopy
        ringed(b, [cx(1.03, g - .8), cx(1.03, g), cx(.98, g)], 'pale granite', (.5, .48, .46), step=3)
        fine = ccw(resample(q, int(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1).sum() / 1.5)))
        for k, m in enumerate(c + (fine - c) * .987):
            n = unit(m - c); a_ = math.degrees(math.atan2(n[1], n[0])) - 90
            with b.at(*m, g, rz=a_ + 180): b.boxes([(0, -.04, base / 2)], [(.06, .16, base)], bevel=0, skip='z+ z-', **dark); k % 6 == 0 and b.cylinder(.22, 0, base, 12, caps=False, mat='painted concrete', tint=(.8, .8, .78), light='vert', base=0)
        for z in (.12, 2.6, base * .72): ringed(b, [cx(.99, g + z - .05), cx(.99, g + z + .05)], 'painted metal', (.13, .13, .14), step=20)
        ringed(b, [cx(.98, g + base - .75), cx(1.075, g + base - .6)], 'painted timber', (.62, .5, .38), step=6); ringed(b, [cx(1.075, g + base - .6), cx(1.075, g + base - .2), cx(.98, g + base)], 'facade metal', alu, step=6)
        lit = cx(1.03, g + base - .72); ringed(b, [lit, lit * [1, 1, 1] + np.column_stack([unit_rows(q - c) * .12, np.zeros(U)])], 'lamp', (1, .82, .6), step=20, glow=.16)
        ringed(b, [top + [0, 0, -.35], top + [0, 0, .35]], 'facade metal', alu, step=20)
        for j in range(V):
            for i in range(U): A, B, C, D = at(i, j / V), at(i + 1, j / V), at(i + 1, (j + 1) / V), at(i, (j + 1) / V); b.quad(A, B, C, D, mat='window', tint=room('concert foyer', .5, (i * .01) % 1), light='vert', step=20, uvoff=False, uv=[(i * 3, j * 3), (i * 3 + 3, j * 3), (i * 3 + 3, j * 3 + 3), (i * 3, j * 3 + 3)])
        kw = dict(mat='facade metal', tint=alu, light='vert')
        for j in range(V * 2 - 1):                                          # beaks: two triangles folded along a ridge, steeper where the sun is stronger
            v0 = j / (2 * V); v1 = min(1, v0 + 1 / V); vm = (v0 + v1) / 2
            if v1 > .985: break
            for i in range(U):
                u = i + (.5 if j % 2 else 0); Lf, Rt, Dn, Up = at(u, vm), at(u + 1, vm), at(u + .5, v0), at(u + .5, v1); m = (Lf + Rt) / 2; n = np.cross(Rt - Lf, Up - Dn); n /= np.linalg.norm(n) + 1e-9; s = np.linalg.norm(Rt - Lf); ph = math.atan2(*(m[:2] - c)); lift = s * (.22 + .30 * (.5 + .5 * math.cos(ph - 1.6)) * (1 - .5 * vm)); tip = Dn * .72 + m * .28 + n * lift
                b.poly([Lf, tip, Up], **kw); b.poly([tip, Rt, Up], **kw)
        cap = [at(i, .985) for i in range(0, U, 2)]; b.poly(cap, mat='facade metal', tint=alu, light='vert')
    b.colliders.append(('poly', q.tolist(), g - 1, g + 5))

# ---- Helix Bridge ----------------------------------------------------------------------------------
def helix(b, o, r):
    """two steel spirals turning opposite ways around a curved walkway"""
    P = np.array(o['path'], float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; L = s[-1]; from scipy.interpolate import CubicSpline; cs = CubicSpline(s, P); zd = o.get('deck', 7.5); steel = colour(o.get('colour'), 'steel'); R1, R2 = o.get('outer', 5.4), o.get('inner', 4.7); hw = o.get('width', 6.0) / 2; warm = colour(o.get('light'), '#b9a4ff'); lift = 2.4
    def fr(x): p = cs(x); t = cs(x, 1); t = t / np.linalg.norm(t); return p, t, np.array([t[1], -t[0]])
    def on(x, a, R): p, t, n = fr(x); return np.array([*(p + n * R * math.cos(a)), zd + lift + R * math.sin(a)])
    m = int(L / 2.7) + 1; X = np.linspace(0, L, m)
    with b.using(base=-100, mat='bare metal', tint=steel, grime=.15):
        for k in range(5): a = 2 * math.pi * k / 5; [(b.tube([on(x, a + 2 * math.pi * x / 27, R1) for x in np.linspace(0, L, int(L / st))], .137, n1, detail=de), b.tube([on(x, a - 2 * math.pi * x / 27, R2) for x in np.linspace(0, L, int(L / st))], .10, n2, detail=de)) for st, n1, n2, de in ((.8, 7, 6, 4), (.3, 12, 10, 3))]     # a coarse one far away, a smooth one up close
        turn = lambda x: -2 * math.pi * x / 27; bay = 5.4
        for k in range(5):                                                  # shade panels over the walkway: fine steel slats between two neighbouring inner tubes
            for i in range(int(L / bay)):
                if r.random() > o.get('shade', .62): continue
                for x0 in (i * bay + .1, i * bay + bay / 3, i * bay + bay * 2 / 3):
                    x1 = min(x0 + bay / 3 - .06, L); m = 15
                    for j in range(1, m):
                        a0 = 2 * math.pi * (k + j / m) / 5; w = 2 * math.pi / 5 / m * .33; q = [(x0, a0 - w + turn(x0)), (x1, a0 - w + turn(x1)), (x1, a0 + w + turn(x1)), (x0, a0 + w + turn(x0))]
                        if min(math.sin(v) for _, v in q) < .42: continue
                        Q = [on(x, v, R2 - .13) for x, v in q]; b.quad(*Q, light='vert', step=9, tint=shade(steel, .8)); b.quad(*Q[::-1], light='vert', step=9, tint=shade(steel, .8))
                    e = [(2 * math.pi * (k + v) / 5 + turn(x0)) for v in (.03, .97)]
                    if min(math.sin(v) for v in e) > .3: b.tube([on(x0, v, R2 - .17) for v in np.linspace(*e, 6)], .03, 5, detail=1)
        for i, x in enumerate(X):                                           # thin rods and rings tie the spirals together
            for k in range(5): a = 2 * math.pi * k / 5 + 2 * math.pi * x / 27; q = -2 * math.pi * x / 27; j = round((a - q) / (2 * math.pi / 5)); a2 = q + j * 2 * math.pi / 5; b.tube([on(x, a, R1), on(x, a2, R2)], .035, 5, detail=1); b.tube([on(x, a, R1), on(min(L, x + 2.7), a2 + 2 * math.pi / 5 - .45, R2)], .025, 4, detail=2)
        for x0, x1 in zip(X, X[1:]):
            (p0, _, n0), (p1, _, n1) = fr(x0), fr(x1); q = lambda p, n, e, z: (*(p + n * e), z)
            b.quad(q(p0, n0, hw, zd), q(p1, n1, hw, zd), q(p1, n1, -hw, zd), q(p0, n0, -hw, zd), mat='granite slabs', tint=(.62, .62, .62), step=3); b.quad(q(p0, n0, -hw, zd - .5), q(p1, n1, -hw, zd - .5), q(p1, n1, hw, zd - .5), q(p0, n0, hw, zd - .5), light='vert', step=9)
            for e in (-1, 1):
                E = [q(p0, n0, e * hw, zd - .5), q(p1, n1, e * hw, zd - .5), q(p1, n1, e * hw, zd + .08), q(p0, n0, e * hw, zd + .08)]; b.quad(*(E if e > 0 else E[::-1]), light='vert', step=9); b.quad(*(E[::-1] if e > 0 else E), light='vert', step=9); v = e * (hw - .12); b.tube([q(p0, n0, v, zd), q(p0, n0, v, zd + 1.12)], .025, 5); [b.tube([q(p0, n0, v, zd + h), q(p1, n1, v, zd + h)], .022 if h > 1 else .008, 5, detail=0 if h > 1 else 2) for h in (.2, .4, .6, .8, 1.0, 1.12)]
            lamp = dict(mat='lamp', tint=warm, glow=o.get('glow', .7)); a = 2 * math.pi * (x0 / 27) + .3; b.tube([on(x0 + .1, a, R1 - .24), on(x0 + .5, a + .1, R1 - .24)], .05, 5, **lamp); b.tube([q(p0, n0, hw - .3, zd + .03), q(p0 * .7 + p1 * .3, n0, hw - .3, zd + .03)], .03, 4, **lamp)
        for f in o.get('pods', (.2, .4, .62, .82)):                         # viewing platforms on the bay side
            p, t, n = fr(L * f); n = -n if o.get('pod_side', 1) < 0 else n; k = 18; th = np.linspace(-.5 * math.pi, .5 * math.pi, k); rim = np.array([p + n * (hw - .3) + t * 6.2 * math.sin(a) + n * 5.2 * math.cos(a) for a in th]); ring = ccw(rim); b.poly(np.column_stack([ring, np.full(k, zd - .01)]), mat='timber boards', tint=(.7, .62, .5)); b.poly(np.column_stack([ring, np.full(k, zd - .45)])[::-1], light='vert')
            for A, B in zip(rim, rim[1:]): Q = [(*A, zd - .45), (*B, zd - .45), (*B, zd + .05), (*A, zd + .05)]; b.quad(*Q, light='vert'); b.quad(*Q[::-1], light='vert'); b.tube([(*A, zd), (*A, zd + 1.12)], .025, 5); [b.tube([(*A, zd + h), (*B, zd + h)], .022 if h > 1 else .008, 5) for h in (.3, .6, .9, 1.12)]
        for f in o.get('piers', (.17, .39, .61, .83)):
            p, t, n = fr(L * f)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)): a = p + t * 7.5 * sx + n * 2.2 * sy; b.tube([(*(p + n * 1.2 * sy), -2.5), (*(p + t * 1.0 * sx + n * 1.5 * sy), 1.2), (*a, zd - .5)], .32, 10)
    e = hw + .1
    for x0, x1 in zip(X[::3], np.r_[X[3::3], L]): (p0, _, n0), (p1, _, n1) = fr(x0), fr(x1); [b.colliders.append(('poly', [tuple(p0 + n0 * v * hw), tuple(p1 + n1 * v * hw), tuple(p1 + n1 * v * e), tuple(p0 + n0 * v * e)], zd - 1, zd + 1.2)) for v in (-1, 1)] if not any(abs((x0 + x1) / 2 - L * f) < 7 for f in o.get('pods', (.2, .4, .62, .82))) else None

# ---- Anderson Bridge -------------------------------------------------------------------------------
def arch_bridge(b, o, r):
    """three steel bowstring arches with lattice webs between stone gateways"""
    A, B = np.array(o['path'][0], float), np.array(o['path'][-1], float); L = np.linalg.norm(B - A); d = (B - A) / L; W = o.get('width', 24.0); zd = o.get('deck', 4.0); H = o.get('rise', 8.5); inset = o.get('inset', 5.0); col = colour(o.get('colour'), 'pale grey'); x0, x1 = inset, L - inset; S = x1 - x0; ribs = (-W / 2 + 3.2, 0, W / 2 - 3.2)
    with b.at(A[0], A[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))), b.using(base=-100, mat='painted metal', tint=col, grime=.35, streak=.35):
        for a, c in zip(np.linspace(0, L, 13), np.linspace(0, L, 13)[1:]):
            for y0, y1, m, t, z in ((-W / 2, -W / 2 + 3, 'granite slabs', (.85, .82, .76), zd + .16), (-W / 2 + 3, W / 2 - 3, 'asphalt', (1, 1, 1), zd), (W / 2 - 3, W / 2, 'granite slabs', (.85, .82, .76), zd + .16)): b.quad((a, y0, z), (c, y0, z), (c, y1, z), (a, y1, z), mat=m, tint=t)
            b.quad((a, W / 2, zd - .7), (c, W / 2, zd - .7), (c, -W / 2, zd - .7), (a, -W / 2, zd - .7), light='vert'); b.box(a - .15, -W / 2, zd - 1.3, a + .15, W / 2, zd - .7, bevel=0, light='vert')
        for s in (-1, 1):
            b.box(0, s * W / 2 - .1, zd - 1.3, L, s * W / 2 + .1, zd + .3, bevel=.02, light='vert'); X = np.arange(0, L, 1.5)
            for x in X: b.box(x - .04, s * W / 2 - .06, zd + .3, x + .04, s * W / 2 + .06, zd + 1.25, bevel=.005, light='vert'); [b.tube([(x + .15 + k * .3, s * W / 2, zd + .34), (x + .15 + k * .3, s * W / 2, zd + 1.2)], .012, 4, detail=2) for k in range(5)]
            b.box(0, s * W / 2 - .07, zd + 1.22, L, s * W / 2 + .07, zd + 1.3, bevel=.01, light='vert')
            b.box(x0, s * (W / 2 - 3) - .12, zd - .1, x1, s * (W / 2 - 3) + .12, zd + .28, bevel=.02, mat='pale granite')
        n = 14; X = np.linspace(x0, x1, n + 1); up = lambda x: zd + 1.2 + H * (1 - (2 * (x - x0) / S - 1) ** 2); lo = lambda x: zd + .6
        for y in ribs:
            for a, c in zip(X, X[1:]):
                for e in (-.28, .28): b.tube([(a, y + e, up(a)), (c, y + e, up(c))], .13, 6)
                b.box(a, y - .3, lo(a) - .15, c, y + .3, lo(a) + .15, bevel=.01, light='vert')
                for e in (-.2, .2): b.tube([(a, y + e, lo(a)), (a, y + e, up(a))], .09, 5); b.tube([(a, y + e, lo(a)), (c, y + e, up(c))] if (a + c) / 2 < (x0 + x1) / 2 else [(a, y + e, up(a)), (c, y + e, lo(c))], .06, 5)
        for x in X[4:-4]:
            for y0, y1 in zip(ribs, ribs[1:]): z = up(x); b.tube([(x, y0, z), (x, y1, z)], .11, 6); b.tube([(x, y0, z - .9), (x, y1, z - .9)], .07, 5); m = 6; ys = np.linspace(y0, y1, m + 1); [b.tube([(x, p, z - (.9 if k % 2 else 0)), (x, q, z - (0 if k % 2 else .9))], .04, 4, detail=1) for k, (p, q) in enumerate(zip(ys, ys[1:]))]
        with b.using(mat='facade stone', tint=colour(o.get('stone'), 'pale stone')):                   # gateways
            for x in (1.6, L - 1.6):
                for y in (*ribs[:1], *ribs[2:], ribs[1]):
                    b.box(x - 1.2, y - 1.0, zd - 3, x + 1.2, y + 1.0, zd + 1.0, bevel=.04); b.box(x - 1.0, y - .85, zd + 1.0, x + 1.0, y + .85, zd + 6.4, bevel=.04); b.box(x - 1.25, y - 1.1, zd + 6.4, x + 1.25, y + 1.1, zd + 6.9, bevel=.05); b.box(x - .8, y - .7, zd + 6.9, x + .8, y + .7, zd + 7.6, bevel=.05)
            for x in (-2.0, L - 1.0): b.box(x, -W / 2 - 1, -3, x + 3, W / 2 + 1, zd - .8, bevel=.04)
    R = lambda x, y: tuple(A + d * x + np.array([-d[1], d[0]]) * y)
    for s in (-1, 1): b.colliders.append(('poly', [R(0, s * W / 2 - .1), R(L, s * W / 2 - .1), R(L, s * W / 2 + .1), R(0, s * W / 2 + .1)], zd - 1, zd + 1.3))
    for x in (1.6, L - 1.6): [b.colliders.append(('poly', [R(x - 1.2, y - 1), R(x + 1.2, y - 1), R(x + 1.2, y + 1), R(x - 1.2, y + 1)], zd - 1, zd + 3)) for y in ribs]
def float_stage(b, o, r):
    """floating stage in the bay with a grandstand on the shore behind it. heading = way the audience looks. People walk right along the foot of the stand"""
    W, D = o.get('stage', [120.0, 83.0]); H = o.get('height', 20.0); L = o.get('stand', 200.0); n = int(o.get('rows', 34)); c = o['at']; gap = o.get('gap', 20.0); seats = [(.12, .3, .62), (.75, .14, .12), (.85, .62, .12), (.12, .45, .28), (.8, .8, .78)]; conc = dict(light='vert', mat='painted concrete')
    with b.at(c[0], c[1], 0, rz=180 - o['heading']), b.using(base=-100, grime=.4):
        b.box(-W / 2, -D / 2, -.6, W / 2, D / 2, 1.1, bevel=.1, tint=(.62, .63, .62), **conc); b.quad((-W / 2 + 6, -D / 2 + 5, 1.13), (W / 2 - 6, -D / 2 + 5, 1.13), (W / 2 - 6, D / 2 - 5, 1.13), (-W / 2 + 6, D / 2 - 5, 1.13), light='vert', mat='lawn', tint=(1, 1, 1), step=8)
        for x in (-W * .4, 0, W * .4): b.box(x - 4, D / 2, .3, x + 4, D / 2 + gap - 11.5, 1.0, bevel=.05, tint=(.6, .6, .58), **conc)                # gangways to the quay
        for x in np.arange(-W / 2 + 4, W / 2, 8):                                                    # mooring posts
            for y in (-D / 2 + .7, D / 2 - .7):
                with b.at(x, y, 0): b.lathe([(.16, 1.1), (.16, 1.45), (.1, 1.5), (.24, 1.62), (.2, 1.7), (.001, 1.72)], 8, light='vert', mat='painted metal', tint=(.18, .18, .2), detail=1)
        y0 = D / 2 + gap; z0 = 3.9; rise = (H - z0) / n; run = 34 / n; m = 18; g = float(terrain.height(*b.world([(0, y0 - 2, 0)])[0][:2]))                             # rows of coloured seats, split by aisles
        for i in range(n):
            y, z = y0 + i * run, z0 + i * rise; b.quad((-L / 2, y, z), (L / 2, y, z), (L / 2, y + run, z), (-L / 2, y + run, z), step=5, tint=(.7, .7, .68), **conc); b.quad((-L / 2, y, z - rise), (L / 2, y, z - rise), (L / 2, y, z), (-L / 2, y, z), step=5, tint=(.66, .66, .64), **conc)
            for j in range(m):
                a = -L / 2 + (j + .08) * L / m; e = -L / 2 + (j + .92) * L / m; col = seats[int((j * 7 + i // 5 * 3) % 5)]; near = i < 14
                kk = dict(light='vert', mat='plastic', tint=col, detail=4 if near else 0, step=5); b.quad((a, y + run * .35, z + .40), (e, y + run * .35, z + .40), (e, y + run * .72, z + .40), (a, y + run * .72, z + .40), **kk); b.quad((a, y + run * .72, z + .3), (e, y + run * .72, z + .3), (e, y + run * .72, z + .74), (a, y + run * .72, z + .74), **kk); b.quad((a, y + run * .35, z + .02), (e, y + run * .35, z + .02), (e, y + run * .35, z + .40), (a, y + run * .35, z + .40), **kk)
                if near:                                                                           # separate seats where people come close
                    k = int((e - a) / .5); w = (e - a) / k
                    for q in range(k):
                        x = a + (q + .5) * w; t = tuple(np.array(col) * r.uniform(.88, 1.06)); up = r.random() < .12; b.box(x - .215, y + run * .70, z + .30, x + .215, y + run * .76, z + .74, bevel=0, light='vert', mat='plastic', tint=t, detail=2, skip='z-')
                        b.box(x - .21, y + run * (.60 if up else .30), z + .36, x + .21, y + run * .70, z + (.72 if up else .41), bevel=0, light='vert', mat='plastic', tint=t, detail=2)
            if i % 2 == 0: [b.box(-L / 2 + j * L / m - .45, y - .02, z - rise * .5, -L / 2 + j * L / m + .45, y + run * .5, z + rise * .0 + .001, bevel=0, tint=(.8, .78, .3), detail=2, **conc) for j in range(1, m)]     # painted edges of the aisle steps
        for s in (-1, 1): q = [(s * L / 2, y0, g), (s * L / 2, y0 + 34, g), (s * L / 2, y0 + 34, H), (s * L / 2, y0, z0)]; b.poly(q if s > 0 else q[::-1], tint=(.72, .72, .7), streak=.7, **conc)
        b.quad((L / 2, y0 + 34, g), (-L / 2, y0 + 34, g), (-L / 2, y0 + 34, H + 1), (L / 2, y0 + 34, H + 1), tint=(.74, .74, .72), step=12, streak=.7, **conc)
        # the wall beside the promenade: panels, doors under the seats, stairs up to the first row, railing on top
        bay = L / m; doors = range(2, m - 1, 4); stairs = range(4, m - 1, 4); D0 = [(-L / 2 + (j + .5) * bay - 1.5, -L / 2 + (j + .5) * bay + 1.5) for j in doors]; ST = [-L / 2 + j * bay for j in stairs]; cuts = sorted(D0); x = -L / 2
        for a, e in cuts + [(L / 2, L / 2)]: b.box(x, y0 - .35, g - .4, a, y0 + .1, z0 + .12, bevel=.03, tint=(.76, .76, .74), streak=.9, grime=.7, **conc); x = e
        for j in range(1, m * 3): b.box(-L / 2 + j * bay / 3 - .012, y0 - .356, g, -L / 2 + j * bay / 3 + .012, y0 - .35, z0 + .1, bevel=0, light='vert', mat='painted metal', tint=(.2, .2, .2), detail=1, skip='y+')
        for a, e in D0:
            b.box(a, y0 - .35, z0 - .28, e, y0 + .1, z0 + .12, bevel=.03, tint=(.76, .76, .74), **conc); b.quad((a, y0 + .02, g), (e, y0 + .02, g), (e, y0 + .02, z0 - .28), (a, y0 + .02, z0 - .28), light='vert', mat='painted metal', tint=(.30, .34, .38), step=1)
            for q in (a + .05, (a + e) / 2 - .04, (a + e) / 2 + .04, e - .05): b.box(q - .03, y0 - .02, g, q + .03, y0 + .02, z0 - .28, bevel=.005, light='vert', mat='painted metal', tint=(.2, .23, .26), detail=1)
            b.box((a + e) / 2 - .5, y0 - .42, z0 - .2, (a + e) / 2 + .5, y0 - .36, z0 - .02, bevel=.01, light='vert', mat='lamp', tint=(1, .88, .70), glow=.6)
        rail = dict(light='vert', mat='painted metal', tint=(.62, .64, .66)); gaps = [(q - 1.2, q + 1.2) for q in ST]; x = -L / 2
        for a, e in gaps + [(L / 2, L / 2)]:
            for h, t in ((1.05, .028), (.72, .014), (.40, .014)): b.tube([(x + .1, y0 - .12, z0 + .12 + h), (a - .05, y0 - .12, z0 + .12 + h)], t, 8 if t > .02 else 6, detail=0 if t > .02 else 1, **rail)
            [b.tube([(q, y0 - .12, z0 + .1), (q, y0 - .12, z0 + 1.17)], .022, 6, **rail) for q in np.linspace(x + .1, a - .05, max(2, int((a - x) / 1.9) + 1))]; x = e
        st = 9; tr = .3; rs = (z0 + .12 - g) / st
        for q in ST:
            for i in range(st): b.box(q - 1.2, y0 - .35 - (st - i) * tr, g - .3, q + 1.2, y0 - .35 - (st - 1 - i) * tr, g + (i + 1) * rs, bevel=.012, tint=(.7, .7, .68), **conc); b.box(q - 1.2, y0 - .35 - (st - i) * tr, g + (i + 1) * rs, q + 1.2, y0 - .35 - (st - i) * tr + .05, g + (i + 1) * rs + .004, bevel=0, tint=(.8, .74, .2), detail=2, **conc)
            for s in (-1.17, 1.17): b.tube([(q + s, y0 - .35 - st * tr, g + 1.0), (q + s, y0 - .3, z0 + 1.15)], .024, 8, **rail); [b.tube([(q + s, y0 - .35 - st * tr * u, g + (1 - u) * (z0 + .12 - g)), (q + s, y0 - .35 - st * tr * u, g + (1 - u) * (z0 + .12 - g) + 1.0)], .018, 6, **rail) for u in (.03, .5, .97)]
            f = b.world([(q - 1.25, y0 - .35 - st * tr, 0), (q + 1.25, y0 - .35 - st * tr, 0), (q + 1.25, y0, 0), (q - 1.25, y0, 0)]); b.colliders.append(('poly', [(float(v[0]), float(v[1])) for v in f], g - 1, H))
        f = b.world([(-L / 2, y0 - .35, 0), (L / 2, y0 - .35, 0), (L / 2, y0 + 34.2, 0), (-L / 2, y0 + 34.2, 0)]); b.colliders.append(('poly', [(float(v[0]), float(v[1])) for v in f], g - 1, H))
        for x in (-L / 2 + 6, -L / 6, L / 6, L / 2 - 6):                                        # floodlight masts
            b.tube([(x, y0 + 36, 2), (x, y0 + 36, H + 14)], .35, 8, light='vert', mat='painted metal', tint=(.7, .7, .7)); b.box(x - 2.6, y0 + 35.4, H + 13, x + 2.6, y0 + 35.8, H + 16, bevel=.05, light='vert', mat='painted metal', tint=(.3, .3, .3))
KINDS = {'sands tower': sands_tower, 'sky park': sky_park, 'lotus museum': lotus, 'observation wheel': wheel, 'spiked dome': spiked_dome, 'helix bridge': helix, 'arch bridge': arch_bridge, 'floating stage': float_stage}
def build(o, ctx=None): b = Builder(o['id'], o.get('light_density', 2.0)); KINDS[o['type']](b, o, b.rng); return b
