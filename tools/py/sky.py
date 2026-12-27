"""Turns, grades and scales a photographed sky to real light levels (cd/m2). Same file feeds Cycles and the browser."""
import os, sys, json, hashlib, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from world import CITY
def read_hdr(p):
    import bpy; im = bpy.data.images.load(p); W, H = im.size; a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(H, W, 4)[::-1, :, :3].copy()
def solid(H, W): t = (np.arange(H) + .5) / H * math.pi; return (np.sin(t) * (math.pi / H) * (2 * math.pi / W))[:, None]
def build(state):
    s = state['sky']; a = read_hdr(os.path.join(CITY, 'source/skies', s['photo'] + '.hdr')); H, W = a.shape[:2]
    a = np.roll(a, int(round(s.get('turn', 0) / 360 * W)), axis=1); lum = a @ np.array([.2126, .7152, .0722], np.float32)
    if s.get('clip'): k = np.minimum(1, np.percentile(lum[:H // 2], s['clip']) / np.maximum(lum, 1e-6)); a = a * k[..., None]
    lum = a @ np.array([.2126, .7152, .0722], np.float32); sat = s.get('saturation', 1); a = np.maximum(0, lum[..., None] + (a - lum[..., None]) * sat)
    if s.get('contrast', 1) != 1: m = np.exp(np.mean(np.log(np.maximum(lum[:H // 2], 1e-6)))); a = a * np.power(np.maximum(lum, 1e-6) / m, s['contrast'] - 1)[..., None]
    a = a * np.array(s.get('tint', [1, 1, 1]), np.float32); el = (0.5 - (np.arange(H) + .5) / H) * 180
    if s.get('zenith_tint'): z = np.clip(el / 60, 0, 1)[:, None, None]; a = a * (1 + (np.array(s['zenith_tint'], np.float32) - 1) * z)
    if s.get('glow'):                                   # city light on the haze near the horizon
        g = s['glow']; a = a + 0
    c = np.cos(np.radians(90 - el)); up = el > 0; E = (a[up] @ np.array([.2126, .7152, .0722]) * (solid(H, W) * np.maximum(c, 0)[:, None])[up]).sum(); a = a * (s['lux'] / max(E, 1e-9))
    if s.get('glow'): g = s['glow']; f = np.exp(-np.maximum(el, 0) / g.get('height', 14)); a = a + (f[:, None, None] * np.array(g['colour'], np.float32) * g['nits'])
    # below the horizon: haze colour, never bright ground
    hz = a[(el > .5) & (el < 4)].mean(0, keepdims=True); hz = np.stack([np.convolve(np.tile(hz[0, :, i], 3), np.ones(201) / 201, 'same')[W:2 * W] for i in range(3)], -1); k = np.clip(-el / 3, 0, 1)[:, None, None]; a = a * (1 - k) + hz[None] * .55 * k
    return np.minimum(a, 60000).astype(np.float32)
def write_exr(a, p):
    import bpy; H, W = a.shape[:2]; im = bpy.data.images.new('sky_tmp', W, H, float_buffer=True, is_data=True); im.pixels.foreach_set(np.dstack([a[::-1], np.ones((H, W), np.float32)]).ravel()); im.filepath_raw = p; im.file_format = 'OPEN_EXR'; im.save(); bpy.data.images.remove(im)
def prepare(state):
    key = hashlib.sha1((json.dumps(state['sky'], sort_keys=True) + open(__file__).read()).encode()).hexdigest()[:12]; d = os.path.join(CITY, 'build/cache/sky'); os.makedirs(d, exist_ok=True); p = os.path.join(d, f"{state['id']}.{key}.exr")
    if not os.path.exists(p):
        for f in os.listdir(d):
            if f.startswith(state['id'] + '.') and time.time() - os.path.getmtime(os.path.join(d, f)) > 6 * 3600: os.remove(os.path.join(d, f))      # another build may still need a recent one
        a = build(state); np.save(p[:-4] + '.npy', a); small = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).mean((1, 3)); write_exr(small, p)
    return p
def load_array(state): return np.load(prepare(state)[:-4] + '.npy')
