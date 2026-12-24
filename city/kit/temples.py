"""Places of worship in Chinatown. type 'gopuram temple' (South Indian temple with a carved gate tower), 'mosque' (twin octagonal minarets
and a palace-like front), 'tang temple' (red and white halls under wide curved roofs). heading = compass direction the front faces."""
import math
import numpy as np
from shapely.geometry import Polygon
from mesh import Builder, unit
from world import colour, room, shade
import terrain
from pavilion import fill
GOLD = (.86, .62, .22)
def faces(b, w, d):
    """yields the four sides of a w x d block as (length, transform) with the outside towards -y"""
    for rz, L, o in ((0, w, d / 2), (90, d, w / 2), (180, w, d / 2), (270, d, w / 2)):
        with b.at(0, 0, 0, rz=rz), b.at(0, -o, 0): yield L
def figure(b, x, y, z, s, r):
    """a small painted statue: robe, torso, head, tall crown, raised hands"""
    P = [(.85, .2, .3), (.95, .72, .2), (.2, .5, .75), (.25, .62, .4), (.9, .45, .6), (.95, .93, .85), (.55, .3, .65), (.95, .5, .2)]; skin = [(.93, .75, .6), (.35, .6, .72), (.85, .6, .42), (.4, .65, .5)][int(r.choice(4, p=[.5, .2, .2, .1]))]; c1, c2 = P[int(r.integers(8))], P[int(r.integers(8))]; k = dict(mat='painted concrete', light='vert', detail=1, streak=.4, grime=.4)
    with b.at(x, y, z, rz=float(r.uniform(-15, 15))):
        b.lathe([(.105 * s, 0), (.13 * s, .04 * s), (.095 * s, .3 * s), (.075 * s, .42 * s)], 7, tint=c1, **k); b.lathe([(.075 * s, .42 * s), (.115 * s, .56 * s), (.09 * s, .63 * s), (.03 * s, .66 * s), (.03 * s, .7 * s)], 7, tint=skin, **k); b.lathe([(.03 * s, .69 * s), (.06 * s, .74 * s), (.055 * s, .8 * s), (.075 * s, .81 * s), (.05 * s, .92 * s), (.001, 1.02 * s)], 7, tint=c2 if r.random() < .3 else GOLD, **k)
        for q in (-1, 1): e = float(r.uniform(.45, .78)); b.tube([(q * .1 * s, 0, .59 * s), (q * .19 * s, -.03 * s, .47 * s), (q * .16 * s, -.12 * s, e * s)], .024 * s, 5, tint=skin, mat='painted concrete', light='vert', detail=2)
def cornice(b, w, d, z, out, h, tint, tint2):
    """rolled Dravidian cornice with a row of little horseshoe gables"""
    for L in faces(b, w, d):
        pr = [(0, 0), (-out * .55, .02), (-out, h * .28), (-out * .92, h * .5), (-out * .5, h * .85), (0, h)]
        for (y0, z0), (y1, z1) in zip(pr, pr[1:]): b.quad((-L / 2 + y0, y0, z + z0), (L / 2 - y0, y0, z + z0), (L / 2 - y1, y1, z + z1), (-L / 2 + y1, y1, z + z1), mat='painted concrete', tint=tint, light='vert', streak=.5)
        n = max(2, int(L / .8))
        for i in range(n): x = (i + .5) * L / n - L / 2; b.lathe([(.001, 0), (.13, 0), (.13, .05), (.07, .06), (.05, .02), (.001, .02)], 9, mat='painted concrete', tint=tint2, light='vert', detail=1) if False else _gable(b, x, -out - .01, z + h * .34, .15, tint2)
def _gable(b, x, y, z, s, c):
    with b.at(x, y, z, rx=90): b.lathe([(s, -.03), (s, .04), (s * .55, .05), (s * .5, 0), (.001, 0)], 9, mat='painted concrete', tint=c, light='vert', detail=1)
