"""Bakes direct and bounced light for one chunk with Cycles.

Four passes: light for the true normal (colour), then brightness for three tilted normals, which lets
the browser relight bumps in the surface. Large faces go to a lightmap, small parts store light per vertex."""
import sys, os, time, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bscene, oidn, lamps
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt
BASIS = np.array([[math.sqrt(2 / 3), 0, 1 / math.sqrt(3)], [-1 / math.sqrt(6), 1 / math.sqrt(2), 1 / math.sqrt(3)], [-1 / math.sqrt(6), -1 / math.sqrt(2), 1 / math.sqrt(3)]])
LUMA = np.array([.2126, .7152, .0722], np.float32)
def split(g):
    """(map triangles, vertex triangles)"""
    m = g['C'][g['F'][:, 0]] >= 0; return g['F'][m], g['F'][~m]
def compact(F, *arrs): u, inv = np.unique(F, return_inverse=True); return u, inv.reshape(-1, 3), [a[u] for a in arrs]
CLAMP = 0.0                                                                   # stops single stray rays from leaving bright blotches
def _bake(ob, target, spp):
    s = bpy.context.scene; s.cycles.samples = spp; s.cycles.sample_clamp_indirect = CLAMP; bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=0, use_clear=True, target=target)
def despike(img, mask, k=2.2):
    """a stray ray that happens to hit a tiny lamp leaves one glaring point, which the denoiser would smear into a blob: hold each point to what its neighbours receive"""
    L = np.where(mask, img @ LUMA, np.nan); H, W = L.shape; Q = np.pad(L, 2, constant_values=np.nan); N = np.stack([Q[2 + y:2 + y + H, 2 + x:2 + x + W] for y in range(-2, 3) for x in range(-2, 3) if x or y])
    n = np.isfinite(N).sum(0); N = np.sort(np.where(np.isfinite(N), N, np.inf), 0); hi = np.take_along_axis(N, np.clip((n * .72).astype(int), 0, 23)[None], 0)[0]; top = np.where((n >= 6) & np.isfinite(hi), hi * k + 1e-4, np.inf); f = np.where(mask & (L > top), top / np.maximum(L, 1e-9), 1)
    return (img * f[..., None]).astype(np.float32)
