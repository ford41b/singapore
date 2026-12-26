"""Things that stand on the pavement: lamp posts, benches, bins, planters, signs, dining terraces, bus stops."""
import math
import numpy as np
from shapely.geometry import LineString, Polygon, Point
from mesh import Builder, unit
from world import colour, shade
import terrain, props
gz = lambda x, y: float(terrain.height(x, y))
def lamp_post(b, o):
    """kind: heritage | promenade | road | uplight. heading = way the arm points, degrees clockwise from north"""
    x, y = o['at']; k = o.get('kind', 'heritage'); col = colour(o.get('colour'), 'lamp black'); warm = colour(o.get('light'), '#ffc98a'); m = 'painted metal'
    with b.at(x, y, o.get('ground', gz(x, y)), rz=-o.get('heading', 0)), b.using(mat=m, tint=col, base=0):
        if k == 'heritage':
            H = o.get('height', 4.0); b.lathe([(.19, 0), (.19, .09), (.165, .12), (.15, .32), (.165, .36), (.105, .46), (.085, .62), (.07, .7)], 12); b.lathe([(.062, .7), (.047, H - .75), (.06, H - .72), (.06, H - .68), (.04, H - .64), (.035, H - .5)], 12, grime=.3)
            for i in range(6): a = i * math.pi / 3; b.boxes([(.056 * math.cos(a), .056 * math.sin(a), (H + .1) / 2)], [(.012, .012, H - 1.6)], bevel=0, detail=2)
            b.tube([(-.32, 0, H - .92), (.32, 0, H - .92)], .013, 6, detail=1); [b.lathe([(.001, -.03), (.026, 0), (.001, .03)], 8, detail=2) for _ in ()]
            with b.at(z=H - .5):
                b.lathe([(.05, 0), (.13, .03), (.14, .05)], 6); b.lathe([(.19, .43), (.215, .45), (.14, .56), (.05, .64), (.03, .68), (.018, .78), (.001, .8)], 6)
                for i in range(6): a = i * math.pi / 3; b.tube([(.135 * math.cos(a), .135 * math.sin(a), .05), (.19 * math.cos(a), .19 * math.sin(a), .43)], .009, 4)
                b.lathe([(.12, .055), (.172, .42)], 6, mat='lamp', tint=warm, glow=.085); b.lathe([(.001, .1), (.045, .14), (.05, .24), (.001, .32)], 8, mat='lamp', tint=warm, glow=.9)
        elif k == 'promenade':
            H = o.get('height', 4.6); b.cylinder(.11, 0, .03, 16); b.cylinder(.055, .03, H, 14, r2=.045); b.lathe([(.05, H), (.36, H + .05), (.37, H + .075), (.05, H + .13), (.001, H + .14)], 20); b.lathe([(.30, H + .038), (.001, H + .02)][::-1], 20, mat='street lamp', tint=warm, glow=1.0); b.cylinder(.05, H - .1, H + .02, 12)
        elif k == 'road':
            H = o.get('height', 9.5); R = o.get('reach', 1.8); b.cylinder(.16, 0, .05, 14); b.cylinder(.1, .05, H * .2, 12, r2=.09); b.tube([(0, 0, H * .2), (0, 0, H * .7), (0, .05, H * .92), (0, R * .35, H), (0, R, H + .12)], [.085, .065, .055, .045, .04], 10); b.box(-.14, R - .1, H + .08, .14, R + .62, H + .2, bevel=.03); b.quad((-.11, R + .58, H + .077), (.11, R + .58, H + .077), (.11, R, H + .077), (-.11, R, H + .077), mat='street lamp', tint=warm, glow=o.get('glow', 2.6), light='vert'); b.box(-.09, -.115, .7, .09, -.08, 1.15, bevel=.005)
        elif k == 'uplight': b.lathe([(.12, -.02), (.12, .012), (.09, .014)], 14, tint=(.4, .4, .4), mat='bare metal'); b.lathe([(.088, .010), (.001, .010)], 12, mat='floodlight', tint=warm, glow=o.get('glow', .5))
        else: raise ValueError(f'{o["id"]}: unknown lamp kind "{k}"; choose heritage, promenade, road or uplight')
    if k != 'uplight': b.colliders.append(('poly', [(x + .13 * math.cos(a), y + .13 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]], gz(x, y), gz(x, y) + 3))
def bench(b, o):
    x, y = o['at']; L = o.get('length', 1.7)
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)):
        k = o.get('kind', 'timber')
        if k == 'stone': b.box(-L / 2, -.24, 0, L / 2, .24, .43, bevel=.02, mat='pale granite', tint=(.9, .9, .88), base=0)
        else:
            for q in (-L / 2 + .2, L / 2 - .2): b.box(q - .025, -.23, 0, q + .025, .23, .4, bevel=.006, mat='painted metal', tint=colour('lamp black'), base=0); (b.box(q - .025, .2, .4, q + .025, .25, .82, bevel=.006, mat='painted metal', tint=colour('lamp black')) if k == 'back' else None)
            for i in range(5): b.box(-L / 2, -.24 + i * .098, .4, L / 2, -.16 + i * .098, .44, bevel=.008, mat='painted timber', tint=shade(colour('bench wood'), b.rng.uniform(.85, 1.1)))
            if k == 'back': [b.box(-L / 2, .195, .52 + i * .11, L / 2, .225, .6 + i * .11, bevel=.006, mat='painted timber', tint=shade(colour('bench wood'), b.rng.uniform(.85, 1.1))) for i in range(3)]
    d = math.radians(o.get('heading', 0)); c, s = math.cos(d), math.sin(d); q = [(x + u * c + v * s, y - u * s + v * c) for u, v in ((-L / 2, -.25), (L / 2, -.25), (L / 2, .25), (-L / 2, .25))]; b.colliders.append(('poly', q, gz(x, y), gz(x, y) + .5))
