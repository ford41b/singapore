"""Small parts and street furniture shared by the generators."""
import json, math, os, functools
import numpy as np
from mesh import rotate, translate, unit, rng_of
from world import CITY, colour, shade, mix

@functools.lru_cache(None)
def _load(name):
    p = os.path.join(CITY, 'build/cache/props', name + '.npz')
    if not os.path.exists(p): raise ValueError(f'prop model "{name}" is not in city/world/materials/props.json (or run: npm run setup)')
    return dict(np.load(p))
@functools.lru_cache(None)
def _light(name, code):
    """a much simpler copy of one part of a scanned model, for seeing it from further away"""
    from fast_simplification import simplify
    from scipy.spatial import cKDTree
    m = _load(name); sel = (m['L'] * 2 + m['K']) == code; idx = np.where(sel)[0]; mp = -np.ones(len(sel), int); mp[idx] = np.arange(len(idx)); F = mp[m['F'][sel[m['F'][:, 0]]]]; n = len(F); want = max(60, int(n * .10))
    if code % 2 or n < 260: return None
    key = np.round(m['P'][idx], 5); u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); f = inv.ravel()[F]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    P, f2 = simplify(u.astype(np.float32), f.astype(np.int32), target_count=want); P, f2 = np.asarray(P, float), np.asarray(f2); q = P[f2]; fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    C = (q * .92 + q.mean(1, keepdims=True) * .08).reshape(-1, 3); near = cKDTree(m['P'][idx]).query(C)[1]; N = m['N'][idx][near] * .5 + np.repeat(fn, 3, 0); return q.reshape(-1, 3), N, m['U'][idx][near], np.arange(len(q) * 3).reshape(-1, 3)
def prop(b, name, x, y, z, rz=0, scale=1.0, tint=(1, 1, 1), detail=1, streak=0.0, grime=0.0):
    m = _load(name); code = m['L'] * 2 + m['K']
    with b.at(x, y, z, rz=rz):
        R = np.diag([scale] * 3 + [1.0]); old = b.M; b.M = b.M @ R
        try:
            for l in np.unique(code):
                sel = code == l; idx = np.where(sel)[0]; mp = -np.ones(len(sel), int); mp[idx] = np.arange(len(idx)); F = m['F'][sel[m['F'][:, 0]]]; lt = _light(name, int(l)) if detail < 2 else None
                b.add(m['P'][idx], m['N'][idx], m['U'][idx], mp[F], mat=f'{"leafsheet" if l % 2 else "propsheet"} {l // 2}', tint=tint, detail=detail if lt is None else 3, uvoff=False, streak=streak, grime=grime)
                if lt is not None: b.add(*lt, mat=f'propsheet {l // 2}', tint=tint, detail=4, uvoff=False, streak=streak, grime=grime)
        finally: b.M = old

# ---- signs -------------------------------------------------------------------------------------
_signs = {}
def sign_uv(key):
    if not _signs: _signs.update(json.load(open(os.path.join(CITY, 'build/signs.json'))))
    if key not in _signs: raise ValueError(f'no sign drawn for "{key}"')
    return _signs[key]
def uplight(b, x, y, z, tint, glow, size=(.34, .2), lean=28, detail=None):
    """a floodlight on the ground or on a ledge, face up and leaning towards +y, where the wall is"""
    w, d = size
    with b.at(x, y, z, rx=-lean): b.box(-w / 2 - .03, -d / 2 - .03, 0, w / 2 + .03, d / 2 + .03, .12, bevel=.01, mat='painted metal', tint=(.09, .09, .1), light='vert', skip='z-'); b.quad((-w / 2, -d / 2, .125), (w / 2, -d / 2, .125), (w / 2, d / 2, .125), (-w / 2, d / 2, .125), mat='floodlight', tint=tint, glow=glow, light='vert')
def _sign_quad(b, a, c, d, e, u, mat, **k):
    b.quad(a, c, d, e, mat=f"{mat} {u['sheet']}", uv=[(u['u0'], u['v0']), (u['u1'], u['v0']), (u['u1'], u['v1']), (u['u0'], u['v1'])], uvoff=False, light='vert', step=.5, tint=(1, 1, 1), **k)