def calm(imgs, X, Y, mask, steps=(1, 2), reach=1.1, edge=.3, grain=.08, most=5):
    """Evens out the soft blotches that few light rays leave on plain walls. Only points on the same flat surface are averaged, real shadow edges stay,
    and the colour of the light is smoothed more than its strength. The denoiser leaves patches of a few points as grainy as they came: where neighbours differ
    without any order (grain), larger differences are averaged too. imgs: sky and bounced light only, never the exact light of the lamps."""
    from scipy.ndimage import uniform_filter
    H, W = mask.shape; ok = mask & np.isfinite(X[..., 0]); X = np.where(ok[..., None], X, 1e6).astype(np.float32); Y = np.where(ok[..., None], Y, 0).astype(np.float32)
    L = [np.maximum(a @ LUMA, 1e-4).astype(np.float32) for a in imgs]; C = [(a / l[..., None]).astype(np.float32) for a, l in zip(imgs, L)]
    def rough(l):                                                              # how far points lie from the middle value of their neighbours: nothing along a clean shadow edge, a lot in grain
        Q = np.pad(np.where(ok, np.log(l), np.nan), 1, constant_values=np.nan); N = np.stack([Q[1 + y:1 + y + H, 1 + x:1 + x + W] for y in (-1, 0, 1) for x in (-1, 0, 1)]); n = np.isfinite(N).sum(0); N.sort(0)
        mid = np.take_along_axis(N, np.maximum(n - 1, 0)[None] // 2, 0)[0]; k = ok.astype(np.float32); d = np.where(ok, np.abs(Q[1:-1, 1:-1] - mid), 0).astype(np.float32); return uniform_filter(d, 5) / np.maximum(uniform_filter(k, 5), 1e-3)
    def cut(o, n): return slice(max(0, o), n + min(0, o)), slice(max(0, -o), n + min(0, -o))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(len(imgs)) as pool:
        for s in steps:
            lg = [np.log(l) for l in L]; ed = [edge * np.clip(rough(l) / grain, 1, most) for l in L]; nL = [l.copy() for l in L]; nC = [c.copy() for c in C]; wL = [np.ones((H, W), np.float32) for _ in L]; wC = [np.ones((H, W), np.float32) for _ in L]
            for dy in (-s, 0, s):
                for dx in (-s, 0, s):
                    if not (dx or dy) or abs(dy) >= H or abs(dx) >= W: continue
                    (y0, y1), (x0, x1) = cut(dy, H), cut(dx, W); a, b = (y0, x0), (y1, x1); D = X[a] - X[b]; d2 = np.einsum('...i,...i', D, D); flat = np.abs(np.einsum('...i,...i', D, Y[b])) < .02 + .02 * np.sqrt(np.minimum(d2, 100)); same = np.einsum('...i,...i', Y[a], Y[b]) > .96
                    g = np.where(flat & same & (d2 < (reach * 2) ** 2), np.exp(-d2 / reach ** 2), 0).astype(np.float32) * (.5 if dx and dy else .75)
                    def one(k): q = ((lg[k][a] - lg[k][b]) / ed[k][b]) ** 2; w, v = g * np.exp(-q), g * np.exp(-q / 9); nL[k][b] += w * L[k][a]; wL[k][b] += w; nC[k][b] += v[..., None] * C[k][a]; wC[k][b] += v
                    list(pool.map(one, range(len(imgs))))
            L = [n / w for n, w in zip(nL, wL)]; C = [n / w[..., None] for n, w in zip(nC, wC)]
    return [np.where(ok[..., None], l[..., None] * c, a).astype(np.float32) for l, c, a in zip(L, C, imgs)]
def pane_points(P, N, F, pane):
    """the corners of a pane sit behind its frame, where it is dark: measure further in and just in front of the frame"""
    f = F[pane[F].all(1)]
    if not len(f): return P
    c = P[f].mean(1); n = np.bincount(f.ravel(), minlength=len(P)); m = np.column_stack([np.bincount(f.ravel(), np.repeat(c[:, j], 3), len(P)) for j in range(3)]) / np.maximum(n, 1)[:, None]; k = n > 0; Q = P.copy(); Q[k] = P[k] + (m[k] - P[k]) * .7 + N[k] * .16; return Q
def smooth_vertices(P, N, V, r=.17):
    t = cKDTree(np.hstack([P, N * r * 1.6])); d, i = t.query(np.hstack([P, N * r * 1.6]), k=20, distance_upper_bound=r * 1.5, workers=-1); ok = np.isfinite(d); i = np.where(ok, i, 0)
    L = V @ LUMA; n = ok.sum(1); Q = np.sort(np.where(ok, L[i], np.inf), 1); hi = Q[np.arange(len(Q)), np.clip((n * .7).astype(int), 0, 19)]; top = np.where((n >= 5) & np.isfinite(hi), hi * 2.2 + 1e-4, np.inf); V = V * np.where(L > top, top / np.maximum(L, 1e-9), 1)[:, None]
    w = np.where(ok, np.exp(-(d / r) ** 2 * 2.5), 0); w[:, 0] = np.maximum(w[:, 0], 1e-6); return (V[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
def smooth_sparse(P, N, V):
    """corners of large smooth shapes stand further apart than smooth_vertices reaches: each is averaged with its neighbours at their own spacing, or every triangle would show"""
    K = np.hstack([P, N * 1.2]); d, i = cKDTree(K).query(K, k=13, distance_upper_bound=3.0, workers=-1); ok = np.isfinite(d); gap = np.where(ok[:, 1:5], d[:, 1:5], 3.0).mean(1); on = gap > .25
    if not on.any(): return V
    d, i, ok, r = d[on], np.where(ok, i, 0)[on], ok[on], np.clip(gap[on] * 1.8, .3, 2.2); w = np.where(ok, np.exp(-(d / r[:, None]) ** 2 * 2.5), 0); V = V.copy(); V[on] = (V[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True); return V
def fill(img, mask):
    if mask.all() or not mask.any(): return img
    i = distance_transform_edt(~mask, return_distances=False, return_indices=True); return img[i[0], i[1]]
def leaf_proxy(g):
    """leaf cards are mostly holes: for baking, each becomes a smaller solid patch facing the way its light normal points"""
    from world import surfaces
    S = list(surfaces().values()); isc = np.array([bool(s.get('cards')) for s in S])[g['M']]
    if not isc.any(): return g
    F = g['F'][isc[g['F'][:, 0]]]
    if len(F) % 2 == 0:                                                       # the flat cards of distant trees: shrink each towards its middle
        f = F.reshape(-1, 2, 3); lo = f.min((1, 2)); ok = (f - lo[:, None, None] == np.array([[0, 1, 3], [0, 3, 2]])).all((1, 2))
        if ok.mean() > .95: lo = lo[ok]; P = g['P'].copy(); i = lo[:, None] + np.arange(4); c = P[i].mean(1, keepdims=True); P[i] = c + (P[i] - c) * .6; return dict(g, P=P)
    f = F.reshape(-1, 4, 3) if len(F) % 4 == 0 else F[:0].reshape(-1, 4, 3); lo = f.min((1, 2)); ok = (f.max((1, 2)) - lo) == 5; ok &= (f - lo[:, None, None] == np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4]])).all((1, 2)); lo = lo[ok]
    if len(lo) == 0: return g
    P = g['P'].copy(); Q = P[lo[:, None] + np.arange(6)]; c = Q.mean(1); size = np.linalg.norm(Q[:, 1] - Q[:, 0], axis=1); n = g['N'][lo]; up = np.where(np.abs(n[:, 2:3]) > .9, [[0, 1, 0]], [[0, 0, 1]]); T = np.cross(up, n); T /= np.linalg.norm(T, axis=1, keepdims=True); B = np.cross(n, T); h = (size * .30)[:, None]
    for k, (u, v) in enumerate(((-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1))): P[lo + k] = c + T * h * u + B * h * v
    return dict(g, P=P)
def is_leaf(g):
    from world import surfaces
    return np.array([bool(s.get('cards')) for s in surfaces().values()])[g['M']]
def sites(P, N, soft, cell=.11, leaf=.38):
    """small parts share light samples (a draft more widely): vertices close together and facing the same way use one. soft marks leaves, which share more widely"""
    from numpy import round as rd
    k = np.column_stack([np.floor(P / np.where(soft, leaf, cell)[:, None]), rd(N * np.where(soft, .8, 1.45)[:, None]), soft]).astype(np.int32); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); m = len(first); c = np.bincount(inv, minlength=m)[:, None]
    A = lambda X: np.column_stack([np.bincount(inv, X[:, j], m) for j in range(3)]) / c
    n = A(N); bad = np.linalg.norm(n, axis=1) < .2; n[bad] = N[first][bad]; n[np.linalg.norm(n, axis=1) < 1e-6] = [0, 0, 1]; n /= np.linalg.norm(n, axis=1, keepdims=True); p = A(P); q = P[first]; near = q + np.clip(p - q, -.03, .03); near -= n * ((near - q) * n).sum(1, keepdims=True); sf = soft[first]; return near + n * np.where(sf, .06, .004)[:, None], n, inv, sf