def gopuram(b, w, d, base, tiers, top, r):
    """gate tower: a stone doorway storey, then ever smaller storeys crowded with statues, then a barrel roof with gold pots"""
    k = dict(mat='painted concrete', light='vert', streak=.6, grime=.45); cream, blue, pink, green = (.93, .9, .8), (.55, .73, .83), (.9, .7, .68), (.62, .78, .62); PAL = [blue, pink, green, cream, blue, pink]
    for sx in (-1, 1): b.box(min(sx * w / 2, sx * 1.25), -d / 2, 0, max(sx * w / 2, sx * 1.25), d / 2, base, bevel=.03, base=0, **{**k, 'light': None}, tint=cream)
    b.box(-1.25, -d / 2, 3.5, 1.25, d / 2, base, bevel=.02, **k, tint=cream)
    for sx in (-1, 1):                                                          # tall studded timber doors, folded open
        with b.at(sx * 1.2, -d / 2 + .5, 0, rz=sx * 78):
            q = (-1.15, 0) if sx > 0 else (0, 1.15); b.box(q[0], -.05, 0, q[1], .05, 3.4, bevel=.01, mat='dark timber', tint=(1, 1, 1), light='vert')
            for i in range(4):
                for j in range(9): b.lathe([(.03, 0), (.024, .03), (.001, .04)], 6, mat='bare metal', tint=(.8, .62, .3), light='vert', detail=3) if False else b.box(q[0] + .15 + i * .28 - .02, -.085, .3 + j * .36, q[0] + .15 + i * .28 + .02, .085, .34 + j * .36, bevel=.008, mat='bare metal', tint=(.75, .58, .28), light='vert', detail=2)
    for sx in (-1, 1):                                                          # pilasters and niches beside the door
        for f in (.42, .62, .93): x = sx * w / 2 * f; b.box(x - .14, -d / 2 - .14, 0, x + .14, -d / 2, base - .1, bevel=.02, **k, tint=shade(cream, .95)); b.box(x - .2, -d / 2 - .2, base - .55, x + .2, -d / 2, base - .38, bevel=.02, **k, tint=pink)
        figure(b, sx * w / 2 * .78, -d / 2 - .3, 1.1, 1.9, r); b.box(sx * w / 2 * .78 - .32, -d / 2 - .55, 0, sx * w / 2 * .78 + .32, -d / 2, 1.1, bevel=.02, **k, tint=blue)
    cornice(b, w, d, base, .5, .62, pink, GOLD); z = base + .62; H = top - base - 2.6; hs = np.array([1.2 - .09 * i for i in range(tiers)]); hs = hs / hs.sum() * H
    for i in range(tiers):
        f = 1 - .56 * (i + .35) / tiers; W, D, h = w * f, d * (1 - .5 * (i + .35) / tiers), float(hs[i]); c, c2 = PAL[i % 6], PAL[(i + 2) % 6]; b.box(-W / 2, -D / 2, z, W / 2, D / 2, z + h, bevel=0, **k, tint=shade(c, .82)); s = h * .72
        for L in faces(b, W, D):
            n = max(3, int(L / (.46 * s))); b.box(-L / 2 - .22, -.34, z, L / 2 + .22, .02, z + .1, bevel=.02, **k, tint=c2)
            for j in range(n): figure(b, (j + .5) * L / n - L / 2, -.17, z + .1, s * float(r.uniform(.82, 1.04)), r)
            for j in range(0, n + 1, 2): x = j * L / n - L / 2; b.box(x - .05, -.12, z + .1, x + .05, 0, z + h - .1, bevel=.01, **k, tint=GOLD, detail=1)
        for sx in (-1, 1):
            for sy in (-1, 1):                                                  # small domed corner shrines
                with b.at(sx * W / 2, sy * D / 2, z + h * .62): b.lathe([(.2, 0), (.26, .05), (.27, .2), (.2, .34), (.07, .42), (.09, .47), (.001, .6)], 10, mat='painted concrete', tint=c2, light='vert', detail=1)
        cornice(b, W, D, z + h, .26, .3, c2, GOLD); z += h + .3
    W, D = w * .42, d * .5; n = 14                                              # barrel roof
    prof = [(math.cos(math.pi * i / n) * D * .62 * (1 + .12 * math.sin(math.pi * i / n)), math.sin(math.pi * i / n) ** .8 * 1.45) for i in range(n + 1)]
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]): b.quad((-W / 2, y1, z + z1), (W / 2, y1, z + z1), (W / 2, y0, z + z0), (-W / 2, y0, z + z0), mat='painted concrete', tint=(.45, .66, .78), light='vert', step=.5)
    for s in (-1, 1):
        q = [(s * W / 2, y, z + zz) for y, zz in prof]; b.poly(q if s < 0 else q[::-1], mat='painted concrete', tint=pink, light='vert')
        for sc, c in ((1.12, GOLD), (.75, green), (.4, GOLD)): b.tube([(s * (W / 2 + .04), y * sc, z + zz * sc) for y, zz in prof], .07, 6, mat='painted concrete', tint=c, light='vert')
    for i in range(5):
        with b.at((i - 2) * W / 5.2, 0, z + 1.42): b.lathe([(.05, 0), (.13, .08), (.15, .18), (.06, .3), (.09, .36), (.04, .42), (.001, .72)], 10, mat='bare metal', tint=(1, .74, .25), light='vert')
