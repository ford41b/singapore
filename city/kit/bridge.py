"""Bridges. type 'chain bridge' is Cavenagh Bridge: iron pylons, straight eyebar chains, lattice parapets."""
import math
import numpy as np
from mesh import Builder, unit
from world import colour, shade
import terrain, ground
def build(o, ctx=None):
    b = Builder(o['id'], 8.0); {'chain bridge': chain, 'road bridge': road, 'footbridge': foot}[o['type']](b, o); return b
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
                    b.quad((-.3, -.1, .64), (.3, -.1, .64), (.3, .1, .64), (-.3, .1, .64), mat='floodlight', tint=colour(o.get('floodlights'), '#ffb765'), glow=.35, light='vert')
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
    with b.at(A[0], A[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))):          # stone ramps from the pavement up to the deck
        for x, sg in ((0, -1), (L, 1)):
            e = x + sg * 3.0; zg = float(terrain.height(*(A + d * e))) + .012; zt = zf(x); p = [(e, -W / 2, zg), (x, -W / 2, zt), (x, W / 2, zt), (e, W / 2, zg)]; b.quad(*(p if sg < 0 else p[::-1]), mat='granite slabs', tint=(.86, .8, .74), base=-100, grime=.4)
            for s in (-1, 1):                                                  # low granite kerbs along both sides
                y0, y1 = sorted((s * W / 2, s * (W / 2 + .28))); lo, hi = min(x, e), max(x, e); b.box(lo, y0, min(zg, zt) - .4, hi, y1, max(zg, zt) + .1, bevel=.02, mat='granite slabs', tint=(.8, .76, .7), light='vert')
    for P, sg in ((A, 1), (B, -1)):
        nrm = np.array([-d[1], d[0]])
        with b.at(P[0], P[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(-ab if sg > 0 else -1.2, -W / 2 - .5, -.3, 1.2 if sg > 0 else ab, W / 2 + .5, min(zd - .2, float(terrain.height(*(P - d * sg * 2.5))) - .06), bevel=.05, mat='river wall', tint=(1, 1, 1), base=.1, grime=.7, streak=.7)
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

def foot(b, o):
    """slender concrete footbridge: a flat curved deck that is deep over its piers and thin in between, with fine steel rods and a lit handrail"""
    from scipy.interpolate import CubicSpline
    P = np.array(o['path'], float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; L = float(s[-1]); cs = CubicSpline(s, P); hw = o.get('width', 6.0) / 2; za, zm, zb = o.get('deck', [2.9, 4.2, 3.0]); piers = o.get('piers', [.33, .67]); white = colour(o.get('colour'), 'off white'); warm = colour(o.get('light'), '#ffd9a8')
    Z = lambda x: (za if x < L / 2 else zb) + (zm - (za if x < L / 2 else zb)) * math.sin(math.pi * min(max(x / L, 0), 1)); D = lambda x: .55 + 1.25 * max(math.exp(-((x / L - f) * L / 11) ** 2) for f in piers)
    def fr(x): p = cs(x); t = cs(x, 1); t = t / np.linalg.norm(t); return p, np.array([t[1], -t[0]])
    m = max(4, int(L / 3)); X = np.linspace(0, L, m + 1); k = dict(mat='painted concrete', tint=white, base=-100, streak=.5, grime=.35, light='vert')
    for x0, x1 in zip(X, X[1:]):
        (p0, n0), (p1, n1) = fr(x0), fr(x1); z0, z1, d0, d1 = Z(x0), Z(x1), D(x0), D(x1); q = lambda p, n, e, z: (*(p + n * e), z)
        b.quad(q(p0, n0, hw - .25, z0), q(p1, n1, hw - .25, z1), q(p1, n1, -hw + .25, z1), q(p0, n0, -hw + .25, z0), mat='granite slabs', tint=colour(o.get('paving'), 'pale grey'), step=3, base=-100); b.quad(q(p0, n0, -hw * .45, z0 - d0), q(p1, n1, -hw * .45, z1 - d1), q(p1, n1, hw * .45, z1 - d1), q(p0, n0, hw * .45, z0 - d0), step=3, **k)
        for e in (-1, 1):
            def face(*v): b.quad(*(v if e > 0 else v[::-1]), step=3, **k)
            face(q(p0, n0, e * hw * .45, z0 - d0), q(p1, n1, e * hw * .45, z1 - d1), q(p1, n1, e * hw, z1 - .22), q(p0, n0, e * hw, z0 - .22)); face(q(p0, n0, e * hw, z0 - .22), q(p1, n1, e * hw, z1 - .22), q(p1, n1, e * hw, z1 + .12), q(p0, n0, e * hw, z0 + .12)); face(q(p0, n0, e * hw, z0 + .12), q(p1, n1, e * hw, z1 + .12), q(p1, n1, e * (hw - .25), z1 + .12), q(p0, n0, e * (hw - .25), z0 + .12)); face(q(p0, n0, e * (hw - .25), z0 + .12), q(p1, n1, e * (hw - .25), z1 + .12), q(p1, n1, e * (hw - .25), z1), q(p0, n0, e * (hw - .25), z0))
            v = e * (hw - .12); b.tube([q(p0, n0, v, z0 + 1.15), q(p1, n1, v, z1 + 1.15)], .035, 7, mat='bare metal', tint=(.6, .6, .6), light='vert'); u = e * (hw - .16); b.tube([q(p0, n0, u, z0 + 1.1), q(p1, n1, u, z1 + 1.1)], .012, 4, mat='lamp', tint=warm, glow=float(o.get('glow', .35)), light='vert')
            for i in range(int(round((x1 - x0) / .13))): f = i * .13 / (x1 - x0); a = p0 + (p1 - p0) * f + (n0 + (n1 - n0) * f) * v; z = z0 + (z1 - z0) * f; b.boxes([(a[0], a[1], z + .63)], [(.012, .012, 1.02)], bevel=0, mat='bare metal', tint=(.55, .55, .55), light='vert', detail=1)
            b.colliders.append(('poly', [tuple(p0 + n0 * v), tuple(p1 + n1 * v), tuple(p1 + n1 * e * hw), tuple(p0 + n0 * e * hw)], min(z0, z1) - 1, max(z0, z1) + 1.2))
    for f in piers:
        p, n = fr(L * f); t = np.array([-n[1], n[0]]); z = Z(L * f) - D(L * f)
        for w0, w1, y0, y1 in ((.55, 1.0, -3.0, z - .5), (1.0, 1.7, z - .5, z + .1)):
            A, C = [[(*(p + n * a * w * hw / 2.2 + t * c * w * .55), y) for a, c in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for w, y in ((w0, y0), (w1, y1))]
            for i in range(4): j = (i + 1) % 4; b.quad(A[j], A[i], C[i], C[j], step=2, **k); b.quad(A[i], A[j], C[j], C[i], step=2, **k)
def foot_walk(o):
    """walkable pieces of a footbridge or helix bridge: (polygon, height at its start, slope)"""
    from scipy.interpolate import CubicSpline
    P = np.array(o['path'], float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; L = float(s[-1]); cs = CubicSpline(s, P); d = o.get('deck', 7.5 if o['type'] == 'helix bridge' else [2.9, 4.2, 3.0]); za, zm, zb = d if isinstance(d, list) else (d, d, d); hw = o.get('width', 6.0) / 2 - .3
    Z = lambda x: (za if x < L / 2 else zb) + (zm - (za if x < L / 2 else zb)) * math.sin(math.pi * min(max(x / L, 0), 1)); m = max(4, int(L / 6)); X = np.linspace(0, L, m + 1); out = []
    for i, (x0, x1) in enumerate(zip(X, X[1:])):
        p0, p1 = cs(x0), cs(x1); f = [cs(x, 1) / np.linalg.norm(cs(x, 1)) for x in (x0, x1)]; n = [np.array([t[1], -t[0]]) for t in f]; a = p0 - f[0] * (.6 if i == 0 else .05); c = p1 + f[1] * (.6 if i == m - 1 else .05); sl = (Z(x1) - Z(x0)) / (x1 - x0); u = (p1 - p0) / np.linalg.norm(p1 - p0); out.append(([a + n[0] * hw, c + n[1] * hw, c - n[1] * hw, a - n[0] * hw], Z(x0), [round(float(u[0] * sl), 5), round(float(u[1] * sl), 5), round(float(p0[0]), 2), round(float(p0[1]), 2)]))
    return out
