"""Bridges. type 'chain bridge' is Cavenagh Bridge: iron pylons, straight eyebar chains, lattice parapets."""
import math
import numpy as np
from mesh import Builder, unit
from world import colour, shade
import terrain, ground
def build(o, ctx=None):
    b = Builder(o['id'], 8.0); {'chain bridge': chain, 'road bridge': road}[o['type']](b, o); return b
def chain(b, o):
    A, B = np.array(o['path'][0], float), np.array(o['path'][-1], float); L = np.linalg.norm(B - A); d = (B - A) / L; W = o.get('width', 9.5); zd = o.get('deck', 3.4); rise = o.get('camber', .55); col = colour(o.get('colour'), 'off white'); m = 'painted metal'; inner = W / 2 - 1.75; H = o.get('pylon', 6.4); inset = o.get('inset', 9.0); warm = colour(o.get('light'), '#ffc98a'); zf = lambda x: zd + rise * (1 - (2 * x / L - 1) ** 2)
    with b.at(A[0], A[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))), b.using(mat=m, tint=col, base=-100, grime=.3, streak=.3):
        xs = np.linspace(0, L, int(L / 2.5) + 1)
        for x0, x1 in zip(xs, xs[1:]):
            z0, z1 = zf(x0), zf(x1)
            b.quad((x0, -inner + .15, z0), (x1, -inner + .15, z1), (x1, inner - .15, z1), (x0, inner - .15, z0), mat='granite slabs', tint=(.86, .8, .74), base=-100)
            for s in (-1, 1): e0, e1 = (inner + .2) * s, (W / 2) * s; lo, hi = min(e0, e1), max(e0, e1); b.quad((x0, lo, z0), (x1, lo, z1), (x1, hi, z1), (x0, hi, z0), mat='granite slabs', tint=(.86, .8, .74), base=-100); b.box(x0, (inner) * s - .16, z0 - .05, x1 + .01, inner * s + .16, z0 + .12, bevel=.01, light='vert')
            b.quad((x0, W / 2, z0 - .5), (x1, W / 2, z1 - .5), (x1, -W / 2, z1 - .5), (x0, -W / 2, z0 - .5), tint=shade(col, .7)); b.box(x0 - .08, -W / 2, z0 - .85, x0 + .08, W / 2, z0 - .5, bevel=0, light='vert', detail=1, tint=shade(col, .7))
            for s in (-1, 1):                                              # riveted edge girder
                y = W / 2 * s; q = [(x0, y, z0 - .85), (x1, y, z1 - .85), (x1, y, z1 + .06), (x0, y, z0 + .06)]; q2 = [(p[0], y + .03 * s, p[2]) for p in q]; b.quad(*(q2 if s < 0 else [q2[1], q2[0], q2[3], q2[2]])); b.quad(*([q[1], q[0], q[3], q[2]] if s < 0 else q)); [b.box(x0, y - .12, z0 + k, x1 + .005, y + .12, z0 + k + .05, bevel=0, light='vert') for k in (-.87, .04)]
        for s in (-1, 1):                                                  # lattice parapet
            y = W / 2 * s - .02 * s; h = 1.12; n = int(L / .42); X = np.linspace(0, L, n + 1); b.tube([(x, y, zf(x) + h) for x in xs], .04, 8); b.tube([(x, y, zf(x) + .16) for x in xs], .025, 6)
            for x0, x1 in zip(X, X[1:]): z0, z1 = zf(x0), zf(x1); b.tube([(x0, y, z0 + .16), (x1, y, z1 + h)], .012, 4, detail=1); b.tube([(x1, y, z1 + .16), (x0, y, z0 + h)], .012, 4, detail=1)
            for x in X[::6]: b.box(x - .03, y - .03, zf(x) + .05, x + .03, y + .03, zf(x) + h + .02, bevel=.005, light='vert')
        tops = []
        for px in (inset, L - inset):
            for s in (-1, 1):
                y = inner * s; z0 = zf(px)
                with b.at(px, y, z0):                                       # open iron pylon with moulded cap
                    b.box(-.62, -.42, -2.4, .62, .42, .5, bevel=.03, light='vert'); b.box(-.7, -.5, .5, .7, .5, .62, bevel=.02, light='vert')
                    for sx in (-1, 1):
                        for sy in (-1, 1): b.boxes([(sx * .42, sy * .24, (H + .62) / 2)], [(.16, .14, H - .62)], bevel=.012, light='vert')
                    for k in np.arange(1.0, H - .5, .62):
                        for sy in (-1, 1): b.tube([(-.4, sy * .24, k), (.4, sy * .24, k + .6)], .022, 4, detail=1); b.tube([(.4, sy * .24, k), (-.4, sy * .24, k + .6)], .022, 4, detail=1)
                        for sx in (-1, 1): b.tube([(sx * .42, -.22, k), (sx * .42, .22, k + .6)], .018, 4, detail=1)
                    b.box(-.66, -.46, H, .66, .46, H + .16, bevel=.02, light='vert'); b.box(-.78, -.56, H + .16, .78, .56, H + .3, bevel=.03, light='vert'); b.box(-.5, -.36, H + .3, .5, .36, H + .62, bevel=.04, light='vert'); b.lathe([(.3, H + .62), (.34, H + .7), (.2, H + .84), (.12, H + .9), (.17, H + 1.05), (.1, H + 1.2), (.001, H + 1.25)], 14)
                    b.quad((-.3, -.1, .64), (.3, -.1, .64), (.3, .1, .64), (-.3, .1, .64), mat='floodlight', tint=warm, glow=.35, light='vert')
                tops.append((px, y, z0 + H - .2)); mid = L / 2
                for sg, reach in ((1, L / 2 - inset), (-1, inset)):              # straight stays made of flat eyebars
                    for f in ((.28, .52, .76, 1.0) if sg > 0 else (1.0, .62)):
                        ex = px + sg * reach * f; end = np.array([ex, y, zf(ex) + .1]); st = np.array([px + sg * .3, y, z0 + H - .25 - .16 * (1 - f)]); nseg = max(2, int(np.linalg.norm(end - st) / 3.2)); t = np.linspace(0, 1, nseg + 1)[:, None]; p = st * (1 - t) + end * t
                        for off in (-.07, .07): b.tube(p + [0, off, 0], .035, 5)
                        for q in p[1:-1]: b.box(q[0] - .1, q[1] - .11, q[2] - .1, q[0] + .1, q[1] + .11, q[2] + .1, bevel=.02, light='vert', detail=1)
        for x in np.arange(3, L - 2, 6.2):                                   # small lamps along the parapet
            for s in (-1, 1):
                with b.at(x, W / 2 * s - .02 * s, zf(x) + 1.16): b.lathe([(.05, 0), (.03, .05), (.025, .32), (.07, .36)], 8); b.lathe([(.07, .36), (.13, .47), (.13, .56), (.05, .68), (.001, .7)], 10, mat='lamp', tint=warm, glow=.16)
    ab = o.get('abutment', 5.0)
    for P, sg in ((A, 1), (B, -1)):
        nrm = np.array([-d[1], d[0]])
        with b.at(P[0], P[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(-ab if sg > 0 else -1.2, -W / 2 - .5, -.3, 1.2 if sg > 0 else ab, W / 2 + .5, zd - .2, bevel=.05, mat='river wall', tint=(1, 1, 1), base=.1, grime=.7, streak=.7)
    for s in (-1, 1): n = np.array([-d[1], d[0]]) * s; [b.colliders.append(('line', A + n * q, B + n * q, .08, zd, 1.1)) for q in (W / 2, inner)]
def road(b, o):
    """a flat-arched road bridge: deck along path, piers, parapet"""
    P = np.array(o['path'], float); W = o['width']; z = o.get('deck', 4.5); col = colour(o.get('colour'), 'pale grey'); th = o.get('thickness', 1.2)
    with b.using(base=-100): ground.sweep(b, P, [(W / 2 - 3, 0), (-W / 2 + 3, 0)], z=z - .12, step=6, mat='asphalt', tint=(1, 1, 1), caps=False)
    for s in (1, -1):
        for prof in ([(W / 2 - 3, -.12), (W / 2 - 3, 0), (W / 2, 0)],): ground.sweep(b, P if s > 0 else P[::-1], prof[::-1], z=z, step=5, mat='granite slabs', tint=(.9, .9, .9), caps=False, base=-100)
        ground.sweep(b, P if s > 0 else P[::-1], [(W / 2 + .1, -th), (W / 2 + .25, -.3), (W / 2 + .25, 0), (W / 2 + .2, .95), (W / 2 - .1, .95), (W / 2 - .1, 0)], z=z, step=5, mat='painted concrete', tint=col, caps=False, streak=.7, grime=.5, base=-100)
    ground.sweep(b, P, [(-W / 2 - .1, -th), (W / 2 + .1, -th)], z=z, step=5, mat='painted concrete', tint=shade(col, .8), caps=False, base=-100)
    for x, y in o.get('piers', []):
        d = unit(P[-1] - P[0])
        with b.at(x, y, 0, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(-.9, -W / 2 + .8, -.5, .9, W / 2 - .8, z - th, bevel=.1, mat='painted concrete', tint=col, base=.1, grime=.8, streak=.6)