def sign_board(b, x, y, z, w, h, u, lit, frame):
    """board centred on x with its middle at height z, face towards -y"""
    a = u['aspect']; w2, h2 = (w, w * a) if w * a <= h else (h / a, h)
    x0, x1, z0, z1 = x - w2 / 2, x + w2 / 2, z - h2 / 2, z + h2 / 2; t = .11 if lit else .045
    b.box(x0 - .03, y - t, z0 - .03, x1 + .03, y, z1 + .03, bevel=.008, mat='painted metal' if lit else 'painted timber', tint=frame, light='vert', skip='y-')
    b.quad((x0 - .03, y - t, z0 - .03), (x1 + .03, y - t, z0 - .03), (x1 + .03, y - t, z1 + .03), (x0 - .03, y - t, z1 + .03), mat='painted metal', tint=frame, light='vert')
    _sign_quad(b, (x0, y - t - .004, z0), (x1, y - t - .004, z0), (x1, y - t - .004, z1), (x0, y - t - .004, z1), u, 'lit sign' if lit else 'signs')
    if not lit:
        for q in np.linspace(x0 + w2 * .2, x1 - w2 * .2, 3):                      # swan-neck lamps wash a painted board
            b.tube([(q, y - .02, z1 + .04), (q, y - .14, z1 + .2), (q, y - .3, z1 + .22), (q, y - .36, z1 + .16)], .009, 6, mat='painted metal', tint=(.08, .08, .08), detail=1)
            with b.at(q, y - .37, z1 + .15, rx=-35): b.lathe([(.055, -.06), (.05, -.02), (.018, .01), (.001, .012)], 10, mat='painted metal', tint=(.08, .08, .08), detail=1, double=True); b.lathe([(.001, -.045), (.04, -.045)][::-1], 8, mat='lamp', tint=(1, .8, .55), glow=1.4)
_FONTS = dict(serif='Abril', condensed='Bebas', script='Lobster', brush='Pacifico', roman='Cinzel', round='Righteous', clean='Josefin', thin='Poiret', deco='Limelight')
@functools.lru_cache(None)
def letter_lines(text, font):
    """the outlines of a line of text as closed lines, one unit high from the lowest to the highest point, starting at x = 0"""
    from fontTools.ttLib import TTFont; from fontTools.pens.basePen import BasePen
    f = TTFont(os.path.join(CITY, 'source/fonts', _FONTS.get(font, 'Righteous') + '.ttf')); G = f.getGlyphSet(); names = f.getBestCmap(); out = []; x = 0
    class Lines(BasePen):
        def _moveTo(s, p): s.l = [p]
        def _lineTo(s, p): s.l.append(p)
        def _curveToOne(s, a, c, d): p = np.array(s.l[-1], float); q = np.linspace(0, 1, 9)[1:, None]; s.l += list((1 - q) ** 3 * p + 3 * (1 - q) ** 2 * q * np.array(a) + 3 * (1 - q) * q * q * np.array(c) + q ** 3 * np.array(d))
        def _closePath(s): out.append(np.array(s.l, float) + (x, 0))
    for ch in text:
        g = G[names.get(ord(ch), '.notdef')]; g.draw(Lines(G)); x += g.width
    A = np.concatenate(out); lo, hi = A.min(0), A.max(0); return [(l - lo) / (hi[1] - lo[1]) for l in out], (hi[0] - lo[0]) / (hi[1] - lo[1])
def _glass(b, line, y, tint):
    """one bent glass tube along a closed line in the plane of the wall; from afar a flat strip that shines the same"""
    from shapely.geometry import LineString
    r = .0065; L = LineString(np.vstack([line, line[:1]]))
    if L.length < .05: return
    q = np.array(L.simplify(.0008).segmentize(.05).coords)[:-1]; b.tube(np.column_stack([q[:, 0], np.full(len(q), y), q[:, 1]]), r, 6, closed=True, mat='neon', tint=tint, light='vert', detail=3)
    q = np.array(L.simplify(.007).coords)
    for a, c in zip(q, q[1:]):
        d = c - a; n = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-6) * r * 1.1; P = [a - n, c - n, c + n, a + n]; b.quad(*[(p[0], y - r, p[1]) for p in P], mat='neon', tint=tint, light='vert', detail=4)