def dome_shrine(b, x, y, z, s, r):
    k = dict(mat='painted concrete', light='vert', streak=.5)
    with b.at(x, y, z):
        for i in range(2):
            q = 2.6 * s * (1 - .24 * i); b.box(-q / 2, -q / 2, i * 1.25 * s, q / 2, q / 2, (i + 1) * 1.25 * s, bevel=.02, **k, tint=[(.62, .78, .85), (.9, .72, .7)][i])
            for L in faces(b, q, q): [figure(b, (j - 1) * L / 3, -.14, i * 1.25 * s + .1, .9 * s, r) for j in range(3)]
            cornice(b, q, q, (i + 1) * 1.25 * s - .22, .2, .24, (.93, .9, .8), GOLD)
        with b.at(0, 0, 2.5 * s): b.lathe([(.85 * s, 0), (1.0 * s, .15 * s), (1.02 * s, .5 * s), (.8 * s, .95 * s), (.35 * s, 1.25 * s), (.2 * s, 1.3 * s), (.24 * s, 1.42 * s), (.08 * s, 1.55 * s), (.001, 2.0 * s)], 16, mat='painted concrete', tint=(.5, .68, .8), light='vert')
def cow(b, x, y, z, rz):
    k = dict(mat='painted concrete', tint=(.94, .93, .9), light='vert', detail=1)
    with b.at(x, y, z, rz=rz):
        with b.at(0, 0, .3, ry=90): b.lathe([(.001, -.5), (.2, -.45), (.28, -.2), (.26, .15), (.27, .35), (.15, .5), (.001, .52)], 10, **k)
        with b.at(.5, 0, .56, ry=60): b.lathe([(.12, -.25), (.13, 0), (.09, .2), (.05, .3), (.001, .31)], 8, **k)
        for s in (-1, 1): b.tube([(.48, s * .07, .74), (.5, s * .15, .85), (.56, s * .1, .95)], .018, 5, mat='painted concrete', tint=GOLD, light='vert', detail=2); b.tube([(.25, s * .2, .12), (.55, s * .22, .06)], .06, 6, **k)
        with b.at(.05, 0, .54): b.lathe([(.12, -.05), (.1, .1), (.001, .17)], 8, **k)
def perimeter(b, ring, z, h, fn, gate=None):
    """fn(length) for every side of an outline, outside towards -y. gate = (point, half width): the wall stops on both sides of it"""
    q = np.array(ring, float); q = q if Polygon(q).exterior.is_ccw else q[::-1]
    for a, c in zip(q, np.roll(q, -1, 0)):
        L = float(np.linalg.norm(c - a))
        if L < .3: continue
        d = (c - a) / L; runs = [(0, L)]
        if gate is not None:
            t = float((gate[0] - a) @ d); off = abs(float((gate[0] - a) @ np.array([-d[1], d[0]])))
            if off < 4 and -gate[1] < t < L + gate[1]: runs = [(0, t - gate[1]), (t + gate[1], L)]
        for u, v in runs:
            if v - u < .3: continue
            with b.at(*(a + d * u), z, rz=math.degrees(math.atan2(d[1], d[0]))): fn(v - u)
    return q
