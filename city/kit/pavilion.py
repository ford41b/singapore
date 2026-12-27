"""Low glass buildings under a broad floating roof, and hipped roofs for any outline.
type 'pavilion'. outline, floors, floor_height, roof {overhang, thickness, rise, colour, slats}, glass room kind, signs (shopfronts along the ground floor), sun_blades, roof masts and ribs"""
import math
import numpy as np
from shapely.geometry import Polygon
from mesh import Builder, unit
from world import colour, room, shade
import terrain, ground, tower, props
def rings(g): return [np.array(p.normalize().exterior.reverse().coords if not p.exterior.is_ccw else p.exterior.coords)[:-1] for p in ground.polys(g)]
def fill(b, g, z, up=True, **k):
    """flat face over a polygon with holes at height z (or z(x, y))"""
    import mapbox_earcut as earcut
    for p in ground.polys(g):
        if p.area < 1e-3: continue
        R = [np.array(p.exterior.coords)[:-1]] + [np.array(h.coords)[:-1] for h in p.interiors]; P = np.vstack(R); F = earcut.triangulate_float64(P, np.cumsum([len(r) for r in R]).astype(np.uint32)).reshape(-1, 3).astype(int)
        if not len(F): continue
        Z = z(P[:, 0], P[:, 1]) if callable(z) else np.full(len(P), float(z)); Q = np.column_stack([P, Z]); c = np.cross(Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]]); F = np.where((c[:, 2:3] < 0) == up, F[:, ::-1], F); n = np.cross(Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]]); L = np.linalg.norm(n, axis=1); F, n = F[L > 1e-7], n[L > 1e-7] / L[L > 1e-7][:, None]
        I = np.arange(len(F) * 3).reshape(-1, 3); b.add(Q[F].reshape(-1, 3), np.repeat(n, 3, 0), P[F].reshape(-1, 2), I, light=k.get('light', 'vert'), **{a: v for a, v in k.items() if a != 'light'})
def hipped(b, outline, z, slope=26, overhang=.7, mat='roof tiles', tint=(1, 1, 1), top=None, step=1.0, soffit=None):
    """tiled roof that rises evenly from every edge; top = stop at this height above the eaves and finish flat"""
    from shapely import distance as _d, points
    g = Polygon(outline).buffer(0).buffer(overhang, join_style=2); t = math.tan(math.radians(slope)); d, prev = 0.0, g; end = (top / t) if top else 1e9; kw = dict(mat=mat, tint=tint, base=-100, streak=.3)
    while d < end - 1e-6:                                                    # shrink the outline step by step: each step is a level line of the roof
        n = min(d + step, end); cur = g.buffer(-n, join_style=2)
        if cur.is_empty:
            lo, hi = d, n
            for _ in range(9): m = (lo + hi) / 2; lo, hi = (lo, m) if g.buffer(-m, join_style=2).is_empty else (m, hi)
            if lo - d < .02: break
            n = lo; cur = g.buffer(-n, join_style=2); end = n
        inner = cur.boundary; fill(b, prev.difference(cur), lambda x, y: z + np.where(_d(points(x, y), inner) < 1e-4, n, d) * t, **kw); prev, d = cur, n
    fill(b, prev, z + d * t, **kw)
    fill(b, g.difference(Polygon(outline).buffer(-.3)), z - .02, up=False, mat='painted timber', tint=soffit or colour('off white'), base=-100)
    for r in rings(g): ground.sweep(b, [tuple(p) for p in r], [(0, -.16), (.03, -.02), (.10, .03), (.10, .06), (.02, .05)], closed=True, z=z, step=4, mat='painted metal', tint=colour('off white'), base=-100, density=6)
_a = math.radians(-18); _tilt = np.array([[1, 0, 0], [0, math.cos(_a), -math.sin(_a)], [0, math.sin(_a), math.cos(_a)]])
def _pt(q):
    from shapely.geometry import Point; return Point(float(q[0]), float(q[1]))
