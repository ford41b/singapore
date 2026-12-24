"""Bakes direct and bounced light for one chunk with Cycles.

Four passes: light for the true normal (colour), then brightness for three tilted normals, which lets
the browser relight bumps in the surface. Large faces go to a lightmap, small parts store light per vertex."""
import sys, os, time, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bscene, oidn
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
def smooth_vertices(P, N, V, r=.17):
    t = cKDTree(np.hstack([P, N * r * 1.6])); d, i = t.query(np.hstack([P, N * r * 1.6]), k=20, distance_upper_bound=r * 1.5, workers=-1); ok = np.isfinite(d); i = np.where(ok, i, 0); w = np.where(ok, np.exp(-(d / r) ** 2 * 2.5), 0); w[:, 0] = np.maximum(w[:, 0], 1e-6); return (V[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
def fill(img, mask):
    if mask.all() or not mask.any(): return img
    i = distance_transform_edt(~mask, return_distances=False, return_indices=True); return img[i[0], i[1]]
def leaf_proxy(g):
    """leaf cards are mostly holes: for baking, each becomes a smaller solid patch facing the way its light normal points"""
    from world import surfaces
    S = list(surfaces().values()); isc = np.array([bool(s.get('cards')) for s in S])[g['M']]
    if not isc.any(): return g
    F = g['F'][isc[g['F'][:, 0]]]; f = F.reshape(-1, 4, 3) if len(F) % 4 == 0 else F[:0].reshape(-1, 4, 3); lo = f.min((1, 2)); ok = (f.max((1, 2)) - lo) == 5; ok &= (f - lo[:, None, None] == np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4]])).all((1, 2)); lo = lo[ok]
    if len(lo) == 0: return g
    P = g['P'].copy(); Q = P[lo[:, None] + np.arange(6)]; c = Q.mean(1); size = np.linalg.norm(Q[:, 1] - Q[:, 0], axis=1); n = g['N'][lo]; up = np.where(np.abs(n[:, 2:3]) > .9, [[0, 1, 0]], [[0, 0, 1]]); T = np.cross(up, n); T /= np.linalg.norm(T, axis=1, keepdims=True); B = np.cross(n, T); h = (size * .30)[:, None]
    for k, (u, v) in enumerate(((-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1))): P[lo + k] = c + T * h * u + B * h * v
    return dict(g, P=P)
def is_leaf(g):
    from world import surfaces
    return np.array([bool(s.get('cards')) for s in surfaces().values()])[g['M']]
def sites(P, N, soft, cell=.11):
    """small parts share light samples: vertices close together and facing the same way use one. soft marks leaves, which share more widely"""
    from numpy import round as rd
    k = np.column_stack([np.floor(P / np.where(soft, .38, cell)[:, None]), rd(N * np.where(soft, .8, 1.45)[:, None]), soft]).astype(np.int32); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); m = len(first); c = np.bincount(inv, minlength=m)[:, None]
    A = lambda X: np.column_stack([np.bincount(inv, X[:, j], m) for j in range(3)]) / c
    n = A(N); bad = np.linalg.norm(n, axis=1) < .2; n[bad] = N[first][bad]; n[np.linalg.norm(n, axis=1) < 1e-6] = [0, 0, 1]; n /= np.linalg.norm(n, axis=1, keepdims=True); p = A(P); q = P[first]; near = q + np.clip(p - q, -.03, .03); near -= n * ((near - q) * n).sum(1, keepdims=True); sf = soft[first]; return near + n * np.where(sf, .06, .004)[:, None], n, inv, sf
def site_mesh(p, n, mat):
    up = np.where(np.abs(n[:, 2:3]) > .9, [[1., 0, 0]], [[0, 0, 1.]]); T = np.cross(up, n); T /= np.linalg.norm(T, axis=1, keepdims=True); B = np.cross(n, T); r = .004; m = len(p); V = np.stack([p + T * r, p - T * r * .5 + B * r * .87, p - T * r * .5 - B * r * .87], 1).reshape(-1, 3); ob = bscene.mesh('sites', V, np.arange(m * 3).reshape(-1, 3), np.repeat(n, 3, 0), np.full((m * 3, 3), .5), np.zeros((m * 3, 3)), mat=mat)
    for k in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_camera', 'visible_volume_scatter'): setattr(ob, k, False)
    return ob