def hindu(b, o, r):
    g = o.get('ground', float(terrain.height(*o['at']))); h = 180 - o['heading']; wall = o.get('wall', 3.4); k = dict(mat='painted concrete', streak=.8, grime=.6); col = colour(o.get('colour'), 'cream'); G = np.array(o['at'], float)
    def side(L):
        b.quad((0, 0, 0), (L, 0, 0), (L, 0, wall), (0, 0, wall), tint=col, light='map' if L > 2 else 'vert', **k, base=0); b.box(0, -.16, 0, L, .2, .5, bevel=.02, light='vert', tint=(.72, .3, .24), base=0, **k); b.moulding([(0, 0), (-.18, .05), (-.24, .16), (-.12, .26), (0, .3)], 0, L, z=wall - .3, tint=(.62, .78, .85), **k); n = max(1, round(L / 2.4))
        for i in range(n + 1): x = min(max(i * L / n, .12), L - .12); b.box(x - .12, -.1, .5, x + .12, 0, wall - .3, bevel=.02, light='vert', tint=(.72, .3, .24) if i % 2 else (.93, .8, .45), **k)
        for i in range(n):
            if L > 3 and i % 2 == 0: cow(b, (i + .5) * L / n, .15, wall, 180 if i % 4 else 0)
    q = perimeter(b, o['outline'], g, wall, side, (G, o.get('gate', [8.4, 5.4])[0] / 2 - .2)); P = Polygon(q).buffer(0)
    fill(b, P, g + wall, mat='worn concrete', tint=(.9, .88, .84), base=-100); hall = P.buffer(-5, join_style=2)
    for p in ([hall] if hall.geom_type == 'Polygon' else hall.geoms):
        if p.is_empty: continue
        perimeter(b, list(p.exterior.coords)[:-1], g + wall, 1.9, lambda L: (b.quad((0, 0, 0), (L, 0, 0), (L, 0, 1.9), (0, 0, 1.9), tint=(.92, .86, .7), light='vert', **k), b.moulding([(0, 0), (-.3, .06), (-.35, .2), (0, .3)], 0, L, z=1.6, tint=(.62, .78, .85), **k))); fill(b, p, g + wall + 1.9, mat='worn concrete', tint=(.8, .78, .74), base=-100)
    for x, y, s in o.get('shrines', []): dome_shrine(b, x, y, g + wall + 1.8, s, r)
    with b.at(G[0], G[1], g, rz=h): gopuram(b, *o.get('gate', [8.4, 5.4]), o.get('base', 4.6), o.get('tiers', 5), o['height'], r); gw = o.get('gate', [8.4, 5.4]); b.colliders.append(('box', b.M.copy(), (-gw[0] / 2, -gw[1] / 2, 0), (gw[0] / 2, gw[1] / 2, 8)))
    b.colliders.append(('poly', q.tolist(), g - 1, g + wall))
def minaret(b, z, H, s, c, c2):
    """octagonal tower in stages, each with small arched panels, under a little onion dome"""
    k = dict(mat='painted plaster' if False else 'painted concrete', light='vert', streak=.6, grime=.4); stages = [(1.0, .26), (.92, .2), (.82, .17), (.7, .13)]; y = 0.0; body = H * .8
    for i, (w, h) in enumerate(stages):
        R, h = s * w, h / .76 * body
        with b.at(0, 0, z + y, rz=22.5): b.lathe([(R, 0), (R, h - .3), (R * 1.13, h - .22), (R * 1.16, h - .08), (R * 1.0, h)], 8, crease=10, tint=c if i % 2 == 0 else shade(c, 1.03), **k)
        for j in range(8):
            with b.at(0, 0, z + y, rz=45 * j), b.at(0, -R * math.cos(math.pi / 8) - .012, 0):
                w2 = R * .5; b.box(-w2 - .05, -.03, h * .14, -w2 + .03, 0, h * .8, bevel=.01, tint=c2, detail=1, **k); b.box(w2 - .03, -.03, h * .14, w2 + .05, 0, h * .8, bevel=.01, tint=c2, detail=1, **k); arch = [(math.cos(a) * w2, -.02, h * .62 + math.sin(a) * w2 * .9) for a in np.linspace(0, math.pi, 9)]; b.poly([(-w2, -.02, h * .2), (w2, -.02, h * .2), *arch], tint=(.3, .42, .36) if i % 2 else c2, **k)
        y += h
    with b.at(0, 0, z + y): b.lathe([(s * .62, 0), (s * .5, .1), (s * .52, H * .03), (s * .66, H * .07), (s * .6, H * .115), (s * .3, H * .15), (s * .08, H * .175), (.03, H * .19), (.02, H * .23), (.001, H * .24)], 16, tint=c2, **k)
