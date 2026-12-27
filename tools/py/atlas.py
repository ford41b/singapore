"""Packs lightmap charts (metres) into one sheet. Rectangles sit on a 4-texel grid so compressed blocks never mix charts."""
import numpy as np
PAD = 1.5
def pack(charts, size=2048, scale=1.0):
    """charts: (w, h, texels per metre). Returns rects (x, y, tw, th, W, H) or None if they do not fit"""
    w = np.maximum(2, np.ceil(charts[:, 0] * charts[:, 2] * scale)); h = np.maximum(2, np.ceil(charts[:, 1] * charts[:, 2] * scale)); lim = size - 8; w = np.minimum(w, lim); h = np.minimum(h, lim)
    rot = h > w * 1.0; W = np.ceil((np.where(rot, h, w) + 2 * PAD) / 4).astype(int); H = np.ceil((np.where(rot, w, h) + 2 * PAD) / 4).astype(int); n = size // 4; sky = np.zeros(n, int); order = np.lexsort((-W, -H)); out = np.zeros((len(W), 2), int)
    for i in order:
        a = W[i]; v = np.lib.stride_tricks.sliding_window_view(sky, a).max(1); x = int(np.argmin(v)); y = int(v[x])
        if y + H[i] > n: return None
        out[i] = (x, y); sky[x:x + a] = y + H[i]
    return dict(x=out[:, 0] * 4, y=out[:, 1] * 4, w=w, h=h, rot=rot, used=int(sky.max()) * 4)
def layout(g, max_size=2048):
    """chooses the sheet and writes light uvs (0..1, y up) into g['LUV']"""
    ch = g['charts']; best = None
    if len(ch) == 0: g['LUV'] = np.zeros((len(g['P']), 2), np.float32); return dict(w=4, h=4, scale=1)
    for size in (256, 512, 1024, 2048):
        if size > max_size: break
        r = pack(ch, size)
        if r: best = (size, r, 1.0); break
    s = 1.0
    while best is None:
        s *= .93; r = pack(ch, max_size, s)
        if r: best = (max_size, r, s)
    size, r, s = best; H = size
    while H > 128 and r['used'] <= H // 2: H //= 2
    c = g['C']; m = c >= 0; k = c[m]; q = g['L'][m].astype(float); dim = np.maximum(ch[k, :2], 1e-6); uv = q / dim; rt = r['rot'][k]; uv = np.where(rt[:, None], uv[:, ::-1], uv); tw = np.where(rt, r['h'][k], r['w'][k]); th = np.where(rt, r['w'][k], r['h'][k])
    L = np.zeros((len(g['P']), 2)); L[m, 0] = (r['x'][k] + PAD + uv[:, 0] * (tw - 0)) / size; L[m, 1] = (r['y'][k] + PAD + uv[:, 1] * (th - 0)) / H; g['LUV'] = L.astype(np.float32); return dict(w=size, h=H, scale=round(s, 3), used=r['used'])
