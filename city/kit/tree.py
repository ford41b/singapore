"""Trees grown by code. species: 'rain tree', 'palm', 'broadleaf', 'hedge palm'. Leaves are cards from the foliage picture;
a tenth of them always show, the rest appear as you come closer, so distant trees stay cheap."""
import math
import numpy as np
from scipy.spatial import cKDTree
from mesh import Builder, unit, rng_of
from world import colour
import terrain
CELL = {'rain': (0, 0), 'broad': (1, 0), 'palm': (0, 1), 'dense': (1, 1)}
def cell_uv(name, u, v):
    cx, cy = CELL[name]; return np.stack([(cx + u) / 2, 1 - (cy + 1 - v) / 2], -1)          # v runs up the picture
def grow(r, attractors, trunk, step, reach, kill, up=.0, limit=160):
    """space colonisation: branches reach towards free light. Returns nodes and parents"""
    P = [np.array(p, float) for p in trunk]; par = [-1] + list(range(len(P) - 1)); A = attractors.copy()
    for it in range(limit):
        t = cKDTree(np.array(P)); d, i = t.query(A, distance_upper_bound=reach); ok = np.isfinite(d)
        if not ok.any(): break
        dirs = {}
        for a, n in zip(np.where(ok)[0], i[ok]): v = A[a] - P[n]; dirs.setdefault(int(n), []).append(v / (np.linalg.norm(v) + 1e-9))
        new = []
        for n, vs in dirs.items():
            v = np.mean(vs, 0) + r.normal(0, .16, 3) + [0, 0, up]
            if par[n] >= 0: w = P[n] - P[par[n]]; v = v + .35 * w / (np.linalg.norm(w) + 1e-9)
            L = np.linalg.norm(v)
            if L < .15: continue
            new.append((P[n] + v / L * step, n))
        if not new: break
        q = np.array([p for p, _ in new]); dd, _ = t.query(q); add = [(p, n) for (p, n), e in zip(new, dd) if e > step * .3]
        if not add: break
        for p, n in add: P.append(p); par.append(n)
        d, _ = cKDTree(np.array(P)).query(A); A = A[d > kill]
        if len(A) == 0: break
    return np.array(P), np.array(par)
def radii(P, par, tip, trunk_r):
    """thickness adds up from the twigs so that the trunk comes out at trunk_r"""
    n = len(P); w = np.zeros(n); kids = np.bincount(par[par >= 0], minlength=n); power = math.log(max(2, (kids == 0).sum())) / math.log(trunk_r / tip)
    for i in range(n - 1, -1, -1):
        if kids[i] == 0: w[i] = tip ** power
        if par[i] >= 0: w[par[i]] += w[i]
    r = w ** (1 / power); return r * trunk_r / r[0], kids
def limbs(b, P, par, R, kids, mat, seg=lambda r: 10 if r > .2 else 7 if r > .07 else 5 if r > .03 else 3, thin=.02, tint=(1, 1, 1)):
    """chains of nodes become smooth tapering tubes"""
    ch = [[] for _ in P]
    for i, p in enumerate(par): (ch[p].append(i) if p >= 0 else None)
    stack = [(0, None)]
    while stack:
        s, frm = stack.pop(); line = ([frm] if frm is not None else []) + [s]; i = s
        while ch[i]:
            k = max(ch[i], key=lambda c: R[c]); [stack.append((c, i)) for c in ch[i] if c != k]; line.append(k); i = k
        r = R[line].copy(); (r.__setitem__(0, min(r[0], r[1] * 1.25)) if frm is not None and len(r) > 1 else None); p = P[line]
        if r.max() < thin or len(line) < 2: continue
        keep = [0] + [j for j in range(1, len(line) - 1) if j % (1 if r[j] > .12 else 2) == 0] + [len(line) - 1]; p, r = p[keep], r[keep]; p = p.copy(); p[1:-1] = .5 * p[1:-1] + .25 * (p[:-2] + p[2:]); m = float(r.max()); b.tube(p, r, seg(m), mat=mat, tint=tint, detail=0 if m > .07 else 1 if m > .035 else 2, base=-100)
