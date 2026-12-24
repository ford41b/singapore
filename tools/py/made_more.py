"""More pictures made by code: foliage cards, drain gratings, tactile paving, road paint."""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import worldio
from world import CITY
M = os.path.join(CITY, 'source/models')
def _im(p, size=1024): return np.asarray(Image.open(os.path.join(M, p)).convert('RGB').resize((size, size), Image.LANCZOS), np.float32) / 255
def _cut(a, box, flip=False, turn=0):
    x0, y0, x1, y1 = [int(v * 1.6) for v in box]; c = a[max(0, y0):y1, max(0, x0):x1]; al = np.clip((c.max(-1) - .09) / .09, 0, 1); al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3)), np.float32) / 255
    from scipy.ndimage import label; lb, k = label(al > .3); sz = np.bincount(lb.ravel()); sz[0] = 0; al = al * np.asarray(Image.fromarray(((lb == sz.argmax()) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32) / 255
    q = np.dstack([c, al]); q = q[:, ::-1] if flip else q; im = Image.fromarray((q * 255).astype(np.uint8), 'RGBA'); return im.rotate(turn, expand=True) if turn else im
def _stamp(can, im, root, ang, length, shade, tint, yscale=1.0):
    """pastes a leaf picture whose stem is at its left edge, growing along ang from root"""
    w = max(4, int(length)); h = max(3, int(im.size[1] * length / im.size[0] * yscale)); q = im.resize((w, h), Image.LANCZOS); pad = Image.new('RGBA', (2 * w, 2 * max(w, h)), (0, 0, 0, 0)); pad.paste(q, (w, max(w, h) - h // 2)); pad = pad.rotate(ang, resample=Image.BICUBIC); a = np.asarray(pad, np.float32) / 255; H, W = can.shape[:2]; x0, y0 = int(root[0] - w), int(root[1] - max(w, h)); xs, ys = max(0, x0), max(0, y0); xe, ye = min(W, x0 + a.shape[1]), min(H, y0 + a.shape[0])
    if xe <= xs or ye <= ys: return
    s = a[ys - y0:ye - y0, xs - x0:xe - x0]; al = s[..., 3:4]; d = can[ys:ye, xs:xe]; d[..., :3] = d[..., :3] * (1 - al) + s[..., :3] * tint * shade * al; d[..., 3:4] = d[..., 3:4] * (1 - al) + al; d[..., 4:5] = d[..., 4:5] * (1 - al) + shade * al
def _line(can, pts, w, col):
    H, W = can.shape[:2]; m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).line([tuple(p) for p in pts], fill=255, width=max(1, int(w)), joint='curve'); a = np.asarray(m, np.float32)[..., None] / 255; can[..., :3] = can[..., :3] * (1 - a) + np.array(col, np.float32) * a; can[..., 3:4] = np.maximum(can[..., 3:4], a); can[..., 4:5] = np.maximum(can[..., 4:5], a * .6)
def _twigs(r, S, n, spread=1.0):
    """a small forked twig from the bottom centre; returns polylines"""
    out = []; main = [np.array([S * .5, S * .98])]; a = -90
    for i in range(7): a += r.uniform(-9, 9); main.append(main[-1] + S * .125 * np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]))
    out.append(main)
    for i in range(n): k = 1 + i * 5 / n; b = main[int(k)] * (1 - k % 1) + main[int(k) + 1] * (k % 1); side = 1 if i % 2 else -1; aa = -90 + side * r.uniform(38, 68) * spread; p = [b]; L = S * r.uniform(.24, .4) * (1 - .4 * abs(k - 2.4) / 4); [p.append(p[-1] + L / 3 * np.array([math.cos(math.radians(aa + j * side * -5)), math.sin(math.radians(aa + j * side * -5))])) for j in range(3)]; out.append(p)
    return out
def foliage(S=2048):
    C = S // 2; r = np.random.default_rng(41); jac = _im('jacaranda_tree/textures/jacaranda_tree_leaves_diff_1k.jpg'); isl = _im('island_tree_01/textures/island_tree_01_leaves_diff_1k.jpg')
    fr = [_cut(jac, (102, 12, 632, 302)), _cut(jac, (0, 205, 274, 446)), _cut(jac, (155, 375, 640, 636), flip=True)]; lv = [_cut(isl, b, turn=-90) for b in ((10, 10, 95, 262), (105, 10, 217, 254), (230, 18, 310, 235), (330, 28, 417, 235), (446, 10, 524, 268), (10, 400, 120, 625), (137, 368, 228, 640), (270, 385, 362, 632))]
    can = np.zeros((S, S, 5), np.float32); cells = []
    # 0 rain tree: fine, flat sprays of fronds
    C0 = C; C = int(C0 * 1.32); c = np.zeros((C, C, 5), np.float32); tw = [[q * .76 + [C * .12, C * .2] for q in t] for t in _twigs(r, C, 9)]
    for layer, sh in ((0, .5), (1, .72), (2, 1.0)):
        if layer == 1: [_line(c, t, 5 if i else 9, (.25, .2, .14)) for i, t in enumerate(tw)]
        for i, t in enumerate(tw):
            d = np.degrees(np.arctan2(t[-1][1] - t[0][1], t[-1][0] - t[0][0]))
            for k in np.linspace(.15, 1, 4 if i else 7):
                j = min(int(k * (len(t) - 1)), len(t) - 2); f = k * (len(t) - 1) - j; p = t[j] * (1 - f) + t[j + 1] * f; side = r.choice([-1, 1]); a = d + side * r.uniform(15, 70) if k < .97 else d + r.uniform(-15, 15); _stamp(c, fr[r.integers(3)], p, -a, C * r.uniform(.19, .26), sh * r.uniform(.88, 1.08), np.array([r.uniform(.8, 1.05), 1, r.uniform(.7, .95)]), r.uniform(.65, 1))
    C = C0; c = np.dstack([np.asarray(Image.fromarray(c[..., i]).resize((C, C), Image.BOX)) for i in range(5)]); c[..., :3] = np.where(c[..., 3:4] > .02, c[..., :3], 0); cells.append(c)
    # 1 broad leaves on twigs
    c = np.zeros((C, C, 5), np.float32); tw = _twigs(r, C, 10)
    for layer, sh in ((0, .45), (1, .7), (2, 1.0)):
        if layer == 1: [_line(c, t, 4 if i else 8, (.27, .22, .16)) for i, t in enumerate(tw)]
        for i, t in enumerate(tw):
            d = np.degrees(np.arctan2(t[-1][1] - t[0][1], t[-1][0] - t[0][0]))
            for k in np.linspace(.12, 1, 7 if i else 9): j = min(int(k * (len(t) - 1)), len(t) - 2); f = k * (len(t) - 1) - j; p = t[j] * (1 - f) + t[j + 1] * f; a = d + r.choice([-1, 1]) * r.uniform(10, 75); _stamp(c, lv[r.integers(8)], p, -a, C * r.uniform(.12, .175), sh * r.uniform(.8, 1.15), np.array([r.uniform(.55, .85), r.uniform(.78, 1), r.uniform(.55, .9)]), r.uniform(.6, 1))
    cells.append(c)
    # 2 palm frond, stem along the middle from left to right
    c = np.zeros((C, C, 5), np.float32); big = Image.new('RGBA', (C * 2, C * 2), (0, 0, 0, 0)); dr = ImageDraw.Draw(big); K = C * 2
    for side in (-1, 1):
        for i in range(78):
            s = .05 + .94 * i / 78; L = K * .47 * math.sin(math.pi * (s * .82 + .16)) ** .7 * r.uniform(.88, 1.06); a = math.radians(r.uniform(-4, 4) + 62 - 34 * s); x, y = K * s * .80, K * .5; w = K * .0085; pts1, pts2 = [], []
            for q in np.linspace(0, 1, 8): bend = a - .35 * q * q; px, py = x + L * q * math.cos(bend), y + side * L * q * math.sin(bend); ww = w * math.sin(math.pi * min(1, q * .85 + .15)) + .5; nx, ny = -math.sin(bend) * ww, math.cos(bend) * ww * side; pts1.append((px + nx, py + ny)); pts2.append((px - nx, py - ny))
            g = r.uniform(.75, 1.1); col = np.array([.26, .36, .11]) * g if r.random() > .06 else np.array([.45, .38, .16]) * g; dr.polygon(pts1 + pts2[::-1], fill=tuple(int(255 * min(1, v)) for v in col) + (255,)); mid = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(pts1, pts2)]; dr.line(mid, fill=tuple(int(255 * min(1, v * 1.25)) for v in col) + (255,), width=2)
    dr.line([(0, K * .5), (K * .82, K * .5)], fill=(120, 128, 60, 255), width=int(K * .011)); q = np.asarray(big.resize((C, C), Image.LANCZOS), np.float32) / 255; c[..., :3] = q[..., :3] / np.maximum(q[..., 3:4], 1e-3); c[..., :3] *= q[..., 3:4] > .01; c[..., 3] = q[..., 3]; c[..., 4] = .75 + .25 * np.abs(np.linspace(-1, 1, C))[:, None]; cells.append(c)
    # 3 dense small leaves for hedges and ground cover
    c = np.zeros((C, C, 5), np.float32)
    for layer, sh, n in ((0, .32, 420), (1, .55, 380), (2, .8, 300), (3, 1.0, 220)):
        for i in range(n): e = .06; p = r.uniform(e, 1 - e, 2) * C; _stamp(c, lv[r.integers(8)], p, r.uniform(0, 360), C * r.uniform(.07, .11), sh * r.uniform(.8, 1.15), np.array([r.uniform(.5, .8), r.uniform(.8, 1), r.uniform(.5, .8)]), r.uniform(.6, 1))
    cells.append(c)
    for k, c in enumerate(cells):
        al = c[..., 3:4]; m = c[..., :3][al[..., 0] > .6].mean(0); col = c[..., :3]; blur = [np.asarray(Image.fromarray((np.clip(np.dstack([col * al, al])[..., i], 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)), np.float32) / 255 for i in range(4)]; near = np.dstack(blur[:3]) / np.maximum(blur[3][..., None], .02); bg = np.where(blur[3][..., None] > .03, near, m); col = col * al + bg * (1 - al); y, x = (k // 2) * C, (k % 2) * C; can[y:y + C, x:x + C] = np.dstack([col, al, np.where(al[..., 0] > .1, c[..., 4], .7)])
    return np.clip(can[..., :3], 0, 1), can[..., 3], np.dstack([np.full((S, S), .5)] * 2 + [np.ones((S, S))]), np.full((S, S), .5), np.clip(can[..., 4], .2, 1)
def _nh(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; n = np.dstack([-dx, dy, np.ones_like(h)]); return n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5
def _noise(S, k, seed):
    r = np.random.default_rng(seed); o = np.zeros((S, S), np.float32)
    for i in range(5): n = k * 2 ** i; o += np.asarray(Image.fromarray(r.random((n, n)).astype(np.float32)).resize((S, S), Image.BICUBIC)) * .55 ** i
    return (o - o.min()) / np.ptp(o)
def drain_grate(S=2048):
    """hot-dip galvanised grating, one tile = 0.5 m: bearing bars, twisted cross rods, dark gap below"""
    y, x = np.mgrid[0:S, 0:S] / S; b = np.abs(((x * 16) % 1) - .5) * 2; bars = np.clip((b - .74) / .06, 0, 1); q = np.abs(((y * 5) % 1) - .5) * 2; rods = np.clip((q - .92) / .03, 0, 1) * .8; edge = ((y < .03) | (y > .97)).astype(float); h = np.maximum(np.maximum(bars, rods), edge); n = _noise(S, 8, 3); col = np.array([.42, .43, .43]) * (.65 + .6 * n)[..., None]; rust = np.clip((_noise(S, 5, 8) - .62) * 4, 0, 1)[..., None] * .5; col = col * (1 - rust) + np.array([.30, .17, .09]) * rust; k = np.clip(h, 0, 1)[..., None]; col = col * k + np.array([.012, .012, .011]) * (1 - k); H = np.asarray(Image.fromarray(h.astype(np.float32)).filter(ImageFilter.GaussianBlur(2))) if False else h; return col, H * .9 + .05, _nh(H, 2.2), .35 + .4 * n * k[..., 0] + .3 * (1 - k[..., 0]), .25 + .75 * k[..., 0]
def tactile(S=2048, bars=False):
    """yellow warning studs (0.3 m tiles, 2 x 2 per picture)"""
    y, x = np.mgrid[0:S, 0:S] / S; u, v = x * 2, y * 2; fu, fv = u % 1, v % 1
    if bars: d = np.abs(((fu * 4) % 1) - .5); h = np.clip((.2 - d) / .05, 0, 1) * (np.abs(fv - .5) < .43)
    else: a, b = (fu * 6) % 1 - .5, (fv * 6) % 1 - .5; h = np.clip((.27 - np.hypot(a, b)) / .07, 0, 1)
    e = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)); g = np.clip((e - .008) / .006, 0, 1); n = _noise(S, 7, 5); f = _noise(S, 60, 6); col = np.array([.70, .52, .10]) * (.7 + .5 * n)[..., None]; wear = np.clip((n - .55) * 3, 0, 1)[..., None] * .5; col = col * (1 - wear) + np.array([.42, .39, .33]) * wear; col = col * (.85 + .3 * f)[..., None] * (.35 + .65 * g)[..., None]; H = g * .4 + h * .5 + f * .04; return col, H, _nh(H, 3.5), .55 + .3 * n, .5 + .5 * g
MADE = dict(foliage=foliage, drain_grate=drain_grate, tactile=tactile, tactile_bars=lambda: tactile(bars=True))
if __name__ == '__main__':
    import sys; c, h, n, r, a = MADE[sys.argv[1]](); k = h[..., None] if sys.argv[1] == 'foliage' else 1; Image.fromarray((np.clip(c * k + (1 - k) * .5, 0, 1) * 255).astype(np.uint8)).resize((1200, 1200)).save(sys.argv[2])