def covered(p, n, soft, P, F, reach=.07):
    """samples lying under something else, such as the upper end of a scale below the next one: their darkness would leak on to the part you see"""
    from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
    if not len(F): return np.zeros(len(p), bool)
    s = rs.EmbreeScene(); keep = TriangleMesh(s, P[F].astype(np.float32)); hit = s.run((p + n * .002).astype(np.float32), n.astype(np.float32), dists=np.full(len(p), reach, np.float32), query='OCCLUDED'); return (np.asarray(hit) >= 0) & ~soft
def borrow(p, n, hid, V, r=.45, shade=1.0):
    """gives covered samples the light of the nearest open ones that face the same way; shade below 1 keeps a soft shadow where two parts meet"""
    if not hid.any() or hid.all(): return V
    K = np.hstack([p, n * .35]); d, i = cKDTree(K[~hid]).query(K[hid], k=6, distance_upper_bound=r, workers=-1); ok = np.isfinite(d); w = np.where(ok, 1 / (d + .01) ** 2, 0); src = V[~hid][np.where(ok, i, 0)]; t = w.sum(1); some = t > 0; new = V[hid].copy(); new[some] = ((src * w[..., None]).sum(1) / np.maximum(t, 1e-9)[:, None])[some] * shade; V = V.copy(); V[hid] = new; return V