def cards(b, C, N, U, size, cell, r, detail, tint, bend=.18, light_n=None, sway=1.0):
    """leaf sprays: centre, facing, up direction, size. Two segments with a soft bend"""
    n = len(C); N = N / np.linalg.norm(N, axis=1, keepdims=True); S = np.cross(U, N); S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-6); U = np.cross(N, S); s = size[:, None] / 2; ln = N if light_n is None else light_n; P, NN, UV = [], [], []
    for v, dz in ((0, -bend), (.5, 0), (1, -bend)):
        for u in (0, 1): P.append(C + S * s * (2 * u - 1) + U * s * (2 * v - 1) + N * s * dz * 2); NN.append(ln); UV.append(np.tile(cell_uv(cell, np.array(u * .985 + .0075), np.array(v * .985 + .0075)), (n, 1)))
    P = np.stack(P, 1).reshape(-1, 3); NN = np.stack(NN, 1).reshape(-1, 3); UV = np.stack(UV, 1).reshape(-1, 2); f = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4]]); F = (np.arange(n)[:, None, None] * 6 + f).reshape(-1, 3); T = np.repeat(np.clip(np.array(tint) * r.uniform(.8, 1.12, (n, 1)) * np.column_stack([r.uniform(.9, 1.12, n), np.ones(n), r.uniform(.85, 1.05, n)]), 0, 1), 6, 0); order = np.arange(n); D = np.repeat(detail, 6)
    for d in np.unique(detail):
        k = D == d; idx = np.where(k)[0]; mp = -np.ones(len(k), int); mp[idx] = np.arange(len(idx)); b.add(P[idx], NN[idx], UV[idx], mp[F[k[F[:, 0]]]], mat='foliage', tint=T[idx], detail=int(d), uvoff=False, streak=sway, base=-100)
def levels(r, n, share=(.34, .30, .36)):
    """which leaves stay in the distance"""
    return r.choice([0, 1, 2], n, p=share)
def rain_tree(b, o, r):
    H, W = o.get('height', 17.0), o.get('spread', 24.0) / 2; fork = H * r.uniform(.20, .27); lean = r.uniform(-.6, .6, 2); n = int(1700 * (W / 12) ** 2); a = r.uniform(0, 2 * math.pi, n); q = np.sqrt(r.uniform(0, 1, n)); lob = 1 + .16 * np.sin(a * 3 + r.uniform(0, 6)) + .10 * np.sin(a * 5 + r.uniform(0, 6)); X = np.stack([np.cos(a) * q * W * lob, np.sin(a) * q * W * lob], 1); top = H * (1 - .30 * q ** 2.2); A = np.column_stack([X, top - r.uniform(0, 1, n) ** 1.6 * H * .24])
    trunk = [(0, 0, 0), (.05, 0, fork * .33), (.12 * lean[0], .12 * lean[1], fork * .66), (.3 * lean[0], .3 * lean[1], fork)]; k = r.integers(4, 6); P, par = [np.array(t, float) for t in trunk], [-1, 0, 1, 2]
    for i in range(k):                                                   # big limbs rise and spread like the ribs of an umbrella
        an = 2 * math.pi * (i + r.uniform(-.25, .25)) / k; last = 3; p = P[3].copy(); el = r.uniform(.75, 1.05)
        for j in range(int(W * .5)): el *= .86; an += r.uniform(-.12, .12); p = p + np.array([math.cos(an) * math.cos(el), math.sin(an) * math.cos(el), math.sin(el)]) * .8; P.append(p); par.append(last); last = len(P) - 1
    P0, par0 = np.array(P), np.array(par); A2 = A; Pn, pn = _grow_from(r, P0, par0, A2, .5, 6.0, .75); R, kids = radii(Pn, pn, .016, o.get('trunk', .02 * H + .16)); R[:2] = [R[0] * 1.5, R[1] * 1.08]; limbs(b, Pn, pn, R, kids, 'rain tree bark', tint=(.95, .93, .9))
    tips = np.where((R < .05) & (np.arange(len(Pn)) > len(P0)))[0]; rep = max(1, round(o.get('density', 1) * 7600 * (W / 12) ** 2 / max(len(tips), 1))); C = np.repeat(Pn[tips], rep, 0) + r.normal(0, [.5, .5, .24], (len(tips) * rep, 3)); m = len(C); out = C - [lean[0] * .3, lean[1] * .3, H * .52]; out /= np.linalg.norm(out, axis=1, keepdims=True); N = np.column_stack([r.normal(0, .62, (m, 2)), np.ones(m)]) + out * [.5, .5, .2]; U = np.column_stack([out[:, :2] + r.normal(0, .7, (m, 2)), r.normal(0, .1, m)]); ln = out + [0, 0, .5] + r.normal(0, .22, (m, 3)); cards(b, C, N, U, r.uniform(.72, 1.2, m), 'rain', r, levels(r, m), o.get('tint', (.42, .50, .30)), light_n=ln / np.linalg.norm(ln, axis=1, keepdims=True))
    return R[0]