def _shopfront(b, x0, x1, fh, sg, r):
    """a framed shop entrance in a glass wall: portal, header with a sign, double doors"""
    c = colour(sg.get('ground'), 'charcoal'); a, e = x0 + .12, x1 - .12; h = min(3.75, fh - 1.0); top = min(h + .95, fh - .58); mid = (a + e) / 2 + float(r.uniform(-.12, .12)) * (e - a); stone = r.random() < .5; k = dict(mat='granite slabs' if stone else 'painted metal', tint=shade(c, .9), light='vert', base=-100, grime=.15)
    for x in (a, e - .34): b.box(x, -.38, 0, x + .34, .02, h, bevel=.012, **k)
    b.box(a, -.42, h, e, .02, top, bevel=.012, **k); b.boxes([((a + e) / 2, -.20, h - .015)], [(e - a - .8, .10, .02)], bevel=0, mat='lamp', tint=(1, .86, .68), glow=.55, light='vert')       # light line under the header
    w = min(3.2, (e - a) * .62); props.sign_board(b, (a + e) / 2, -.425, (h + top) / 2, w, (top - h) * .72, props.sign_uv('text:' + sg['text']), sg.get('lit', True), shade(c, .8))
    for sx in (-1, 1):                                                         # doors
        y = -.09
        for X, Z, S in ((mid + sx * .04, 1.3, (.05, .06, 2.6)), (mid + sx * 1.0, 1.3, (.06, .06, 2.6)), (mid + sx * .52, 2.58, (.96, .06, .07)), (mid + sx * .52, .10, (.96, .06, .16))): b.boxes([(X, y, Z)], [S], bevel=.004, mat='painted metal', tint=(.10, .10, .105), light='vert')
        b.tube([(mid + sx * .14, y - .03, .85), (mid + sx * .14, y - .09, .88), (mid + sx * .14, y - .09, 1.55), (mid + sx * .14, y - .03, 1.58)], .016, 7, mat='bare metal', tint=(.75, .72, .66), light='vert', detail=1)
    b.box(mid - 1.1, -1.35, .002, mid + 1.1, -.42, .016, bevel=.004, mat='canvas', tint=(.10, .10, .11), light='vert', detail=1)                                                # door mat