def bin_(b, o):
    x, y = o['at']
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)): b.box(-.24, -.24, 0, .24, .24, .95, bevel=.03, mat='painted metal', tint=colour(o.get('colour'), 'dark green'), base=0); b.box(-.27, -.27, .95, .27, .27, 1.03, bevel=.03, mat='painted metal', tint=colour('charcoal')); b.box(-.17, -.255, .72, .17, -.235, .87, bevel=.01, mat='plastic', tint=(.02, .02, .02))
    b.colliders.append(('poly', [(x - .27, y - .27), (x + .27, y - .27), (x + .27, y + .27), (x - .27, y + .27)], gz(x, y), gz(x, y) + 1))
def leaf_mass(b, x0, x1, y0, y1, z0, z1, r, n, tint, size=(.28, .46)):
    """hedge or shrubs filling a box: dense small leaves"""
    import tree
    P = np.column_stack([r.uniform(x0, x1, n), r.uniform(y0, y1, n), z0 + (z1 - z0) * r.uniform(.1, 1, n) ** .6]); c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, z0 + (z1 - z0) * .3]); h = np.array([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) * .7]); q = (P - c) / h; k = np.abs(q).argmax(1); out = np.sign(q) * (np.abs(q) > np.abs(q).max(1, keepdims=True) - .15) + r.normal(0, .35, (n, 3)); out[:, 2] += .3; out /= np.linalg.norm(out, axis=1, keepdims=True); tree.cards(b, P, out, r.normal(0, 1, (n, 3)) + [0, 0, .6], r.uniform(*size, n), 'broad', r, r.choice([0, 1, 2], n, p=(.45, .3, .25)), tint, light_n=out, sway=.4)
def planter(b, o):
    """trough with plants. size [length, width], height"""
    x, y = o['at']; L, W = o.get('size', [1.6, .5]); H = o.get('height', .5); t = .05; k = o.get('kind', 'timber'); m, c = {'timber': ('timber boards', 'dark brown'), 'stone': ('pale granite', 'pale stone'), 'metal': ('painted metal', 'charcoal'), 'concrete': ('concrete', 'white')}[k]; c = colour(o.get('colour'), c); r = b.rng
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)):
        with b.using(mat=m, tint=c, base=0, grime=.4): b.box(-L / 2, -W / 2, 0, L / 2, -W / 2 + t, H, bevel=.01); b.box(-L / 2, W / 2 - t, 0, L / 2, W / 2, H, bevel=.01); b.box(-L / 2, -W / 2, 0, -L / 2 + t, W / 2, H, bevel=.01); b.box(L / 2 - t, -W / 2, 0, L / 2, W / 2, H, bevel=.01)
        b.quad((-L / 2 + t, -W / 2 + t, H - .06), (L / 2 - t, -W / 2 + t, H - .06), (L / 2 - t, W / 2 - t, H - .06), (-L / 2 + t, W / 2 - t, H - .06), mat='worn concrete', tint=(.16, .11, .07), light='vert'); p = o.get('plants', 'hedge')
        if p == 'hedge': leaf_mass(b, -L / 2 + .04, L / 2 - .04, -W / 2, W / 2, H - (.2 if k == 'stone' else .05), H + o.get('growth', .45), r, int((430 if k == 'stone' else 330) * L), o.get('tint', (.42, .52, .32)), size=(.14, .24))
        elif p != 'none':
            if L * W > .9: leaf_mass(b, -L / 2 + .05, L / 2 - .05, -W / 2 + .03, W / 2 - .03, H - .08, H + .16, r, int(300 * L * W), o.get('tint', (.34, .45, .27)), size=(.09, .17))      # low plants that cover the soil
            n = max(1, int(L / .5)); big = 1.65 if L * W > .9 else 1
            for i in range(n): props.prop(b, p, -L / 2 + (i + .5) * L / n + r.uniform(-.05, .05), r.uniform(-.22, .22) * W, H - .1, rz=r.uniform(0, 360), scale=r.uniform(.85, 1.15) * big)
    d = math.radians(o.get('heading', 0)); c, s = math.cos(d), math.sin(d); b.colliders.append(('poly', [(x + u * c + v * s, y - u * s + v * c) for u, v in ((-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2))], gz(x, y), gz(x, y) + H + .3))
def hedge(b, o):
    p = np.array(o['path'], float); w, h = o.get('width', .7), o.get('height', .8)
    for a, c in zip(p, p[1:]):
        L = np.linalg.norm(c - a); d = (c - a) / L; m = (a + c) / 2
        with b.at(*m, gz(*m), rz=math.degrees(math.atan2(d[1], d[0]))): leaf_mass(b, -L / 2, L / 2, -w / 2, w / 2, 0, h, b.rng, int(330 * L * (w + h) / 1.5), o.get('tint', (.42, .52, .32)), size=(.16, .27))
    b.colliders += [('line', a, c, w / 2, gz(*a), h) for a, c in zip(p, p[1:])]