def mosque(b, o, r):
    g = o.get('ground', float(terrain.height(*o['at']))); c, c2 = colour(o.get('colour'), 'pale mint'), colour(o.get('trim'), 'jade'); h = 180 - o['heading']; H = o['height']; k = dict(mat='painted concrete', light='vert', streak=.6, grime=.45); w = o.get('front_width', 8.0); G = np.array(o['at'], float)
    with b.at(G[0], G[1], g, rz=h):
        for s in (-1, 1):
            with b.at(s * w / 2, 0, 0): b.box(-1.15, -1.15, 0, 1.15, 1.15, 1.0, bevel=.03, base=0, tint=c, **k); minaret(b, 1.0, H - 1.0, 1.08, c, c2)
        x0, x1 = -w / 2 + 1.0, w / 2 - 1.0                                      # the palace front: rows of tiny doors and windows between the minarets
        b.box(x0, -.2, 3.0, x1, .5, 5.0, bevel=.02, tint=c, **k); [b.box(min(s * 1.2, s * x1), -.2, 0, max(s * 1.2, s * x1), .5, 3.0, bevel=.02, base=0, tint=c, **k) for s in (-1, 1)]; b.quad((-1.2, .45, 0), (1.2, .45, 0), (1.2, .45, 3), (-1.2, .45, 3), mat='dark timber', tint=(1, 1, 1), light='vert')
        for j, (z0, n, hh) in enumerate(((3.3, 9, 1.0), (4.6, 7, .95), (5.75, 5, .85), (6.75, 3, .7))):
            half = (x1 - x0) / 2 * (n / 9) ** .8; j and b.box(-half, -.12, z0 - .2, half, .4, z0 + hh + .15, bevel=.02, tint=c, **k); b.box(-half - .08, -.27, z0 + hh + .1, half + .08, .45, z0 + hh + .2, bevel=.02, tint=c2, **k)
            for i in range(n):
                x = (i + .5) / n * 2 * half - half; q = half / n * .56; y = -.215 if j == 0 else -.135; arch = [(x + math.cos(a) * q, y, z0 + hh * .6 + math.sin(a) * q) for a in np.linspace(0, math.pi, 7)]; b.poly([(x - q, y, z0), (x + q, y, z0), *arch], tint=(.2, .3, .26), detail=1, **k); b.box(x - q * 1.25 - .03, y - .03, z0, x - q * 1.05, y, z0 + hh * .7, bevel=0, tint=c2, detail=1, **k); b.box(x + q * 1.05, y - .03, z0, x + q * 1.25 + .03, y, z0 + hh * .7, bevel=0, tint=c2, detail=1, **k)
            for i in range(n + 1): x = i / n * 2 * half - half; b.lathe([(.045, 0)], 6, tint=c2, **k) if False else b.box(x - .04, -.2, z0 + hh + .2, x + .04, -.1, z0 + hh + .42, bevel=.01, tint=c2, detail=1, **k)
    wall, W = o.get('wall', 5.4), []
    def side(L):
        n = max(1, round(L / 2.6)); op = [((i + .5) * L / n - .55, .9, (i + .5) * L / n + .55, 3.6, .55) for i in range(n)] if L > 3 else []; b.quad((0, 0, 0), (L, 0, 0), (L, 0, wall), (0, 0, wall), mat='painted concrete', tint=c, light='map' if L > 2 else 'vert', streak=.7, grime=.5, base=0); b.box(0, -.08, 0, L, 0, .55, bevel=.01, tint=c2, base=0, **k); b.moulding([(0, 0), (-.14, .05), (-.2, .16), (0, .24)], 0, L, z=wall - .24, tint=c2, **{a: v for a, v in k.items() if a != 'light'})
        for x0, z0, x1, z1, _ in op:
            m, q = (x0 + x1) / 2, .55; arch = [(m + math.cos(a) * q, -.015, z1 - q + math.sin(a) * q) for a in np.linspace(0, math.pi, 9)]; b.poly([(x0, -.015, z0), (x1, -.015, z0), *arch], mat='window', tint=room('shuttered room' if False else 'upstairs room', .5, float(r.random())), light='vert', detail=0) if _has('upstairs room') else b.poly([(x0, -.015, z0), (x1, -.015, z0), *arch], tint=(.12, .16, .15), **k); [b.box(x0 + u - .02, -.05, z0, x0 + u + .02, 0, z1 - .1, bevel=0, tint=c2, detail=1, **k) for u in (0, .37, .73, 1.1)]; b.box(x0 - .1, -.12, z0 - .1, x1 + .1, 0, z0, bevel=.01, tint=c2, **k)
    q = perimeter(b, o['outline'], g, wall, side, (G, w / 2 + .9)); from pavilion import hipped; hipped(b, q, g + wall, slope=22, overhang=.6, top=4.2); b.colliders += [('poly', q.tolist(), g - 1, g + wall)]
