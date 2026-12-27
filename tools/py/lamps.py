"""Direct light of lamps, worked out exactly.
Cycles picks lamps at random and most of them are hidden behind walls in a street full of rooms, which leaves blotches unless it runs for hours.
So Cycles does the sky, the sun, the windows and every bounce, and this file adds what each lamp sends straight to a point: one shadow ray per lamp nearby."""
import numpy as np, os, multiprocessing as mp
AXES = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], np.float32)
def frame(N): up = np.where(np.abs(N[:, 2:3]) > .92, [[0, 1., 0]], [[0, 0, 1.]]); T = np.cross(up, N); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9); return T, np.cross(N, T)
def pieces(P, F, E):
    """emitting triangles -> small lamps: place, light sent along the six axes (cd per channel)"""
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; n = np.cross(b - a, c - a); A = np.linalg.norm(n, axis=1) / 2; ok = A > 1e-9; F, n, A, m = F[ok], n[ok] / (2 * A[ok, None]), A[ok], ((a + b + c) / 3)[ok]; L = E[F].mean(1)
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    _, w = np.unique(np.round(P[F.ravel()] * 500).astype(np.int64), axis=0, return_inverse=True); w = w.reshape(-1, 3); k = len(w); _, lab = connected_components(coo_matrix((np.ones(2 * k), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), shape=(w.max() + 1,) * 2), False); lab = lab[w[:, 0]]
    q = np.lexsort((lab,)); lo = np.full((lab.max() + 1, 3), np.inf); np.minimum.at(lo, lab, m); hi = np.full_like(lo, -np.inf); np.maximum.at(hi, lab, m); big = (hi - lo).max(1) > .6; cell = np.where(big[lab, None], np.floor((m - lo[lab]) / .5), 0).astype(np.int64)      # long tubes and wide signs become several
    return gather(np.column_stack([lab, cell]), m, (L * A[:, None])[:, None, :] * np.maximum(n @ AXES.T, 0)[..., None])
def gather(key, m, I):
    _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); k = inv.max() + 1; p = I.sum((1, 2)) + 1e-12; S = lambda v: np.bincount(inv, v, k); W = S(p)
    return np.column_stack([S(m[:, j] * p) / W for j in range(3)]).astype(np.float32), np.stack([np.stack([S(I[:, a, c]) for c in range(3)], -1) for a in range(6)], 1).astype(np.float32)
_G = {}
def _cell(ids):
    G = _G; P, N, B = G['P'][ids], G['N'][ids], G['B'][ids]; out = np.zeros((len(ids), 4, 3), np.float32); lo, hi = P.min(0), P.max(0); rng = np.random.default_rng(int(ids[0]))
    for lev, (Q, I, R, near, far, member) in enumerate(G['lamps']):
        gap = np.linalg.norm(np.maximum(np.maximum(lo - Q, Q - hi), 0), axis=1); c = np.flatnonzero((gap < np.minimum(R, far)))
        for s in range(0, len(c), 256):
            k = c[s:s + 256]; D = Q[k][None] - P[:, None]; d2 = (D * D).sum(-1); d = np.sqrt(d2); l = D / np.maximum(d, 1e-6)[..., None]; cn = (l * N[:, None]).sum(-1); ok = (cn > 0) & (d >= near) & (d < far) & (d < R[k][None]); i, j = np.nonzero(ok)
            if not len(i): continue
            v = l[i, j]; away = np.maximum(-v @ AXES.T, 0) ** 2; J = np.einsum('na,nac->nc', away, I[k[j]]) / (np.pi * np.maximum(d2[i, j], .0025))[:, None]; use = J.max(1) > G['tol']; i, j, v, J = i[use], j[use], v[use], J[use]
            if not len(i): continue
            to = Q[k[j]] if member is None else member(k[j], rng); o = P[i] + N[i] * .006; r = to - o; dist = np.linalg.norm(r, axis=1); r /= np.maximum(dist, 1e-6)[:, None]; hit = G['scene'].run(o.astype(np.float32), r.astype(np.float32), dists=np.maximum(dist - .05, 1e-3).astype(np.float32), query='OCCLUDED') >= 0
            i, v, J = i[~hit], v[~hit], J[~hit]; cs = np.maximum(np.einsum('nbc,nc->nb', B[i], v), 0)
            for b in range(4):
                for ch in range(3): out[:, b, ch] += np.bincount(i, J[:, ch] * cs[:, b], len(ids))
    return ids, out
def direct(P, N, lampsrc, blockers, basis, white, tilt=True):
    """P, N: points and normals. lampsrc: [(P, F, light)], blockers: [(P, F)]. Returns light for the plain normal and the three tilted ones: (n, 4, 3)"""
    from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
    out = np.zeros((len(P), 4, 3), np.float32); L = [pieces(p, f, e) for p, f, e in lampsrc if len(f)]
    if not L or not len(P): return out
    Q, I = np.concatenate([q for q, _ in L]), np.concatenate([i for _, i in L]); tol = .0025 * white; reach = lambda I: np.sqrt(I.max((1, 2)) / (np.pi * tol)); key = np.floor(Q / 2.4).astype(np.int64); Q2, I2 = gather(key, Q, I); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); pw = I.sum((1, 2)).astype(float) + 1e-12; order = np.argsort(inv, kind='stable'); cum = np.cumsum(pw[order]); start = np.r_[0, cum[np.flatnonzero(np.diff(inv[order]))]]; end = np.r_[start[1:], cum[-1]]
    pick = lambda k, rng: Q[order[np.clip(np.searchsorted(cum, start[k] + (end[k] - start[k]) * rng.random(len(k))), 0, len(order) - 1)]]           # far away a group of lamps counts as one, seen through one of its members
    T, B = frame(N); basis = np.concatenate([[[0, 0, 1.]], basis]); BN = np.stack([T * a + B * b + N * c for a, b, c in basis], 1).astype(np.float32); s = rs.EmbreeScene(); keep = [TriangleMesh(s, p[f].astype(np.float32)) for p, f in blockers if len(f)]
    s.run(np.zeros((1, 3), np.float32), np.ones((1, 3), np.float32), dists=np.ones(1, np.float32), query='OCCLUDED')                                 # builds the search tree once, before the work is shared out
    _G.update(P=P.astype(np.float32), N=N.astype(np.float32), B=BN, scene=s, keep=keep, tol=tol, lamps=[(Q, I, reach(I), 0, 9.0, None), (Q2, I2, reach(I2), 9.0, 1e9, pick)])
    _, c = np.unique(np.floor(P / 3).astype(np.int64), axis=0, return_inverse=True); c = c.ravel(); o = np.argsort(c, kind='stable'); jobs = [j for q in np.split(o, np.flatnonzero(np.diff(c[o])) + 1) for j in np.array_split(q, max(1, len(q) // 1500))]
    with mp.get_context('fork').Pool(os.cpu_count()) as ex:
        for i, v in ex.imap_unordered(_cell, jobs, chunksize=8): out[i] = v
    _G.clear(); return out
