"""Stone public buildings: rusticated base, giant order of columns, cornices, tall sash windows.
type 'classical'. outline, storeys (see below), colour, style options per edge.

bands, from the ground up, each {kind, height, ...}:
  base       rusticated wall with openings           opening: arch|flat, width, sill, head
  columns    giant columns in front of a recessed wall with 'floors' rows of windows
  wall       plain wall with 'floors' rows of windows, pilasters: true|false
  cornice    projecting moulding, out
  parapet    solid | balustrade
  eave       sloping band of roof tiles, out, run (how far it reaches inwards), colour"""
import math
import numpy as np
from shapely.geometry import Polygon, Point
from mesh import Builder, unit
from world import colour, room, shade, load
import terrain, ground, tower, props
def window(b, x, z0, z1, w, y, seed, lit, col, panes=(2, 4), kind='hotel room', sill=True, arch='flat', stone=None):
    """sash window set at depth y inside an opening"""
    f = .07; x0, x1 = x - w / 2, x + w / 2; ux = load('materials/rooms.json')['rooms'][kind]['size'][0] * (.5 - round(seed * 255) / 255); b.quad((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1), mat='window', tint=room(kind, lit, seed), light='vert', step=9, uvoff=False, uv=[(ux - w / 2, 0.8), (ux + w / 2, .8), (ux + w / 2, .8 + z1 - z0), (ux - w / 2, .8 + z1 - z0)], grime=.25)
    X = np.linspace(x0, x1, panes[0] + 1); Z = np.linspace(z0, z1, panes[1] + 1); d = y - .06; k = dict(mat='painted metal', tint=col, light='vert', step=9)
    for i, q in enumerate(X):                                              # bars: a front and two sides, nothing behind
        e = f / 2 if i in (0, panes[0]) else .018; t = 0 if e > .02 else 1; b.quad((q - e, d, z0), (q + e, d, z0), (q + e, d, z1), (q - e, d, z1), detail=t, **k); b.quad((q - e, y, z0), (q - e, d, z0), (q - e, d, z1), (q - e, y, z1), detail=2, **k); b.quad((q + e, d, z0), (q + e, y, z0), (q + e, y, z1), (q + e, d, z1), detail=2, **k)
    for i, q in enumerate(Z): e = f / 2 if i in (0, panes[1]) else .015; b.quad((x0, d, q - e), (x1, d, q - e), (x1, d, q + e), (x0, d, q + e), detail=0 if e > .02 else 1, **k); b.quad((x0, d, q + e), (x1, d, q + e), (x1, y, q + e), (x0, y, q + e), detail=2, **k)
def column(b, x, y, z0, z1, r, mat, col, fluted=True, order='doric'):
    H = z1 - z0; s = dict(mat=mat, tint=col)
    with b.at(x, y, z0):
        b.box(-r * 1.32, -r * 1.32, 0, r * 1.32, r * 1.32, r * .38, bevel=.015, light='vert', **s); b.lathe([(r * 1.25, r * .38), (r * 1.28, r * .52), (r * 1.18, r * .66), (r * 1.06, r * .7), (r * 1.1, r * .84), (r, r * .95)], 18, **s); h0, h1 = r * .95, H - r * 1.15
        n = 20; a = np.linspace(0, 2 * math.pi, n * 4 + 1); depth = (np.cos(a * n) * .5 + .5) * .055 if fluted else a * 0; rows = 5; P, N, U, F = [], [], [], []
        for i in range(rows + 1):
            t = i / rows; rr = r * (1 - .16 * t ** 1.6); q = rr * (1 - depth); P.append(np.column_stack([q * np.cos(a), q * np.sin(a), np.full_like(a, h0 + (h1 - h0) * t)])); sl = np.sin(a * n) * (.9 if fluted else 0); N.append(np.column_stack([np.cos(a - sl * .8), np.sin(a - sl * .8), np.full_like(a, .02)])); U.append(np.column_stack([a * r, P[-1][:, 2]]))
        m = len(a); k = np.arange(m - 1)
        for i in range(rows): F += [np.column_stack([i * m + k, i * m + k + 1, (i + 1) * m + k + 1]), np.column_stack([i * m + k, (i + 1) * m + k + 1, (i + 1) * m + k])]
        b.add(np.vstack(P), np.vstack(N), np.vstack(U), np.vstack(F), light='vert', **s); e = r * .84
        b.lathe([(e, H - r * 1.15), (e * 1.08, H - r * 1.1), (e * 1.02, H - r * 1.0), (e * 1.02, H - r * .8), (e * 1.3, H - r * .5), (e * 1.32, H - r * .42)], 18, **s); b.box(-r * 1.22, -r * 1.22, H - r * .42, r * 1.22, r * 1.22, H, bevel=.015, light='vert', **s)