def street_sign(b, o):
    """green street-name plate on two posts"""
    x, y = o['at']; u = props.sign_uv('street:' + o['name']); w = min(2.2, .23 / u['aspect']); h = w * u['aspect']
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)):
        for q in (-w / 2 + .15, w / 2 - .15): b.cylinder(.027, 0, 2.35, 10, mat='bare metal', tint=(.6, .62, .62), base=0)
        b.box(-w / 2 - .01, -.05, 2.35 - h - .02, w / 2 + .01, -.03, 2.37, bevel=.004, mat='painted metal', tint=colour('signal green')); props._sign_quad(b, (-w / 2, -.052, 2.35 - h), (w / 2, -.052, 2.35 - h), (w / 2, -.052, 2.35), (-w / 2, -.052, 2.35), u, 'signs'); props._sign_quad(b, (w / 2, -.028, 2.35 - h), (-w / 2, -.028, 2.35 - h), (-w / 2, -.028, 2.35), (w / 2, -.028, 2.35), u, 'signs')
def terrace(b, o):
    """riverside dining: rows of parasols, tables, chairs, planters and string lights inside a strip.
    path = middle line, width, spacing, colour, stripe, chairs, closed (share of folded parasols), lights, gap_every"""
    r = b.rng; L = LineString(o['path']); n = max(1, int(L.length / o.get('spacing', 3.3))); W = o.get('width', 4.5); rows = o.get('rows', 1 if W < 4.6 else 2); cols = [colour(c) for c in o.get('colours', ['cream'])]; warm = colour(o.get('light'), '#ffb469'); H = o.get('height', 2.45); tops = [[] for _ in range(rows)]
    for i in range(n):
        s = (i + .5) / n * L.length; p = np.array(L.interpolate(s).coords[0]); q = np.array(L.interpolate(min(L.length, s + .1)).coords[0]) - np.array(L.interpolate(max(0, s - .1)).coords[0]); d = unit(q); nrm = np.array([-d[1], d[0]]); gap = o.get('gap_every') and i % o['gap_every'] == o['gap_every'] - 1
        first = len(b.parts)
        for j in range(rows):
            c = p + nrm * ((j + .5) / rows - .5) * W; z = gz(*c); ang = math.degrees(math.atan2(d[1], d[0]))
            if gap: continue
            col = cols[(i // o.get('block', 3)) % len(cols)]; sz = min(L.length / n, W / rows) / 2 * .97
            with b.at(*c, z, rz=ang + r.uniform(-1.5, 1.5)):
                shut = r.random() < o.get('closed', .06); props.umbrella(b, 0, 0, 0, sz, H + r.uniform(-.05, .05), col, closed=shut, stripe=colour(o['stripe']) if o.get('stripe') else None)
                for tx in ((-.78, .78) if sz > 1.35 else (.0,)):
                    if r.random() < .94: props.table_set(b, tx + r.uniform(-.06, .06), (.55 if sz < 1.2 else 0) + r.uniform(-.12, .12), 0, r, chair=o.get('chairs', 'dining_chair_02'), table=o.get('table', 'outdoor_table'), rz=90 + r.uniform(-8, 8) if sz > 1.35 else None)
                if not shut and o.get('lights', True): _bulb(b, .3, .3, H - .35, warm)
            tops[j].append((*c, z + H + .28))
        if o.get('planters', True) and i % 2 == 0:
            near = [q[(q[:, 2] < gz(*p) + 1.0) & (q[:, 2] > gz(*p) + .02)][:, :2] for q in (x["P"] for x in b.parts[first:])]; near = np.vstack(near) if near else np.zeros((0, 2)); out = W / 2 * 1.02
            for push in range(6):                                                         # a chair in the way: the planter moves outwards
                v = near - (p + nrm * out)
                if not (np.abs(v @ d) < .77).any() or not ((np.abs(v @ d) < .77) & (np.abs(v @ nrm) < .2)).any(): break
                out += .12
            c = p + nrm * out; planter(b, dict(id=o['id'], at=list(c), size=[1.5, .36], height=.62, heading=-math.degrees(math.atan2(d[1], d[0])), kind=o.get('planter_kind', 'timber')))
    if o.get('string_lights', True):
        for t in tops:
            for a, c in zip(t, t[1:]): (_string(b, np.array(a), np.array(c), warm) if np.linalg.norm(np.array(a) - c) < 7 else None)
def _bulb(b, x, y, z, warm):
    b.tube([(x, y, z + .32), (x, y, z + .06)], .004, 3, mat='plastic', tint=(.03, .03, .03), detail=2)
    with b.at(x, y, z): b.lathe([(.001, -.07), (.045, -.045), (.055, 0), (.03, .05), (.015, .07)], 9, mat='lamp', tint=warm, glow=1.0)
def _string(b, p, q, col, sag=.22, pitch=.55):
    n = max(2, int(np.linalg.norm(q - p) / pitch)); t = np.linspace(0, 1, 9)[:, None]; w = p * (1 - t) + q * t; w[:, 2] -= (sag * 4 * t * (1 - t))[:, 0]; b.tube(w, .006, 4, mat='plastic', tint=(.03, .03, .03), detail=1)
    for i in range(n): s = (i + .5) / n; c = p + (q - p) * s; c[2] -= sag * 4 * s * (1 - s); _small(b, c, col)
def _small(b, c, col):
    with b.at(*c): b.lathe([(.001, -.105), (.02, -.095), (.028, -.07), (.02, -.045), (.012, -.03)], 6, mat='lamp', tint=col, glow=.7)
def string_lights(b, o): P = [np.array(p, float) for p in o['path']]; [_string(b, a, c, colour(o.get('light'), '#ffb469'), o.get('sag', .4)) for a, c in zip(P, P[1:])]
def prop(b, o): x, y = o['at']; props.prop(b, o['model'], x, y, o.get('ground', gz(x, y)) + o.get('raised', 0), rz=-o.get('heading', 0), scale=o.get('scale', 1), tint=colour(o.get('colour'), 'white'), detail=o.get('detail', 1))
def road_sign(b, o):
    x, y = o['at']; k = o.get('kind', 'no entry')
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)):
        b.cylinder(.03, 0, 2.7, 10, mat='bare metal', tint=(.55, .56, .56), base=0); disc = lambda r0, r1, c, d: b.poly([(r1 * math.sin(a), -.036 - d, 2.4 + r1 * math.cos(a)) for a in np.linspace(0, -2 * math.pi, 25)[:-1]], mat='painted metal', tint=colour(c), light='vert')
        disc(0, .3, 'red' if k != 'one way' else 'royal blue', 0)
        if k == 'no entry': b.quad((-.2, -.041, 2.35), (.2, -.041, 2.35), (.2, -.041, 2.45), (-.2, -.041, 2.45), mat='painted metal', tint=colour('white'), light='vert')
        else: disc(0, .235, 'white', .004)
