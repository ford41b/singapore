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
def _rain_spray(C):
    r = np.random.default_rng(77); K = C * 2; im = Image.new('RGBA', (K, K), (0, 0, 0, 0)); d = ImageDraw.Draw(im); mm = K / 900                       # the picture is 0.9 m wide
    rot = lambda a: np.array([math.cos(a), math.sin(a)]); q = lambda c: tuple(int(255 * min(1, max(0, v))) for v in c) + (255,)
    main = [np.array([K * .5, K * .985])]; a = -math.pi / 2
    for i in range(9): a += r.uniform(-.2, .2) - (a + math.pi / 2) * .25; main.append(main[-1] + rot(a) * K * .078)
    stalks = []; twigs = []
    for i in range(46):                                                       # leaves point every way, so that the outline is ragged rather than shaped like one big leaf
        a0 = 2.399963 * i; q0 = math.sqrt((i + .5) / 46); p = np.array([K * .5, K * .49]) + rot(a0) * [K * .325, K * .335] * q0; k = int(np.argmin([np.linalg.norm(p - v + [0, -K * .05]) for v in main])); twigs.append((main[k], p)); stalks.append((p, a0 + r.normal(0, 1.0), r.uniform(120, 200), r.random()))
    for u, v in twigs: d.line([tuple(u), tuple((u + v) / 2 + r.normal(0, K * .008, 2)), tuple(v)], fill=q((.17, .14, .09)), width=max(2, int(2.4 * mm)))
    order = np.argsort([s[3] for s in stalks])
    for n, o in enumerate(order):
        p, a, L, _ = stalks[o]; shade = .58 + .42 * n / len(order); hue = np.array([r.uniform(.20, .28), r.uniform(.33, .41), r.uniform(.09, .14)]) * shade; droop = r.uniform(-.25, .25); pts = [p]; aa = a
        for i in range(10): aa += droop / 10; pts.append(pts[-1] + rot(aa) * L * mm / 10)
        d.line([tuple(v) for v in pts], fill=q((.24 * shade, .22 * shade, .10 * shade)), width=max(2, int(2.6 * mm)))
        for j in range(5):
            t = 1.6 + 8.2 * j / 4; k = min(int(t), 9); c = pts[k] * (1 - t % 1) + pts[min(k + 1, 10)] * (t % 1) if k < 10 else pts[10]; base = math.atan2(*(pts[min(k + 1, 10)] - pts[max(k - 1, 0)])[::-1])
            for side in (-1, 1):
                if r.random() < .06: continue
                l = L * (.33 + .16 * math.sin(math.pi * (j + 1) / 6)) * r.uniform(.85, 1.1) * mm; e = base + side * r.uniform(.8, 1.05); m = 6; tip = c + rot(e) * l; d.line([tuple(c), tuple(tip)], fill=q((.24 * shade, .24 * shade, .10 * shade)), width=max(1, int(1.4 * mm)))
                for h in range(m):
                    b = c + rot(e) * l * (h + .8) / m; size = (11 + 8 * h / m) * mm * r.uniform(.88, 1.1)
                    for s2 in (-1, 1):
                        g = e + s2 * r.uniform(.72, 1.0); u, v = rot(g), rot(g + math.pi / 2); w = size * r.uniform(.24, .31); th = np.linspace(0, 2 * math.pi, 11)[:-1]; col = hue * r.uniform(.82, 1.16) * (1.0 if s2 > 0 else .9); d.polygon([tuple(b + u * size * (.5 - .5 * math.cos(x)) + v * w * math.sin(x) * (1 + .25 * math.cos(x))) for x in th], fill=q(col)); d.line([tuple(b), tuple(b + u * size * .9)], fill=q(col * 1.22), width=1)
    d.line([tuple(v) for v in main], fill=q((.2, .16, .11)), width=int(7 * mm)); x = np.asarray(im.resize((C, C), Image.BOX), np.float32) / 255; c = np.zeros((C, C, 5), np.float32); pre = np.asarray(Image.fromarray((np.asarray(im, np.float32)[..., :3] * (np.asarray(im)[..., 3:4] > 0)).astype(np.uint8)).resize((C, C), Image.BOX), np.float32) / 255
    c[..., :3] = pre / np.maximum(x[..., 3:4], .02); c[..., 3] = x[..., 3]; c[..., 4] = .7 + .3 * np.asarray(im.resize((C, C), Image.BOX), np.float32)[..., 1] / 110; return c