def _has(n):
    from world import load
    return n in load('materials/rooms.json')['rooms']
def tang_roof(b, hw, hd, z, rise, over, tint, ridge=None, lift=.9):
    """wide hipped roof with a hollow slope and corners that turn up. hw, hd = half size of the walls below; ridge = half length of the top"""
    W, D = hw + over, hd + over; ridge = max(0, W - D) if ridge is None else ridge; n, m = 16, 8
    def pt(side, u, v):
        up = lift * abs(u) ** 5 * (1 - v) ** 1.5; zz = z + rise * (v ** 1.45 * .85 + v * .15) + up; f = 1 + .02 * abs(u) ** 5 * (1 - v)
        if side in (0, 2): s = 1 if side == 0 else -1; return (s * u * (W * f + (ridge - W) * v), -s * D * f * (1 - v), zz)
        s = 1 if side == 1 else -1; return (s * (W * f + (ridge - W) * v), s * u * D * f * (1 - v), zz)
    for side in range(4):
        L = 2 * (W if side in (0, 2) else D); run = math.hypot(D if side in (0, 2) else W - ridge, rise)
        for i in range(n):
            for j in range(m):
                u0, u1, v0, v1 = i / n * 2 - 1, (i + 1) / n * 2 - 1, j / m, (j + 1) / m; q = [pt(side, u0, v0), pt(side, u1, v0), pt(side, u1, v1), pt(side, u0, v1)]; uv = [(u * L / 2 * (1 - v), v * run) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
                if np.linalg.norm(np.subtract(q[2], q[3])) < 1e-3: b.poly(q[:3], mat='roof tiles', tint=tint, light='vert')
                else: b.quad(*q, mat='roof tiles', tint=tint, light='vert', uv=uv, step=30)
            a, c = pt(side, i / n * 2 - 1, 0), pt(side, (i + 1) / n * 2 - 1, 0); lo = lambda p, dz: (p[0], p[1], p[2] - dz); b.quad(lo(a, .32), lo(c, .32), c, a, mat='painted timber', tint=(.93, .88, .72), light='vert', step=30); k = lambda p, f: (p[0] * f, p[1] * f, z + .02); fi = max(.5, 1 - over * .97 / (D if side in (0, 2) else W)); e0, e1 = pt(side, (i / n * 2 - 1), 0), pt(side, ((i + 1) / n * 2 - 1), 0); inner = lambda p: (max(-hw, min(hw, p[0])), max(-hd, min(hd, p[1])), z - .12); b.quad(lo(c, .32), lo(a, .32), inner(e0), inner(e1), mat='painted timber', tint=(.62, .2, .14), light='vert', step=30) if np.linalg.norm(np.subtract(inner(e0), inner(e1))) > 1e-3 else b.poly([lo(c, .32), lo(a, .32), inner(e0)], mat='painted timber', tint=(.62, .2, .14), light='vert')
    dark = tuple(np.array(tint) * .75)
    for sx in (-1, 1):
        for sy in (-1, 1): b.tube([(lambda p: (p[0], p[1], p[2] + .06))(pt(0 if sy < 0 else 2, sx * (1 if sy < 0 else -1), j / 10)) for j in range(11)], .13, 6, mat='roof tiles', tint=dark, light='vert'); p = pt(0 if sy < 0 else 2, sx * (1 if sy < 0 else -1), .02); b.lathe([(.001, 0)], 3, mat='painted metal', tint=GOLD) if False else b.box(p[0] - .1, p[1] - .1, p[2] + .1, p[0] + .1, p[1] + .1, p[2] + .5, bevel=.05, mat='bare metal', tint=(1, .74, .25), light='vert')
    if ridge > .5:
        b.box(-ridge - .2, -.22, z + rise - .1, ridge + .2, .22, z + rise + .5, bevel=.05, mat='roof tiles', tint=dark, light='vert')
        for s in (-1, 1): b.tube([(s * (ridge + .1), 0, z + rise + .2), (s * (ridge + .45), 0, z + rise + .7), (s * (ridge + .25), 0, z + rise + 1.35), (s * (ridge - .25), 0, z + rise + 1.5)], .17, 7, mat='bare metal', tint=(1, .74, .25), light='vert')
    else:
        with b.at(0, 0, z + rise - .1): b.lathe([(.5, 0), (.42, .3), (.16, .45), (.3, .75), (.32, 1.0), (.12, 1.35), (.05, 2.4), (.001, 2.9)], 12, mat='bare metal', tint=(1, .74, .25), light='vert')
def tang(b, o, r):
    """storeys of red columns, white panels and lattice windows, each under its own roof"""
    W, D = o['size']; H = o['height']; g = o.get('ground', float(terrain.height(*o['at']))); red = colour(o.get('colour'), 'chinese red'); white = (.93, .9, .84); tile = colour(o.get('roof'), 'charcoal'); tile = tuple(min(1, v * 2.2 + .25) for v in tile); k = dict(mat='painted concrete', light='vert', streak=.4, grime=.35)
    with b.at(*o['at'], g, rz=180 - o['heading']):
        b.box(-W / 2 - 1.6, -D / 2 - 1.6, 0, W / 2 + 1.6, D / 2 + 1.6, .9, bevel=.04, mat='pale granite', tint=(1, 1, 1), base=0); L = o.get('levels', [[1, 5.4, 3.2, 2.3], [.94, 4.6, 2.9, 2.2], [.86, 4.3, 2.8, 2.6], [.52, 3.6, 2.5, 4.6]]); z = .9; S = (H - .9 - 1.6) / sum(h + rise * (.45 if i < len(L) - 1 else 1) for i, (f, h, ov, rise) in enumerate(L))
        for i, (f, h, ov, rise) in enumerate(L):
            w, d, h, rise = W * f, D * f, h * S, rise * S; last = i == len(L) - 1
            for wl in faces(b, w, d):
                n = max(3, 2 * round((wl / 4.6 - 1) / 2) + 1); bw = wl / n; hd = h - 1.1
                b.quad((-wl / 2, 0, z), (wl / 2, 0, z), (wl / 2, 0, z + h), (-wl / 2, 0, z + h), mat='painted concrete', tint=white, light='map', streak=.4, base=0 if i == 0 else -100)
                for j in range(n + 1): x = j * bw - wl / 2; b.cylinder(.24, z, z + hd, 12, mat='painted timber', tint=red, light='vert', caps=False) if False else _col(b, x, z, hd, red)
                b.box(-wl / 2 - .2, -.3, z + hd - .1, wl / 2 + .2, 0, z + hd + .35, bevel=.02, mat='painted timber', tint=red, light='vert'); b.box(-wl / 2 - .15, -.16, z + .02, wl / 2 + .15, 0, z + .3, bevel=.02, mat='painted timber', tint=red, light='vert')
                for j in range(n):
                    x = (j + .5) * bw - wl / 2; door = i == 0 and abs(j - n // 2) <= 1; q = bw * .36; z0, z1 = z + (.05 if door else .3 + .28 * h * .5), z + hd - .35
                    b.quad((x - q, -.03, z0), (x + q, -.03, z0), (x + q, -.03, z1), (x - q, -.03, z1), mat='window', tint=room(o.get('room', 'temple hall'), 1 if door or r.random() < .75 else .5, float(r.random())), light='vert', step=30, uvoff=False, uv=[(x - q + 50, 0), (x + q + 50, 0), (x + q + 50, z1 - z0), (x - q + 50, z1 - z0)])
                    for u in np.linspace(x - q, x + q, 7 if not door else 5): b.box(u - .035, -.11, z0, u + .035, -.02, z1, bevel=0, mat='painted timber', tint=red, light='vert', detail=1)
                    for v in np.linspace(z0, z1, 4): b.box(x - q, -.1, v - .035, x + q, -.02, v + .035, bevel=0, mat='painted timber', tint=red, light='vert', detail=1)
                for j in range(2 * n + 1):                                    # brackets under the eaves
                    x = j * bw / 2 - wl / 2
                    for q, (hw2, out, z2) in enumerate(((.14, .45, .35), (.34, .75, .55), (.55, 1.05, .75))): b.box(x - hw2, -out, z + hd + z2, x + hw2, 0, z + hd + z2 + .14, bevel=.015, mat='painted timber', tint=red if q % 2 else white, light='vert', detail=1)
                if i: b.box(-wl / 2 - .9, -1.15, z - .1, wl / 2 + .9, -1.08, z + .02, bevel=.01, mat='painted timber', tint=red, light='vert', detail=1); [b.box(-wl / 2 - .9, -1.14, z + v, wl / 2 + .9, -1.09, z + v + .06, bevel=.01, mat='painted timber', tint=red, light='vert', detail=1) for v in (.35, .65)]
                b.box(-1.7, -.5, z + hd - .05, 1.7, -.36, z + hd + .75, bevel=.02, mat='painted timber', tint=(.1, .08, .07), light='vert') if i == 0 else None
            if last: tang_roof(b, w / 2, d / 2, z + h, rise, ov, tile, ridge=None if w > d * 1.15 else 0)
            else:
                nf = L[i + 1][0]; w2, d2 = W * nf, D * nf; tang_skirt(b, w / 2, d / 2, w2 / 2, d2 / 2, z + h, rise * .45, ov, tile); z += rise * .45
            z += h
        b.colliders.append(('box', b.M.copy(), (-W / 2 - .3, -D / 2 - .3, 0), (W / 2 + .3, D / 2 + .3, H)))
        for i in range(5): b.box(-3.2, -D / 2 - 1.6 - .34 * (i + 1), 0, 3.2, -D / 2 - 1.6 - .34 * i, .9 - .18 * (i + 1) + .001, bevel=.015, mat='pale granite', tint=(1, 1, 1), light='vert', base=0)
def _col(b, x, z, h, red):
    with b.at(x, -.12, z): b.lathe([(.32, 0), (.32, .14), (.25, .2), (.24, h - .1), (.22, h)], 12, mat='painted timber', tint=red, light='vert')
def tang_skirt(b, hw, hd, tw, td, z, rise, over, tint):
    """roof around a storey, up to the smaller storey above it"""
    W, D = hw + over, hd + over; n, m = 14, 5
    def pt(side, u, v):
        up = .75 * abs(u) ** 5 * (1 - v) ** 1.5; zz = z + rise * v ** 1.3 + up; x, y = (u * (W + (tw - W) * v), -(D + (td - D) * v)) if side % 2 == 0 else (u * (D + (td - D) * v), -(W + (tw - W) * v)); a = side * math.pi / 2; return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), zz)
    for side in range(4):
        L = 2 * (W if side % 2 == 0 else D); run = math.hypot(over + (hd - td), rise)
        for i in range(n):
            u0, u1 = i / n * 2 - 1, (i + 1) / n * 2 - 1
            for j in range(m): v0, v1 = j / m, (j + 1) / m; b.quad(pt(side, u0, v0), pt(side, u1, v0), pt(side, u1, v1), pt(side, u0, v1), mat='roof tiles', tint=tint, light='vert', step=30, uv=[(u * L / 2, v * run) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])
            a, c = pt(side, u0, 0), pt(side, u1, 0); lo = lambda p: (p[0], p[1], p[2] - .3); b.quad(lo(a), lo(c), c, a, mat='painted timber', tint=(.93, .88, .72), light='vert', step=30); s = lambda p: (max(-hw, min(hw, p[0])), max(-hd, min(hd, p[1])), z - .12); e, f = s(a), s(c); q = [lo(c), lo(a), e] + ([f] if np.linalg.norm(np.subtract(e, f)) > 1e-3 else []); b.poly(q, mat='painted timber', tint=(.62, .2, .14), light='vert')
        b.tube([(lambda p: (p[0], p[1], p[2] + .05))(pt(side, 1, j / 6)) for j in range(7)], .11, 6, mat='roof tiles', tint=tuple(np.array(tint) * .75), light='vert')
TYPES = {'gopuram temple': hindu, 'mosque': mosque, 'tang temple': tang}
def build(o, ctx=None):
    b = Builder(o['id'], 6.0); TYPES[o['type']](b, o, b.rng); return b