def traffic_light(b, o):
    x, y = o['at']; st = o.get('showing', 'green')
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)):
        b.cylinder(.06, 0, 3.6, 12, mat='painted metal', tint=colour('signal green'), base=0); b.box(-.17, -.22, 2.5, .17, -.07, 3.5, bevel=.03, mat='painted metal', tint=(.02, .02, .02))
        for i, (n, c) in enumerate((('green', '#35ff9a'), ('amber', '#ffb020'), ('red', '#ff3020'))):
            with b.at(0, -.225, 2.68 + i * .32, rx=90): b.lathe([(.11, 0), (.11, .13)], 12, mat='plastic', tint=(.02, .02, .02), arc=(0, 180), double=True); b.lathe([(.1, .004), (.001, .012)], 14, mat='neon' if st == n else 'plastic', tint=colour(c) if st == n else shade(colour(c), .12), glow=.8)
def bus_stop(b, o):
    x, y = o['at']; L = o.get('length', 8.0); D = 2.3; H = 2.75; g = colour(o.get('colour'), 'steel')
    with b.at(x, y, gz(x, y), rz=-o.get('heading', 0)):
        for q in np.linspace(-L / 2 + .4, L / 2 - .4, 3): b.box(q - .07, D / 2 - .3, 0, q + .07, D / 2 - .16, H, bevel=.01, mat='painted metal', tint=g, base=0); b.box(q - .06, -D / 2 + .1, H - .16, q + .06, D / 2 - .16, H, bevel=.01, mat='painted metal', tint=g)
        b.box(-L / 2, -D / 2, H, L / 2, D / 2, H + .12, bevel=.03, mat='painted metal', tint=colour('off white'), streak=.5); b.quad((-L / 2 + .4, D / 2 - .5, H - .004), (L / 2 - .4, D / 2 - .5, H - .004), (L / 2 - .4, -D / 2 + .6, H - .004), (-L / 2 + .4, -D / 2 + .6, H - .004), mat='street lamp', tint=(1, .96, .88), glow=.06, light='vert')
        for q in np.linspace(-L / 2 + 1.2, L / 2 - 1.2, 3): b.box(q - .75, D / 2 - .62, .44, q + .75, D / 2 - .3, .48, bevel=.012, mat='bare metal', tint=(.7, .7, .7)); [b.cylinder(.025, 0, .44, 8, mat='bare metal', tint=(.5, .5, .5)) for _ in ()]
        u = props.sign_uv('street:' + o.get('name', 'Bus Stop')) if o.get('name') else None

def lantern_string(b, o):
    """red lanterns on a cable, usually across a street"""
    P = [np.array(p, float) for p in o['path']]; col = colour(o.get('colour'), 'chinese red'); r = b.rng; every = o.get('spacing', 1.5); s = o.get('size', .34); sag = o.get('sag', .45)
    for a, c in zip(P, P[1:]):
        L = float(np.linalg.norm(c - a)); n = max(1, int(L / every)); t = np.linspace(0, 1, 11)[:, None]; w = a * (1 - t) + c * t; w[:, 2] -= (sag * 4 * t * (1 - t))[:, 0]; b.tube(w, .008, 4, mat='plastic', tint=(.03, .03, .03), detail=1)
        for i in range(n):
            u = (i + .5) / n; q = a + (c - a) * u; q[2] -= sag * 4 * u * (1 - u); k = s * float(r.uniform(.92, 1.08))
            with b.at(q[0], q[1], q[2] - .1 - k * .42, rz=float(r.uniform(0, 90))):
                b.lathe([(.16 * k, -.42 * k), (.36 * k, -.3 * k), (.5 * k, -.02 * k), (.46 * k, .18 * k), (.3 * k, .36 * k), (.16 * k, .42 * k)], 12, mat='lamp', tint=col, glow=.075 * float(o.get('glow', 1.0)), light='vert')
                for z in (-.45, .42): b.lathe([(.001, (z - .03) * k), (.18 * k, (z - .03) * k), (.18 * k, (z + .05) * k), (.001, (z + .05) * k)], 10, mat='painted metal', tint=(.8, .58, .2), light='vert', detail=1)
                b.tube([(0, 0, -.48 * k), (0, 0, -.95 * k)], .022 * k, 5, mat='canvas', tint=(.75, .1, .08), light='vert', detail=1); b.tube([(0, 0, .45 * k), (0, 0, .1 + .42 * k)], .006, 3, mat='plastic', tint=(.03, .03, .03), light='vert', detail=2)
