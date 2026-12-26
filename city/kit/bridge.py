"""Bridges. type 'chain bridge' is Cavenagh Bridge: iron pylons, straight eyebar chains, lattice parapets."""
import math
import numpy as np
from shapely.geometry import LineString, Point
from mesh import Builder, unit
from world import colour, shade
import terrain, ground
def build(o, ctx=None):
    b = Builder(o['id'], 8.0); {'chain bridge': chain, 'road bridge': road, 'footbridge': foot}[o['type']](b, o); return b
def chain(b, o):
    A, B = np.array(o['path'][0], float), np.array(o['path'][-1], float); L = np.linalg.norm(B - A); d = (B - A) / L; W = o.get('width', 9.5); zd = o.get('deck', 3.4); rise = o.get('camber', .55); col = colour(o.get('colour'), 'off white'); m = 'painted metal'; inner = W / 2 - 1.75; H = o.get('pylon', 7.6); inset = o.get('inset', 3.6); gird = colour(o.get('girders'), '#5d6f86'); strip = o.get('strip_light'); warm = colour(o.get('light'), '#ffc98a'); zf = lambda x: zd + rise * (1 - (2 * x / L - 1) ** 2)
    with b.at(A[0], A[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))), b.using(mat=m, tint=col, base=-100, grime=.3, streak=.3):
        xs = np.linspace(0, L, int(L / 2.5) + 1)
        for x0, x1 in zip(xs, xs[1:]):
            z0, z1 = zf(x0), zf(x1)
            b.quad((x0, -inner + .15, z0), (x1, -inner + .15, z1), (x1, inner - .15, z1), (x0, inner - .15, z0), mat='granite slabs', tint=(.86, .8, .74), base=-100)
            for s in (-1, 1): e0, e1 = (inner + .2) * s, (W / 2) * s; lo, hi = min(e0, e1), max(e0, e1); b.quad((x0, lo, z0), (x1, lo, z1), (x1, hi, z1), (x0, hi, z0), mat='granite slabs', tint=(.86, .8, .74), base=-100); b.box(x0, (inner) * s - .16, z0 - .05, x1 + .01, inner * s + .16, z0 + .12, bevel=.01, light='vert')
            b.quad((x0, W / 2, z0 - .5), (x1, W / 2, z1 - .5), (x1, -W / 2, z1 - .5), (x0, -W / 2, z0 - .5), tint=shade(gird, .8)); b.box(x0 - .1, -W / 2 - .5, z0 - .98, x0 + .1, W / 2 + .5, z0 - .6, bevel=0, light='vert', tint=gird)                      # cross beams that stick out on both sides
            for s in (-1, 1):                                              # riveted edge girder
                y = W / 2 * s; q = [(x0, y, z0 - .85), (x1, y, z1 - .85), (x1, y, z1 + .06), (x0, y, z0 + .06)]; q2 = [(p[0], y + .03 * s, p[2]) for p in q]; b.quad(*(q2 if s < 0 else [q2[1], q2[0], q2[3], q2[2]]), tint=gird); b.quad(*([q[1], q[0], q[3], q[2]] if s < 0 else q), tint=gird); [b.box(x0, y - .12, z0 + k, x1 + .005, y + .12, z0 + k + .05, bevel=0, light='vert', tint=gird) for k in (-.87, .04)]
                if strip:                                                  # a thin line of light at the foot of the railing and one on the girder's lower lip, both facing up
                    for k in (.092, -.818): e0, e1 = sorted((y + .045 * s, y + .105 * s)); zk = max(z0, z1) + k + .012; b.quad((x0, e0, zk), (x1, e0, zk), (x1, e1, zk), (x0, e1, zk), mat='floodlight', tint=colour(strip), glow=o.get('strip_strength', .05), light='vert')
        for s in (-1, 1):                                                  # cast iron parapet: a ring and a cross in every panel
            y = W / 2 * s - .02 * s; h = 1.14; n = int(L / 1.02); X = np.linspace(0, L, n + 1)
            for hh, w in ((h, .045), (.14, .035)):
                for x0, x1 in zip(xs, xs[1:]): b.tube([(x0, y, zf(x0) + hh), (x1, y, zf(x1) + hh)], w * .8, 6)
            lo, hi = .16, h - .02; R = (hi - lo) / 2; a = np.linspace(0, 2 * math.pi, 19)
            for x0, x1 in zip(X, X[1:]):
                xm, z = (x0 + x1) / 2, zf((x0 + x1) / 2) + (lo + hi) / 2; b.tube([(xm + math.cos(q) * R, y, z + math.sin(q) * R) for q in a], .02, 5, light='vert'); b.tube([(xm + math.cos(q) * .1, y, z + math.sin(q) * .1) for q in a[::2]], .016, 4, detail=1, light='vert')
                for sx in (-1, 1): c = (x1 - x0) / 2; b.tube([(xm - c, y, z - R * sx), (xm + c, y, z + R * sx)], .015, 4, detail=1, light='vert')
            for x in X: b.box(x - .028, y - .034, zf(x) + .05, x + .028, y + .034, zf(x) + h + .03, bevel=.005, light='vert')
        tops = []
        for px in (inset, L - inset):
            for s in (-1, 1):
                y = inner * s; z0 = zf(px)
                with b.at(px, y, z0):                                       # granite pier with an iron cap, as heavy as it looks
                    stone = dict(mat='stone blocks', tint=(.80, .77, .72), grime=.35, streak=.5, base=0); iron = dict(mat='painted metal', tint=col, light='vert')
                    b.box(-1.18, -.98, -3.2, 1.18, .98, .85, bevel=.04, **stone); b.box(-1.24, -1.04, .85, 1.24, 1.04, 1.02, bevel=.04, light='vert', **stone); b.box(-1.0, -.8, 1.02, 1.0, .8, H * .66, bevel=.05, **stone)
                    for k in np.arange(1.02 + .56, H * .66 - .2, .56):       # deep joints between the courses
                        b.box(-1.012, -.812, k - .018, 1.012, .812, k + .018, bevel=0, light='vert', detail=1, mat='stone blocks', tint=(.42, .40, .37))
                    b.box(-1.1, -.9, H * .66, 1.1, .9, H * .66 + .16, bevel=.03, **iron); b.box(-.94, -.74, H * .66 + .16, .94, .74, H - .18, bevel=.02, **iron)
                    for sy in (-1, 1): b.box(*((-.66, -.80, H * .66 + .42, .66, -.735, H - .42) if sy < 0 else (-.66, .735, H * .66 + .42, .66, .80, H - .42)), bevel=.02, **iron)      # panels on the four faces
                    for sx in (-1, 1): b.box(*((-1.0, -.48, H * .66 + .42, -.935, .48, H - .42) if sx < 0 else (.935, -.48, H * .66 + .42, 1.0, .48, H - .42)), bevel=.02, **iron)
                    b.box(-1.06, -.86, H - .18, 1.06, .86, H - .02, bevel=.03, **iron); b.box(-1.24, -1.04, H - .02, 1.24, 1.04, H + .16, bevel=.04, **iron); b.box(-.98, -.78, H + .16, .98, .78, H + .34, bevel=.05, **iron)
                    for (x0, y0), (x1, y1) in zip([(-.9, -.7), (.9, -.7), (.9, .7), (-.9, .7)], [(.9, -.7), (.9, .7), (-.9, .7), (-.9, -.7)]): b.quad((x0, y0, H + .34), (x1, y1, H + .34), (x1 * .22, y1 * .28, H + .86), (x0 * .22, y0 * .28, H + .86), **iron)
                    b.lathe([(.2, H + .84), (.24, H + .92), (.1, H + 1.02), (.07, H + 1.1), (.15, H + 1.24), (.15, H + 1.32), (.04, H + 1.46), (.02, H + 1.9), (.001, H + 1.95)], 14, **iron)
                    if o.get('floodlights'):
                        for sx in (-1, 1): b.quad(*[(sx * 1.45 + u, v, .06 + .02) for u, v in ((-.14, -.3), (.14, -.3), (.14, .3), (-.14, .3))], mat='floodlight', tint=colour(o['floodlights']), glow=.13, light='vert')
                w = b.world([[px, y, 0]])[0]; c, sn = d; b.colliders.append(('poly', [(w[0] + u * c - v * sn, w[1] + u * sn + v * c) for u, v in ((-1.2, -1), (1.2, -1), (1.2, 1), (-1.2, 1))], z0 - 1, z0 + H))
                tops.append((px, y, z0 + H - .5)); mid = L / 2
                for sg, reach in ((1, L / 2 - inset), (-1, inset + 4.5)):        # straight stays: pairs of round rods with a joint every few metres
                    for f in ((.28, .52, .76, 1.0) if sg > 0 else (1.0, .62)):
                        ex = px + sg * reach * f; end = np.array([ex, y, zf(ex) + .1 if 0 < ex < L else zf(0) - .5]); st = np.array([px + sg * .9, y, z0 + H - .45 - .55 * (1 - f)]); nseg = max(2, int(np.linalg.norm(end - st) / 3.2)); t = np.linspace(0, 1, nseg + 1)[:, None]; p = st * (1 - t) + end * t
                        for off in (-.11, .11): b.tube(p + [0, off, 0], .05, 8, light='vert')
                        for q in p[1:-1]: b.box(q[0] - .11, q[1] - .18, q[2] - .11, q[0] + .11, q[1] + .18, q[2] + .11, bevel=.03, light='vert')
                        if not 0 < ex < L:                                      # the stone that holds the chain in the ground
                            b.box(ex - sg * -.75 - .55, y - .4, zf(0) - .9, ex - sg * -.75 + .55, y + .4, zf(0) + .34, bevel=.05, mat='pale granite', tint=(.86, .83, .78), light='vert', base=0); w = b.world([[ex + sg * .75, y, 0]])[0]; c, sn = d; b.colliders.append(('poly', [(w[0] + u * c - v * sn, w[1] + u * sn + v * c) for u, v in ((-.55, -.4), (.55, -.4), (.55, .4), (-.55, .4))], zf(0) - .9, zf(0) + .34))
        for x in np.arange(3, L - 2, 6.2) if o.get('lamps') else ():         # small lamps along the parapet
            for s in (-1, 1):
                with b.at(x, W / 2 * s - .02 * s, zf(x) + 1.16): b.lathe([(.05, 0), (.03, .05), (.025, .32), (.07, .36)], 8); b.lathe([(.07, .36), (.13, .47), (.13, .56), (.05, .68), (.001, .7)], 10, mat='lamp', tint=warm, glow=.16)
    ab = o.get('abutment', 5.0)
    with b.at(A[0], A[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))):          # stone ramps from the pavement up to the deck
        for x, sg in ((0, -1), (L, 1)):
            e = x + sg * 3.0; zg = float(terrain.height(*(A + d * e))) + .012; zt = zf(x); p = [(e, -W / 2, zg), (x, -W / 2, zt), (x, W / 2, zt), (e, W / 2, zg)]; b.quad(*(p if sg < 0 else p[::-1]), mat='granite slabs', tint=(.86, .8, .74), base=-100, grime=.4)
            for s in (-1, 1):                                                  # low granite kerbs along both sides
                yi, yo = s * W / 2, s * (W / 2 + .28); ze, zx, zb = zg + .1, zt + .1, min(zg, zt) - .4                 # their tops climb with the ramp
                for q, out in (([(e, yi, ze), (x, yi, zx), (x, yo, zx), (e, yo, ze)], (0, 0, 1)), ([(e, yi, zb), (x, yi, zb), (x, yi, zx), (e, yi, ze)], (0, -s, 0)), ([(e, yo, zb), (x, yo, zb), (x, yo, zx), (e, yo, ze)], (0, s, 0)), ([(e, yi, zb), (e, yo, zb), (e, yo, ze), (e, yi, ze)], (sg, 0, 0))):
                    q = np.array(q, float); b.quad(*(q if np.dot(np.cross(q[1] - q[0], q[3] - q[0]), out) > 0 else q[::-1]), mat='pale granite', light='vert', step=.6)
    for P, sg in ((A, 1), (B, -1)):
        nrm = np.array([-d[1], d[0]])
        with b.at(P[0], P[1], 0, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(-ab if sg > 0 else -1.2, -W / 2 - .5, -.3, 1.2 if sg > 0 else ab, W / 2 + .5, min(zd - .2, float(terrain.height(*(P - d * sg * 2.5))) - .06), bevel=.05, mat='river wall', tint=(1, 1, 1), base=.1, grime=.7, streak=.7)
    for s in (-1, 1): n = np.array([-d[1], d[0]]) * s; [b.colliders.append(('line', A + n * q, B + n * q, .08, zd, 1.1)) for q in (W / 2, inner)]
def deck_of(o):
    """path, distance along it, deck height and half the width at a distance, thickness, footway widths (left, right)"""
    P = np.array(o['path'], float); run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; V = {}
    for k, z in (('deck', o.get('deck', 4.5)), ('width', o['width'])):
        V[k] = z if isinstance(z, list) else [z] * len(P)
        if len(V[k]) != len(P): raise ValueError(f'{o["id"]}: "{k}" has {len(V[k])} numbers but the path has {len(P)} points; give one for each point')
    return P, run, (lambda q: float(np.interp(q, run, V['deck']))), (lambda q: float(np.interp(q, run, V['width'])) / 2), o.get('thickness', 1.2), o.get('footways', [3, 3])
def pieces(o, step=5.0):
    """the deck cut into short straight pieces: (from, to, direction, to the right, distance from, distance to). Corners are mitred"""
    P, run, Z, H, th, fw = deck_of(o); p, s = ground.resample(P, step); d = np.diff(p, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); t = np.vstack([d[:1], d]) + np.vstack([d, d[-1:]]); t /= np.linalg.norm(t, axis=1, keepdims=True); c = np.clip((t * np.vstack([d[:1], d])).sum(1), .5, 1)[:, None]; n = np.column_stack([t[:, 1], -t[:, 0]]) / c
    return [(p[k], p[k + 1], d[k], (n[k], n[k + 1]), s[k], s[k + 1]) for k in range(len(d))]
def road_walk(o):
    """walkable pieces of a road bridge, footways and road: (polygon, height at its start, slope)"""
    P, run, Z, H, th, fw = deck_of(o); out = []; Q = pieces(o, 6.0)
    for k, (a, c, d, (n0, n1), s0, s1) in enumerate(Q):
        e0, e1 = (.6 if k == 0 else .05), (.6 if k == len(Q) - 1 else .05); sl = (Z(s1) - Z(s0)) / (s1 - s0); out.append(([a - d * e0 + n0 * (H(s0) - .15), c + d * e1 + n1 * (H(s1) - .15), c + d * e1 - n1 * (H(s1) - .15), a - d * e0 - n0 * (H(s0) - .15)], Z(s0), [round(float(d[0] * sl), 5), round(float(d[1] * sl), 5), round(float(a[0]), 2), round(float(a[1]), 2)]))
    return out
def footprint(o, extra=0):
    """the ground covered by a bridge of any kind"""
    from shapely.geometry import Polygon; from shapely.ops import unary_union
    if o['type'] != 'road bridge': return LineString(np.array(o['path'], float)[:, :2]).buffer(o.get('width', 9) / 2 + extra, cap_style=2)
    H = deck_of(o)[3]; return unary_union([Polygon([a + n0 * (H(s0) + extra), c + n1 * (H(s1) + extra), c - n1 * (H(s1) + extra), a - n0 * (H(s0) + extra)]).buffer(.01) for a, c, d, (n0, n1), s0, s1 in pieces(o)])
def road(b, o):
    """a road bridge or a rising street: deck along path with kerbs, footways, parapets, lane lines, lamps and flowers. "banks" are solid ground under the deck, "passage" is a way for walkers beneath it"""
    import street; from shapely.geometry import Polygon
    P, run, Z, H, th, (fl, fr) = deck_of(o); col = colour(o.get('colour'), 'pale grey'); L = float(run[-1]); line = LineString(P); near = lambda x, y: Z(line.project(Point(x, y))); par = o.get('parapets', [True, True]); r = b.rng
    ground.sweep(b, P, [((1, -fr), 0), ((-1, fl), 0)], half=H, z=lambda q: Z(q) - .12, step=6, mat='asphalt', tint=(1, 1, 1), caps=False, base=-100)
    for s, f, up in ((1, fr, par[1]), (-1, fl, par[0])):
        path = P if s > 0 else P[::-1]; h = Z if s > 0 else (lambda q: Z(L - q)); k = dict(z=h, half=H if s > 0 else (lambda q: H(L - q)), step=5, caps=False, base=-100)
        if f > 0: ground.sweep(b, path, [((1, -f), -.14), ((1, -f), -.015), ((1, .015 - f), 0), ((1, .16 - f), 0)][::-1], mat='pale granite', tint=colour('pale stone'), grime=.5, **k); ground.sweep(b, path, [((1, .16 - f), 0), ((1, 0), 0)][::-1], mat='granite slabs', tint=(.9, .9, .9), **k)
        ground.sweep(b, path, [((1, .1), -th), ((1, .25), -.3), ((1, .25), 0)] + ([((1, .2), .95), ((1, -.1), .95), ((1, -.1), 0)] if up else [((1, 0), 0)]), mat='painted concrete', tint=col, streak=.7, grime=.5, **k)
    ground.sweep(b, P, [((-1, -.1), 0), ((1, .1), 0)], half=H, z=lambda q: Z(q) - th, step=5, mat='painted concrete', tint=shade(col, .8), caps=False, base=-100)
    for x, y in o.get('piers', []):
        d = unit(P[-1] - P[0]); W = 2 * H(line.project(Point(x, y)))
        with b.at(x, y, 0, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(-.9, -W / 2 + .8, -.5, .9, W / 2 - .8, near(x, y) - th, bevel=.1, mat='painted concrete', tint=col, base=.1, grime=.8, streak=.6)
    # markings: lanes counted from the left kerb, "median" is the raised strip between the two directions
    ln = o.get('lanes'); lift = -.12 + .006; med = o.get('median', 0)
    def at(q, off, dz=0): c = np.array(line.interpolate(q).coords[0]); t = along(line, q, L); return (c[0] + t[1] * off, c[1] - t[0] * off, Z(q) + dz)
    def lane(i, side): return lambda q: (lambda lw: -H(q) + fl + lw * i + (med if side else 0))((2 * H(q) - fl - fr - med) / sum(ln))          # the line left of lane i
    def dash(f, q0, q1, dx=0): b.quad(at(q0, f(q0) + dx + .05, lift), at(q1, f(q1) + dx + .05, lift), at(q1, f(q1) + dx - .05, lift), at(q0, f(q0) + dx - .05, lift), light='vert', step=9, mat='road paint', tint=colour('road white'))
    if ln:
        with b.using(base=-100, detail=1):
            for f in [lane(i, 0) for i in range(1, ln[0])] + [lane(ln[0] + i, 1) for i in range(1, ln[1])]: [dash(f, q, q + 2) for q in np.arange(2, L - 3, 6.0)]
            if ln[1] and not med: [dash(lane(ln[0], 0), q, min(L, q + 6), dx) for dx in (-.12, .12) for q in np.arange(.2, L - 1, 6.0)]
        if med:
            c0 = lane(ln[0], 0); shift = lambda q: c0(q) + med / 2; ground.sweep(b, P, [((1, med / 2), -.12), ((1, med / 2 - .02), .03), ((1, .02 - med / 2), .03), ((1, -med / 2), -.12)], half=shift, z=Z, step=6, mat='pale granite', tint=(.86, .86, .84), base=-100)
            if med > 1.5 and o.get('flowers'):                                      # a low hedge along the middle
                for a, c, d, (n0, n1), s0, s1 in pieces(o, 4.0):
                    m = (a + n0 * shift(s0) + c + n1 * shift(s1)) / 2
                    with b.at(m[0], m[1], Z((s0 + s1) / 2), rz=math.degrees(math.atan2(d[1], d[0]))): street.leaf_mass(b, -(s1 - s0) / 2, (s1 - s0) / 2, -med * .32, med * .32, 0, .85, r, int(26 * (s1 - s0) * min(2, med / 2)), (.38, .48, .27), size=(.24, .40))
    gap = o.get('lamp_every', 0)
    if gap:
        for k, q in enumerate(np.arange(gap * .5, L - 2, gap)):
            for s in (1, -1):
                if (fr if s > 0 else fl) <= 0: continue
                x, y, z = at(q, s * (H(q) - .45)); t = along(line, q, L); inward = np.array([t[1], -t[0]]) * -s; street.lamp_post(b, dict(id=o['id'], at=[x, y], ground=z, kind='road', heading=math.degrees(math.atan2(inward[0], inward[1]))))
    if o.get('flowers'):                                                              # troughs of bougainvillea along the outside
        for a, c, d, (n0, n1), s0, s1 in pieces(o, 4.0):
            for s, up in ((1, par[1]), (-1, par[0])):
                m = (a + c) / 2 + (n0 + n1) / 2 * s * (H((s0 + s1) / 2) + .47); z = Z((s0 + s1) / 2)
                if not up or z - float(terrain.height(*m)) < 1.4: continue
                with b.at(m[0], m[1], z, rz=math.degrees(math.atan2(d[1], d[0]))):
                    l = (s1 - s0) / 2; b.box(-l + .02, -.24, .28, l - .02, .24, .74, bevel=.02, light='vert', mat='painted concrete', tint=shade(col, .92), streak=.6)
                    street.leaf_mass(b, -l, l, -.36, .36, .55, 1.25, r, int(120 * l), (.40, .50, .26), size=(.19, .30)); street.leaf_mass(b, -l, l, -.42, .42, .35, 1.3, r, int(105 * l), tuple(np.array((.86, .10, .42)) * r.uniform(.75, 1.05)), size=(.15, .25))
    banks = [Polygon(q).buffer(0) for q in o.get('banks', [])]
    for g in banks:                                                                   # solid ground under the deck, faced with stone
        q = np.array(g.exterior.coords if g.exterior.is_ccw else g.exterior.coords[::-1])
        for a, c in zip(q, q[1:]):
            n = max(1, round(float(np.linalg.norm(c - a)) / 3)); u = [a + (c - a) * k / n for k in range(n + 1)]
            for e, f in zip(u, u[1:]):
                z0, z1 = float(terrain.height(*e)) - .4, float(terrain.height(*f)) - .4; t0, t1 = near(*e) - th + .01, near(*f) - th + .01
                if max(t0 - z0, t1 - z1) > .02: b.quad((*e, z0), (*f, z1), (*f, max(t1, z1 + .01)), (*e, max(t0, z0 + .01)), step=3, mat=o.get('bank_surface', 'stone blocks'), tint=colour(o.get('bank_colour'), 'pale stone'), streak=.8, grime=.6)
        b.colliders += [('poly', [tuple(v) for v in x.exterior.coords[:-1]], -2.0, near(*x.centroid.coords[0]) - .4) for a, c, d, (n0, n1), s0, s1 in pieces(o) for x in polys_of(g.intersection(Polygon([a + n0 * (H(s0) + .1), c + n1 * (H(s1) + .1), c - n1 * (H(s1) + .1), a - n0 * (H(s0) + .1)]).buffer(0)))]
    if o.get('passage'):                                                              # lights in the ceiling of the way beneath
        y = LineString(o['passage'])
        for q in np.arange(1.2, y.length, 3.6):
            c = y.interpolate(q); a, e = y.interpolate(max(0, q - .5)), y.interpolate(min(y.length, q + .5))
            if line.distance(c) > H(line.project(c)) - .8: continue
            with b.at(c.x, c.y, near(c.x, c.y) - th, rz=math.degrees(math.atan2(e.y - a.y, e.x - a.x))): b.box(-.62, -.11, -.07, .62, .11, .02, bevel=.01, light='vert', mat='painted metal', tint=(.8, .8, .8)); b.quad((-.58, .08, -.074), (.58, .08, -.074), (.58, -.08, -.074), (-.58, -.08, -.074), light='vert', step=2, mat='lamp', tint=colour(o.get('light'), '#ffd9a8'), glow=1.0)
    for a, c, d, (n0, n1), s0, s1 in pieces(o):
        b.colliders.append(('poly', [tuple(a + n0 * (H(s0) + .2)), tuple(c + n1 * (H(s1) + .2)), tuple(c - n1 * (H(s1) + .2)), tuple(a - n0 * (H(s0) + .2))], min(Z(s0), Z(s1)) - th, max(Z(s0), Z(s1)) - .5))
        for s, up in ((1, par[1]), (-1, par[0])):
            if up: b.colliders.append(('line', a + n0 * s * (H(s0) + .05), c + n1 * s * (H(s1) + .05), .15, min(Z(s0), Z(s1)), 1.1))
def along(line, q, L):
    a, c = line.interpolate(max(0, q - .5)), line.interpolate(min(L, q + .5)); return unit(np.array([c.x - a.x, c.y - a.y]))
def polys_of(g): return [q for q in getattr(g, 'geoms', [g]) if q.geom_type == 'Polygon' and q.area > .1]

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
            v = e * (hw - .12); b.tube([q(p0, n0, v, z0 + 1.15), q(p1, n1, v, z1 + 1.15)], .035, 7, mat='bare metal', tint=(.6, .6, .6), light='vert'); u = e * (hw - .16); b.tube([q(p0, n0, u, z0 + 1.1), q(p1, n1, u, z1 + 1.1)], .012, 4, mat='lamp', tint=warm, glow=float(o.get('glow', .07)), light='vert')
            for i in range(int(round((x1 - x0) / .13))): f = i * .13 / (x1 - x0); a = p0 + (p1 - p0) * f + (n0 + (n1 - n0) * f) * v; z = z0 + (z1 - z0) * f; b.boxes([(a[0], a[1], z + .618)], [(.012, .012, .984)], bevel=0, mat='bare metal', tint=(.55, .55, .55), light='vert', detail=1)         # ends just clear of kerb and rail: light is stored at the ends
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
