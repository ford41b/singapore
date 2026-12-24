"""Towers and modern blocks. Each part is an outline pulled up from one height to another with a skin from facades.json.
Piers and bands are modelled strips in front of the glass, so windows have depth at any distance and triangles stay few."""
import math
import numpy as np
from shapely.geometry import Polygon
from mesh import Builder, unit, rng_of
from world import load, colour, room, shade
import terrain
def facade(name):
    F = load('materials/facades.json')['facades']
    if name not in F: raise ValueError(f'unknown facade "{name}"; choose from {", ".join(F)}')
    return F[name]
def ring_of(p):
    q = np.array(p, float); q = q[:-1] if np.allclose(q[0], q[-1]) else q; a = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]); return q if a > 0 else q[::-1]
def skin(b, A, B, z0, z1, f, r, seed, lit=.5, ground=0.0, near=60.0, tint=None):
    """one straight wall from A to B (outside on the right of travel for a counter-clockwise ring)"""
    A, B = np.array(A, float), np.array(B, float); L = np.linalg.norm(B - A)
    if L < .05 or z1 - z0 < .05: return
    d = (B - A) / L; ang = math.degrees(math.atan2(d[1], d[0])); col = colour(tint or f['colour']); m = f['surface']; H = z1 - z0
    with b.at(A[0], A[1], z0, rz=ang), b.using(base=-100, streak=.35, grime=.25, density=1.5):
        if f['glass'] is None or L < f['bay'] * .7:
            for a, c in _steps(0, H, 30): b.quad((0, 0, a), (L, 0, a), (L, 0, c), (0, 0, c), mat=m, tint=col, light='vert', step=8)
            return
        n = max(1, round(L / f['bay'])); bw = L / n; nf = max(1, round(H / f['floor'])); fh = H / nf; seed = (seed * 7.31 + A[0] * .013 + A[1] * .017) % 1
        for a, c in _steps(0, nf, 12): b.quad((0, 0, a * fh), (L, 0, a * fh), (L, 0, c * fh), (0, 0, c * fh), mat='window', tint=room(f['glass'], lit, seed), light='vert', step=30, uvoff=False, uv=[(0, a * _rh(f)), (L, a * _rh(f)), (L, c * _rh(f)), (0, c * _rh(f))], grime=.3, streak=.2)
        pw, bh, po, bo = f['pier'], f['band'], f['pier_out'], f['band_out']; ev = f.get('pier_every', 1)
        for i in range(n + 1):
            x = i * bw; solid = i % ev == 0; w, o = (pw, po) if solid else (.07, min(po, .12)); x0, x1 = max(0, x - w / 2), min(L, x + w / 2)
            for a, c in _steps(0, H, 60): _strip(b, x0, x1, a, c, o, m, col, sides=True)
        for j in range(nf + 1):
            z = j * fh; a, c = max(0, z - bh * .45), min(H, z + bh * .55)
            for u, v in _steps(0, L, 60): _band(b, u, v, a, c, bo, m, col)
def _rh(f): 
    R = load('materials/rooms.json')['rooms'][f['glass']]; return R['size'][1]
def _steps(a, b, s): n = max(1, math.ceil((b - a) / s)); q = np.linspace(a, b, n + 1); return list(zip(q[:-1], q[1:]))
def _strip(b, x0, x1, z0, z1, o, m, c, sides):
    k = dict(mat=m, tint=c, light='vert', step=40); b.quad((x0, -o, z0), (x1, -o, z0), (x1, -o, z1), (x0, -o, z1), **k)
    if o > .05: b.quad((x0, 0, z0), (x0, -o, z0), (x0, -o, z1), (x0, 0, z1), **k); b.quad((x1, -o, z0), (x1, 0, z0), (x1, 0, z1), (x1, -o, z1), **k)
def _band(b, x0, x1, z0, z1, o, m, c):
    k = dict(mat=m, tint=c, light='vert', step=40); b.quad((x0, -o, z0), (x1, -o, z0), (x1, -o, z1), (x0, -o, z1), **k)
    if o > .04: b.quad((x0, -o, z1), (x1, -o, z1), (x1, 0, z1), (x0, 0, z1), **k); b.quad((x1, -o, z0), (x0, -o, z0), (x0, 0, z0), (x1, 0, z0), **k)
def roof(b, ring, z, o, inset=None, parapet=1.1, col=None):
    P = Polygon(ring).buffer(0); g = [P] if P.geom_type == 'Polygon' else list(P.geoms)
    for q in g: b.poly([(x, y, z) for x, y in list((q.exterior if q.exterior.is_ccw else q.exterior.reverse()).coords)[:-1]], light='vert', mat='concrete floor', tint=(.8, .8, .8), base=-100)
def coarse(f):
    """skin for towers that are only seen from far away: larger modules, flat strips"""
    return dict(f, bay=f['bay'] * 3, floor=f['floor'] * 2, pier=f.get('pier', 0) * 2, band=f.get('band', 0) * 1.7, pier_out=.04, band_out=.03)