def _cell(c, u0=0, v0=0, u1=1, v1=1): m = .004; x, y = c % 8 / 8 + m / 8, 1 - (c // 8 + 1) / 8 + m / 8; k = (1 - 2 * m) / 8; return [(x + u0 * k, y + v0 * k), (x + u1 * k, y + v0 * k), (x + u1 * k, y + v1 * k), (x + u0 * k, y + v1 * k)]
PRINT = dict(mat='goods', tint=(1, 1, 1), light='vert', uvoff=False, grime=0, streak=0)
def _pack(b, x0, y0, z0, x1, y1, z1, c, top=False):
    """a printed packet, front towards -y; c is the picture's place on the sheet of goods (0-63, row by row). top: the picture lies on top, as on folded cloth"""
    e = _cell(c, 0, 0, 1, .12) if top else _cell(c); s = _cell(c, 0, .1, .1, .9); b.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv=e, detail=1, **PRINT)
    b.quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), uv=s, detail=1, **PRINT); b.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), uv=s, detail=1, **PRINT); b.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv=_cell(c) if top else _cell(c, .05, .9, .95, 1), detail=1, **PRINT)
def _tin(b, x0, y0, z0, x1, y1, z1, c):
    r = (x1 - x0) / 2; cx, cy = x0 + r, y0 + r; n = 10
    for i in range(n):
        a, e = math.pi * (1 + 1.2 * (i / n) - .1), math.pi * (1 + 1.2 * ((i + 1) / n) - .1); p, q = (cx + r * math.cos(a), cy + r * math.sin(a)), (cx + r * math.cos(e), cy + r * math.sin(e)); b.quad((*p, z0), (*q, z0), (*q, z1), (*p, z1), uv=_cell(c, i / n, 0, (i + 1) / n, 1), detail=1, **PRINT)
    b.poly([(cx + r * math.cos(t), cy + r * math.sin(t), z1) for t in np.linspace(0, 2 * math.pi, 11)[:-1]], mat='bare metal', tint=(.7, .68, .6), light='vert', detail=1)
def _card(b, x0, x1, y, z, h, lean, c): t = math.radians(lean); dy, dz = h * math.cos(t), h * math.sin(t); b.quad((x0, y, z), (x1, y, z), (x1, y + dy, z + dz), (x0, y + dy, z + dz), uv=_cell(c), detail=1, **PRINT); b.quad((x1, y + .004, z - .004), (x0, y + .004, z - .004), (x0, y + dy + .004, z + dz - .004), (x1, y + dy + .004, z + dz - .004), mat='canvas', tint=(.5, .47, .42), light='vert', detail=1)
def _cloth(b, x0, x1, y, top, h, c, r):
    """a length of printed cloth in soft folds"""
    n = 5; X = np.linspace(x0, x1, n + 1); Y = y + np.array([0 if i % 2 else .028 for i in range(n + 1)]) + r.uniform(-.006, .006, n + 1)
    for i in range(n): p, q = (X[i], Y[i]), (X[i + 1], Y[i + 1]); b.quad((*p, top - h), (*q, top - h), (*q, top), (*p, top), uv=_cell(c, i / n, 0, (i + 1) / n, 1), detail=1, **PRINT); b.quad((q[0], q[1] + .003, top - h), (p[0], p[1] + .003, top - h), (p[0], p[1] + .003, top), (q[0], q[1] + .003, top), uv=_cell(c, i / n, 0, (i + 1) / n, 1), detail=1, **PRINT)
def _shirt(b, x, y, top, w, tint, c):
    """a T-shirt on a hanger, falling in soft folds, with a printed front that follows them"""
    A = np.linspace(-.3, .3, 9); ph = float(b.rng.uniform(0, 6.28)); Z = top - .06; neck = lambda a: float(np.interp(abs(a), (0, .09, .22, .3), (-.06, 0, -.03, -.085))); k = dict(mat='canvas', tint=tint, light='vert', detail=1)
    fold = lambda a, z: y + (.016 * math.cos(a * 23 + ph) + .009 * math.cos(a * 41 + 2 * ph)) * min(1, max(0, -z - .1) * 1.1) * w / .45; at = lambda a, z, off=0: (x + a * w, fold(a, z) + off, Z + z * w)
    for a, e in zip(A, A[1:]):
        rows = [(neck(a), neck(e)), (-.42, -.42), (-.72, -.72), (-1.35, -1.35)]
        for i, ((h0, h1), (l0, l1)) in enumerate(zip(rows, rows[1:])):
            b.quad(at(a, l0), at(e, l1), at(e, h1), at(a, h0), **k); b.quad(at(e, l1, .012), at(a, l0, .012), at(a, h0, .012), at(e, h1, .012), **k)
            if i == 1 and abs(a + e) < .3: b.quad(at(a, l0, -.003), at(e, l1, -.003), at(e, h1, -.003), at(a, h0, -.003), uv=_cell(c, .08 + .84 * (a + .15) / .3, .08, .08 + .84 * (e + .15) / .3, .92), detail=1, **PRINT)
    for s in (-1, 1): P = [at(s * u, v) for u, v in ((.3, -.36), (.47, -.5), (.5, -.3), (.3, -.085))][::s]; b.poly(P, **k); b.poly([(u, v + .012, z) for u, v, z in P[::-1]], **k)
    b.tube([(x - .2 * w, y + .006, top - .075), (x, y + .006, top - .04), (x + .2 * w, y + .006, top - .075)], .004, 4, mat='painted timber', tint=(.5, .35, .2), light='vert', detail=2); b.tube([(x, y + .006, top - .04), (x, y + .006, top)], .0025, 4, mat='bare metal', tint=(.6, .6, .6), light='vert', detail=2)