def site_mesh(p, n, mat):
    up = np.where(np.abs(n[:, 2:3]) > .9, [[1., 0, 0]], [[0, 0, 1.]]); T = np.cross(up, n); T /= np.linalg.norm(T, axis=1, keepdims=True); B = np.cross(n, T); r = .004; m = len(p); V = np.stack([p + T * r, p - T * r * .5 + B * r * .87, p - T * r * .5 - B * r * .87], 1).reshape(-1, 3); ob = bscene.mesh('sites', V, np.arange(m * 3).reshape(-1, 3), np.repeat(n, 3, 0), np.full((m * 3, 3), .5), np.zeros((m * 3, 3)), mat=mat)
    for k in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_camera', 'visible_volume_scatter'): setattr(ob, k, False)
    return ob
def sort_lamps(g, emi, pane, lampsrc, blockers):
    F = g['F']; on = (emi[F].max((1, 2)) > .5) & ~pane[F[:, 0]]; far = on & (g['D'][F[:, 0]] == 4); F, on = F[~far], on[~far]      # the far stand-ins of neon tubes would count twice
    lampsrc.append((g['P'], F[on], emi)); blockers.append((g['P'], F[~on]))
def texels(g, sheet):
    """place and normal of every point of the light map"""
    import build; q = dict(g); X = build.texel_positions(g, sheet); q['P'] = g['N']; Y = build.texel_positions(q, sheet); return X, Y / np.maximum(np.linalg.norm(Y, axis=-1, keepdims=True), 1e-9)
