"""Writes generated geometry and light in the compact files the browser loads.

.geo.gz   [u32 header length][json header][arrays]. Arrays are stored as deltas split into byte planes, which gzips well.
.light.gz per-vertex light for one lighting state
.ktx2     lightmaps (HDR colour) and light direction + rain exposure"""
import json, gzip, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textures import BASISU
import worldio
from world import surfaces, CITY
TMP = os.path.join(CITY, 'build/cache/tex')
def planes(a, delta=True):
    """(n, k) integers -> bytes"""
    a = np.ascontiguousarray(a); a = a.reshape(len(a), -1)
    if delta: a = np.diff(a, axis=0, prepend=np.zeros((1, a.shape[1]), a.dtype))
    b = a.T.copy().view(np.uint8).reshape(a.shape[1], len(a), a.dtype.itemsize); return b.transpose(0, 2, 1).tobytes()
def write(path, header, arrays):
    body = []; off = 0; header = dict(header, arrays={})
    for k, (a, delta) in arrays.items(): b = planes(a, delta); header['arrays'][k] = dict(type=a.dtype.name, items=1 if a.ndim == 1 else a.shape[1], count=len(a), offset=off, delta=delta); body.append(b); off += len(b)
    j = json.dumps(header, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f: f.write(gzip.compress(np.uint32(len(j)).tobytes() + j + b''.join(body), 9, mtime=0))
    return os.path.getsize(path)
sn8 = lambda v: (np.clip(np.round(v * 127), -127, 127).astype(np.int8)).view(np.uint8).astype(np.uint32)
un8 = lambda v: np.clip(np.round(v * 255), 0, 255).astype(np.uint32)
def half(v): return np.asarray(v, np.float32).astype(np.float16).view(np.uint16).astype(np.uint32)
def coarse(v, bits): return (v + (1 << bits >> 1)) >> bits << bits
def pack4(a): return a[:, 0] | a[:, 1] << 8 | a[:, 2] << 16 | a[:, 3] << 24
KIND = {}
def kinds():
    """draw group of each surface: 0 solid, 1 window, 2 leaf, 3 water"""
    return np.array([1 if s.get('window') else 2 if s.get('leaf') else 3 if s.get('water') else 0 for s in surfaces().values()])
def order(g):
    """sort triangles by draw group, then level of detail, then object; renumber vertices to match"""
    k = kinds()[g['M'][g['F'][:, 0]]]; d = g['D'][g['F'][:, 0]]; key = k * 1000000 + d.astype(np.int64) * 100000 + g['O']; o = np.argsort(key, kind='stable'); F = g['F'][o]; key = key[o]; u, first = np.unique(F, return_index=True); r = np.argsort(first); perm = u[r]; inv = np.empty(len(g['P']), np.int64); inv[perm] = np.arange(len(perm)); return perm, inv[F].astype(np.int32), k[o], d[o], g['O'][o]
def part(g, close):
    """the triangles that are always wanted, or those only wanted from close by (detail 2 and 3)"""
    d = g['D'][g['F'][:, 0]]; m = (d == 2) | (d == 3); m = m if close else ~m; return dict(g, F=g['F'][m], O=g['O'][m])
def geometry(path, g, desc):
    perm, F, k, d, O = order(g); P = g['P'][perm]; lo, hi = P.min(0), P.max(0); c = np.round((lo + hi) / 2, 1); q = np.round((P - c) * 2048).astype(np.int32)
    uv = np.round(g['UV'][perm] * 16384).astype(np.int32); lm = (g['C'][perm] >= 0).astype(np.float32); flag = np.stack([g['M'][perm].astype(np.uint32), lm.astype(np.uint32), g['D'][perm].astype(np.uint32), np.zeros(len(perm), np.uint32)], 1)
    N = np.hstack([g['N'][perm], np.zeros((len(perm), 1))]); T = np.hstack([g['T'][perm], np.zeros((len(perm), 1))]); luv = np.clip(np.round(g['LUV'][perm] * 65535), 0, 65535).astype(np.uint32); B = np.where(g['B'][perm] < -50, 60, P[:, 2] - g['B'][perm]) * 0 + g['B'][perm]
    groups = []
    for kk in range(4):
        for dd in range(5):
            m = np.where((k == kk) & (d == dd))[0]
            if len(m): groups.append([kk, dd, int(m[0] * 3), int(len(m) * 3)])
    e = np.where(np.diff(O * 16 + k * 4 + d, prepend=-1) != 0)[0]; ranges = [[int(a), int(O[a])] for a in e]
    size = write(path, dict(desc, origin=c.tolist(), lo=lo.tolist(), hi=hi.tolist(), groups=groups, ids=g['ids'], ranges=ranges), dict(index=(F.reshape(-1), True), pos=(q, True), nrm=(pack4(np.hstack([sn8(N[:, :3]), un8(np.zeros((len(perm), 1)))])), False), tint=(pack4(un8(T)), False), luv=(luv[:, 0] | luv[:, 1] << 16, False), uv=(uv, True), flag=(pack4(flag), True), aux=(half(g['G'][perm]) | half(g['S'][perm]) << 16, False), base=(np.round(B * 256).astype(np.int32), True)))
    return perm, dict(tris=len(F), verts=len(perm), bytes=size, groups=groups, lo=[round(float(v), 2) for v in lo], hi=[round(float(v), 2) for v in hi])
def vertex_light(path, perm, r, rain):
    # steps of 1.6 % in brightness and 3 % in direction: nobody sees them, and the files are a third smaller
    E = np.minimum(r['vert'][perm], 60000); D = r['vert_dir'][perm]; half = lambda v: coarse(np.asarray(v, np.float32).astype(np.float16).view(np.uint16).astype(np.uint32), 4); un8 = lambda v: np.minimum(coarse(np.clip(np.round(v * 255), 0, 255).astype(np.uint32), 3), 255); return write(path, {}, dict(rg=(half(E[:, 0]) | half(E[:, 1]) << 16, False), b=(half(E[:, 2]), False), dir=(pack4(un8(np.stack([D[:, 0], D[:, 1], rain[perm], np.zeros(len(perm))], 1))), False)))
def exr(p, a):
    import bpy; H, W = a.shape[:2]; im = bpy.data.images.new('tmp', W, H, float_buffer=True, is_data=True); im.pixels.foreach_set(np.dstack([a[::-1], np.ones((H, W), np.float32)]).astype(np.float32).ravel()); im.filepath_raw = p; im.file_format = 'OPEN_EXR'; im.save(); bpy.data.images.remove(im)
def ktx_hdr(img, out, mip=False):
    os.makedirs(TMP, exist_ok=True); os.makedirs(os.path.dirname(out), exist_ok=True); t = os.path.join(TMP, os.path.basename(out) + '.exr'); exr(t, np.clip(img, 0, 60000)); subprocess.run([BASISU, '-hdr', '-uastc_level', '1', '-ktx2'] + (['-mipmap'] if mip else []) + ['-file', t, '-output_file', out], check=True, stdout=subprocess.DEVNULL); os.remove(t)
def ktx_ldr(img, out, linear=True, mip=False, rdo=.6):
    from PIL import Image; os.makedirs(TMP, exist_ok=True); os.makedirs(os.path.dirname(out), exist_ok=True); t = os.path.join(TMP, os.path.basename(out) + '.png'); Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)).save(t); subprocess.run([BASISU, '-uastc', '-uastc_level', '1', '-uastc_rdo_l', str(rdo), '-ktx2', '-linear' if linear else '-srgb'] + (['-mipmap'] if mip else []) + ['-file', t, '-output_file', out], check=True, stdout=subprocess.DEVNULL); os.remove(t)