GOODS = {'souvenirs': [(.75, .15, .12), (.9, .72, .2), (.15, .4, .65), (.9, .88, .82), (.2, .5, .35), (.85, .4, .55)], 'fruit': [(.85, .45, .1), (.8, .7, .15), (.6, .12, .1), (.35, .5, .15), (.75, .25, .3)], 'cloth': [(.7, .12, .2), (.15, .3, .5), (.85, .75, .5), (.1, .4, .35), (.5, .2, .45)], 'snacks': [(.65, .45, .22), (.8, .65, .4), (.55, .3, .15), (.85, .8, .7)]}
def fruit(b, kind, q, tint, r):
    """one piece of fruit, round enough to look at from a hand's width; q is half its thickness"""
    long = {0: .95, 1: 1.45, 2: .92, 3: .97, 4: 1.3}.get(kind, 1.0) * float(r.uniform(.94, 1.06)); a = np.linspace(-90, 90, 7); fat = 1 + (.10 if kind == 1 else 0) * np.sin(np.radians(a)); P = [(max(q * math.cos(math.radians(t)) * w, .0012), q * long * math.sin(math.radians(t))) for t, w in zip(a, fat)]
    if kind in (0, 2, 3): P[-1] = (.001, q * long * .93); P[-2] = (P[-2][0], P[-2][1] * 1.01)              # dimple at the stalk
    k = dict(light='vert', detail=3); b.lathe(P, 12, mat='plastic', tint=tint, crease=60, **k); top = q * long * .93
    if kind in (0, 3): b.lathe([(q * .13, top - .001), (q * .10, top + .002), (.001, top + .0025)], 6, mat='plastic', tint=(.22, .30, .10), **k)
    elif kind in (1, 2): b.lathe([(q * .06, top - .002), (q * .045, top + q * .28), (.001, top + q * .30)], 5, mat='plastic', tint=(.25, .17, .09), **k)
    elif kind == 4:                                                             # dragon fruit: green-tipped scales standing off the skin
        for i in range(11):
            t = i * 2.4; z = q * long * (-.62 + 1.45 * i / 10); w = q * math.sqrt(max(.05, 1 - (z / (q * long)) ** 2)); u, v = np.array([math.cos(t), math.sin(t), 0]), np.array([-math.sin(t), math.cos(t), 0]); c = u * w * .97 + [0, 0, z]; tip = u * (w + q * .42) + [0, 0, z + q * .62]; s = q * .26
            b.quad(c - v * s, c + v * s, tip + v * .001, tip - v * .001, mat='plastic', tint=(.45, .55, .2), **k); b.quad(c + v * s, c - v * s, tip - v * .001, tip + v * .001, mat='plastic', tint=(.6, .4, .3), **k)
def _skirt(b, path, z0, z1, tint, r):
    """cloth pinned round a table: flat at the top edge, in folds at the hem. The path runs with the outside on its right"""
    k = dict(mat='canvas', tint=tint, light='vert')
    for p, q in zip(path, path[1:]):
        p, q = np.array(p, float), np.array(q, float); l = float(np.linalg.norm(q - p)); d = (q - p) / l; n = np.array([d[1], -d[0]]); m = max(4, int(l / .075)); S = np.linspace(0, 1, m + 1); wave = np.array([(1 if i % 2 else -1) * r.uniform(.5, 1.2) for i in range(m + 1)]); wave[[0, -1]] = 0; hem = r.uniform(-.012, .012, m + 1)
        at = lambda i, v: (*(p + (q - p) * S[i] + n * (.006 + wave[i] * (.021 - .017 * v) + .012 * (1 - v))), z0 + (z1 - z0) * v + hem[i] * (1 - v))
        for i in range(m):
            for v0, v1 in ((0, .55), (.55, 1)): b.quad(at(i, v0), at(i + 1, v0), at(i + 1, v1), at(i, v1), **k)
            b.quad(at(i + 1, 0), at(i, 0), at(i, 1), at(i + 1, 1), **k)
