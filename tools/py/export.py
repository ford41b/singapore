"""npm run world:export -- --district boat-quay     Writes ordinary GLB files that open in Blender, Unreal, Unity, Godot or any three.js page.
   --object boat-quay/shophouse-14   just this one        --out exports        --detail 3 (3 = everything, 1 = medium, 0 = light, for things seen from far away)        --textures 1024
One file per area, one named node per object, metres, y up. Baked light is not included: it belongs to the viewer's lighting states."""
import sys, os, io, json, struct, argparse, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'city', 'kit')]
import numpy as np
from PIL import Image
import worldio, compile as comp
from world import CITY, ROOT, surfaces
MAX = 48e6                                                                  # keep every file under 50 MB
def picture(name, size, kind):
    d = os.path.join(CITY, 'source/textures', name, kind + '.jpg') if ':' not in name else os.path.join(CITY, 'build/cache/sheets', name.split(':')[1] + f'_{kind}.png')
    if not os.path.exists(d): return None
    im = Image.open(d); alpha = im.mode == 'RGBA' and kind == 'color'; im = im.convert('RGBA' if alpha else 'RGB'); im.thumbnail((size, size), Image.LANCZOS); o = io.BytesIO(); im.save(o, 'PNG' if alpha else 'JPEG', **({} if alpha else {'quality': 88})); return o.getvalue(), 'image/png' if alpha else 'image/jpeg', alpha
class Glb:
    def __init__(s, size): s.bin = bytearray(); s.j = dict(asset=dict(version='2.0', generator='singapore world:export', copyright='Map data (c) OpenStreetMap contributors, ODbL. See CREDITS.md'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], accessors=[], bufferViews=[], materials=[], textures=[], images=[], samplers=[dict(wrapS=10497, wrapT=10497)]); s.mat = {}; s.size = size
    def view(s, b, target=None):
        while len(s.bin) % 4: s.bin.append(0)
        v = dict(buffer=0, byteOffset=len(s.bin), byteLength=len(b)); target and v.update(target=target); s.bin += b; s.j['bufferViews'].append(v); return len(s.j['bufferViews']) - 1
    def acc(s, a, kind, ct, target, **k): s.j['accessors'].append(dict(bufferView=s.view(a.tobytes(), target), componentType=ct, count=len(a), type=kind, **k)); return len(s.j['accessors']) - 1
    def tex(s, name, kind):
        p = picture(name, s.size, kind)
        if not p: return None, False
        s.j['images'].append(dict(bufferView=s.view(p[0]), mimeType=p[1], name=f'{name} {kind}')); s.j['textures'].append(dict(source=len(s.j['images']) - 1, sampler=0)); return len(s.j['textures']) - 1, p[2]
    def material(s, name, sf):
        if name in s.mat: return s.mat[name]
        m = dict(name=name, doubleSided=bool(sf.get('leaf')), pbrMetallicRoughness=dict(metallicFactor=float(sf.get('metal', 0)), roughnessFactor=float(np.mean(sf['roughness']))))
        if name == 'window': m['pbrMetallicRoughness'].update(baseColorFactor=[.04, .05, .06, 1], roughnessFactor=.05)
        else:
            c, alpha = s.tex(sf['texture'], 'color'); n, _ = s.tex(sf['texture'], 'normal')
            if c is not None: m['pbrMetallicRoughness']['baseColorTexture'] = dict(index=c)
            if n is not None: m['normalTexture'] = dict(index=n, scale=float(sf['bump']))
            if alpha: m.update(alphaMode='MASK', alphaCutoff=.45)
            if sf.get('glow'): m['emissiveFactor'] = [1, .85, .6]
        s.j['materials'].append(m); s.mat[name] = len(s.j['materials']) - 1; return s.mat[name]
    def add(s, o, g, detail, names, S):
        D = g['D'][g['F'][:, 0]]; F = g['F'][(D <= detail) & (D < 4) | (D == 4) & (detail < 3)]; prim = []
        if not len(F): return
        for mi in np.unique(g['M'][F[:, 0]]):
            f = F[g['M'][F[:, 0]] == mi]; u, inv = np.unique(f, return_inverse=True); n = names[mi]; sf = S[n]; P = g['P'][u][:, [0, 2, 1]] * [1, 1, -1]; N = g['N'][u][:, [0, 2, 1]] * [1, 1, -1]; N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); T = np.clip(g['T'][u], 0, 1); T = np.where(T <= .04045, T / 12.92, ((T + .055) / 1.055) ** 2.4); T = np.clip(T * (2 if sf.get('paint') else sf.get('brightness', 1)), 0, 1)
            P, N, uv = P.astype('<f4'), N.astype('<f4'), (g['UV'][u] / sf['tile'] * [1, -1]).astype('<f4'); at = dict(POSITION=s.acc(P, 'VEC3', 5126, 34962, min=P.min(0).tolist(), max=P.max(0).tolist()), NORMAL=s.acc(N, 'VEC3', 5126, 34962), TEXCOORD_0=s.acc(uv, 'VEC2', 5126, 34962))
            if n != 'window': at['COLOR_0'] = s.acc(np.hstack([T * 65535, np.full((len(T), 1), 65535)]).round().astype('<u2'), 'VEC4', 5123, 34962, normalized=True)
            prim.append(dict(attributes=at, indices=s.acc(inv.ravel().astype('<u4'), 'SCALAR', 5125, 34963), material=s.material(n, sf)))
        s.j['meshes'].append(dict(name=o['id'], primitives=prim)); s.j['nodes'].append(dict(name=o['id'], mesh=len(s.j['meshes']) - 1, extras={k: v for k, v in o.items() if k in ('type', 'description', 'name', 'colour', 'floors')})); s.j['scenes'][0]['nodes'].append(len(s.j['nodes']) - 1)
    def save(s, p):
        while len(s.bin) % 4: s.bin.append(0)
        s.j['buffers'] = [dict(byteLength=len(s.bin))]; j = json.dumps({k: v for k, v in s.j.items() if v != []}, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f: f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(s.bin))); f.write(struct.pack('<I4s', len(j), b'JSON') + j); f.write(struct.pack('<I4s', len(s.bin), b'BIN\0') + bytes(s.bin))
        print(f'{os.path.relpath(p, ROOT)}   {len(s.j["nodes"])} objects, {os.path.getsize(p) / 1e6:.1f} MB', flush=True)
