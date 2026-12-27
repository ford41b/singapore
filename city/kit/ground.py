"""Ground: paving, roads, kerbs, drains, river walls, railings, steps. All follow the terrain."""
import math, json, os
import numpy as np
from shapely.geometry import Polygon, LineString, box as sbox
from shapely.ops import unary_union
from mesh import Builder, unit, rng_of
from world import colour, shade
import terrain, props

def polys(g):
    if g.is_empty: return []
    if g.geom_type == 'Polygon': return [g]
    return [p for q in getattr(g, 'geoms', []) for p in polys(q)]
def drape(b, g, dz=0.0, cell=8.0, z=None, **k):
    """lays a flat shape on the terrain in pieces, so light and slope follow the ground"""
    # the grid is turned to follow the shape, so light sheets stay tight and long streets need few of them
    from shapely import affinity
    if g.is_empty or g.area < .002: return
    q = np.array(g.minimum_rotated_rectangle.exterior.coords) if hasattr(g.minimum_rotated_rectangle, 'exterior') else np.array([(0, 0), (1, 0)]); e = np.diff(q, axis=0); e = e[np.argmax(np.linalg.norm(e, axis=1))]; ang = math.atan2(e[1], e[0]); ca, sa = math.cos(ang), math.sin(ang); g = affinity.rotate(g, -math.degrees(ang), origin=(0, 0)); back = np.array([[ca, sa], [-sa, ca]])
    x0, y0, x1, y1 = g.bounds; big = cell * 8; b.drapes = key = getattr(b, 'drapes', 0) + 1     # a running number: two shapes must never share a light sheet
    for i in range(math.floor(x0 / cell), math.ceil(x1 / cell)):
        for j in range(math.floor(y0 / cell), math.ceil(y1 / cell)):
            for p in polys(g.intersection(sbox(i * cell, j * cell, (i + 1) * cell, (j + 1) * cell))):
                if p.area < .002: continue
                p = p.normalize(); H = lambda q: [(x, y, 0) for x, y in list(q.coords)[:-1]]; e = p.exterior if p.exterior.is_ccw else p.exterior.reverse()
                bi, bj = i // 8, j // 8; a0, c0 = max(x0, bi * big), max(y0, bj * big); a1, c1 = min(x1, (bi + 1) * big), min(y1, (bj + 1) * big); _poly(b, H(e), [H(r) for r in p.interiors], z, dz, dict(k, sheet=((key, bi, bj), a0, c0, a1 - a0, c1 - c0)), back)
def _poly(b, ext, holes, z, dz, k, back):
    import mapbox_earcut as earcut
    P = np.vstack([np.array(ext)] + [np.array(h) for h in holes]); F = earcut.triangulate_float64(P[:, :2], np.cumsum([len(ext)] + [len(h) for h in holes]).astype(np.uint32)).reshape(-1, 3).astype(int)
    if not len(F): return
    c = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])[:, 2]; F = np.where(c[:, None] < 0, F[:, ::-1], F)[np.abs(c) > 1e-7]
    flat = P[:, :2].copy(); P[:, :2] = flat @ back; P[:, 2] = (terrain.height(P[:, 0], P[:, 1]) if z is None else z) + dz; k = dict(k); sh = k.pop('sheet', None); m = min(sh[3:5]) > .42 if sh else min(P[:, :2].max(0) - P[:, :2].min(0)) > .42
    b.add(P, np.tile([0, 0, 1.], (len(P), 1)), P[:, :2], F, light='map' if m else 'vert', chart=flat if m else None, sheet=sh if m else None, uvoff=False, **k)
def resample(path, step):
    L = LineString(path); n = max(1, math.ceil(L.length / step)); s = np.unique(np.concatenate([np.linspace(0, L.length, n + 1), [L.project(__import__('shapely.geometry', fromlist=['Point']).Point(p)) for p in path]])); s = s[np.concatenate([[True], np.diff(s) > 1e-3])]; return np.array([L.interpolate(v).coords[0] for v in s]), s