def market_stall(b, o):
    """a street market stall: canvas roof on poles, a table and shelves crowded with goods, one bright lamp"""
    L, D, H = o.get('length', 2.6), o.get('depth', 1.7), o.get('height', 2.5); x, y = o['at']; r = b.rng; c1, c2 = colour(o.get('colour'), 'chinese red'), colour(o.get('stripe'), 'cream'); pal = GOODS[o.get('goods', 'souvenirs')]; pick = lambda: pal[int(r.integers(len(pal)))]
    with b.at(x, y, gz(x, y), rz=180 - o.get('heading', 0)):
        for sx in (-1, 1):
            for sy in (-1, 1): b.tube([(sx * (L / 2 - .05), sy * (D / 2 - .05), 0), (sx * (L / 2 - .05), sy * (D / 2 - .05), H + (.3 if sy > 0 else 0))], .02, 7, mat='bare metal', tint=(.5, .5, .5), light='vert')
        n = max(3, int(L / .3)); f = lambda v: (-D / 2 - .45 + v * (D + .5), H - .02 + .36 * v ** .8)
        for i in range(n):                                                      # sloped canvas roof in stripes, with a hanging edge
            a, e = -L / 2 - .15 + (L + .3) * i / n, -L / 2 - .15 + (L + .3) * (i + 1) / n; c = c1 if i % 2 == 0 or o.get('plain') else c2
            for v0, v1 in ((0, .33), (.33, .66), (.66, 1)): (y0, z0), (y1, z1) = f(v0), f(v1); sg = -.03; b.quad((a, y0, z0 + (sg if v0 else 0)), (e, y0, z0 + (sg if v0 else 0)), (e, y1, z1 + (sg if v1 < 1 else 0)), (a, y1, z1 + (sg if v1 < 1 else 0)), mat='canvas', tint=c, light='vert'); b.quad((a, y1, z1 - .012), (e, y1, z1 - .012), (e, y0, z0 - .012), (a, y0, z0 - .012), mat='canvas', tint=c, light='vert')
            y0, z0 = f(0); w = .17 if i % 2 else .21; b.quad((a, y0 - .01, z0 - w), (e, y0 - .01, z0 - w), (e, y0, z0), (a, y0, z0), mat='canvas', tint=c, light='vert'); b.quad((e, y0 + .004, z0 - w), (a, y0 + .004, z0 - w), (a, y0 + .006, z0), (e, y0 + .006, z0), mat='canvas', tint=c, light='vert')
        b.box(-L / 2, -D / 2, .78, L / 2, D / 2 - .5, .82, bevel=.005, mat='timber boards', tint=(.8, .7, .55), light='vert'); _skirt(b, [(-L / 2 + .01, D / 2 - .52), (-L / 2 + .01, -D / 2), (L / 2 - .01, -D / 2), (L / 2 - .01, D / 2 - .52)], .1, .8, shade(c1, .7), r)
        k = o.get('goods', 'souvenirs'); shelf = lambda z: b.box(-L / 2 + .05, D / 2 - .34, z, L / 2 - .05, D / 2 - .06, z + .02, bevel=0, mat='timber boards', tint=(.7, .6, .45), light='vert')
        X = -L / 2 + .06; y0, y1 = -D / 2 + .05, D / 2 - .56                      # the table, bay by bay; each bay sells one thing
        while X < L / 2 - .25:
            w = min(float(r.uniform(.5, .8)), L / 2 - .05 - X); kind = {'souvenirs': ['magnets', 'packets', 'tins', 'cards', 'cloth', 'packets'], 'cloth': ['cloth', 'cloth', 'cloth', 'packets'], 'snacks': ['packets', 'tins', 'packets', 'heap'], 'fruit': ['heap', 'heap', 'heap', 'heap', 'packets']}[k][int(r.integers(4 if k != 'fruit' else 5)) if k != 'souvenirs' else int(r.integers(6))]
            if kind == 'magnets': n = max(1, round(w / .33)); [_card(b, X + i * w / n + .01, X + (i + 1) * w / n - .01, y0 + .02 + j * .36, .84 + j * .1, .36, 24, 40 + int(r.integers(8))) for i in range(n) for j in range(2)]
            elif kind == 'cards': n = max(2, round(w / .15)); [_card(b, X + i * w / n + .008, X + (i + 1) * w / n - .008, y0 + .04 + j * .17, .84 + j * .07, .13, 68, 48 + int(r.integers(8))) for i in range(n) for j in range(4)]
            elif kind == 'cloth':
                n = max(1, round(w / .3))
                for i in range(n):
                    for j in range(2):
                        z = .82; x0, x1 = X + i * w / n + .015, X + (i + 1) * w / n - .015
                        for q in range(int(r.integers(3, 8))): h = float(r.uniform(.018, .03)); e = float(r.uniform(0, .012)); _pack(b, x0 + e, y0 + .02 + j * .34, z, x1 - e, y0 + .32 + j * .34, z + h, 32 + int(r.integers(8)), top=True); z += h + .002
            elif kind == 'heap':
                j = int(r.integers(len(pal))); c = pal[j]; q = float(r.uniform(.034, .05)) * ([1, .9, .85, .78, 1.15][j] if k == 'fruit' else 1); b.box(X, y0, .82, X + w - .02, y1, .87, bevel=.004, mat='timber boards', tint=(.75, .62, .45), light='vert', detail=1)
                with b.using(mat='timber boards', tint=(.78, .64, .46)): b.boxes([(X + .006, (y0 + y1) / 2, .885), (X + w - .026, (y0 + y1) / 2, .885), (X + w / 2 - .01, y0 + .006, .885), (X + w / 2 - .01, y1 - .006, .885)], [(.012, y1 - y0, .07), (.012, y1 - y0, .07), (w - .02, .012, .07), (w - .02, .012, .07)], bevel=.002, light='vert', detail=1)          # crate
                nx, ny = max(1, int((w - .05) / q / 2)), max(1, int((y1 - y0 - .04) / q / 2)); tall = float(r.uniform(.4, 1)); squash = float(r.uniform(.8, 1.15))
                for a in range(nx):
                    for e in range(ny):
                        u, v = (a + .5) / nx * 2 - 1, (e + .5) / ny * 2 - 1; z = .87 + q * .6 + tall * .16 * max(0, 1 - u * u) * max(0, 1 - v * v) + float(r.uniform(0, .008))
                        with b.at(X + .02 + (a + .5 + .25 * (e % 2)) * 2 * q, y0 + .02 + (e + .5) * 2 * q, z, rx=float(r.uniform(-25, 25)), ry=float(r.uniform(-25, 25))):
                            t = shade(c, float(r.uniform(.82, 1.12))); b.lathe([(q * .6, -q * .8 * squash), (q, 0), (q * .72, q * .7 * squash), (.001, q * .92 * squash)], 6, mat='plastic', tint=t, light='vert', detail=4 if k == 'fruit' else 2)
                            if k == 'fruit':
                                with b.at(0, 0, 0, rx=float(r.uniform(60, 120)) if j in (1, 4) else float(r.uniform(-50, 50)), ry=float(r.uniform(-50, 50))): fruit(b, j, q, t, r)
            else:
                c = [int(r.integers(32)) for _ in range(3)] if kind == 'packets' else [56 + int(r.integers(8)) for _ in range(3)]; q = float(r.uniform(.085, .13))
                for row in range(3):
                    n = max(1, int((w - .03) / q)); h = q * float(r.uniform(1.1, 1.7)) if kind == 'packets' else q * 1.25; Y = y0 + .03 + row * .26; z = .82 + row * .1
                    if row: b.box(X, Y - .02, .82, X + w - .02, Y + .24, z, bevel=0, mat='canvas', tint=shade(c1, .6), light='vert')
                    for i in range(n):
                        if r.random() < .07: continue
                        x = X + (i + .5) * (w - .03) / n; e = float(r.uniform(-.006, .006)); [(_pack if kind == 'packets' else _tin)(b, x - q * .46, Y + e + t * q * .62, z, x + q * .46, Y + e + q * .55 + t * q * .62, z + h, c[row]) for t in range(2 if row < 2 else 3)]
            X += w + .015
        for z in (1.35, 1.75): shelf(z)
        for z in (.84, 1.37, 1.77):                                             # shelves behind: runs of the same thing, some gaps
            X = -L / 2 + .08
            while X < L / 2 - .2:
                q = float(r.uniform(.09, .2)); n = int(r.integers(2, 6)); c = int(r.integers(32)) if k != 'cloth' or r.random() < .3 else 32 + int(r.integers(8)); h = min(.33, q * float(r.uniform(1.0, 1.8))); tin = r.random() < .25
                for i in range(n):
                    if X + q > L / 2 - .06: break
                    if r.random() < .93: (_tin if tin else _pack)(b, X, D / 2 - .31, z, X + q * .96, D / 2 - .31 + min(.2, q), z + h * (.8 if tin else 1), c if not tin else 56 + c % 8)
                    X += q
                X += float(r.uniform(.02, .09))
        X = -L / 2 + .1                                                          # things hanging from the front rail and the side
        while X < L / 2 - .15:
            t = r.random(); y = -D / 2 + .03; top = H - .2
            if t < (.6 if k == 'cloth' else .22): w = .5 * float(r.uniform(.8, 1)); _shirt(b, X + w / 2, y, top, w, pick() if r.random() < .6 else (.92, .91, .88), 48 + int(r.integers(8)) if r.random() < .7 else 40 + int(r.integers(8))); X += w + .02
            elif t < .62: w = float(r.uniform(.1, .22)); h = float(r.uniform(.45, .95)); _cloth(b, X, X + w, y, top, h, 32 + int(r.integers(8)), r); X += w + .02
            elif t < .85: w = float(r.uniform(.12, .2)); _pack(b, X, y, top - .09 - w * 1.3, X + w, y + .035, top - .09, int(r.integers(32))); b.tube([(X + w / 2, y + .02, top - .09), (X + w / 2, y + .02, top)], .002, 3, mat='plastic', tint=(.1, .1, .1), light='vert', detail=2); X += w + .03
            else: X += float(r.uniform(.1, .3))
        for sx in ((-.28, .28) if L > 2.2 else (0,)):
            b.tube([(sx * L, -.1, H + .1), (sx * L, -.1, H - .22)], .005, 4, mat='plastic', tint=(.03, .03, .03), light='vert', detail=1)
            with b.at(sx * L, -.1, H - .32): b.lathe([(.001, -.075), (.05, -.05), (.06, 0), (.035, .06), (.018, .09)], 9, mat='lamp', tint=colour(o.get('light'), '#fff0d2'), glow=1.6, light='vert')
        b.colliders.append(('box', b.M.copy(), (-L / 2, -D / 2, 0), (L / 2, D / 2, 2.0)))
TYPES = {'lamp post': lamp_post, 'bench': bench, 'bin': bin_, 'planter': planter, 'street sign': street_sign, 'terrace': terrace, 'bus stop': bus_stop, 'string lights': string_lights, 'prop': prop, 'hedge': hedge, 'traffic light': traffic_light, 'road sign': road_sign, 'lantern string': lantern_string, 'market stall': market_stall}
def build(o, ctx=None): b = Builder(o['id'], 10.0); TYPES[o['type']](b, o); return b