def bake(g, sheet, state, context=(), spp=64, dir_spp=24, leaves=None, log=print):
    """g: joined chunk with LUV. context: other joined chunks that cast shadow and bounce light."""
    g = leaf_proxy(g); context = [leaf_proxy(q) for q in context]; t0 = time.time(); s = bscene.reset(); s.render.use_persistent_data = True; mat = bscene.material(); col, emi = bscene.vertex_shading(g, state); Fm, Fv = split(g); W, H = sheet['w'], sheet['h']; obs = {}
    if len(Fm): u, f, (P, N, c, e, L) = compact(Fm, g['P'], g['N'], col, emi, g['LUV']); obs['map'] = bscene.mesh('map', P, f, N, c, e, uv=L, mat=mat)
    if len(Fv): uv_, f, (Pv, Nv, c, e) = compact(Fv, g['P'], g['N'], col, emi); bscene.mesh('small', Pv, f, Nv, c, e, mat=mat); Ps, Ns, inv, soft = sites(Pv, Nv, is_leaf(g)[uv_]); obs['vert'] = site_mesh(Ps, Ns, mat); log(f'  {len(Pv)} small vertices share {len(Ps)} samples', flush=True)
    for i, q in enumerate(context): c, e = bscene.vertex_shading(q, state); bscene.mesh(f'ctx{i}', q['P'], q['F'], q['N'], c, e, mat=mat)
    if leaves is not None:
        lm = bscene.leaf_material()
        for i, (P, F, c) in enumerate(leaves): bscene.mesh(f'leaf{i}', P, F, None, c, None, mat=lm)
    global CLAMP; CLAMP = 3.6 * 2 ** state['exposure']['ev']; bscene.world(state); n = mat.node_tree.nodes; im = None
    if 'map' in obs: im = bpy.data.images.new('light', W, H, float_buffer=True, is_data=True, alpha=True); t = n.new('ShaderNodeTexImage'); t.image = im; n.active = t; t.select = True
    if 'vert' in obs: a = obs['vert'].data.attributes.new('light', 'FLOAT_COLOR', 'POINT'); obs['vert'].data.color_attributes.active_color = a
    out = {}; res = {k: [] for k in obs}
    for p in range(4):
        d = (0, 0, 1) if p == 0 else BASIS[p - 1]; bscene.tilt(*map(float, d)); q = spp if p == 0 else dir_spp
        t1 = time.time(); tm = 0                                             # every shared sample is baked at three points, so it needs fewer rays
        if 'map' in obs:
            _bake(obs['map'], 'IMAGE_TEXTURES', q); a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); tm = time.time() - t1; a = a.reshape(H, W, 4); mask = a[..., 3] > .5; res['map'].append((a[..., :3].copy(), mask))
        if 'vert' in obs:
            _bake(obs['vert'], 'VERTEX_COLORS', max(3, round(q * .45))); m = len(obs['vert'].data.vertices); a = np.empty(m * 4, np.float32); obs['vert'].data.attributes['light'].data.foreach_get('color', a); res['vert'].append(a.reshape(-1, 3, 4)[..., :3].mean(1))
        log(f'  pass {p} {time.time() - t0:.0f}s (map {tm:.0f}s)', flush=True)
    if 'map' in obs:
        E = [oidn.denoise(fill(a, m)) for a, m in res['map']]; mask = res['map'][0][1]; E = [np.maximum(fill(e, mask), 0) for e in E]; r = np.stack([e @ LUMA for e in E[1:]], -1) + 1e-5; r /= r.sum(-1, keepdims=True); out['map'], out['map_dir'] = E[0], r[..., :2].astype(np.float32); out['mask'] = mask
    else: out.update(map=np.zeros((H, W, 3), np.float32), map_dir=np.full((H, W, 2), 1 / 3, np.float32), mask=np.zeros((H, W), bool))
    V = np.zeros((len(g['P']), 3), np.float32); R = np.full((len(g['P']), 2), 1 / 3, np.float32)
    if 'vert' in obs:
        for a in res['vert']:                                                    # a crown is lit as one soft body, not card by card
            for on, rad in ((soft, .85), (~soft, .17)):
                if on.any(): a[on] = smooth_vertices(Ps[on], Ns[on], a[on], rad)
        E = [a[inv] for a in res['vert']]; r = np.stack([e @ LUMA for e in E[1:]], -1) + 1e-5; r /= r.sum(-1, keepdims=True); V[uv_] = np.maximum(E[0], 0); R[uv_] = r[:, :2]
    out['vert'], out['vert_dir'] = V, R; log(f'  baked {W}x{H}, {len(Fv)} small tris in {time.time() - t0:.0f}s', flush=True); return out
if __name__ == '__main__':
    import compile as comp, worldio, atlas, fnmatch
    obs = [o for d in worldio.districts() for o in worldio.read(d)['objects'] if fnmatch.fnmatch(o['id'], sys.argv[1])]; g = comp.join([comp.build_object(o) for o in obs]); sh = atlas.layout(g); print(sh, len(g['charts']), 'charts', len(g['F']), 'tris', len(g['P']), 'verts', 'map tris', len(split(g)[0]))
    r = bake(g, sh, bscene.light_state('blue-hour'), spp=int(sys.argv[2]), dir_spp=int(sys.argv[3])); from PIL import Image
    m = r['map'][::-1]; Image.fromarray((np.clip(m / 40, 0, 1) ** .45 * 255).astype(np.uint8)).save(sys.argv[4])