def neon_board(b, x, y, z, w, h, text, font, tint, frame, border=None):
    """letters bent from glowing glass tube on a dark board, face towards -y; border: colour of a tube running round the edge"""
    lines, wide = letter_lines(text, font); s = min((w - .22) / wide, h - .2); w, h = wide * s + .26, s + .2; x0, z0 = x - wide * s / 2, z - s / 2; t = .07
    b.box(x - w / 2, y - t, z - h / 2, x + w / 2, y, z + h / 2, bevel=.012, mat='painted metal', tint=frame, light='vert', skip='y-'); b.quad((x - w / 2, y - t, z - h / 2), (x + w / 2, y - t, z - h / 2), (x + w / 2, y - t, z + h / 2), (x - w / 2, y - t, z + h / 2), mat='painted metal', tint=frame, light='vert', step=.12)
    for l in lines: _glass(b, l * s + (x0, z0), y - t - .028, tint)
    if border is not None:
        c = .06; q = [(np.cos(a), np.sin(a)) for a in np.radians(np.arange(0, 360, 15))]; W, H = w / 2 - .045 - c, h / 2 - .045 - c; _glass(b, np.array([(x + np.sign(round(u, 6) or -np.sign(v)) * W + u * c, z + np.sign(round(v, 6) or np.sign(u)) * H + v * c) for u, v in q]), y - t - .028, border)
    b.box(x + w / 2 - .16, y - .06, z - h / 2 - .085, x + w / 2 - .04, y, z - h / 2 - .005, bevel=.006, mat='painted metal', tint=(.16, .16, .17), light='vert', detail=2)      # the transformer
def blade_sign(b, x, z, u, lit, frame):
    """sign hung at right angles to the front"""
    h = 1.5 if u['aspect'] > 1.2 else .8; w = h / u['aspect']; y1 = -.22; y0 = y1 - w; t = .06
    b.box(x - t, y0 - .02, z - .02, x + t, y1 + .02, z + h + .02, bevel=.01, mat='painted metal', tint=frame, light='vert')
    _sign_quad(b, (x - t - .004, y1, z), (x - t - .004, y0, z), (x - t - .004, y0, z + h), (x - t - .004, y1, z + h), u, 'lit sign' if lit else 'signs')
    _sign_quad(b, (x + t + .004, y0, z), (x + t + .004, y1, z), (x + t + .004, y1, z + h), (x + t + .004, y0, z + h), u, 'lit sign' if lit else 'signs')
    b.boxes([(x, (y1) / 2, z + h * .85), (x, y1 / 2, z + h * .15)], [(.03, -y1, .03)], mat='painted metal', tint=(.1, .1, .1))