def sweep(b, path, profile, closed=False, step=3.0, z=None, dz=0.0, uv=1.0, caps=True, half=None, **k):
    """runs a cross-section along a path. profile: (offset to the right of travel, height); visible side on the left of the profile's direction. z: one height, or a function of the distance along the path.
    half: half the width as a function of the distance; an offset may then be a pair (part of it, metres)"""
    p, s = resample(list(path) + ([path[0]] if closed else []), step); d = np.diff(p, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); n = len(p); t0 = np.vstack([d[-1] if closed else d[0], d]); t1 = np.vstack([d, d[0] if closed else d[-1]]); m = t0 + t1; m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-6); c = np.clip((m * t0).sum(1), .5, 1); R = np.stack([m[:, 1], -m[:, 0]], 1) / c[:, None]; h = (terrain.height(p[:, 0], p[:, 1]) if z is None else np.array([z(q) for q in s]) if callable(z) else np.full(n, float(z))) + dz; v = 0
    if half: hw = np.array([half(q) for q in s])[:, None]; profile = [(hw * o[0] + o[1] if isinstance(o, tuple) else o, zz) for o, zz in profile]
    for (o0, z0), (o1, z1) in zip(profile, profile[1:]):
        w = math.hypot(float(np.max(np.abs(o1 - o0))), z1 - z0)
        if w < 1e-5: continue
        A = np.column_stack([p + R * o0, h + z0]); B = np.column_stack([p + R * o1, h + z1]); fl = abs(z1 - z0) < w * .4
        for i in range(n - 1):
            a, c1, c2, e = A[i], A[i + 1], B[i + 1], B[i]
            if np.linalg.norm(c1 - a) < 1e-4 and np.linalg.norm(c2 - e) < 1e-4: continue
            N = unit(np.cross(c1 - a, e - a) + np.cross(c2 - c1, a - c1) * 0); N = unit(np.cross(c1 - a, c2 - a)) if np.linalg.norm(N) < .5 else N; u0, u1 = s[i] * uv, s[i + 1] * uv; map_ = w > .42 and s[i + 1] - s[i] > .42
            U = np.array([(u0, v), (u1, v), (u1, v + w), (u0, v + w)]) * 1.0; P = np.array([a, c1, c2, e]); b.add(P, np.tile(N, (4, 1)), P[:, :2] if fl and w > .6 else U, [[0, 1, 2], [0, 2, 3]], light='map' if map_ else 'vert', chart=np.array([(0, 0), (s[i + 1] - s[i], 0), (s[i + 1] - s[i], w), (0, w)]) if map_ else None, uvoff=False, **k)
        v += w
    if caps and not closed and len(profile) > 2:
        for i, sg in ((0, -1), (n - 1, 1)):
            q = [tuple(p[i] + R[i] * (o[i] if np.ndim(o) else o)) + (h[i] + zz,) for o, zz in profile]; b.poly(q if sg < 0 else q[::-1], light='vert', **k)
def curve(pts, step=1.0):
    """smooth line through points"""
    p = np.array(pts, float)
    if len(p) < 3: return p
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for i in range(1, len(q) - 2):
        n = max(1, int(np.linalg.norm(q[i + 1] - q[i]) / step)); t = np.arange(n)[:, None] / n; out.append(.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2 + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3))
    return np.vstack(out + [p[-1:]])

# ---- object types --------------------------------------------------------------------------------
def paving(b, o):
    """outline, surface, tint, raised, holes, border {surface, width}"""
    g = Polygon(o['outline'], o.get('holes', [])).buffer(0); z = o.get('ground'); t = colour(o.get('colour'), 'white'); dz = o.get('raised', 0); bd = o.get('border')
    with b.using(base=-100, density=o.get('light_density', 7)):
        if bd: inner = g.buffer(-bd['width'], join_style=2); drape(b, g.difference(inner), dz, z=z, mat=bd['surface'], tint=colour(bd.get('colour'), 'white')); g = inner
        for q in o.get('bands', []):                                  # stripes of another stone across the paving
            s = LineString(q['path']).buffer(q['width'] / 2, cap_style=2); drape(b, g.intersection(s), dz, z=z, mat=q['surface'], tint=colour(q.get('colour'), 'white')); g = g.difference(s)
        drape(b, g, dz, z=z, cell=o.get('piece', 8.0), mat=o['surface'], tint=t)