CORNICE = lambda o, h: [(0, 0), (.08 * o, 0), (.10 * o, .16 * h), (.22 * o, .22 * h), (.24 * o, .40 * h), (.42 * o, .46 * h), (.9 * o, .52 * h), (.9 * o, .72 * h), (1.0 * o, .78 * h), (1.0 * o, .92 * h), (.92 * o, h), (0, h + .04)]
def build(o, ctx=None):
    b = Builder(o['id'], 6.0); ring = tower.ring_of(o['outline']); g = o.get('ground', float(terrain.height(*ring.mean(0)))); col = colour(o.get('colour'), 'pale stone'); mat = o.get('surface', 'stone blocks'); fr = colour(o.get('frames'), 'dark green'); n = len(ring); z = g; r = b.rng; bay = o.get('bay', 4.2); lit = o.get('lit', .5); rk = o.get('rooms', 'hotel room'); cx = ring.mean(0); fc = colour(o['floodlights'], 'warm white') if o.get('floodlights') else None; fs = o.get('floodlight_strength', .5)
    if o.get('base_steps'): ground.sweep(b, [tuple(p) for p in ring], [(.9, -.4), (.9, .16), (.45, .16), (.45, .32), (0, .32)], closed=True, z=g, mat='pale granite', tint=shade(col, .9), base=g)
    for bi, bd in enumerate(o['bands']):
        k, h = bd['kind'], bd['height']; out = bd.get('out', .9)
        if k == 'cornice':
            ground.sweep(b, [tuple(p) for p in ring], CORNICE(out, h), closed=True, step=6, z=z, mat=mat, tint=col, streak=.35, base=-100, density=6)
            if bd.get('dentils', True):
                for i in range(n):
                    A, B = ring[i], ring[(i + 1) % n]; L = np.linalg.norm(B - A); d = (B - A) / L; m = int(L / .8)
                    if m > 1:
                        with b.at(*A, z, rz=math.degrees(math.atan2(d[1], d[0]))): b.boxes([((q + .5) * L / m, -.32 * out, .36 * h) for q in range(m)], [(.3, .42 * out, .2 * h)], bevel=0, skip='y+ z+', light='vert', mat=mat, tint=shade(col, .95), detail=1)
            z += h; continue
        if k == 'eave':
            e, run = bd.get('out', 1.2), bd.get('run', 1.4); tc = colour(bd.get('colour'), '#7a2e24'); R = [tuple(p) for p in ring]; ground.sweep(b, R, [(0, -.02), (e, -.1), (e, .08)], closed=True, step=6, z=z, mat='smooth plaster', tint=shade(col, .9), base=-100); ground.sweep(b, R, [(e, .08), (-run, h)], closed=True, step=4, z=z, mat='roof tiles', tint=tc, base=-100, streak=.3)
            z += h; continue
        if k == 'parapet':
            if bd.get('style') == 'balustrade': ground.sweep(b, [tuple(p) for p in ring], [(-.05, 0), (-.05, .18), (-.4, .18)], closed=True, step=6, z=z, mat=mat, tint=col, base=-100); ground.sweep(b, [tuple(p) for p in ring], [(-.02, h - .2), (0, h), (-.42, h), (-.42, h - .2), (-.02, h - .2)], closed=True, step=6, z=z, mat=mat, tint=col, base=-100)
            else: ground.sweep(b, [tuple(p) for p in ring], [(-.05, 0), (-.05, h), (-.45, h), (-.45, 0)], closed=True, step=6, z=z, mat=mat, tint=col, streak=.4, base=-100)
            for i in range(n):
                A, B = ring[i], ring[(i + 1) % n]; L = np.linalg.norm(B - A); d = (B - A) / L
                if bd.get('style') == 'balustrade' and L > 1:
                    m = int(L / .34)
                    with b.at(*A, z, rz=math.degrees(math.atan2(d[1], d[0]))):
                        for q in range(m):
                            x = (q + .5) * L / m
                            if q % 12 == 0: b.box(x - .22, .03, .15, x + .22, .43, h - .15, bevel=.01, mat=mat, tint=col, light='vert')
                            else:
                                with b.at(x, .23, .18): b.lathe([(.07, 0), (.09, (h - .4) * .3), (.045, (h - .4) * .62), (.07, h - .38)], 6, mat=mat, tint=col, detail=1)
            tower.roof(b, ring, z + .05, o); z += h; continue
        for i in range(n):
            A, B = ring[i], ring[(i + 1) % n]; L = np.linalg.norm(B - A); d = (B - A) / max(L, 1e-6)
            if L < .05: continue
            if fc is not None and L > 2.4 and k != 'parapet':                              # floodlights: on the pavement below, and on the ledge under each upper storey
                led = o['bands'][bi - 1].get('out', .9) if bi and o['bands'][bi - 1]['kind'] == 'cornice' else .8 if bd.get('uplights') else 0; nf = max(1, round(L / (bay if k == 'base' else bay * 1.0)))
                if k == 'base' or led > .3:
                    with b.at(*A, z, rz=math.degrees(math.atan2(d[1], d[0]))): 
                        for q in range(nf):
                            u = (q + .5) * L / nf + (bay / 2 if nf > 2 and q < nf - 1 else 0); w = b.world([[u, -1.35 if k == 'base' else -led * .72, 0]])[0]
                            if Polygon(ring).buffer(.2).contains(Point(w[0], w[1])): continue                    # the wing next door stands here
                            props.uplight(b, u, -1.35 if k == 'base' else -led * .72, .03 if k != 'base' else (.12 if o['id'].endswith('/upper') else float(terrain.height(w[0], w[1])) - z + .03), fc, fs * (1.0 if k == 'base' else .6))
            with b.at(*A, z, rz=math.degrees(math.atan2(d[1], d[0]))), b.using(mat=mat, tint=col, grime=.25, streak=.35, base=z if bi == 0 else -100):
                m = max(1, round(L / bay)) if L > 2.4 else 0; X = [(q + .5) * L / m for q in range(m)] if m else []
                if k == 'base':
                    w, s0, s1, ar = bd.get('width', 2.1), bd.get('sill', .9), bd.get('head', h - 1.3), bd.get('opening', 'arch'); door = bd.get('doors', 0); ops = []
                    for q, x in enumerate(X): dr = door and L > 18 and abs(q - (m - 1) / 2) < door / 2; ops.append(dict(x0=x - w / 2, x1=x + w / 2, z0=.02 if dr else s0, z1=s1, arch='semi' if ar == 'arch' else 'flat'))
                    b.wall(0, L, 0, h, ops, depth=.39); [window(b, x, p['z0'], p['z1'], w, .4, r.random(), 1 if r.random() < lit else 0, fr, (3, 4), bd.get('rooms', 'lobby')) for x, p in zip(X, ops)]
                    gr = np.arange(.62, h - .3, .62)                                   # deep horizontal joints
                    for zz in gr:
                        cuts = [0.] + [v for p in ops if p['z0'] < zz < p['z1'] - (w / 2 if ar == 'arch' else 0) for v in (p['x0'], p['x1'])] + [L]
                        for a, c in zip(cuts[::2], cuts[1::2]):
                            if c - a > .1: b.quad((a, -.002, zz - .022), (c, -.002, zz - .022), (c, -.002, zz + .022), (a, -.002, zz + .022), light='vert', step=4, tint=shade(col, .38), detail=1, streak=0)
                else:
                    fl = bd.get('floors', 1); fh = h / fl; w = bd.get('width', 1.7); giant = k == 'columns' and L > bd.get('min_edge', 14); rec = bd.get('recess', 2.4) if giant else 0; ops = [dict(x0=x - w / 2, x1=x + w / 2, z0=q * fh + bd.get('sill', .8), z1=(q + 1) * fh - bd.get('head', .7), arch='flat') for q in range(fl) for x in X]
                    if giant:
                        cap = 1.2; b.wall(0, L, 0, h, ops, y=rec, depth=.24); [window(b, (p['x0'] + p['x1']) / 2, p['z0'], p['z1'], w, rec + .25, r.random(), 1 if r.random() < lit else 0, fr, (2, 4), rk) for p in ops]; rad = bd.get('radius', .62); e = bd.get('end', 1.9)
                        b.quad((0, 0, 0), (L, 0, 0), (L, rec, 0), (0, rec, 0), tint=shade(col, .8)); b.quad((0, rec, h - cap), (L, rec, h - cap), (L, 0, h - cap), (0, 0, h - cap)); b.box(0, 0, h - cap, L, .05, h, bevel=0, skip='y+ z+'); b.quad((0, 0, h - cap), (L, 0, h - cap), (L, 0, h), (0, 0, h))
                        for x0, x1 in ((0, e), (L - e, L)): b.quad((x0, 0, 0), (x1, 0, 0), (x1, 0, h - cap), (x0, 0, h - cap)); b.quad((x1, 0, 0), (x1, rec, 0), (x1, rec, h - cap), (x1, 0, h - cap)) if x0 == 0 else b.quad((x0, rec, 0), (x0, 0, 0), (x0, 0, h - cap), (x0, rec, h - cap))
                        nc = max(1, round((L - 2 * e) / bay)) ; [column(b, e + q * (L - 2 * e) / nc, rad * .9, 0, h - cap, rad, mat, col) for q in range(1, nc)]
                        b.box(0, .02, 0, L, .22, .9, bevel=.01, light='vert', detail=1) if bd.get('rail') else None
                        if fc is not None and bd.get('glow_behind', True): [props.uplight(b, e + (q + .5) * (L - 2 * e) / nc, rec * .5, .04, fc, fs * .55) for q in range(nc)]              # light behind the columns
                    else:
                        b.wall(0, L, 0, h, ops, depth=.27); [window(b, (p['x0'] + p['x1']) / 2, p['z0'], p['z1'], w, .28, r.random(), 1 if r.random() < lit else 0, fr, (2, 4 if fh > 3.4 else 3), rk) for p in ops]
                        for p in ops: b.box(p['x0'] - .15, -.14, p['z0'] - .16, p['x1'] + .15, .02, p['z0'], bevel=.01, light='vert', skip='y+')
                        if (bd.get('pilasters', k == 'columns')) and m > 1 or (k == 'columns' and m): [b.box(x - .42, -.2, 0, x + .42, .02, h, bevel=.012, light='vert', skip='y+ z-') for x in [q * L / m for q in range(m + 1)] if .5 < x < L - .5]
                        if bd.get('surround'):
                            for p in ops: b.box(p['x0'] - .22, -.07, p['z0'], p['x0'], .02, p['z1'] + .22, bevel=0, light='vert', skip='y+', detail=1); b.box(p['x1'], -.07, p['z0'], p['x1'] + .22, .02, p['z1'] + .22, bevel=0, light='vert', skip='y+', detail=1); b.box(p['x0'] - .3, -.16, p['z1'] + .2, p['x1'] + .3, .02, p['z1'] + .38, bevel=.01, light='vert', skip='y+')
        z += h
    R = o.get('roof')
    if R: import pavilion; pavilion.hipped(b, ring, z, R.get('slope', 24), R.get('overhang', .9), tint=colour(R.get('colour'), 'white'), top=R.get('top'))
    for q in o.get('upper', []): c = build(dict({**o, 'base_steps': False, 'roof': None, 'upper': [], 'id': o['id'] + '/upper', **q}, ground=z + q.get('lift', 0))); b.merge(c)
    tower.crowns(b, o, g)
    b.colliders.append(('poly', ring.tolist(), g - 1, g + 8)); return b