def relief_text(b, text, x, y, z, h, mat, tint):
    """raised numerals and letters built from strokes on a 3x5 grid"""
    G = {'0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111', '4': '101101111001001', '5': '111100111001111', '6': '111100111101111', '7': '111001001001001', '8': '111101111101111', '9': '111101111001111'}
    c = h / 5; w = len(text) * c * 4 - c
    for i, ch in enumerate(text):
        g = G.get(ch)
        if not g: continue
        P = [(x - w / 2 + (i * 4 + k % 3 + .5) * c, y, z + h / 2 - (k // 3 + .5) * c) for k, v in enumerate(g) if v == '1']; b.boxes(P, [(c * 1.02, .03, c * 1.02)], mat=mat, tint=tint, bevel=.003, detail=2)

# ---- lamps -------------------------------------------------------------------------------------
def lantern(b, x, y, z, col, drop=.55, glow=1.0):
    """hanging four-sided glass lantern"""
    with b.at(x, y, z - drop):
        b.tube([(0, 0, .3), (0, 0, drop)], .007, 5, mat='painted metal', tint=(.07, .07, .07), detail=1)
        b.lathe([(.001, .31), (.03, .30), (.05, .26), (.15, .2), (.16, .19)][::-1], 4, mat='painted metal', tint=(.07, .07, .07), crease=5, double=True)
        for i in range(4):
            a = math.radians(45 + 90 * i); c, s = math.cos(a), math.sin(a); b.tube([(.10 * c, .10 * s, -.1), (.14 * c, .14 * s, .19)], .008, 4, mat='painted metal', tint=(.07, .07, .07))
        b.lathe([(.001, -.11), (.105, -.105), (.105, -.09)], 4, mat='painted metal', tint=(.07, .07, .07), crease=5)
        b.lathe([(.02, -.06), (.045, -.03), (.055, .03), (.045, .09), (.015, .12)], 10, mat='lamp', tint=col, glow=glow)
def wall_lamp(b, x, y, z, col):
    with b.at(x, y, z):
        b.box(-.05, -.02, -.09, .05, 0, .09, mat='painted metal', tint=(.08, .08, .08)); b.tube([(0, -.02, .02), (0, -.09, .06), (0, -.16, .03)], .01, 6, mat='painted metal', tint=(.08, .08, .08))
        with b.at(0, -.16, -.02): b.lathe([(.02, -.09), (.055, -.05), (.06, .0), (.045, .05), (.012, .07)], 10, mat='lamp', tint=col, glow=.8); b.lathe([(.075, .045), (.02, .09), (.001, .095)], 10, mat='painted metal', tint=(.08, .08, .08), double=True)
def festoon(b, p, q, sag, n, col=(1, .74, .42), glow=1.0):
    p, q = np.array(p, float), np.array(q, float); t = np.linspace(0, 1, max(9, n * 2 + 1)); L = p + (q - p) * t[:, None]; L[:, 2] -= sag * 4 * t * (1 - t)
    b.tube(L, .006, 4, mat='plastic', tint=(.05, .05, .05), detail=1)
    for i in range(n):
        s = (i + .5) / n; c = p + (q - p) * s; c[2] -= sag * 4 * s * (1 - s)
        with b.at(*c): b.lathe([(.016, -.06), (.016, 0)], 6, mat='plastic', tint=(.05, .05, .05), detail=2); b.lathe([(.001, -.135), (.022, -.125), (.031, -.1), (.024, -.075), (.014, -.06)], 7, mat='lamp', tint=col, glow=glow)

# ---- canopies ----------------------------------------------------------------------------------
def awning(b, x0, x1, y, z, reach, drop, col, stripe):
    n = max(2, round((x1 - x0) / .32)); xs = np.linspace(x0, x1, n + 1)
    for i in range(n):
        c = col if i % 2 == 0 else stripe; a, d = xs[i], xs[i + 1]; pts = []
        S = np.linspace(0, 1, 5); prof = [(y - reach * s, z - drop * s - .05 * math.sin(math.pi * s)) for s in S]
        for (ya, za), (yb, zb) in zip(prof, prof[1:]): b.quad((a, yb, zb), (d, yb, zb), (d, ya, za), (a, ya, za), mat='canvas', tint=c, light='vert', double=True, streak=.3)
        yb, zb = prof[-1]; m = (a + d) / 2; b.poly([(a, yb, zb), (a, yb, zb - .18), (m, yb, zb - .25), (d, yb, zb - .18), (d, yb, zb)], mat='canvas', tint=c, light='vert', double=True)
    with b.using(mat='painted metal', tint=(.75, .75, .73), detail=1):
        b.tube([(x0, y - reach, z - drop), (x1, y - reach, z - drop)], .018, 6)
        for x in (x0 + .05, x1 - .05): b.tube([(x, y, z - .75), (x, y - reach, z - drop)], .014, 6)
def umbrella(b, x, y, z, r, h, col, closed=False, square=True, stripe=None):
    with b.at(x, y, z, rz=b.rng.uniform(-4, 4)):
        b.cylinder(.24, 0, .07, 16, mat='concrete floor', tint=(1, 1, 1)); b.cylinder(.024, .05, h + .06, 10, mat='painted timber' if b.rng.random() < .5 else 'bare metal', tint=(.55, .38, .22) if b.rng.random() < .5 else (.8, .8, .8))
        if closed: b.lathe([(.05, h * .45), (.11, h * .55), (.1, h * .8), (.04, h)], 9, mat='canvas', tint=col, crease=10); return
        n = 4 if square else 8; rise = r * .3; ring = lambda f, dz: [(r * f * (1.414 if square else 1) * math.cos(2 * math.pi * (i + .5) / n), r * f * (1.414 if square else 1) * math.sin(2 * math.pi * (i + .5) / n), h - rise * f + dz) for i in range(n)]
        F = [0.02, .2, .4, .6, .8, 1.0]; R = [ring(f, -.05 * r * math.sin(math.pi * f)) for f in F]
        for i in range(n):
            c = col if (stripe is None or i % 2 == 0) else stripe
            for q in range(5):
                j = (i + 1) % n; b.quad(R[q + 1][i], R[q + 1][j], R[q][j], R[q][i], mat='canvas', tint=c, light='vert', double=True, step=.36)
            a, d = np.array(R[5][i]), np.array(R[5][(i + 1) % n]); dn = np.array([0, 0, -.2]); b.quad(a + dn, d + dn, d, a, mat='canvas', tint=c, light='vert', double=True, step=.6)
            b.tube([(0, 0, h - .55), np.array(R[2][i]) * [1.1, 1.1, 1] + [0, 0, -.1 * r]], .008, 4, mat='bare metal', tint=(.7, .7, .7), detail=2)

# ---- bar and restaurant rooms ------------------------------------------------------------------
BOTTLES = [(.10, .22, .10), (.24, .12, .05), (.5, .33, .12), (.65, .6, .5), (.08, .13, .2), (.45, .08, .07), (.7, .68, .62), (.2, .3, .12)]
def bottles(b, x0, x1, y, z, r, axis='x', detail=2):
    n = int((x1 - x0) / .085)
    for i in range(n):
        if r.random() < .12: continue
        q = x0 + (i + .5) * (x1 - x0) / n; h = r.uniform(.24, .33); w = r.uniform(.028, .038); c = BOTTLES[int(r.integers(len(BOTTLES)))]
        with b.at(*( (q, y, z) if axis == 'x' else (y, q, z) )): b.lathe([(w, 0), (w, h * .58), (w * .36, h * .76), (w * .36, h)], 6, mat='plastic', tint=c, detail=detail)
def bar_room(b, x0, x1, y0, y1, z, zt, shop, r):
    kind = shop.get('kind', 'bar'); W = x1 - x0; acc = colour(shop.get('accent'), 'teak'); warm = colour(shop.get('light_colour'), '#ffb066'); side = 1 if r.random() < .5 else -1
    if kind in ('bar', 'pub'):
        # long counter down one side with a back bar of lit shelves
        cx0, cx1 = (x1 - 1.55, x1 - .95) if side > 0 else (x0 + .95, x0 + 1.55); cy0, cy1 = y0 + 1.0, y1 - .7
        b.box(cx0, cy0, z, cx1, cy1, z + 1.05, bevel=.01, mat='dark timber', tint=shade(acc, 1.6), light='vert'); b.box(cx0 - .06, cy0 - .06, z + 1.05, cx1 + .06, cy1 + .06, z + 1.1, bevel=.012, mat='marble' if r.random() < .5 else 'dark timber', tint=(1, 1, 1), light='vert')
        fx = cx0 if side > 0 else cx1
        for q in np.arange(cy0 + .3, cy1 - .2, .55): b.box(fx - .015, q, z + .18, fx + .015, q + .42, z + .92, bevel=.008, mat='painted timber', tint=shade(acc, .8), detail=2)
        wx = x1 if side > 0 else x0; sg = -1 if side > 0 else 1
        b.box(wx, cy0, z, wx + sg * .42, cy1, z + .92, mat='dark timber', tint=(1, 1, 1), light='vert')
        for lv in (1.35, 1.75, 2.15):
            b.box(wx, cy0, z + lv, wx + sg * .26, cy1, z + lv + .03, mat='dark timber', tint=(1, 1, 1), light='vert'); b.box(wx + sg * .02, cy0 + .02, z + lv + .032, wx + sg * .035, cy1 - .02, z + lv + .05, mat='lamp', tint=warm, glow=.35, bevel=.002)
            bottles(b, cy0 + .05, cy1 - .05, wx + sg * .15, z + lv + .03, r, axis='y')
        b.quad(*([(wx + sg * .008, cy0, z + 1.0), (wx + sg * .008, cy1, z + 1.0), (wx + sg * .008, cy1, z + 2.6), (wx + sg * .008, cy0, z + 2.6)] if side < 0 else [(wx + sg * .008, cy1, z + 1.0), (wx + sg * .008, cy0, z + 1.0), (wx + sg * .008, cy0, z + 2.6), (wx + sg * .008, cy1, z + 2.6)]), mat='glazed tiles', tint=(1, 1, 1), light='vert')
        for q in np.arange(cy0 + .35, cy1 - .2, .72): prop(b, 'bar_chair_round_01', fx - side * .42 + r.uniform(-.05, .05), q, z, rz=r.uniform(0, 360), detail=1)
        for q in np.arange(cy0 + .5, cy1, 1.15): pendant(b, (cx0 + cx1) / 2, q, zt, zt - z - 1.95, warm, r)
        tx = x0 + 1.0 if side > 0 else x1 - 1.0
        for q in np.arange(y0 + 1.2, y1 - .8, 1.7): table_set(b, tx, q, z, r, chair='dining_chair_02', n=2); pendant(b, tx, q, zt, zt - z - 1.9, warm, r)
    else:
        for q in np.arange(y0 + 1.0, y1 - 1.0, 1.65):
            for x in np.linspace(x0 + 1.05, x1 - 1.05, max(2, int(W / 2.3))): table_set(b, x, q, z, r, chair=shop.get('chairs', 'dining_chair_02')); pendant(b, x, q, zt, zt - z - 1.85, warm, r)
        b.box(x0 + .5, y1 - .75, z, x1 - .5, y1 - .1, z + 1.1, bevel=.01, mat='dark timber', tint=(1, 1, 1), light='vert'); b.box(x0 + .8, y1 - .05, z + 1.55, x1 - .8, y1 - .02, z + 1.62, mat='lamp', tint=warm, glow=.05); b.box(x0 + .8, y1 - .05, z + 2.05, x1 - .8, y1 - .02, z + 2.12, mat='lamp', tint=warm, glow=.05)
    # soft general light: slim lamps along both sides of the ceiling
    for q in np.arange(y0 + 1.1, y1 - .5, 2.1):
        for x in (x0 + W * .27, x0 + W * .73): b.box(x - .035, q - .55, zt - .12, x + .035, q + .55, zt - .07, bevel=0, mat='lamp', tint=warm, glow=.55, light='vert'); b.box(x - .045, q - .57, zt - .07, x + .045, q + .57, zt - .01, bevel=.004, mat='painted metal', tint=(.07, .07, .07), light='vert', detail=1)
    # things on the walls, a menu screen, ceiling fan and skirting
    for sx, sgn in ((x0, 1), (x1, -1)):
        if kind in ('bar', 'pub') and (sx == (x1 if side > 0 else x0)): continue
        q = y0 + .7
        while q < y1 - .9:
            w, h = r.uniform(.45, .9), r.uniform(.45, .8); zz = z + 1.45 + r.uniform(-.05, .1); c = colour(['ochre', 'faded teal', 'oxblood', 'cream', 'slate blue', 'olive'][int(r.integers(6))])
            b.box(sx, q, zz, sx + sgn * .03, q + w, zz + h, mat='dark timber', tint=(1, 1, 1), bevel=.006, detail=1); b.box(sx + sgn * .028, q + .05, zz + .05, sx + sgn * .034, q + w - .05, zz + h - .05, mat='plastic', tint=c, bevel=.001, detail=1); q += w + r.uniform(.25, .8)
    b.quad(*[(x0, y1 - .012, z), (x1, y1 - .012, z), (x1, y1 - .012, z + 1.05), (x0, y1 - .012, z + 1.05)], mat='timber boards', tint=shade(acc, .9), light='vert')
    prop(b, 'ceiling_fan', (x0 + x1) / 2, y0 + 1.6, zt - .55, rz=r.uniform(0, 90), tint=(.8, .75, .7), detail=1)
def pendant(b, x, y, zt, drop, col, r, glow=1.0):
    st = int(r.integers(3)); b.tube([(x, y, zt), (x, y, zt - drop)], .005, 4, mat='plastic', tint=(.05, .05, .05), detail=1)
    with b.at(x, y, zt - drop):
        if st == 0: b.lathe([(.17, -.09), (.15, -.03), (.06, .04), (.02, .09)], 14, mat='painted metal', tint=(.1, .1, .1), double=True); b.lathe([(.001, -.07), (.045, -.05), (.05, -.02), (.02, .02)], 8, mat='lamp', tint=col, glow=glow)
        elif st == 1: b.lathe([(.001, -.12), (.07, -.095), (.1, -.03), (.09, .04), (.04, .09), (.02, .1)], 12, mat='lamp', tint=col, glow=glow * .35)
        else: b.lathe([(.12, -.14), (.115, .08), (.02, .1)], 12, mat='canvas', tint=(.75, .62, .42), double=True); b.lathe([(.001, -.08), (.05, -.05), (.05, .02), (.02, .05)], 8, mat='lamp', tint=col, glow=glow)
def table_set(b, x, y, z, r, chair='plastic_monobloc_chair_01', table='outdoor_table', n=2, rz=None, detail=1, tint=(1, 1, 1)):
    rz = r.uniform(-12, 12) if rz is None else rz
    with b.at(x, y, z, rz=rz):
        prop(b, table, 0, 0, 0, rz=r.uniform(-4, 4), detail=detail)
        for i in range(n): a = 90 + i * 360 / n + r.uniform(-9, 9); d = .62 + r.uniform(-.04, .14); prop(b, chair, d * math.cos(math.radians(a)), d * math.sin(math.radians(a)), 0, rz=a - 90 + r.uniform(-14, 14), detail=detail, tint=tint)
        if r.random() < .75:
            with b.at(r.uniform(-.12, .12), r.uniform(-.12, .12), .735): b.lathe([(.03, 0), (.034, .08), (.03, .09)], 8, mat='lamp', tint=(1, .55, .2), glow=.25, detail=1)
