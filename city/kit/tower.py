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
def build(o, ctx=None):
    far = o.get('detail') == 'far'; b = Builder(o['id'], 2.0); r = b.rng; g = o.get('ground', float(terrain.height(*np.mean(np.array(o['parts'][0]['outline'], float), 0)))); lit = .5
    for k, p in enumerate(o['parts']):
        ring = ring_of(p['outline']); f = facade(p['facade']); f = coarse(f) if far else f; z0, z1 = p.get('from', 0) + g, p['to'] + g; base = f.get('base', 0) if not far and p.get('from', 0) == 0 and p['to'] > 25 else 0; bf = facade(p.get('base_facade', 'podium glass')); s = r.random()
        for i in range(len(ring)):
            A, B = ring[i], ring[(i + 1) % len(ring)]
            if base: skin(b, A, B, z0, z0 + base, dict(bf, floor=base, colour=f['colour'], surface=f['surface']), r, s, 1 if o.get('lobby_lit', True) else .5, tint=p.get('colour'))
            skin(b, A, B, z0 + base, z1, f, r, s, lit, tint=p.get('colour'))
        if p.get('roof', True): roof(b, ring, z1, o)
        if p.get('from', 0) == 0: b.colliders.append(('poly', ring.tolist(), z0 - 2, z0 + 6))
    for s in o.get('strips', []):                                        # lines of light around a crown
        q = ring_of(s['outline'])
        for a, c in zip(q, np.roll(q, -1, 0)):
            d = c - a
            with b.at(a[0], a[1], s['z'] + g, rz=math.degrees(math.atan2(d[1], d[0]))): b.box(0, -.15, 0, np.linalg.norm(d), 0, s.get('height', .3), bevel=0, mat='lamp', tint=colour(s.get('colour'), '#ffd9a8'), glow=s.get('glow', .1))
    return b