def road(b, o):
    """path, width, lines: left/right 'double yellow'|'single yellow'|'none', centre: 'dashed'|'solid'|'none', lanes"""
    P = curve(o['path'], 3.0) if o.get('smooth', True) else np.array(o['path'], float); w = o['width']; g = LineString(P).buffer(w / 2, cap_style=2, join_style=1)
    if o.get('clip'): g = g.intersection(Polygon(o['clip']))
    with b.using(base=-100, density=5): drape(b, g, -.13, mat=o.get('surface', 'asphalt'), tint=(1, 1, 1))
def lines(b, o):
    """road markings: path, kind"""
    P = curve(o['path'], 2.0) if o.get('smooth', True) else np.array(o['path'], float); kind = o['kind']; col = colour('road yellow' if 'yellow' in kind or 'zigzag' in kind else 'road white'); L = LineString(P); w = .1; dz = -.13 + .004
    def strip(a, c, off=0, ww=w):
        q = L if not off else L.parallel_offset(abs(off), 'left' if off > 0 else 'right'); q = LineString([q.interpolate(v) for v in np.arange(a, c, 1.5)] + [q.interpolate(c)]) if c - a > .05 else None
        if q is not None: drape(b, q.buffer(ww / 2, cap_style=2), dz + o.get('raised', 0), cell=16, mat='road paint', tint=col)
    with b.using(base=-100, detail=1):
        if kind == 'double yellow': strip(0, L.length, .1); strip(0, L.length, -.1)
        elif kind in ('single yellow', 'solid white'): strip(0, L.length)
        elif kind == 'dashed white':
            for a in np.arange(1, L.length - 2, 6.0): strip(a, min(a + 2.0, L.length))
        elif kind == 'crossing':
            for a in np.arange(.3, L.length - .4, 1.2): strip(a, a + .6, ww=o.get('width', 3))
        elif kind == 'stop': strip(0, L.length, ww=.3)
def kerb(b, o):
    """granite kerb along a path, road on the right of travel; "flush": an edging stone level with both sides"""
    if o.get('flush'): sweep(b, o['path'], [(.075, .003), (-.075, .003)], closed=o.get('closed', False), step=2.4, mat=o.get('surface', 'pale granite'), tint=colour(o.get('colour'), 'pale stone'), base=-100, grime=.5, caps=False); return
    sweep(b, o['path'], [(.0, -.14), (.0, -.015), (-.015, 0), (-.16, 0)], closed=o.get('closed', False), step=2.4, mat=o.get('surface', 'pale granite'), tint=colour(o.get('colour'), 'pale stone'), base=-100, grime=.5, caps=False)
def drain(b, o):
    w = o.get('width', .36); sweep(b, o['path'], [(-w / 2, .001), (-w / 2 - .06, .001)], step=3, mat='pale granite', tint=(.7, .7, .7), base=-100, caps=False); sweep(b, o['path'], [(w / 2 + .06, .001), (w / 2, .001)], step=3, mat='pale granite', tint=(.7, .7, .7), base=-100, caps=False)
    p, s = resample(curve(o['path'], 1.5), 2.0)
    for i in range(len(p) - 1):
        d = unit(p[i + 1] - p[i]); r = np.array([d[1], -d[0]]) * w / 2; z = terrain.height(p[i:i + 2, 0], p[i:i + 2, 1]) + .004; P = [np.array([*(p[i] + r), z[0]]), np.array([*(p[i + 1] + r), z[1]]), np.array([*(p[i + 1] - r), z[1]]), np.array([*(p[i] - r), z[0]])]; u = s[i], s[i + 1]
        b.quad(*P, light='vert', step=1, mat='drain grating', tint=(1, 1, 1), uv=[(0, u[0]), (0, u[1]), (.5, u[1]), (.5, u[0])], uvoff=False, base=-100)
