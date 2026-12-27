"""Simplifies the downloaded CC0 models and packs their textures into shared sheets.

writes city/build/cache/props/<name>.npz and sheets city/build/cache/sheets/{props,leaves}_<n>_{color,normal,orm}.png
"""
import bpy, json, os, sys, math
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'city', 'kit'))
from world import ROOT, load
SRC = os.path.join(ROOT, 'city/source/models'); OUT = os.path.join(ROOT, 'city/build/cache/props'); SH = os.path.join(ROOT, 'city/build/cache/sheets')
os.makedirs(OUT, exist_ok=True); os.makedirs(SH, exist_ok=True); SIZE = 2048

def img(node_input):
    if not node_input.is_linked: return None
    n = node_input.links[0].from_node
    while n and n.type != 'TEX_IMAGE':
        ins = [i for i in n.inputs if i.is_linked and i.type in ('RGBA', 'VECTOR')] or [i for i in n.inputs if i.is_linked]
        n = ins[0].links[0].from_node if ins else None
    return bpy.path.abspath(n.image.filepath) if n and n.image else None

def main():
    P = load('materials/props.json')['props']; sheets = {'props': [], 'leaves': []}; cur = {'props': [0, 0], 'leaves': [0, 0]}; place = {}
    def cell(kind, paths, size):
        key = (kind, paths['color']);
        if key in place: return place[key]
        n = SIZE // size; i, k = cur[kind]
        if k >= n * n: i, k = i + 1, 0
        while len(sheets[kind]) <= i:
            sheets[kind].append(dict(color=Image.new('RGBA', (SIZE, SIZE), (128, 128, 128, 255 if kind == 'props' else 0)), normal=Image.new('RGB', (SIZE, SIZE), (128, 128, 255)), orm=Image.new('RGB', (SIZE, SIZE), (255, 160, 0))))
        x, y = (k % n) * size, (k // n) * size; cur[kind] = [i, k + 1]; S = sheets[kind][i]
        c = Image.open(paths['color']).convert('RGB').resize((size, size), Image.LANCZOS); a = Image.new('L', (size, size), 255)
        if paths.get('alpha'): a = Image.open(paths['alpha']).convert('L').resize((size, size), Image.LANCZOS)
        elif Image.open(paths['color']).mode == 'RGBA': a = Image.open(paths['color']).getchannel('A').resize((size, size), Image.LANCZOS)
        if kind == 'leaves':                                                # bleed leaf colour outwards so mips stay green
            ar = np.asarray(c).astype(float); al = np.asarray(a).astype(float)[..., None] / 255; from scipy.ndimage import gaussian_filter
            fill, w = ar * al, al.copy()
            for s in (2, 6, 20, 60): bl = gaussian_filter(ar * al, (s, s, 0)); bw = gaussian_filter(al, (s, s, 0)); fill = np.where(w > .02, fill, bl / np.maximum(bw, 1e-4) * (bw > 1e-3)); w = np.maximum(w, (bw > 1e-3) * 1.)
            c = Image.fromarray(np.clip(np.where(al > .5, ar, fill), 0, 255).astype(np.uint8))
        c = c.convert('RGBA'); c.putalpha(a); S['color'].paste(c, (x, y))
        if paths.get('normal'): S['normal'].paste(Image.open(paths['normal']).convert('RGB').resize((size, size), Image.LANCZOS), (x, y))
        if paths.get('orm'): S['orm'].paste(Image.open(paths['orm']).convert('RGB').resize((size, size), Image.LANCZOS), (x, y))
        place[key] = (i, x / SIZE, y / SIZE, size / SIZE); return place[key]
    for name, sp in P.items():
        src = sp.get('source', name); path = f'{SRC}/{src}/{src}.gltf'
        if not os.path.exists(path): print('missing', name); continue
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path)
        obs = [o for o in bpy.data.objects if o.type == 'MESH' and (not sp.get('parts') or o.name in sp['parts'])]
        if not obs: print('no parts', name, [o.name for o in bpy.data.objects]); continue
        tot = sum(len(p.vertices) - 2 for o in obs for p in o.data.polygons); ratio = min(1, sp['triangles'] / tot); 
        dg = None; V, N, U, F, LY = [], [], [], [], []; KK = []; base = 0
        for o in obs:
            if ratio < 1: m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio; m.use_collapse_triangulate = True
            else: o.modifiers.new('t', 'TRIANGULATE')
        dg = bpy.context.evaluated_depsgraph_get()
        for o in obs:
            e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); nl = len(me.loops)
            co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
            cn = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get('vector', cn); cn = cn.reshape(-1, 3); uv = np.empty(nl * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
            M = np.array(e.matrix_world); tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', tri); mi = np.empty(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get('material_index', mi)
            layer = np.zeros(nl); kinds = np.zeros(nl)
            for s, slot in enumerate(o.material_slots):
                nt = slot.material.node_tree; bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); col = img(bs.inputs['Base Color'])
                if col is None: print('  no colour map', name, slot.material.name); continue
                tdir = os.path.dirname(col); stem = os.path.basename(col)
                alpha = next((os.path.join(tdir, f) for f in os.listdir(tdir) if ('alpha' in f or 'opacity' in f) and stem.split('_diff')[0] in f), None)
                kind = 'leaves' if sp.get('leaves') and (alpha or 'leaves' in slot.material.name or len(o.material_slots) == 1) and 'pot' not in slot.material.name.split('_')[-1] else 'props'; L, x, y, sc = cell(kind, dict(color=col, normal=img(bs.inputs['Normal']), orm=img(bs.inputs['Roughness']), alpha=alpha), sp['cell'])
                sel = np.zeros(nl, bool); sel[tri.reshape(-1, 3)[mi == s].ravel()] = True; q = uv[sel] % 1.0 if (uv[sel].min() < -.01 or uv[sel].max() > 1.01) else np.clip(uv[sel], 0, 1); pad = 2 / sp['cell']
                q = q * (1 - 2 * pad) + pad; uv[sel] = np.stack([x + q[:, 0] * sc, 1 - (y + (1 - q[:, 1]) * sc)], 1); layer[sel] = L; kinds[sel] = kind == 'leaves'
            Pw = co[vi] @ M[:3, :3].T + M[:3, 3]; Nw = cn @ np.linalg.inv(M[:3, :3])
            V.append(Pw); N.append(Nw); U.append(uv); LY.append(layer); KK.append(kinds); F.append(tri.reshape(-1, 3) + base); base += nl
        V, N, U, LY, F, KK = map(np.concatenate, (V, N, U, LY, F, KK)); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        c = (V.min(0) + V.max(0)) / 2; V -= (c[0], c[1], V[:, 2].min())
        key = np.round(np.hstack([V, N, U, LY[:, None], KK[:, None]]), 4); uq, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
        np.savez_compressed(f'{OUT}/{name}.npz', P=V[idx].astype(np.float32), N=N[idx].astype(np.float32), U=U[idx].astype(np.float32), L=LY[idx].astype(np.int32), F=inv[F].astype(np.int32), K=KK[idx].astype(np.int32))
        print(name, len(F), 'tris', np.round(np.ptp(V, axis=0), 2), 'leaves' if KK.any() else '', flush=True)
    for kind, L in sheets.items():
        for i, S in enumerate(L):
            for k, im in S.items(): im.save(f'{SH}/{kind}_{i}_{k}.png')
    json.dump({k: len(v) for k, v in sheets.items()}, open(f'{SH}/sheets.json', 'w'))
main()