def crowns(b, o, g):
    """domes, spires and discs that finish a building"""
    for c in o.get('crowns', []):
        R, H, z, dr = c['radius'], c['height'], c['from'] + g, c.get('drum', 0); col = colour(c.get('colour'), 'pale stone'); kw = dict(tint=col, light='vert')
        with b.at(c['at'][0], c['at'][1], z), b.using(base=-100, density=1.5, grime=.25, streak=.35):
            if c['kind'] == 'dome':
                if dr:
                    n = 16; b.lathe([(R * .86, 0), (R * .86, dr)], 32, mat='window', tint=room('back office', .5, .3), light='vert'); b.lathe([(R * 1.06, 0), (R * 1.06, .7), (R * .84, .7)], 32, mat='facade stone', tint=colour('pale stone')); b.lathe([(R * .84, dr - .9), (R * 1.08, dr - .9), (R * 1.12, dr), (R * .9, dr + .3)], 32, mat='facade stone', tint=colour('pale stone'))
                    for i in range(n):
                        a = 2 * math.pi * i / n
                        with b.at(R * .97 * math.cos(a), R * .97 * math.sin(a), .7): b.lathe([(R * .06, 0), (R * .05, dr - 1.6)], 10, mat='facade stone', tint=colour('pale stone'), light='vert')
                t = np.linspace(0, math.pi / 2, 12); h = H - dr; b.lathe([(R * .93 * math.cos(a), dr + .2 + h * .82 * math.sin(a)) for a in t], 36, mat='facade metal', **kw); b.lathe([(R * .16, dr + h * .8), (R * .16, dr + h * .93), (R * .2, dr + h * .93), (.01, dr + h)], 14, mat='facade stone', tint=colour('pale stone'), light='vert')
            elif c['kind'] == 'spire': b.lathe([(R, 0), (R * .62, H * .3), (.02, H)], 8, mat='smooth plaster', **kw)
            else: b.lathe([(.01, H * .1), (R * .55, 0), (R * .96, H * .3), (R, H * .42)], 56, mat='facade metal', **kw); b.lathe([(R * .985, H * .42), (R * .985, H * .78)], 56, mat='window', tint=room('coated office', .8, .4), light='vert'); b.lathe([(R, H * .78), (R * .97, H * .92), (.01, H)], 56, mat='facade metal', **kw)
def distant(b, A, B, z0, z1, f, seed, lit, tint=None):
    """skyline wall: panes, one strip of wall for every few floors, solid corners. Thirty triangles or so"""
    A, B = np.array(A, float), np.array(B, float); L = np.linalg.norm(B - A); H = z1 - z0
    if L < .5 or H < 1: return
    d = (B - A) / L; col = colour(tint or f['colour']); m = f['surface']; k = dict(mat=m, tint=col, light='vert', step=60)
    with b.at(A[0], A[1], z0, rz=math.degrees(math.atan2(d[1], d[0]))), b.using(base=-100, streak=.35, grime=.25, density=1):
        if f['glass'] is None or L < 3: b.quad((0, 0, 0), (L, 0, 0), (L, 0, H), (0, 0, H), **k); return
        nf = max(1, round(H / f['floor'])); rh = _rh(f); b.quad((0, 0, 0), (L, 0, 0), (L, 0, H), (0, 0, H), mat='window', tint=room(f['glass'], lit, (seed * 7.31 + A[0] * .013 + A[1] * .017) % 1), light='vert', step=60, uvoff=False, uv=[(0, 0), (L, 0), (L, nf * rh), (0, nf * rh)], grime=.3, streak=.2)
        n = max(1, min(round(H / f['floor']), 14 if H > 40 else 5)); share = min(.62, f['band'] / f['floor'] + .1); w = min(.8, f['pier'] + .25); o = .12
        for j in range(n + 1): z = j * H / n; a, c = max(0, z - H / n * share * .45), min(H, z + H / n * share * .55); b.quad((0, -o, a), (L, -o, a), (L, -o, c), (0, -o, c), **k)
        for x in np.linspace(0, L, max(1, min(6, round(L / 9))) + 1): x0, x1 = max(0, x - w), min(L, x + w); b.quad((x0, -o, 0), (x1, -o, 0), (x1, -o, H), (x0, -o, H), **k)
def build(o, ctx=None):
    far = o.get('detail') in ('far', 'distant'); plain = o.get('detail') == 'distant'; b = Builder(o['id'], 2.0); r = b.rng; g = o.get('ground', float(terrain.height(*np.mean(np.array(o['parts'][0]['outline'], float), 0)))); lit = .5
    for k, p in enumerate(o['parts']):
        ring = ring_of(p['outline']); f = facade(p['facade']); f = coarse(f) if far else f; z0, z1 = p.get('from', 0) + g, p['to'] + g; base = f.get('base', 0) if not far and p.get('from', 0) == 0 and p['to'] > 25 else 0; bf = facade(p.get('base_facade', 'podium glass')); s = r.random()
        for i in range(len(ring)):
            A, B = ring[i], ring[(i + 1) % len(ring)]
            if plain: distant(b, A, B, z0, z1, facade(p['facade']), s, lit, tint=p.get('colour')); continue
            if base: skin(b, A, B, z0, z0 + base, dict(bf, floor=base, colour=f['colour'], surface=f['surface']), r, s, 1 if o.get('lobby_lit', True) else .5, tint=p.get('colour'))
            skin(b, A, B, z0 + base, z1, f, r, s, lit, tint=p.get('colour'))
        if p.get('roof', True): roof(b, ring, z1, o)
        if p.get('from', 0) == 0: b.colliders.append(('poly', ring.tolist(), z0 - 2, z0 + 6))
    crowns(b, o, g)
    for s in o.get('strips', []):                                        # lines of light around a crown
        q = ring_of(s['outline'])
        for a, c in zip(q, np.roll(q, -1, 0)):
            d = c - a
            with b.at(a[0], a[1], s['z'] + g, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(0, -.15, 0, np.linalg.norm(d), 0, s.get('height', .3), bevel=0, mat='lamp', tint=colour(s.get('colour'), '#ffd9a8'), glow=s.get('glow', .1))
    return b