def bake(g, sheet, state, context=(), spp=64, dir_spp=24, leaves=None, log=print):
    """g: joined chunk with LUV. context: other joined chunks that cast shadow and bounce light."""
    g = leaf_proxy(g); context = [leaf_proxy(q) for q in context]; t0 = time.time(); s = bscene.reset(); s.render.use_persistent_data = True; mat = bscene.material(); col, emi = bscene.vertex_shading(g, state); pane = bscene.panes(g); Fm, Fv = split(g); lampsrc, blockers = [], []; sort_lamps(g, emi, pane, lampsrc, blockers); W, H = sheet['w'], sheet['h']; obs = {}
    if len(Fm): u, f, (P, N, c, e, L, w) = compact(Fm, g['P'], g['N'], col, emi, g['LUV'], pane); obs['map'] = bscene.mesh('map', P, f, N, c, e, uv=L, mat=mat, pane=w)
    if len(Fv): uv_, f, (Pv, Nv, c, e, w) = compact(Fv, g['P'], g['N'], col, emi, pane); bscene.mesh('small', Pv, f, Nv, c, e, mat=mat, pane=w); Ps, Ns, inv, soft = sites(pane_points(Pv, Nv, f, w), Nv, is_leaf(g)[uv_], *((.24, .8) if spp <= 8 else ())); obs['vert'] = site_mesh(Ps, Ns, mat); hid = covered(Ps, Ns, soft, g['P'], g['F'][~is_leaf(g)[g['F'][:, 0]]]); log(f'  {len(Pv)} small vertices share {len(Ps)} samples, {int(hid.sum())} of them covered', flush=True)
    for i, q in enumerate(context): c, e = bscene.vertex_shading(q, state); w = bscene.panes(q); bscene.mesh(f'ctx{i}', q['P'], q['F'], q['N'], c, e, mat=mat, pane=w); sort_lamps(q, e, w, lampsrc, blockers)
    if leaves is not None:
        lm = bscene.leaf_material()
        for i, (P, F, c) in enumerate(leaves): bscene.mesh(f'leaf{i}', P, F, None, c, None, mat=lm)
    global CLAMP; CLAMP = 3.6 * 2 ** state['exposure']['ev']; bscene.world(state); im = None
    if 'map' in obs: im = bpy.data.images.new('light', W, H, float_buffer=True, is_data=True, alpha=True); [bscene.bake_into(m, im) for m in obs['map'].data.materials]
    if 'vert' in obs: a = obs['vert'].data.attributes.new('light', 'FLOAT_COLOR', 'POINT'); obs['vert'].data.color_attributes.active_color = a
    out = {}; res = {k: [] for k in obs}
    for p in range(4 if dir_spp else 1):                                       # dir_spp 0: sky and bounced light come from everywhere, only lamps keep their direction. Four times faster
        d = (0, 0, 1) if p == 0 else BASIS[p - 1]; bscene.tilt(*map(float, d)); q = spp if p == 0 else dir_spp
        t1 = time.time(); tm = 0                                             # every shared sample is baked at three points, so it needs fewer rays
        if 'map' in obs:
            _bake(obs['map'], 'IMAGE_TEXTURES', q); a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); tm = time.time() - t1; a = a.reshape(H, W, 4); mask = a[..., 3] > .5; res['map'].append((a[..., :3].copy(), mask))
        if 'vert' in obs:
            _bake(obs['vert'], 'VERTEX_COLORS', max(3, round(q * .45))); m = len(obs['vert'].data.vertices); a = np.empty(m * 4, np.float32); obs['vert'].data.attributes['light'].data.foreach_get('color', a); res['vert'].append(a.reshape(-1, 3, 4)[..., :3].mean(1))
        log(f'  pass {p} {time.time() - t0:.0f}s (map {tm:.0f}s)', flush=True)
    t1 = time.time(); white = 2 ** state['exposure']['ev']; X, Y = texels(g, sheet) if 'map' in obs else (np.zeros((0, 0, 3)),) * 2; on = (res['map'][0][1] & np.isfinite(X[..., 0])) if 'map' in obs else np.zeros((0, 0), bool); nm = int(on.sum()); D = lamps.direct(np.concatenate([X[on].reshape(-1, 3)] + ([Ps] if 'vert' in obs else [])), np.concatenate([Y[on].reshape(-1, 3)] + ([Ns] if 'vert' in obs else [])), lampsrc, blockers, BASIS, white * (3.5 if spp <= 8 else 1)); log(f'  lamps {time.time() - t1:.0f}s', flush=True)
    if 'map' in obs:
        def with_lamps(k, e): v = np.zeros((H, W, 3), np.float32); v[on] = D[:nm, k]; return e + np.maximum(oidn.denoise(fill(v, on)), 0)
        mask = res['map'][0][1]; soft_light = calm([oidn.denoise(fill(despike(a, m), m)) for a, m in res['map'][:4 if dir_spp else 1]], X, Y, mask) * (1 if dir_spp else 4); E = [with_lamps(k, a) for k, a in enumerate(soft_light)]; E = [np.maximum(fill(e, mask), 0) for e in E]; r = np.stack([e @ LUMA for e in E[1:]], -1) + 1e-5; r /= r.sum(-1, keepdims=True); out['map'], out['map_dir'] = E[0], r[..., :2].astype(np.float32); out['mask'] = mask
    else: out.update(map=np.zeros((H, W, 3), np.float32), map_dir=np.full((H, W, 2), 1 / 3, np.float32), mask=np.zeros((H, W), bool))
    V = np.zeros((len(g['P']), 3), np.float32); R = np.full((len(g['P']), 2), 1 / 3, np.float32)
    if 'vert' in obs:
        res['vert'] = [borrow(Ps, Ns, hid, a) for a in res['vert']]
        for a in res['vert']:                                                    # a crown is lit as one soft body, not card by card
            for on, rad in ((soft, .85), (~soft, .17)):
                if on.any(): a[on] = smooth_vertices(Ps[on], Ns[on], a[on], rad)
            if (~soft).any(): a[~soft] = smooth_sparse(Ps[~soft], Ns[~soft], a[~soft])
        if not dir_spp: res['vert'] = res['vert'] * 4
        E = [borrow(Ps, Ns, hid, a + D[nm:, k], shade=.88)[inv] for k, a in enumerate(res['vert'])]; r = np.stack([e @ LUMA for e in E[1:]], -1) + 1e-5; r /= r.sum(-1, keepdims=True); V[uv_] = np.maximum(E[0], 0); R[uv_] = r[:, :2]
    out['vert'], out['vert_dir'] = V, R; log(f'  baked {W}x{H}, {len(Fv)} small tris in {time.time() - t0:.0f}s', flush=True); return out
if __name__ == '__main__':
    import compile as comp, worldio, atlas, fnmatch
    obs = [o for d in worldio.districts() for o in worldio.read(d)['objects'] if fnmatch.fnmatch(o['id'], sys.argv[1])]; g = comp.join([comp.build_object(o) for o in obs]); sh = atlas.layout(g); print(sh, len(g['charts']), 'charts', len(g['F']), 'tris', len(g['P']), 'verts', 'map tris', len(split(g)[0]))
    r = bake(g, sh, bscene.light_state('blue-hour'), spp=int(sys.argv[2]), dir_spp=int(sys.argv[3])); from PIL import Image
    m = r['map'][::-1]; Image.fromarray((np.clip(m / 40, 0, 1) ** .45 * 255).astype(np.uint8)).save(sys.argv[4])
