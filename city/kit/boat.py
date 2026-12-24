"""Bumboats: the wooden river boats of Singapore. A boat with a "route" sails along it; without one it lies moored."""
import math
import numpy as np
from mesh import Builder, unit
from world import colour, shade
L, B = 13.6, 3.7                                                             # length and beam in metres
def _section(t):
    """half cross-section of the hull at t = 0 (stern) .. 1 (bow): (half width, height) from keel to rail"""
    s = math.sin(min(1, t / .42) * math.pi / 2) ** .5 if t < .42 else 1; bow = max(0, (t - .62) / .38); w = B / 2 * (.72 + .28 * s) * (1 - bow ** 2.1 * .93); lift = .95 * bow ** 2.2 + .25 * max(0, (.2 - t) / .2) ** 2
    return [(.02, -.55 + lift * .9), (w * .62, -.42 + lift * .8), (w * .93, -.05 + lift * .55), (w, .38 + lift * .75), (w * 1.02, .78 + lift)]
def _hull(b, hull, stripe):
    n = 26; T = [i / n for i in range(n + 1)]; S = [_section(t) for t in T]; X = [-L / 2 + t * L + (.5 * max(0, (t - .8) / .2) ** 2) for t in T]
    for sg in (1, -1):
        for i in range(n):
            for k in range(4):
                q = [(X[i], sg * S[i][k][0], S[i][k][1]), (X[i + 1], sg * S[i + 1][k][0], S[i + 1][k][1]), (X[i + 1], sg * S[i + 1][k + 1][0], S[i + 1][k + 1][1]), (X[i], sg * S[i][k + 1][0], S[i][k + 1][1])]
                b.quad(*(q if sg < 0 else q[::-1]), mat='painted timber', tint=stripe if k == 3 else hull, light='vert', base=-.1, grime=.55, streak=.5)
            a, c = S[i][4], S[i + 1][4]; b.tube([(X[i], sg * a[0], a[1]), (X[i + 1], sg * c[0], c[1])], .055, 6, mat='painted timber', tint=(.32, .2, .12), light='vert')
    w, h = S[0][4]; k = S[0]; b.poly([(X[0], y, z) for y, z in [(-q[0], q[1]) for q in k[::-1]] + [(q[0], q[1]) for q in k]], light='vert', mat='painted timber', tint=hull, double=True)
    for i in range(n):                                                      # deck
        b.quad((X[i], -S[i][3][0], .3), (X[i + 1], -S[i + 1][3][0], .3), (X[i + 1], S[i + 1][3][0], .3), (X[i], S[i][3][0], .3), mat='timber boards', tint=(.42, .3, .2), light='vert')
    for sg in (1, -1):                                                      # the painted eyes that look out for the boat
        t = .885; s = _section(t); s2 = _section(t + .02); x = -L / 2 + t * L + .5 * ((t - .8) / .2) ** 2; y, z = (s[3][0] + s[4][0]) / 2 + .012, (s[3][1] + s[4][1]) / 2; ang = math.degrees(math.atan2(s2[4][0] - s[4][0], .02 * L))
        with b.at(x, sg * y, z, rz=(ang if sg > 0 else -ang)), b.at(rx=-90 if sg > 0 else 90): b.lathe([(.17, 0), (.165, .02), (.001, .022)] if True else [], 18, mat='painted timber', tint=(.93, .93, .9), light='vert', double=True); b.lathe([(.085, .022), (.08, .036), (.001, .038)], 14, mat='painted timber', tint=(.03, .03, .03), light='vert', double=True)