def build(o, ctx=None):
    b = Builder(o['id'], 8.0); ring = tower.ring_of(o['outline']); g = o.get('ground', float(terrain.height(*ring.mean(0)))); nf, fh = o.get('floors', 2), o.get('floor_height', 5.0); r = b.rng; col = colour(o.get('frames'), 'charcoal'); R = o.get('roof', {}); kinds = o.get('rooms', ['shop interior', 'lobby']); lit = o.get('lit', .85); P = Polygon(ring); n = len(ring); H = nf * fh; bay = o.get('bay', 1.6); inset = o.get('setback', 0.0)
    shops = o.get('signs'); count = [0]; blades = o.get('sun_blades')
    for f in range(nf):
        z0, z1 = g + f * fh, g + (f + 1) * fh; Q = tower.ring_of(rings(P.buffer(-inset * f, join_style=2))[0]) if inset and f else ring; kind = kinds[min(f, len(kinds) - 1)]
        for i in range(len(Q)):
            A, B = Q[i], Q[(i + 1) % len(Q)]; L = np.linalg.norm(B - A); d = (B - A) / max(L, 1e-6)
            if L < .3: continue
            with b.at(*A, z0, rz=math.degrees(math.atan2(d[1], d[0]))):
                m = max(1, round(L / bay)); seed = r.random(); blk = 0
                while blk < m:
                    k = int(min(m - blk, r.integers(3, 7))); x0, x1 = blk * L / m, (blk + k) * L / m; b.quad((x0, 0, .12), (x1, 0, .12), (x1, 0, fh - .55), (x0, 0, fh - .55), mat='window', tint=room(kind, 1 if r.random() < lit else 0, r.random()), light='vert', step=6, uvoff=False, uv=[(x0, .1), (x1, .1), (x1, fh - .55), (x0, fh - .55)], grime=.15); blk += k
                    if f == 0 and shops and x1 - x0 > 4.2: _shopfront(b, x0, x1, fh, shops[count[0] % len(shops)], r); count[0] += 1
                with b.using(mat='painted metal', tint=col, base=-100):
                    X = np.linspace(0, L, m + 1); b.boxes([(x, -.05, fh / 2 - .2) for x in X], [(.055, .16, fh - .5)], bevel=0, light='vert'); b.boxes([(L / 2, -.03, q) for q in (.08, fh * .62, fh - .56)], [(L, .1, .07)], bevel=0, light='vert')
                    b.box(0, -.12, fh - .56, L, .05, fh, bevel=0, mat=o.get('band_surface', 'facade metal'), tint=colour(o.get('band'), 'pale grey'), light='vert')
                if blades and f and L > 2:                                      # slim sun blades on brackets in front of the upper floors
                    Z = np.linspace(.75, fh - 1.05, max(2, round((fh - 1.8) / .62)) + 1); c = colour(blades if isinstance(blades, str) else None, 'off white')
                    for q0 in np.arange(0, L, 9.0): q1 = min(q0 + 9.0, L); b.boxes([((q0 + q1) / 2, -.42, z) for z in Z], [(q1 - q0 - .02, .30, .035)], bevel=0, rot=np.repeat(_tilt[None], len(Z), 0), mat='painted metal', tint=c, light='vert', base=-100)
                    X = np.linspace(0, L, max(1, round(L / (2 * bay))) + 1); b.boxes([(x, -.30, (Z[0] + Z[-1]) / 2) for x in X], [(.05, .06, Z[-1] - Z[0] + .5)], bevel=0, mat='painted metal', tint=c, light='vert', base=-100, detail=1); b.boxes([(x, -.17, z) for x in X for z in (Z[0] - .2, Z[-1] + .2)], [(.04, .30, .05)], bevel=0, mat='painted metal', tint=c, light='vert', base=-100, detail=1)
    zt = g + H; ov, th, rise = R.get('overhang', 2.2), R.get('thickness', .45), R.get('rise', 0); eave = P.buffer(ov, join_style=2, mitre_limit=2.5); rc = colour(R.get('colour'), 'pale grey'); a = math.radians(R.get('direction', 90)); ax = np.array([math.sin(a), math.cos(a)]); s = np.array(eave.exterior.coords) @ ax; s0, s1 = s.min(), s.max(); wave = lambda x, y: zt + rise * np.sin(np.clip((x * ax[0] + y * ax[1] - s0) / max(s1 - s0, 1), 0, 1) * math.pi * R.get('waves', 1) + R.get('phase', 0)) ** 2
    pieces = eave
    if rise: from shapely.geometry import box as sbox; x0, y0, x1, y1 = eave.bounds; ps = [q for i in range(math.ceil((x1 - x0) / 3)) for j in range(math.ceil((y1 - y0) / 3)) for q in ground.polys(eave.intersection(sbox(x0 + i * 3, y0 + j * 3, x0 + i * 3 + 3, y0 + j * 3 + 3)))]
    else: ps = [eave]
    for q in ps: fill(b, q, lambda x, y: wave(x, y) + th, mat=R.get('surface', 'facade metal'), tint=rc, base=-100, streak=.5); fill(b, q, lambda x, y: wave(x, y), up=False, mat=R.get('soffit', 'painted timber'), tint=colour(R.get('soffit_colour'), 'off white'), base=-100)
    for q in rings(eave):
        p, _ = ground.resample([tuple(v) for v in q] + [tuple(q[0])], 2.5); zz = wave(p[:, 0], p[:, 1])
        for i in range(len(p) - 1): b.quad((*p[i], zz[i]), (*p[i + 1], zz[i + 1]), (*p[i + 1], zz[i + 1] + th), (*p[i], zz[i] + th), mat='facade metal', tint=rc, light='vert', base=-100, streak=.6)
    if R.get('masts') or R.get('ribs'):                                       # white steel carrying a wide eave
        sp = R.get('masts') or R['ribs']; top = tower.ring_of(rings(P.buffer(-inset * (nf - 1), join_style=2))[0]) if inset else ring; reach = ov + inset * (nf - 1)
        for i in range(n):
            A, B = ring[i], ring[(i + 1) % n]; L = np.linalg.norm(B - A); d = (B - A) / max(L, 1e-6); out = np.array([d[1], -d[0]])
            if L < 5: continue
            with b.at(*A, g, rz=math.degrees(math.atan2(d[1], d[0]))), b.using(mat='painted metal', tint=rc, base=-100, grime=.25, streak=.3):
                k = max(1, round(L / sp)); X = (np.arange(k) + .5) * L / k
                if R.get('ribs'):
                    for x in np.arange(R['ribs'] / 2, L, R['ribs']): w = A + d * x + out * ov * .97; z = float(wave(*w)) - g; v = inset * (nf - 1); lo, li, hi, ho = (-ov * .97, z - .10), (v, z - .55), (v, z), (-ov * .97, z); b.quad((x - .05, *li), (x - .05, *lo), (x - .05, *ho), (x - .05, *hi), light='vert'); b.quad((x + .05, *lo), (x + .05, *li), (x + .05, *hi), (x + .05, *ho), light='vert'); b.quad((x - .05, *li), (x + .05, *li), (x + .05, *lo), (x - .05, *lo), light='vert')
                if R.get('masts'):
                    for x in X:
                        foot = np.array([x, -.95, 0])
                        for sx in (-1, 1):
                            q = A + d * (x + sx * 1.7) + out * ov * .80
                            if P.buffer(.4).contains(_pt(q)): continue
                            z = float(wave(*q)) - g - .1; e = np.array([x + sx * 1.7, -ov * .80, z]); m = (foot + e) / 2; b.tube([foot + [sx * .10, 0, .32], foot + (e - foot) * .12, m, foot + (e - foot) * .88, e], [.085, .125, .15, .125, .075], 12, light='vert')
                        b.box(x - .32, -1.27, 0, x + .32, -.63, .34, bevel=.03, mat='painted concrete', tint=(.8, .8, .79), light='vert'); b.colliders.append(('poly', [tuple(float(v) for v in A + d * (x + u) + out * w) for u, w in ((-.34, .6), (.34, .6), (.34, 1.3), (-.34, 1.3))], g - 1, g + 2))
    if o.get('columns'):
        for x, y in o['columns']:
            with b.at(x, y, g): b.cylinder(.16, 0, H + rise * .5, 14, mat='painted metal', tint=rc, base=0)
    b.colliders.append(('poly', ring.tolist(), g - 1, g + H)); return b