def tactile(b, o): sweep(b, o['path'], [(o.get('width', .6) / 2, .004), (-o.get('width', .6) / 2, .004)], step=3, mat='tactile bars' if o.get('kind') == 'bars' else 'tactile paving', tint=(1, 1, 1), base=-100, caps=False)
def river_wall(b, o):
    """wall down to the water with a stone coping; water on the right of travel"""
    c = o.get('coping', .5); top = colour(o.get('coping_colour'), 'pale stone'); s = o.get('surface', 'river wall'); wl = colour(o.get('colour'), 'white'); z = o.get('ground')
    if o.get('detail') == 'far':                                             # a shore nobody walks along: coping, wall and a dark foot
        p, _ = resample(o['path'], 9.0); H = terrain.height(p[:, 0], p[:, 1])
        for a, d, h0, h1 in zip(p, p[1:], H, H[1:]):
            if np.linalg.norm(d - a) < .05: continue
            n = unit(d - a); n = np.array([-n[1], n[0]]) * 1.2; k = dict(mat=s, light='vert', step=9, base=.15)
            b.quad((*a, .45), (*d, .45), (*d, h1 + .06), (*a, h0 + .06), tint=wl, streak=.8, grime=.5, **k); b.quad((*a, -.25), (*d, -.25), (*d, .45), (*a, .45), tint=tuple(np.array((.45, .47, .38)) * wl), grime=.9, **k)
            b.quad((*a, h0 + .06), (*d, h1 + .06), (*(d + n), h1 + .06), (*(a + n), h0 + .06), mat='pale granite', tint=top, light='vert', step=9)
        return
    P = o['path']; sweep(b, P, [(-c, .0), (-c, .06), (-c + .02, .08), (.05, .08), (.07, .06), (.07, -.12), (.05, -.14), (0, -.14)][::-1], step=2.4, z=z, mat='pale granite', tint=top, base=-100, density=12, streak=.3)
    p, _ = resample(P, 3.0); H = terrain.height(p[:, 0], p[:, 1]) if z is None else np.full(len(p), z)
    for i in range(len(p) - 1):
        a, d = p[i], p[i + 1]; h0, h1 = H[i] - .14, H[i + 1] - .14
        for lo, hi, t, g in ((-.25, .22, (.34, .38, .28), .95), (.22, .5, (.62, .62, .52), .8), (.5, None, wl, .5)):
            t = tuple(x * y for x, y in zip(t, wl)) if hi else t; z1a, z1b = (h0, h1) if hi is None else (hi, hi); b.quad((*a, lo), (*d, lo), (*d, z1b), (*a, z1a), mat=s, tint=t, grime=g, streak=.8 if hi is None else .2, density=8, base=.15)
def steps(b, o):
    """straight flight. origin at the bottom front left corner, x to the right, going up along heading"""
    n = o['count']; r, t, w = o.get('rise', .16), o.get('tread', .32), o['width']
    with b.at(*o['at'], o.get('ground', float(terrain.height(*o['at']))), rz=-o.get('heading', 0)):
        for i in range(n): b.box(0, i * t, -.3, w, n * t + .02, (i + 1) * r, bevel=.012, mat=o.get('surface', 'pale granite'), tint=colour(o.get('colour'), 'pale stone'), skip='z-', light='vert')
def railing(b, o):
    """path, kind: 'bars' | 'rails' | 'chain' | 'glass', height"""
    h = o.get('height', 1.05); col = colour(o.get('colour'), 'charcoal'); kind = o.get('kind', 'rails'); L = LineString(o['path']); sp = o.get('spacing', 1.8); n = max(1, round(L.length / sp)); q = np.array([L.interpolate(i / n, normalized=True).coords[0] for i in range(n + 1)]); z = terrain.height(q[:, 0], q[:, 1]) if o.get('ground') is None else np.full(len(q), o['ground']); z = z + o.get('raised', 0); P = np.column_stack([q, z]); m = 'painted metal'
    with b.using(mat=m, tint=col, base=-100):
        for a in P:
            with b.at(*a): b.cylinder(.026 if kind != 'chain' else .05, 0, h, 10, caps=True); b.cylinder(.055, 0, .012, 10); kind == 'chain' and b.lathe([(.05, h - .02), (.07, h + .02), (.05, h + .07), (.001, h + .09)], 10)
        up = lambda k: P + [0, 0, k]
        if kind == 'chain':
            for a, c in zip(P, P[1:]):
                for f in (.85, .45): t = np.linspace(0, 1, 9)[:, None]; d = a * (1 - t) + c * t; d[:, 2] += h * f - .16 * 4 * (t * (1 - t))[:, 0]; b.tube(d, .011, 5, detail=1)
            return
        _run(b, up(h), .024 if kind != 'glass' else .02)
        if kind == 'rails': [_run(b, up(h * f), .013) for f in (.2, .4, .6, .8)]
        if kind == 'bars':
            _run(b, up(.12), .014); _run(b, up(h - .14), .014); s = np.arange(.11, L.length, .11); d = np.array([L.interpolate(v).coords[0] for v in s]); zz = (terrain.height(d[:, 0], d[:, 1]) if o.get('ground') is None else np.full(len(d), o['ground'])) + o.get('raised', 0); b.boxes(np.column_stack([d, zz + h / 2]), [(.013, .013, h - .27)], bevel=0, detail=1)
        if kind == 'glass':
            for a, c in zip(P, P[1:]): d = unit(c - a) * .04; b.quad(a + d + [0, 0, .1], c - d + [0, 0, .1], c - d + [0, 0, h - .06], a + d + [0, 0, h - .06], mat='window', tint=(0, 0, .3), double=True, light='vert')