def _grow_from(r, P, par, A, step, reach, kill):
    Pn, pn = grow(r, A, P, step, reach, kill); pn[:len(par)] = par; return Pn, pn
def broadleaf(b, o, r):
    """an upright street tree with glossy leaves"""
    H, W = o.get('height', 9.0), o.get('spread', 6.0) / 2; fork = H * r.uniform(.26, .34); n = int(520 * W / 3); d = r.normal(0, 1, (n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); q = r.uniform(.25, 1, n) ** .5; c = np.array([0, 0, fork + (H - fork) * .52]); A = c + d * q[:, None] * [W, W, (H - fork) * .5] * .55; k = int(r.integers(8, 12)); e = r.normal(0, 1, (k, 3)); e /= np.linalg.norm(e, axis=1, keepdims=True); hub = c + e * r.uniform(.45, .72, (k, 1)) * [W, W, (H - fork) * .5]; g = r.integers(0, k, n); A = np.vstack([A[: n // 4], hub[g] + d * (q * r.uniform(.30, .46, k)[g] * W)[:, None] * [1, 1, .72]])[: n + n // 4];      # foliage gathers in clumps with gaps between
    P = np.array([(0, 0, 0), (.02, .02, fork * .5), (.05, -.03, fork), (.02, .04, fork * 1.25)]); par = np.array([-1, 0, 1, 2]); Pn, pn = _grow_from(r, P, par, A, .28, 4.0, .42); R, kids = radii(Pn, pn, .008, o.get('trunk', .012 * H + .04)); R[0] *= 1.35; limbs(b, Pn, pn, R, kids, 'rain tree bark', thin=.011, tint=(1.0, .98, .95))
    tips = np.where((R < .03) & (np.arange(len(Pn)) > 4))[0]; rep = max(1, round(o.get('density', 1) * 1900 * (W / 3) ** 2 / max(len(tips), 1))); C = np.repeat(Pn[tips], rep, 0) + r.normal(0, .2, (len(tips) * rep, 3)); m = len(C); out = C - c; out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-6; near = C - hub[cKDTree(hub).query(C)[1]]; near /= np.linalg.norm(near, axis=1, keepdims=True) + 1e-6; N = out * .3 + r.normal(0, .75, (m, 3)) + [0, 0, .3]; U = near * .6 + r.normal(0, .45, (m, 3)) + [0, 0, .15]; ln = out * .6 + near * .8 + r.normal(0, .12, (m, 3)) + [0, 0, .25]; cards(b, C, N, U, r.uniform(.42, .78, m), 'broad', r, levels(r, m), o.get('tint', (.44, .5, .32)), light_n=ln / np.linalg.norm(ln, axis=1, keepdims=True)); return R[0]
def palm(b, o, r):
    H = o.get('height', 10.0); n = o.get('fronds', 19); L0 = o.get('frond', 3.4); lean = r.uniform(-.05, .05, 2) * H; t = np.linspace(0, 1, 14); p = np.column_stack([lean[0] * t ** 2, lean[1] * t ** 2, H * t]); R = (.17 + .10 * np.exp(-t * 9) - .045 * t) * o.get('girth', 1.0); b.tube(p, R, 14, mat='palm bark', tint=(.95, .93, .88), base=0); top = p[-1]
    with b.at(*top): b.lathe([(.13, -.1), (.16, .15), (.12, .7), (.05, 1.1), (.001, 1.15)], 10, mat='painted timber', tint=(.42, .50, .22), base=-100)
    for i in range(n):
        az = 2.399963 * i + r.uniform(-.2, .2); k = i / n; el0 = math.radians(82 - 104 * k ** .8 + r.uniform(-6, 6)); L = L0 * r.uniform(.88, 1.08); m = 9; q = [top + [0, 0, .75 - .6 * k]]; e = el0
        for j in range(m): q.append(q[-1] + L / m * np.array([math.cos(az) * math.cos(e), math.sin(az) * math.cos(e), math.sin(e)])); e -= math.radians(5.5 + 5.5 * j / m + 5 * k)
        q = np.array(q); tan = np.gradient(q, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True); S = np.array([-math.sin(az), math.cos(az), 0]); up = np.cross(tan, S) * -1; up = np.where(up[:, 2:3] < 0, -up, up) if e > -1.3 else up; s = np.linspace(0, 1, m + 1); hw = L * .30; roll = r.uniform(-.25, .25); P, N, UV, F = [], [], [], []
        for side in (1, -1):
            w = S * side * math.cos(.45) - np.array([0, 0, 1]) * np.sin(.45 + .2 * s[:, None]); b0 = sum(len(x) for x in P); P += [q, q + w * hw]; nn = np.cross(tan, w) * side; nn /= np.linalg.norm(nn, axis=1, keepdims=True); nn = np.where(nn[:, 2:3] < 0, -nn, nn); nn = nn * .5 + [0, 0, .5] + .3 * tan; N += [nn, nn]; UV += [cell_uv('palm', s * .985, np.full(m + 1, .5)), cell_uv('palm', s * .985, np.full(m + 1, .5 + side * .46))]; j = np.arange(m); F += [np.stack([b0 + j, b0 + j + 1, b0 + m + 2 + j], 1), np.stack([b0 + j, b0 + m + 2 + j, b0 + m + 1 + j], 1)]
        g = r.uniform(.8, 1.1); dry = i >= n - 2 and r.random() < .5; b.add(np.vstack(P), np.vstack(N), np.vstack(UV), np.vstack(F), mat='foliage', tint=(.62 * g, .5 * g, .34 * g) if dry else (.44 * g, .5 * g, .40 * g), uvoff=False, streak=1.3, base=-100)
        b.tube(q[:6], np.linspace(.03, .008, 6), 5, mat='painted timber', tint=(.45, .48, .22), detail=1, base=-100)
    return R[0]
def build(o, ctx=None):
    b = Builder(o['id'], 10.0); r = b.rng; x, y = o['at']; z = o.get('ground', float(terrain.height(x, y))); sp = o.get('species', 'broadleaf')
    with b.at(x, y, z - .05, rz=o.get('turn', float(r.uniform(0, 360)))):
        f = {'rain tree': rain_tree, 'broadleaf': broadleaf, 'palm': palm}.get(sp)
        if not f: raise ValueError(f'{o["id"]}: unknown species "{sp}"; choose rain tree, broadleaf or palm')
        R = f(b, o, r)
    if o.get('grate', True) and sp != 'rain tree':
        with b.at(x, y, z): b.box(-.75, -.75, -.1, .75, .75, .012, bevel=.004, mat='worn concrete', tint=(.35, .28, .2), skip='z-', base=-100)
    b.colliders.append(('poly', [(x + R * 1.1 * math.cos(a), y + R * 1.1 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]], z, z + 3)); return b