def main():
    a = argparse.ArgumentParser(); a.add_argument('--district'); a.add_argument('--object'); a.add_argument('--area'); a.add_argument('--out', default='exports'); a.add_argument('--detail', type=int, default=3); a.add_argument('--textures', type=int, default=1024); a = a.parse_args()
    d = a.district or (a.object or '').split('/')[0]
    if d not in worldio.districts(): sys.exit('Say which district: ' + ', '.join(worldio.districts()))
    obs = [o for o in worldio.read(d)['objects'] if not o.get('hidden') and a.object in (None, o['id']) and a.area in (None, o.get('area'))]; S = surfaces(); names = list(S)
    if not obs: sys.exit('Nothing matches. Look up ids with: npm run world:find "..."')
    for ar in sorted({o.get('area', 'all') for o in obs}):
        G, k = Glb(a.textures), 1; base = os.path.join(ROOT, a.out, (a.object or f'{d}/{ar}').replace('/', '-'))
        for o in [o for o in obs if o.get('area', 'all') == ar]:
            g = comp.build_object(o)['geo']
            if g is None: continue
            if len(G.bin) + len(g['P']) * 48 + len(g['F']) * 12 > MAX and G.j['nodes']: G.save(f'{base}-{k}.glb'); k += 1; G = Glb(a.textures)
            G.add(o, g, a.detail, names, S)
        if G.j['nodes']: G.save(f'{base}{"-" + str(k) if k > 1 else ""}.glb')
if __name__ == '__main__': main()