def foliage(S=2048):
    C = S // 2; cells = []; r = np.random.default_rng(41); jac = _im('jacaranda_tree/textures/jacaranda_tree_leaves_diff_1k.jpg'); isl = _im('island_tree_01/textures/island_tree_01_leaves_diff_1k.jpg')
    fr = [_cut(jac, (102, 12, 632, 302)), _cut(jac, (0, 205, 274, 446)), _cut(jac, (155, 375, 640, 636), flip=True)]; lv = [_cut(isl, b, turn=-90) for b in ((10, 10, 95, 262), (105, 10, 217, 254), (230, 18, 310, 235), (330, 28, 417, 235), (446, 10, 524, 268), (10, 400, 120, 625), (137, 368, 228, 640), (270, 385, 362, 632))]
    can = np.zeros((S, S, 5), np.float32)
    # 0 rain tree: small oval leaflets in pairs on ribs, the ribs in pairs on a stalk, the stalks around a twig, with sky between them
    cells.append(_rain_spray(C))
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
def palm_frond(S=2048):
    """one feather leaf of a royal palm, stem in the middle from left to right, drawn leaflet by leaflet with sky between them"""
    r = np.random.default_rng(8); K = S * 2; big = Image.new('RGBA', (K, K), (0, 0, 0, 0)); d = ImageDraw.Draw(big); n = 62; q = lambda c: tuple(int(255 * min(1, max(0, v))) for v in c) + (255,); order = [(i, side) for i in range(n) for side in (-1, 1)]; r.shuffle(order)
    for i, side in order:
        s = .055 + .925 * (i + (.5 if side > 0 else 0) + r.uniform(-.18, .18)) / n
        if r.random() < .05: continue
        full = min(1, .35 + s * 3.4) * (1 - max(0, s - .45) / .55 * .62); L = K * .53 * full * r.uniform(.86, 1.05); a = math.radians(68 - 40 * s ** 1.3 + r.uniform(-7, 7)); w = K * .0041 * (.75 + .25 * full) * r.uniform(.85, 1.15); droop = r.uniform(.12, .5); P = [np.array([K * s * .85, K * .5])]; A = []
        for j in range(12): e = a - droop * (j / 11) ** 1.6; A.append(e); P.append(P[-1] + L / 12 * np.array([math.cos(e), side * math.sin(e)]))
        P = np.clip(np.array(P), 8, K - 8); A.append(A[-1]); t = np.linspace(0, 1, 13); W = w * np.clip(np.minimum(.45 + t * 5, (1 - t) ** .55 * 1.35), .06, 1); nn = np.column_stack([-np.sin(A), side * np.cos(A)]); up, dn = P + nn * W[:, None], P - nn * W[:, None]
        dry = r.random() < .035; g = r.uniform(.72, 1.14); col = np.array([.47, .39, .17] if dry else [.25, .36, .11]) * g; tipc = np.array([.46, .40, .18]) * g if r.random() < .3 else col * 1.06
        for j in range(12): f = np.clip((t[j] - .72) / .28, 0, 1); c = col * (1 - f) + tipc * f; d.polygon([tuple(up[j]), tuple(up[j + 1]), tuple(P[j + 1]), tuple(P[j])], fill=q(c * .86)); d.polygon([tuple(P[j]), tuple(P[j + 1]), tuple(dn[j + 1]), tuple(dn[j])], fill=q(c * 1.08))       # folded along the middle: one half darker
        d.line([tuple(p) for p in P[:11]], fill=q(col * 1.3), width=3)
    for j in range(40): x0, x1 = K * j / 40 * .84, K * (j + 1) / 40 * .84; w = K * (.0085 * (1 - j / 40) + .0016); d.rectangle([x0, K * .5 - w, x1, K * .5 + w], fill=q((.42, .46, .20))); d.rectangle([x0, K * .5 - w * .4, x1, K * .5 + w * .4], fill=q((.50, .54, .26)))
    x = np.asarray(big.resize((S, S), Image.LANCZOS), np.float32) / 255; pre = np.asarray(Image.fromarray((np.asarray(big, np.float32)[..., :3] * (np.asarray(big)[..., 3:4] > 0)).astype(np.uint8)).resize((S, S), Image.BOX), np.float32) / 255; al = np.clip(x[..., 3], 0, 1); col = pre / np.maximum(al[..., None], .02)
    m = col[al > .6].mean(0); near = np.dstack([np.asarray(Image.fromarray((np.clip((col * al[..., None])[..., i], 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)), np.float32) / 255 for i in range(3)]); wide = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)), np.float32)[..., None] / 255; bg = np.where(wide > .03, near / np.maximum(wide, .02), m); col = np.clip(col, 0, 1) * al[..., None] + bg * (1 - al[..., None])
    return np.clip(col, 0, 1), al, np.dstack([np.full((S, S), .5)] * 2 + [np.ones((S, S))]), np.full((S, S), .5), np.clip(.75 + .25 * np.abs(np.linspace(-1, 1, S))[:, None] * np.ones((1, S)), .2, 1)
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
def goods(S=2048):
    """64 invented things for market stalls: packets, tins, magnets, postcards, printed cloth. Rows 0-3 packets, 4 cloth, 5 magnets, 6 postcards, 7 tins"""
    from PIL import ImageFont; F = os.path.join(CITY, 'source/fonts/'); K = 512; r = np.random.default_rng(77); out = Image.new('RGB', (S, S)); rough = np.zeros((S, S), np.float32); q = S // 8
    PAL = [((176, 28, 30), (236, 190, 92), (250, 238, 214)), ((22, 74, 64), (214, 172, 88), (244, 236, 216)), ((24, 48, 96), (230, 96, 60), (246, 240, 226)), ((238, 178, 44), (150, 26, 34), (255, 250, 236)), ((226, 120, 138), (120, 30, 60), (255, 244, 240)), ((70, 120, 70), (240, 214, 120), (250, 248, 232)), ((90, 44, 92), (232, 176, 88), (246, 236, 240)), ((240, 234, 216), (176, 36, 34), (30, 30, 34)), ((36, 128, 150), (250, 214, 90), (250, 250, 244)), ((206, 84, 34), (38, 44, 60), (252, 238, 214))]
    ZH = ['茶', '福', '香', '糖', '餅', '花', '月', '喜', '囍', '春', '金', '果', '蜜', '龍', '竹', '米']; EN = ['ORCHID TEA', 'Lucky Sweets', 'KAYA', 'Pandan', 'Old Street', 'LOTUS', 'Golden Lime', 'RIVERSIDE', 'Jasmine', 'Little Tiger', 'PINEAPPLE', 'Spice Row', 'MOONCAKE', 'Harbour', 'White Crane', 'Ginger Moon']
    font = lambda n, z: ImageFont.truetype(F + n, z); zh = ['TCSerif.ttf', 'MaShan.ttf', 'XiaoWei.ttf', 'HuangYou.ttf']; la = ['Abril.ttf', 'Lobster.ttf', 'Righteous.ttf', 'Cinzel.ttf', 'Limelight.ttf', 'Pacifico.ttf', 'Josefin.ttf']
    def text(d, xy, t, fn, z, col, w=None):
        f = font(fn, z); f = font('TCSerif.ttf', z) if bytes(f.getmask(t[0])) == bytes(f.getmask('\U000e0fff')) else f          # not every font has every character
        while w and d.textlength(t, font=f) > w and z > 14: z = int(z * .92); f = font(fn, z)
        d.text(xy, t, font=f, fill=col, anchor='mm')
    def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
    def pattern(d, k, c, e):
        if k == 0:
            for i in range(24): a0 = i * 15; (i % 2) and d.pieslice((-K, -K * .9, 2 * K, 2 * K * 1.05), a0, a0 + 7.5, fill=e)
        elif k == 1: [d.line((x, 0, x - K, K), fill=e, width=16) for x in range(0, 2 * K, 46)]
        elif k == 2:
            for y in range(-1, 12):
                for x in range(-1, 9):
                    X, Y = x * 72 + (y % 2) * 36, y * 48
                    for z in (36, 26, 16, 6): d.ellipse((X - z, Y - z, X + z, Y + z), fill=e if z in (36, 16) else c)
        elif k == 3: [d.rectangle((x, y, x + 32, y + 32), fill=e) for x in range(0, K, 64) for y in range(0, K, 64)]; [d.rectangle((x + 32, y + 32, x + 64, y + 64), fill=e) for x in range(0, K, 64) for y in range(0, K, 64)]
        elif k == 4:
            for _ in range(16): X, Y, z = r.uniform(0, K), r.uniform(0, K), r.uniform(20, 52); [d.ellipse((X + z * math.cos(t) - z * .62, Y + z * math.sin(t) - z * .62, X + z * math.cos(t) + z * .62, Y + z * math.sin(t) + z * .62), fill=e) for t in np.arange(5) * 1.2566]; d.ellipse((X - z * .35, Y - z * .35, X + z * .35, Y + z * .35), fill=c)
        elif k == 5: [d.arc((K / 2 - z, K / 2 - z, K / 2 + z, K / 2 + z), 0, 360, fill=e, width=9) for z in range(20, 420, 26)]
    def scene(d, c, e, w, sky):
        for y in range(K): d.line((0, y, K, y), fill=mix(sky, w, y / K * .8))
        d.ellipse((K * .6, K * .12, K * .82, K * .34), fill=e); k = int(r.integers(4)); hz = int(K * .68)
        if k == 0: x = 0; [(d.rectangle((X, hz - H, X + W, hz), fill=mix(c, sky, float(r.uniform(.1, .5))))) for X, W, H in [(i * 34 + r.integers(8), int(r.integers(22, 40)), int(r.integers(60, 270))) for i in range(16)]]
        elif k == 1: [d.polygon([(X, hz), (X, hz - 150), (X + 30, hz - 190), (X + 60, hz - 150), (X + 60, hz)], fill=m) or d.rectangle((X + 18, hz - 120, X + 42, hz - 70), fill=c) for X, m in [(i * 64, mix(PAL[int(r.integers(10))][0], w, .35)) for i in range(8)]]
        elif k == 2: [d.rectangle((X, hz - 240, X + 44, hz), fill=c) for X in (150, 235, 320)]; d.polygon([(110, hz - 240), (430, hz - 240), (410, hz - 262), (120, hz - 262)], fill=c)
        else: [d.line((X, hz + 30, X + 14, hz - 190), fill=mix(c, (60, 40, 20), .5), width=10) or [d.line((X + 14, hz - 190, X + 14 + 90 * math.cos(t), hz - 190 + 60 * math.sin(t) + 14), fill=(40, 90, 50), width=11) for t in np.arange(0, 6.28, .7)] for X in (90, 300, 410)]
        d.rectangle((0, hz, K, K), fill=mix(c, sky, .35)); [d.line((r.uniform(0, K), y, r.uniform(0, K), y), fill=mix(w, sky, .4), width=3) for y in range(hz + 8, K, 13)]
    for i in range(64):
        row, col = divmod(i, 8); c, e, w = PAL[int(r.integers(10))]; im = Image.new('RGB', (K, K), c); d = ImageDraw.Draw(im); g = .45
        if row < 4:
            pattern(d, int(r.integers(6)), c, mix(c, e, float(r.uniform(.18, .55)))); st = int(r.integers(4)); z = str(r.choice(ZH)) if r.random() < .6 else None; name = str(r.choice(EN)); fn = str(r.choice(la))
            if st == 0: d.rectangle((60, 90, K - 60, K - 110), fill=w); d.rectangle((74, 104, K - 74, K - 124), outline=e, width=6); z and text(d, (K / 2, 210), z, str(r.choice(zh)), 170, e); text(d, (K / 2, 330 if z else 250), name, fn, 74, c if sum(c) < 560 else (40, 30, 30), 330)
            elif st == 1: d.ellipse((70, 60, K - 70, K - 80), fill=w); d.ellipse((90, 80, K - 90, K - 100), outline=e, width=9); z and text(d, (K / 2, 190), z, str(r.choice(zh)), 180, c if sum(c) < 560 else e); text(d, (K / 2, 320 if z else 245), name, fn, 70, e, 290)
            elif st == 2: d.rectangle((0, 150, K, 330), fill=e); text(d, (K / 2, 240), name, fn, 110, w, 460); z and text(d, (K / 2, 78), z, str(r.choice(zh)), 120, w)
            else: d.rectangle((0, 0, 130, K), fill=w); text(d, (65, 120), z or '香', str(r.choice(zh)), 110, c if sum(c) < 560 else e); text(d, (320, 220), name, fn, 92, w, 340); d.ellipse((230, 300, 420, 470), fill=e)
            text(d, (K / 2, K - 60), 'NET %d g' % (int(r.integers(4, 40)) * 10), 'Overpass.ttf', 30, w); g = float(r.uniform(.2, .5))
        elif row == 4:
            pattern(d, col % 6, c, mix(c, e, .8)); pattern(d, 4, c, mix(w, e, .4)) if col > 3 else None; [d.rectangle((0, y, K, y + 22), fill=e) for y in (14, K - 36)]; g = .9
        elif row == 5:
            d.rectangle((0, 0, K, K), fill=(226, 222, 214))
            for y in range(6):
                for x in range(6):
                    X, Y = 42 + x * 85 + r.uniform(-5, 5), 42 + y * 85 + r.uniform(-5, 5); a, b_, w2 = PAL[int(r.integers(10))]; d.ellipse((X - 34, Y - 30, X + 38, Y + 42), fill=(150, 146, 140)); k = int(r.integers(3)); [d.ellipse, d.rectangle, lambda B, fill: d.rounded_rectangle(B, 14, fill=fill)][k]((X - 35, Y - 35, X + 33, Y + 33), fill=a); d.ellipse((X - 22, Y - 22, X + 20, Y + 20), fill=b_); text(d, (X, Y), str(r.choice(ZH)), 'TCSerif.ttf', 34, w2)
            g = .3
        elif row == 6:
            scene(d, mix(c, (20, 26, 40), .5), e, w, [(120, 170, 205), (232, 150, 110), (60, 70, 120), (200, 214, 214)][int(r.integers(4))]); d.rectangle((0, 0, K - 1, K - 1), outline=(248, 246, 240), width=16); text(d, (K / 2, 70), str(r.choice(['Singapore', 'Hello Singapore', 'Chinatown', 'Lion City'])), str(r.choice(la)), 72, (252, 250, 244), 430); g = .25
        else:
            pattern(d, int(r.integers(6)), c, mix(c, e, .3)); [d.rectangle((0, y, K, y + 30), fill=e) for y in (0, 58, K - 88, K - 30)]; [text(d, (x, K / 2), str(r.choice(ZH)), 'MaShan.ttf', 190, w) for x in (128, 384)]; g = .18
        im = im.resize((q, q), Image.LANCZOS); out.paste(im, (col * q, row * q)); rough[row * q:row * q + q, col * q:col * q + q] = g
    C = np.asarray(out, np.float32) / 255; C = C * .86 + .02; h = np.full((S, S), .5, np.float32); return C, h, np.dstack([np.full((S, S), .5)] * 2 + [np.ones((S, S))]), rough, np.ones((S, S))
MADE = dict(goods=goods, foliage=foliage, palm_frond=palm_frond, drain_grate=drain_grate, tactile=tactile, tactile_bars=lambda: tactile(bars=True))
if __name__ == '__main__':
    import sys; c, h, n, r, a = MADE[sys.argv[1]](); k = h[..., None] if sys.argv[1] in ('foliage', 'palm_frond') else 1; Image.fromarray((np.clip(c * k + (1 - k) * .5, 0, 1) * 255).astype(np.uint8)).resize((1200, 1200)).save(sys.argv[2])