def _run(b, P, r):
    for a, c in zip(P, P[1:]): b.tube([a, c], r, 7)
def bollards(b, o):
    for i, (x, y) in enumerate(o['at']):
        with b.at(x, y, float(terrain.height(x, y))): b.lathe([(.09, 0), (.09, .05), (.065, .08), (.06, .62), (.075, .66), (.075, .72), (.04, .79), (.001, .8)], 12, mat='painted metal', tint=colour(o.get('colour'), 'charcoal'), base=0)
def water(b, o):
    g = Polygon(o['outline'], o.get('holes', [])).buffer(0)
    with b.using(base=-100, density=.2): drape(b, g, 0, cell=60, z=0.0, mat='river water', tint=(.2, .25, .2))
def cover(b, o):
    """utility covers in the ground: round = sewer, square = telecom and power, hydrant = small yellow lid"""
    x, y = o['at']; k = o.get('kind', 'round'); z = float(terrain.height(x, y)) + o.get('raised', 0) + .003; steel = dict(mat='bare metal', light='vert', base=-100, grime=.8)
    with b.at(x, y, z, rz=-o.get('heading', 0)):
        if k == 'round':
            b.lathe([(.39, -.01), (.39, .003), (.335, .003), (.333, -.004), (.327, -.004), (.325, .002), (.001, .002)], 28, tint=(.2, .19, .18), **steel)
            for i in range(7):
                for j in range(7):
                    u, v = (i - 3) * .088, (j - 3) * .088
                    if math.hypot(u, v) < .3: b.box(u - .028, v - .012, 0, u + .028, v + .012, .007, bevel=0, tint=(.27, .26, .24), **steel) if (i + j) % 2 else b.box(u - .012, v - .028, 0, u + .012, v + .028, .007, bevel=0, tint=(.27, .26, .24), **steel)
        else:
            L, W, n = {'square': (.72, .72, 1), 'double': (1.35, .72, 2), 'hydrant': (.34, .26, 1)}[k]; c = (.42, .34, .1) if k == 'hydrant' else (.17, .165, .16)
            b.box(-L / 2 - .04, -W / 2 - .04, -.02, L / 2 + .04, W / 2 + .04, .002, bevel=0, tint=(.16, .15, .15), **steel)
            for i in range(n):
                a = -L / 2 + i * L / n; e = a + L / n - .012; b.box(a, -W / 2, 0, e, W / 2, .006, bevel=.002, tint=c, **steel)
                for u in np.arange(a + .06, e - .03, .07):
                    for v in np.arange(-W / 2 + .06, W / 2 - .03, .07): b.box(u - .018, v - .005, .005, u + .018, v + .005, .009, bevel=0, tint=tuple(q * 1.25 for q in c), detail=2, **steel)
TYPES = dict(cover=cover, paving=paving, road=road, lines=lines, kerb=kerb, drain=drain, tactile=tactile, river_wall=river_wall, steps=steps, railing=railing, bollards=bollards, water=water)
def build(o, ctx=None):
    b = Builder(o['id'], 10.0); TYPES[o['type'].replace(' ', '_')](b, o)
    if o['type'] in ('river wall', 'railing') and o.get('solid', True):
        for a, c in zip(o['path'], o['path'][1:]): b.colliders.append(('line', a, c, .06, float(terrain.height(*a)), 1.1))
    return b