def build(o, ctx=None):
    b = Builder(o['id'], 2.0); r = b.rng; hull = colour(o.get('colour'), 'dark brown'); stripe = colour(o.get('trim'), 'brick red'); roof = colour(o.get('roof'), 'bottle green'); warm = (1, .62, .3); move = bool(o.get('route')); at = (0, 0) if move else o['at']; rz = 0 if move else 90 - o.get('heading', 0)
    with b.at(at[0], at[1], 0, rz=rz), b.using(density=.8):
        _hull(b, hull, stripe); x0, x1, y, z0, z1 = -L * .36, L * .24, B / 2 * .93, .3, 2.55
        for x in np.linspace(x0, x1, 6):
            for s in (1, -1): b.box(x - .035, s * y - .035, z0 + .45, x + .035, s * y + .035, z1, bevel=.006, mat='painted timber', tint=(.85, .82, .74), light='vert')
        n = 10; Y = [-1 + 2 * i / n for i in range(n + 1)]; Z = [z1 + .3 * (1 - v * v) for v in Y]                # curved canopy
        for i in range(n):
            a, c, za, zc = Y[i] * (y + .28), Y[i + 1] * (y + .28), Z[i], Z[i + 1]; b.quad((x0 - .5, a, za + .05), (x1 + .6, a, za + .05), (x1 + .6, c, zc + .05), (x0 - .5, c, zc + .05), mat='painted timber', tint=roof, light='vert', grime=.5); b.quad((x1 + .6, a, za), (x0 - .5, a, za), (x0 - .5, c, zc), (x1 + .6, c, zc), mat='painted timber', tint=(.8, .76, .66), light='vert')
            for X, f in ((x0 - .5, 1), (x1 + .6, -1)): q = [(X, a, za), (X, a, za + .05), (X, c, zc + .05), (X, c, zc)]; b.quad(*(q if f < 0 else q[::-1]), mat='painted timber', tint=stripe, light='vert')
        for s in (1, -1): b.box(x0 - .5, s * (y + .28) - .03, z1 - .2, x1 + .6, s * (y + .28) + .03, z1 + .07, bevel=.01, mat='painted timber', tint=stripe, light='vert')
        for x in np.arange(x0 + .5, x1 - .2, .95):                              # benches with backs
            for s in (1, -1): b.box(x, s * .28 if s > 0 else -y + .16, z0 + .4, x + .42, y - .16 if s > 0 else -.28, z0 + .45, bevel=.008, mat='timber boards', tint=(.62, .42, .25), light='vert'); b.box(x - .03, s * .28 if s > 0 else -y + .16, z0 + .45, x + .02, y - .16 if s > 0 else -.28, z0 + .85, bevel=.008, mat='timber boards', tint=(.62, .42, .25), light='vert')
        b.box(x1 + .15, -.7, z0, x1 + .5, .7, z0 + 1.15, bevel=.03, mat='painted timber', tint=(.82, .8, .72), light='vert'); b.lathe([(.001, 0), (.2, 0), (.2, .02), (.001, .02)], 12, mat='dark timber', tint=(1, 1, 1))
        for i, x in enumerate(np.linspace(x0 - .3, x1 + .4, 8)):               # red lanterns under the edge of the roof
            for s in (1, -1):
                with b.at(x, s * (y + .26), z1 - .38): b.lathe([(.03, -.13), (.1, -.1), (.135, 0), (.1, .1), (.03, .13)], 10, mat='lamp', tint=(1, .16, .07), glow=.045); b.lathe([(.035, .13), (.035, .15), (.001, .15)], 8, mat='painted metal', tint=(.75, .6, .2))
        for x in np.linspace(x0 + .6, x1 - .4, 4):
            with b.at(x, 0, z1 + .16): b.lathe([(.001, -.06), (.05, -.04), (.055, 0), (.03, .05)], 8, mat='lamp', tint=warm, glow=.35)
        for x in np.linspace(-L * .3, L * .22, 4):                              # tyres along the side
            for s in (1, -1):
                with b.at(x, s * (B / 2 + .1), .42, rx=90): b.lathe([(.2, -.07), (.31, -.08), (.33, 0), (.31, .08), (.2, .07), (.17, 0), (.2, -.07)], 14, mat='plastic', tint=(.03, .03, .03))
        with b.at(L / 2 - .7, 0, 1.75): b.lathe([(.001, -.05), (.04, -.03), (.04, .03), (.001, .05)], 8, mat='lamp', tint=(1, .95, .85), glow=.6); b.cylinder(.02, -1.0, -.05, 8, mat='painted metal', tint=(.2, .2, .2))
    return b
