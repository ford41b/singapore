"""Shophouse generator.

Local frame: x along the front as seen from the street (left to right), y into the building,
z up. y = 0 is the face of the upper storeys and columns; the five-foot way is cut in under it.
"""
import math
import numpy as np
from mesh import Builder, frame, rotate, translate, rng_of, unit, opening_outline
from world import colour, shade, mix, room
import props, terrain

STYLES = {
    # window rows: arch type, transom light over the shutters, balustrade under the opening
    'early':  dict(bays=2, arch='flat', fan=False, balustrade=False, pilaster=0.0, cornice='plain', ornament=0),
    'first transitional': dict(bays=2, arch='segment', fan=True, balustrade=False, pilaster=0.22, cornice='simple', ornament=0.3),
    'late':   dict(bays=3, arch='semi', fan=True, balustrade=True, pilaster=0.30, cornice='rich', ornament=1.0),
    'second transitional': dict(bays=3, arch='flat', fan=True, balustrade=True, pilaster=0.24, cornice='simple', ornament=0.4),
    'art deco': dict(bays=3, arch='flat', fan=False, balustrade=False, pilaster=0.0, cornice='deco', ornament=0.2),
}
CORNICES = {
    'plain':  [(0, 0), (0.05, 0.02), (0.05, 0.10), (0.09, 0.12), (0.09, 0.17), (0, 0.18)],
    'simple': [(0, 0), (0.03, 0.01), (0.03, 0.06), (0.07, 0.09), (0.10, 0.15), (0.17, 0.18), (0.17, 0.24), (0.20, 0.25), (0.20, 0.29), (0, 0.31)],
    'rich':   [(0, 0), (0.03, 0.0), (0.03, 0.05), (0.06, 0.07), (0.075, 0.11), (0.075, 0.15), (0.11, 0.17), (0.16, 0.23), (0.23, 0.27), (0.23, 0.34), (0.27, 0.355), (0.27, 0.40), (0, 0.43)],
    'deco':   [(0, 0), (0.06, 0.0), (0.06, 0.08), (0.12, 0.08), (0.12, 0.16), (0.18, 0.16), (0.18, 0.24), (0, 0.24)],
}
STRING = [(0, 0), (0.04, 0.012), (0.04, 0.05), (0.075, 0.075), (0.075, 0.115), (0.03, 0.135), (0, 0.14)]
SILL = [(0, 0), (0.05, 0.0), (0.07, 0.02), (0.07, 0.05), (0, 0.06)]

def ground_of(spec):
    """the pavement in front of the house, unless the object gives its own height"""
    return spec['ground'] if 'ground' in spec else round(float(terrain.height(*np.mean(np.array(spec['front'], float)[:, :2], 0))), 3)

def build(spec, ctx=None):
    b = Builder(spec['id'], density=17); r = rng_of(spec['id'], 'shape')
    a, c = np.array(spec['front'][0], float), np.array(spec['front'][1], float); W = float(np.linalg.norm(c - a)); z0 = ground_of(spec)
    b.M = frame((a[0], a[1], z0), (*(c - a), 0)); b.base = z0
    s = House(b, spec, W, r); s.run()
    if s.far: b.keep(lambda q: q['D'].max() == 0 and q['mat'] != 'lamp' and not q['mat'].startswith('propsheet'))
    return b

class House:
    def __init__(self, b, spec, W, r):
        self.b, self.spec, self.W, self.r = b, spec, W, r
        self.st = dict(STYLES[spec.get('style', 'second transitional')]); self.st.update(spec.get('details', {}))
        self.floors = spec.get('floors', 3); self.wear = spec.get('wear', 0.5); self.D = spec.get('depth', 18.0)
        self.wall = colour(spec.get('colour'), 'cream'); self.trim = colour(spec.get('trim'), 'white')
        self.shut = colour((spec.get('shutters') or {}).get('colour'), 'dark green'); self.frame = colour(spec.get('frames'), 'cream')
        self.gh = spec.get('ground_height', 4.0); self.fh = spec.get('floor_heights') or [3.55 - 0.12 * i for i in range(self.floors - 1)]
        self.ffw = spec.get('five_foot_way', {}).get('depth', 2.3); self.step = 0.16; self.party = 0.22
        self.top = self.gh + sum(self.fh)
        self.style = b.using; self.far = spec.get('detail') == 'far'                # far: a house that is only seen over roofs or down a lane
        if self.far: b.density = 7; b.square = True
    def run(self):
        b = self.b; b.grime = 0.15 + 0.5 * self.wear; b.streak = 0.0; b.tint = self.wall
        self.walkway(); self.shopfront(); self.shut_up() if self.far else self.interior(); self.upper(); self.roof(); self.far or self.extras()
        for s in ('left', 'right'):
            if self.spec.get('open_side') in (s, 'both'): self.flank(s)
        if self.spec.get('back') == 'lane' and not self.far: self.rear()
        b.colliders.append(('box', b.M.copy(), (0, self.ffw, 0), (self.W, self.D, self.top)))
        for x in (0, self.W): b.colliders.append(('box', b.M.copy(), (x - self.cw(), 0, 0), (x + self.cw(), 0.46, self.gh)))
    def cw(self): return 0.21 + 0.04 * (self.spec.get('style') == 'late')

    def shut_up(self):
        """the ground floor of a far house: closed timber doors in panels"""
        b, W, f, st = self.b, self.W, self.ffw + .10, self.step; n = max(3, round(W / .85)); w = W / n; c = shade(self.shut, .8)
        b.quad((0, f, st), (W, f, st), (W, f, self.gh), (0, f, self.gh), mat='painted timber', tint=shade(c, .7), light='vert')
        b.boxes([((i + .5) * w, f - .02, st + 1.35) for i in range(n)], [(w - .07, .04, 2.6)], mat='painted timber', tint=c, light='vert')

    # ---- five-foot way ---------------------------------------------------------------------
    def walkway(self):
        b, W, gh, f, st = self.b, self.W, self.gh, self.ffw, self.step; sp = self.spec.get('five_foot_way', {})
        tiles = sp.get('tiles', 'terracotta floor'); cw = self.cw()
        # floor, granite edge and step
        with b.using(density=24, grime=0.35, streak=0):
            b.quad((0, .24, st), (W, .24, st), (W, f, st), (0, f, st), mat=tiles, tint=(1, 1, 1))
        with b.using(tint=(.95, .94, .92), mat='pale granite', grime=.4):
            n = max(3, round(W / 1.1)); xs = np.linspace(0, W, n + 1)
            for i in range(n): b.box(xs[i] + .003, -.02, -.25, xs[i + 1] - .003, .24, st + self.r.uniform(-.004, .004), bevel=.012, skip='z- y+')
        # columns: plinth, shaft, capital. Half a column each side, the neighbour owns the other half
        cd = .46
        for side in (0, 1):
            x0, x1 = (0, cw) if side == 0 else (W - cw, W); sk = 'z- z+ ' + ('x-' if side == 0 else 'x+')
            with b.using(mat='smooth plaster', tint=self.wall if self.wear > .35 else self.trim, streak=.3):
                b.box(x0, 0, st, x1, cd, gh - .42, bevel=.015, skip=sk, density=26)
            ex = lambda d: (x0, x1 + d) if side == 0 else (x0 - d, x1)
            pm = sp.get('plinth', 'pale granite'); ptint = (1, 1, 1) if pm != 'smooth plaster' else self.trim
            q = ex(.035); b.box(q[0], -.035, st, q[1], cd + .035, st + .62, bevel=.012, skip='z- ' + sk.split()[2], mat=pm, tint=ptint, grime=.5, density=26)
            with b.using(mat='smooth plaster', tint=self.trim):
                for dz, h, d in ((.78, .05, .02), (.72, .07, .045), (.65, .09, .07)):
                    q = ex(d); b.box(q[0], -d, gh - dz, q[1], cd + d, gh - dz + h, bevel=.01, skip=sk.split()[2])
        # beam over the columns, with a slight arch in ornate houses
        with b.using(mat='plaster', tint=self.wall, streak=.45):
            bz = gh - .56
            if self.st['ornament'] > .6: b.wall(0, W, gh - .56 - .28, gh, [dict(x0=cw, x1=W - cw, z0=gh - .9, z1=gh - .5, arch='segment', rise=.055, depth=.32, open_bottom=True)], streak=.4)
            else:
                b.quad((0, 0, bz), (W, 0, bz), (W, 0, gh), (0, 0, gh), streak=.4)
                b.quad((cw, .32, bz), (W - cw, .32, bz), (W - cw, 0, bz), (cw, 0, bz), light='vert', step=.5)
            b.quad((W - cw, .32, bz - .3), (cw, .32, bz - .3), (cw, .32, gh - .28), (W - cw, .32, gh - .28), streak=0)
        # ceiling with timber joists or boards
        zc = gh - .28
        if sp.get('ceiling', 'joists') == 'joists':
            b.quad((0, f, zc), (W, f, zc), (W, .3, zc), (0, .3, zc), mat='timber boards', tint=shade(self.trim, .92), density=14)
            n = max(4, round(W / .62))
            b.boxes([((i + .5) * W / n, (f + .3) / 2, zc - .06) for i in range(n)], [(.07, f - .3, .12)], mat='painted timber', tint=shade(self.trim, .85), detail=1, skip='z+ y- y+')
        else: b.quad((0, f, zc), (W, f, zc), (W, .3, zc), (0, .3, zc), mat='smooth plaster', tint=self.trim, density=14)
        # side walls of the walkway are open to the neighbours; add the party wall only where asked
        for side in (sp.get('closed') or []):
            x = 0 if side == 'left' else W
            pts = [(x, cd, st), (x, f, st), (x, f, zc), (x, cd, zc)]
            b.poly(pts if side == 'left' else pts[::-1], mat='plaster', tint=self.wall)
        # lights under the ceiling
        kind = sp.get('light', 'lantern'); n = 1 if W < 6.5 else 2
        for i in range(n):
            x = W * (i + .5) / n; y = f * .5
            if kind == 'lantern': props.lantern(b, x, y, zc - .02, colour(sp.get('light_colour'), '#ffb469'))
            elif kind == 'downlights':
                for dx in (-1.3, 0, 1.3): b.cylinder(.055, zc - .012, zc - .002, 12, mat='lamp', tint=(1, .82, .6)) if False else self._down(x + dx, y, zc)
            elif kind == 'tube':
                b.box(x - .6, y - .05, zc - .07, x + .6, y + .05, zc, mat='painted metal', tint=(.9, .9, .88)); b.box(x - .57, y - .018, zc - .105, x + .57, y + .018, zc - .072, mat='lamp', tint=(.95, 1, .95), bevel=.01)
    def _down(self, x, y, zc):
        b = self.b
        with b.at(x, y, zc): b.lathe([(.075, 0), (.075, -.012), (.055, -.012)][::-1], 14, mat='bare metal', tint=(.8, .8, .8), detail=2); b.lathe([(.001, -.008), (.055, -.008)][::-1], 12, mat='lamp', tint=(1, .8, .58))

    # ---- shopfront -------------------------------------------------------------------------
    def shopfront(self):
        b, W, gh, f, st = self.b, self.W, self.gh, self.ffw, self.step; shop = self.spec.get('shop', {}); kind = shop.get('front', 'open bar'); zt = gh - .28
        m = .26; self.open_front = kind in ('open bar', 'folding doors', 'glazed')
        def wall(ops, mat='plaster', tint=None): b.wall(0, W, st, zt, ops, y=f, depth=.16, mat=mat, tint=tint or self.wall, grime=.25 + .5 * self.wear)
        if kind in ('open bar', 'folding doors'):
            h = min(2.95, zt - st - .35); wall([dict(x0=m, x1=W - m, z0=st, z1=st + h, open_bottom=True, depth=.3)])
            # header light and folded-back door leaves stacked at the sides
            fc = colour(shop.get('door_colour'), None) if shop.get('door_colour') else self.shut
            with b.using(mat='painted timber', tint=fc):
                b.box(m, f + .06, st + h - .09, W - m, f + .18, st + h, bevel=.006); b.box(m, f + .06, st, m + .08, f + .18, st + h - .09, bevel=.006, skip='z- z+'); b.box(W - m - .08, f + .06, st, W - m, f + .18, st + h - .09, bevel=.006, skip='z- z+')
                for side in (0, 1):
                    for k in range(3 if kind == 'folding doors' else 2):
                        x = m + .12 + k * .075 if side == 0 else W - m - .12 - k * .075
                        with b.at(x, f + .1 - .0 * k, st + .02, rz=90 + (6 if k % 2 else -6) * (1 if side == 0 else -1)): self._leaf(.62, h - .13, glass=True)
        elif kind == 'glazed':
            h = min(2.9, zt - st - .3); n = 5 if W > 5.4 else 4; wall([dict(x0=m, x1=W - m, z0=st, z1=st + h, open_bottom=True)])
            fc = colour(shop.get('door_colour'), 'charcoal'); w = (W - 2 * m) / n; dk = n // 2
            with b.using(mat='painted timber', tint=fc):
                for i in range(n + 1): b.box(m + i * w - .035, f + .05, st, m + i * w + .035, f + .13, st + h, bevel=.006, skip='z-')
                b.box(m, f + .05, st + h - .07, W - m, f + .13, st + h, bevel=.006); b.box(m, f + .05, st + 2.2, W - m, f + .13, st + 2.26, bevel=.006)
                for i in range(n):
                    if i != dk: b.box(m + i * w + .035, f + .06, st, m + (i + 1) * w - .035, f + .12, st + .42, bevel=.006, skip='z-')
        elif kind == 'shutter':
            h = 2.75; wall([dict(x0=m, x1=W - m, z0=st, z1=st + h, open_bottom=True)])
            b.quad((m, f + .12, st), (W - m, f + .12, st), (W - m, f + .12, st + h - .28), (m, f + .12, st + h - .28), mat='roller shutter', tint=colour(shop.get('door_colour'), 'pale grey'), grime=(.7, .2), streak=.5)
            b.box(m, f + .02, st + h - .3, W - m, f + .16, st + h, mat='painted metal', tint=(.55, .55, .54)); b.box(m, f + .1, st, W - m, f + .15, st + .07, mat='painted metal', tint=(.3, .3, .3))
            for x in (m + .02, W - m - .07): b.box(x, f + .06, st, x + .05, f + .13, st + h - .3, mat='painted metal', tint=(.5, .5, .5), skip='z-')
        else:                                                                      # traditional: double door between two barred windows
            dw = 1.25; cx = W / 2; ww = min(1.05, (W - dw) / 2 - .75); ops = [dict(x0=cx - dw / 2, x1=cx + dw / 2, z0=st, z1=st + 2.55, open_bottom=True)]
            for sgn in (-1, 1): x = cx + sgn * (dw / 2 + .42 + ww / 2); ops += [dict(x0=x - ww / 2, x1=x + ww / 2, z0=st + .95, z1=st + 2.55)]; ops += [dict(x0=x - .3, x1=x + .3, z0=st + 2.78, z1=st + 3.02)] if zt > st + 3.2 else []
            wall(ops); fc = self.shut
            with b.at(cx - dw / 2 + .04, f + .07, st): self._leaf(dw / 2 - .045, 2.5, panels=True)
            with b.at(cx + .005, f + .07, st): self._leaf(dw / 2 - .045, 2.5, panels=True)
            for o in ops[1:]:
                x0, x1, z, z1 = o['x0'], o['x1'], o['z0'], o['z1']
                if z1 - z < .5: b.quad((x0, f + .1, z), (x1, f + .1, z), (x1, f + .1, z1), (x0, f + .1, z1), mat='painted timber', tint=shade(self.trim, .3), light='vert'); b.boxes([(x0 + (i + .5) * (x1 - x0) / 5, f + .04, (z + z1) / 2) for i in range(5)], [(.03, .03, z1 - z)], mat='smooth plaster', tint=self.trim, detail=2); continue
                self._casement(x0, x1, z, z1, f + .1, lit=shop.get('lit', True)); n = max(5, round((x1 - x0) / .12))
                b.boxes([(x0 + (i + .5) * (x1 - x0) / n, f + .03, (z + z1) / 2) for i in range(n)], [(.014, .014, z1 - z)], mat='painted metal', tint=(.13, .13, .13), detail=2, bevel=.002)
                b.moulding(SILL, x0 - .08, x1 + .08, y=f, z=z - .06, mat='smooth plaster', tint=self.trim)
        # sign over the shop
        sg = shop.get('sign')
        if sg:
            u = props.sign_uv(shop.get('name', '')); lit = sg.get('lit', True); where = sg.get('place', 'beam')
            if sg.get('neon'): at = (W / 2, -.03, gh - .30, W - .9, .62) if where == 'beam' else (W / 2, f - .03, st + 3.2, W - 1.2, .55); props.neon_board(b, *at[:3], min(at[3], sg.get('width', 3.2)), at[4], sg.get('text', shop.get('name', '')), sg.get('font', 'round'), colour(sg['neon']), colour(sg.get('frame'), 'charcoal'), colour(sg['neon_border']) if sg.get('neon_border') else None)
            elif where == 'beam': w = min(W - .9, sg.get('width', 3.2)); h = w * u['aspect']; props.sign_board(b, W / 2, -.03, gh - .30, w, min(h, .62), u, lit, colour(sg.get('frame'), 'charcoal'))
            elif where == 'inner': w = min(W - 1.2, sg.get('width', 2.6)); h = min(.55, w * u['aspect']); props.sign_board(b, W / 2, f - .03, st + 3.2, w, h, u, lit, colour(sg.get('frame'), 'charcoal'))
            if sg.get('blade'):
                v = props.sign_uv(shop.get('name', '') + '|blade'); props.blade_sign(b, sg.get('blade_x', W - .35), gh + .55, v, lit, colour(sg.get('frame'), 'charcoal'))
    def _leaf(self, w, h, glass=False, panels=False):
        """one door leaf standing in local x, facing -y"""
        b = self.b; t = .04
        with b.using(mat='painted timber', tint=self.shut if not self.spec.get('shop', {}).get('door_colour') else colour(self.spec['shop']['door_colour'])):
            for x0, x1, z0, z1 in ((0, .085, 0, h), (w - .085, w, 0, h), (.085, w - .085, 0, .22), (.085, w - .085, h - .1, h), (.085, w - .085, .95, 1.06)): b.box(x0, 0, z0, x1, t, z1, bevel=.005, light='vert')
            for z0, z1 in ((.22, .95), (1.06, h - .1)):
                if glass and z0 > 1: b.quad((.085, .02, z0), (w - .085, .02, z0), (w - .085, .02, z1), (.085, .02, z1), mat='window', tint=room('shop interior', 0, b.rng.random()), grime=.35, streak=.35, light='vert', uvoff=False); b.quad((w - .085, .024, z0), (.085, .024, z0), (.085, .024, z1), (w - .085, .024, z1), mat='window', tint=room('shop interior', 0, b.rng.random()), grime=.35, streak=.35, light='vert', uvoff=False)
                else:
                    b.box(.085, .012, z0, w - .085, .028, z1, bevel=.002, light='vert'); b.box(.13, .004, z0 + .05, w - .13, .036, z1 - .05, bevel=.012, light='vert') if panels or z0 < 1 else None

    # ---- room behind an open front ---------------------------------------------------------
    def interior(self):
        if not self.open_front: return
        b, W, f, st = self.b, self.W, self.ffw, self.step; shop = self.spec.get('shop', {}); zt = self.gh - .28; D = f + .3 + shop.get('room_depth', 6.5); p = .12; r = rng_of(self.spec['id'], 'room')
        wc = colour(shop.get('walls'), 'warm grey'); y0 = f + .3
        with b.using(density=9, grime=.15, streak=0, base=-99):
            b.quad((p, y0 - .3, st), (W - p, y0 - .3, st), (W - p, D, st), (p, D, st), mat=shop.get('floor', 'concrete floor'), tint=(1, 1, 1), density=16)
            b.quad((p, D, zt), (W - p, D, zt), (W - p, y0, zt), (p, y0, zt), mat='smooth plaster', tint=colour(shop.get('ceiling'), 'dark grey'))
            b.quad((p, D, st), (W - p, D, st), (W - p, D, zt), (p, D, zt), mat='plaster', tint=wc)
            b.quad((p, y0, st), (p, D, st), (p, D, zt), (p, y0, zt), mat='plaster', tint=wc); b.quad((W - p, D, st), (W - p, y0, st), (W - p, y0, zt), (W - p, D, zt), mat='plaster', tint=wc)
            b.quad((W - .26, y0, st + 2.9), (.26, y0, st + 2.9), (.26, y0, zt), (W - .26, y0, zt), mat='plaster', tint=wc, light='vert')
        props.bar_room(b, p, W - p, y0, D, st, zt, shop, r)

    # ---- upper storeys ---------------------------------------------------------------------
    def upper(self):
        b, W, S = self.b, self.W, self.st; z = self.gh; pil = S['pilaster']; edge = pil if pil else .32
        wins = self.spec.get('windows', {}); lit = wins.get('lit', [])
        for fl, h in enumerate(self.fh):
            topf = fl == len(self.fh) - 1; n = wins.get('bays', S['bays']); gap = .26 if n == 3 else .5
            ow = min(1.12, (W - 2 * edge - .2 - gap * (n + 1)) / n); tot = n * ow + (n - 1) * gap; x = (W - tot) / 2
            sill = z + (.12 if S['balustrade'] else .85); head = z + h - (.55 if not topf else .62); spring = head
            arch = S['arch']; fan = S['fan']; ops = []
            for i in range(n): ops.append(dict(x0=x + i * (ow + gap), x1=x + i * (ow + gap) + ow, z0=sill, z1=head, arch=arch, depth=.2))
            b.wall(0, W, z, z + h, ops, mat='plaster', tint=self.wall, streak=.55 + .3 * self.wear, reveal_tint=mix(self.wall, self.trim, .5), density=20)
            b.moulding(STRING, 0, W, z=z - .02, returns=False, mat='smooth plaster', tint=self.trim, streak=.4)
            if pil:
                for q in (pil / 2, W - pil / 2): self._pilaster(q, z + .12, z + h, pil, S)
                if n == 3 and S['ornament'] >= .9:
                    for i in range(n - 1): self._pilaster(x + (i + 1) * ow + i * gap + gap / 2, z + .12, z + h, gap * .62, S)
            for i, o in enumerate(ops): self._window(o, fl, i, S, z, h, lit)
            if S['ornament'] > .2: self._ornament(z, h, ops, S, topf)
            z += h
        prof = CORNICES[S['cornice']]
        b.moulding(prof, 0, W, z=z - .02, returns=False, mat='smooth plaster', tint=self.trim, streak=.5); self.zc = z + prof[-1][1] - .02
        if S['cornice'] == 'rich':
            n = max(8, round(W / .32)); b.boxes([((i + .5) * W / n, -.09, z + .185) for i in range(n)], [(.09, .12, .09)], mat='smooth plaster', tint=self.trim, detail=2, bevel=.008)
    def _pilaster(self, x, z0, z1, w, S):
        b = self.b
        with b.using(mat='smooth plaster', tint=self.trim, streak=.45):
            b.box(x - w / 2, -.055, z0, x + w / 2, .0, z1 - .14, bevel=.008, skip='y+ z-', density=26)
            b.box(x - w / 2 - .025, -.085, z0, x + w / 2 + .025, 0, z0 + .22, bevel=.01, skip='y+ z-')
            for dz, e, hh in ((.42, .012, .035), (.34, .02, .04), (.25, .04, .06), (.18, .06, .05)): b.box(x - w / 2 - e, -.055 - e, z1 - dz, x + w / 2 + e, 0, z1 - dz + hh, bevel=.008, skip='y+')
            if S['ornament'] > .8:
                ph = z1 - .6 - (z0 + .34)
                b.box(x - w * .28, -.062, z0 + .34, x + w * .28, -.05, z0 + .34 + ph, bevel=.004, skip='y+', tint=shade(self.wall, 1.03), detail=1)
    def _window(self, o, fl, i, S, z, h, lit):
        b = self.b; r = self.r; x0, x1, z0, z1 = o['x0'], o['x1'], o['z0'], o['z1']; w = x1 - x0; sh = self.spec.get('shutters') or {}; arch = o['arch']
        rise = 0 if arch == 'flat' else (w / 2 if arch == 'semi' else w * .16); fanh = (rise if arch != 'flat' else 0) + (.42 if S['fan'] and arch == 'flat' else (.06 if S['fan'] else 0))
        zs = z1 - fanh if S['fan'] or arch != 'flat' else z1; is_lit = [fl, i] in lit
        state = sh.get('state', {}).get(f'{fl}-{i}') or sh.get('default', 'closed'); fr = self.frame
        # surround
        if S['ornament'] > .2 or arch != 'flat':
            e = .07; ring = opening_outline(dict(o, x0=x0 - e, x1=x1 + e, z1=z1 + e, z0=z0)); inner = opening_outline(o); m = len(ring)
            with b.using(mat='smooth plaster', tint=self.trim, detail=1):
                for k in range(1, m):
                    a, c = ring[k], ring[(k + 1) % m]; p, q = inner[k], inner[(k + 1) % m]
                    if k == m - 1 and abs(a[0] - c[0]) > .01: continue
                    d = -.03; b.quad((p[0], d, p[1]), (a[0], d, a[1]), (c[0], d, c[1]), (q[0], d, q[1]), light='vert', step=.7); b.quad((a[0], d, a[1]), (a[0], 0, a[1]), (c[0], 0, c[1]), (c[0], d, c[1]), light='vert', step=.7); b.quad((q[0], d, q[1]), (q[0], 0.0, q[1]), (p[0], 0.0, p[1]), (p[0], d, p[1]), light='vert', step=.7)
        b.moulding(SILL, x0 - .1, x1 + .1, z=z0 - .06, mat='smooth plaster', tint=self.trim, streak=.3)
        # fanlight
        yf = .1
        if fanh > .1:
            b.box(x0, yf - .03, zs - .03, x1, yf + .05, zs + .035, bevel=.006, mat='painted timber', tint=fr)
            out = opening_outline(dict(x0=x0, x1=x1, z0=zs + .03, z1=z1, arch=arch)); pane = colour(self.spec.get('windows', {}).get('fan_glass'), None) if self.spec.get('windows', {}).get('fan_glass') else None
            b.poly([(p[0], yf + .03, p[1]) for p in out], mat='window', tint=room('upstairs room', 1 if is_lit else 0, .13 * fl + .29 * i % 1), light='vert', uvoff=False, uv=np.array([(p[0], p[1] - z) for p in out]), grime=.3, streak=.35)
            cx = (x0 + x1) / 2
            if arch == 'semi':
                for a in (30, 60, 90, 120, 150):
                    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a)); R = w / 2 - .02; b.tube([(cx + .1 * ca, yf, zs + .04 + .1 * sa), (cx + R * ca, yf, zs + .03 + R * sa * .98)], .011, 5, mat='painted timber', tint=fr, detail=2)
                b.tube([(cx + .1 * math.cos(t), yf, zs + .04 + .1 * math.sin(t)) for t in np.linspace(0, math.pi, 7)], .012, 5, mat='painted timber', tint=fr, detail=2)
            else:
                for k in range(1, 4): xx = x0 + w * k / 4; b.box(xx - .011, yf - .01, zs + .03, xx + .011, yf + .03, z1 - (0 if arch == 'flat' else .02), bevel=.003, mat='painted timber', tint=fr, detail=2)
        # leaves
        hs = zs - .03 - z0
        for side in (0, 1):
            hx = x0 + .015 if side == 0 else x1 - .015; lw = w / 2 - .018
            ang = {'closed': 0, 'ajar': self.r.uniform(14, 34), 'open': self.r.uniform(150, 172), 'half': 0 if side == self.r.integers(2) else self.r.uniform(80, 165)}.get(state, 0)
            y = .035 if ang < 40 else -.03
            m = translate(hx, y, z0 + .02) @ rotate('z', (-ang if side == 0 else ang)) @ (np.eye(4) if side == 0 else np.diag([-1., 1, 1, 1]))
            with b.at(m=m): self._shutter(lw, hs - .03, sh.get('kind', 'louvred'))
        if state != 'closed': self._casement(x0, x1, z0, zs - .03, .15, lit=is_lit, z=z, seed=(fl * .37 + i * .21) % 1)
        else: b.quad((x0, .11, z0), (x1, .11, z0), (x1, .11, zs), (x0, .11, zs), mat='painted timber', tint=shade(self.shut, .22), light='vert')
        if S['balustrade']: self._balustrade(x0, x1, z0, h)
    def _shutter(self, w, h, kind):
        """leaf hinged at x = 0, lying in x, front towards -y"""
        b = self.b; t = .036; c = self.shut; k = 1 + self.r.uniform(-.07, .07); c = shade(c, k); mid = h * .46
        with b.using(mat='painted timber', tint=c, grime=.2 + .5 * self.wear, streak=.2):
            b.boxes([(.0325, 0, h / 2), (w - .0325, 0, h / 2), (w / 2, 0, .05), (w / 2, 0, h - .04), (w / 2, 0, mid)], [(.065, t, h), (.065, t, h), (w - .13, t, .10), (w - .13, t, .08), (w - .13, t, .07)], bevel=.004)
            for z0, z1 in ((.10, mid - .035), (mid + .035, h - .08)):
                if kind == 'panelled' and z0 < .2: b.box(.065, -.008, z0, w - .065, .008, z1, bevel=.002, light='vert'); b.box(.1, -.014, z0 + .04, w - .1, .014, z1 - .04, bevel=.008, light='vert'); continue
                b.quad((.065, .004, z0), (w - .065, .004, z0), (w - .065, .004, z1), (.065, .004, z1), tint=shade(c, .72), light='vert'); b.quad((w - .065, .006, z0), (.065, .006, z0), (.065, .006, z1), (w - .065, .006, z1), tint=shade(c, .72), light='vert')
                self._slats(.065, w - .065, z0, z1, c)
    def _slats(self, x0, x1, z0, z1, c, pitch=.046):
        b = self.b; n = max(2, int((z1 - z0) / pitch)); z = z0 + (np.arange(n) + .5) * (z1 - z0) / n; d = .015; hh = .019
        for yo, sg in ((-d, 1), (d, -1)):          # front and back faces of each slanted slat plus its lower lip
            P = np.stack([np.stack([np.full(n, x0), np.full(n, x1), np.full(n, x1), np.full(n, x0), np.full(n, x0), np.full(n, x1)], 1),
                          np.broadcast_to([yo, yo, yo * .15, yo * .15, yo * .6, yo * .6], (n, 6)),
                          np.stack([z - hh, z - hh, z + hh, z + hh, z - hh - .006, z - hh - .006], 1)], -1)
            nn = unit((0, -sg * hh * 2, .85 * d)); nl = unit((0, sg * .3, -1.)); N = np.broadcast_to(np.array([nn, nn, nn, nn, nl, nl]), (n, 6, 3))
            U = np.stack([P[..., 2] * 1.0, P[..., 0]], -1); T = np.array([[0, 1, 2], [0, 2, 3], [4, 5, 1], [4, 1, 0]]); T = T if sg > 0 else T[:, ::-1]
            F = (T[None] + np.arange(n)[:, None, None] * 6).reshape(-1, 3); jit = np.repeat(self.r.uniform(.93, 1.05, n), 6)
            b.add(P.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), F, tint=np.array(c)[None] * jit[:, None], detail=2)
    def _casement(self, x0, x1, z0, z1, y, lit=False, z=None, seed=None):
        b = self.b; w = x1 - x0; cx = (x0 + x1) / 2; seed = b.rng.random() if seed is None else seed; zz = z if z is not None else z0
        b.quad((x0, y + .03, z0), (x1, y + .03, z0), (x1, y + .03, z1), (x0, y + .03, z1), mat='window', tint=room('upstairs room', 1 if lit else 0, seed), light='vert', step=9, uvoff=False, uv=[(x0, z0 - zz), (x1, z0 - zz), (x1, z1 - zz), (x0, z1 - zz)], grime=.3, streak=.3)
        with b.using(mat='painted timber', tint=self.frame, grime=.2 + .4 * self.wear):
            H = z1 - z0; cz = (z0 + z1) / 2
            b.boxes([(x0 + .025, y, cz), (x1 - .025, y, cz), (cx, y - .005, cz), (cx, y, z0 + .035), (cx, y, z1 - .025)], [(.05, .06, H), (.05, .06, H), (.07, .06, H), (w - .1, .06, .07), (w - .1, .06, .05)], bevel=.005)
            n = max(2, round(H / .62)); b.boxes([(cx, y + .005, z0 + H * k / n) for k in range(1, n)], [(w - .1, .03, .024)], bevel=.003, detail=2)
    def _balustrade(self, x0, x1, z0, h):
        """glazed ceramic balusters or an iron rail across a full-height opening"""
        b = self.b; kind = (self.spec.get('windows') or {}).get('balustrade', 'ceramic'); w = x1 - x0; H = .82
        if kind == 'ceramic':
            with b.using(mat='smooth plaster', tint=self.trim): b.box(x0, -.05, z0 + H - .07, x1, .03, z0 + H, bevel=.012); b.box(x0, -.04, z0 + .02, x1, .02, z0 + .08, bevel=.01)
            n = max(4, round(w / .17)); prof = [(.03, 0), (.045, .02), (.045, .05), (.024, .09), (.036, .18), (.058, .28), (.05, .38), (.028, .5), (.024, .56), (.043, .60), (.043, .64), (.03, .66)]; sc = (H - .15) / .66
            for i in range(n):
                with b.at(x0 + (i + .5) * w / n, -.01, z0 + .08): b.lathe([(rr, zz * sc) for rr, zz in prof], 10, mat='smooth plaster', tint=colour((self.spec.get('windows') or {}).get('baluster_colour'), 'jade'), detail=1)
        elif kind == 'iron':
            with b.using(mat='painted metal', tint=(.12, .13, .12)): b.box(x0, -.03, z0 + H - .03, x1, .005, z0 + H, bevel=.004); b.box(x0, -.02, z0 + .08, x1, -.004, z0 + .1, bevel=.003); n = max(5, round(w / .11)); b.boxes([(x0 + (i + .5) * w / n, -.012, z0 + (H + .1) / 2) for i in range(n)], [(.013, .013, H - .12)], bevel=.002, detail=1)
        else:
            b.box(x0 + .0, -.02, z0, x1, .05, z0 + H - .06, bevel=.01, mat='plaster', tint=self.wall, streak=.4); b.box(x0 + .1, -.035, z0 + .1, x1 - .1, 0, z0 + H - .2, bevel=.012, mat='smooth plaster', tint=self.trim, detail=1); b.box(x0 - .02, -.06, z0 + H - .06, x1 + .02, .06, z0 + H, bevel=.01, mat='smooth plaster', tint=self.trim)
    def _ornament(self, z, h, ops, S, topf):
        b = self.b; o0 = S['ornament']; zf = max(o['z1'] for o in ops) + .11; H = z + h - .16 - zf
        if o0 > .8:
            with b.using(mat='smooth plaster', tint=self.trim, detail=2):
                for o in ops:                          # keystone and a small garland in relief
                    cx = (o['x0'] + o['x1']) / 2; b.boxes([(cx, -.05, o['z1'] + .04)], [(.12, .09, .2)], bevel=.02)
                    if H > .16:
                        t = np.linspace(-1, 1, 11); b.tube([(cx + q * .42, -.022, zf + H * .78 - (1 - q * q) * H * .5) for q in t], [.012 + .022 * (1 - abs(q)) for q in t], 6)
                        for q in (-.42, .42):
                            with b.at(cx + q, 0, zf + H * .78, rx=90): b.lathe([(.001, .035), (.03, .03), (.05, .012), (.055, 0)][::-1], 10)
                        for q in np.linspace(-.3, .3, 5):
                            with b.at(cx + q, 0, zf + H * .78 - (1 - (q / .42) ** 2) * H * .5, rx=90): b.lathe([(.001, .05), (.02, .046), (.034, .03), (.036, 0)][::-1], 8)
        elif H > .2 and o0 >= .3 and not topf:
            with b.using(mat='smooth plaster', tint=self.trim, detail=2):
                x0, x1 = ops[0]['x0'], ops[-1]['x1']; b.box(x0, -.018, zf + H * .2, x1, 0, zf + H * .8, bevel=.008, skip='y+', tint=mix(self.wall, self.trim, .6))

    # ---- roof ------------------------------------------------------------------------------
    def roof(self):
        b, W, D = self.b, self.W, self.D; rf = self.spec.get('roof', {}); z = self.zc; kind = rf.get('type', 'pitched'); zt = self.top
        side = 'worn plaster'; pw = .16; ridge = min(D * .42, 7.0); pitch = math.tan(math.radians(rf.get('pitch', 29))); rise = ridge * pitch
        eave = -.62 if kind == 'pitched' else .0; zr = z + (ridge - eave) * pitch
        if kind == 'parapet':
            ph = rf.get('height', 1.0); steps = rf.get('steps', 1); pc = self.wall
            with b.using(mat='plaster', tint=pc, streak=.8):
                b.box(0, 0, z - .1, W, .2, z + ph, bevel=.02, skip='z-'); b.box(-.0, -.05, z + ph - .0, W, .25, z + ph + .08, bevel=.015, mat='smooth plaster', tint=self.trim)
                for k in range(steps): q = W * (.18 + .13 * k); zz = z + ph + .08 + k * .34; b.box(q, 0, zz, W - q, .2, zz + .34, bevel=.02, skip='z-'); b.box(q - .04, -.05, zz + .34, W - q + .04, .25, zz + .40, bevel=.012, mat='smooth plaster', tint=self.trim)
                if rf.get('year'): props.relief_text(b, rf['year'], W / 2, -.012, z + ph * .5, .34, 'smooth plaster', self.trim)
            y0 = .2; z1 = z + .15
        else: y0 = eave; z1 = z
        with b.using(density=5, mat='roof tiles', tint=mix((1, 1, 1), colour(rf.get('tint'), 'terracotta'), .22), streak=.3):
            f0 = lambda y: z1 + (y - y0) * pitch
            b.quad((0, y0, z1), (W, y0, z1), (W, ridge, f0(ridge)), (0, ridge, f0(ridge))); zr = f0(ridge); back = D
            b.quad((W, back, zr - (back - ridge) * pitch * .8), (0, back, zr - (back - ridge) * pitch * .8), (0, ridge, zr), (W, ridge, zr))
            with b.at(0, ridge, zr - .05): b.add(*_half_pipe(W, .12), light='vert')
        if kind == 'pitched':
            # underside, rafter ends, fascia, rounded tile ends, gutter
            b.quad((0, 0.02, z1 - .06 + .62 * pitch), (W, .02, z1 - .06 + .62 * pitch), (W, y0 + .03, z1 - .07), (0, y0 + .03, z1 - .07), mat='timber boards', tint=shade(self.trim, .8), density=12)
            n = max(6, round(W / .5)); R = rotate('x', math.degrees(math.atan(pitch)))[:3, :3]
            b.boxes([((i + .5) * W / n, y0 / 2 + .02, z1 + .31 * pitch - .12) for i in range(n)], [(.05, .62, .09)], rot=np.repeat(R[None], n, 0), mat='painted timber', tint=shade(self.trim, .7), detail=1)
            b.box(0, y0 - .005, z1 - .16, W, y0 + .02, z1 - .01, bevel=.004, mat='painted timber', tint=self.trim, streak=.5)
            nt = int(W / .19); c = [];
            for i in range(nt):
                with b.at((i + .5) * W / nt, y0 - .045, z1 + .0): b.add(*_tile_end(.085, .30, pitch), light='vert', mat='roof tiles', tint=(1, .93, .86), detail=1)
            g = [(0, y0 - .02, z1 - .10), (W, y0 - .02, z1 - .10)]
            if rf.get('gutter', True):
                b.add(*_gutter(W, .065), light='vert', mat='painted metal', tint=shade(self.trim, .75), detail=1) if False else None
                with b.at(0, y0 - .075, z1 - .10): b.add(*_gutter(W, .06), light='vert', double=True, mat='painted metal', tint=shade(self.trim, .7), detail=1)
        # party walls standing proud of the tiles
        with b.using(mat=side, tint=mix(self.wall, (.82, .8, .76), .7), density=5, streak=.9, grime=.6):
            ty = -.12 if kind == 'pitched' else .2
            for x, s in ((0, -1), (W, 1)):
                zw = self.gh - .28; yf = self.ffw; pts = [(x, yf, 0), (x, D, 0), (x, D, zr - (D - ridge) * pitch * .8 + .3), (x, ridge, zr + .34), (x, ty, f0(ty) + .3), (x, .02, zt - .3), (x, .02, zw), (x, yf, zw)]      # the covered walkway stays open from house to house
                b.poly(pts[::-1] if s < 0 else pts)
                xi = x + (pw / 2 if s < 0 else -pw / 2); q = [(ty, f0(ty) + .3), (ridge, zr + .34), (D, zr - (D - ridge) * pitch * .8 + .3)]
                for (ya, za), (yb, zb) in zip(q, q[1:]):
                    xo = xi + (pw / 2 if s < 0 else -pw / 2)
                    b.quad((x, ya, za), (xo, ya, za), (xo, yb, zb), (x, yb, zb), light='vert', step=1.5) if s < 0 else b.quad((xo, ya, za), (x, ya, za), (x, yb, zb), (xo, yb, zb), light='vert', step=1.5)
                    a, c, d, e = (xo, ya, za), (xo, ya, za - .34), (xo, yb, zb - .34), (xo, yb, zb); b.quad(*((a, c, d, e) if s < 0 else (e, d, c, a)), light='vert', step=1.5)
                b.quad(*[(x, ty, f0(ty) - .25), (x + (pw if s < 0 else 0), ty, f0(ty) - .25), (x + (pw if s < 0 else 0), ty, f0(ty) + .3), (x, ty, f0(ty) + .3)] if s < 0 else [(x - pw, ty, f0(ty) - .25), (x, ty, f0(ty) - .25), (x, ty, f0(ty) + .3), (x - pw, ty, f0(ty) + .3)], light='vert')
            # rear
            zb = zr - (D - ridge) * pitch * .8; b.wall(-W, 0, 0, zb, [dict(x0=-W + W * (k + .5) / 3 - .45, x1=-W + W * (k + .5) / 3 + .45, z0=self.gh + fl * 3.4 + .9, z1=self.gh + fl * 3.4 + 2.2) for fl in range(self.floors - 1) for k in range(3)], y=0, depth=.15) if False else None
            with b.at(W, D, 0, rz=180):
                ops = [dict(x0=W * (k + .5) / 3 - .45, x1=W * (k + .5) / 3 + .45, z0=self.gh + fl * 3.4 + .9, z1=self.gh + fl * 3.4 + 2.2) for fl in range(self.floors - 1) for k in range(3)]; ops = [o for o in ops if o['z1'] < zb - .3]
                b.wall(0, W, 0, max(zb, 1), ops)
                for k, o in enumerate(ops): b.quad((o['x0'], .15, o['z0']), (o['x1'], .15, o['z0']), (o['x1'], .15, o['z1']), (o['x0'], .15, o['z1']), mat='window', tint=room('back office', 1 if (k * 7 + int(W * 100)) % 5 == 0 else 0, (k * .37) % 1), light='vert', step=9, uvoff=False, uv=[(o['x0'], .9), (o['x1'], .9), (o['x1'], 2.2), (o['x0'], 2.2)])
        if rf.get('jack'):
            jy0, jy1, jw = ridge - 1.6, ridge + 1.6, W * .62; x0 = (W - jw) / 2; jz = zr + .55
            with b.using(density=5, mat='plaster', tint=self.wall, streak=.7):
                b.box(x0, jy0, zr - 1.2, x0 + jw, jy1, jz, skip='z- z+'); b.boxes([(x0 + jw * (i + .5) / 4, jy0 - .01, jz - .33) for i in range(4)], [(jw / 5, .04, .36)], mat='painted timber', tint=shade(self.shut, .6))
                b.quad((x0 - .3, jy0 - .4, jz), (x0 + jw + .3, jy0 - .4, jz), (x0 + jw + .3, ridge, jz + .95), (x0 - .3, ridge, jz + .95), mat='roof tiles', tint=(1, 1, 1)); b.quad((x0 + jw + .3, jy1 + .4, jz), (x0 - .3, jy1 + .4, jz), (x0 - .3, ridge, jz + .95), (x0 + jw + .3, ridge, jz + .95), mat='roof tiles', tint=(1, 1, 1))
                for x, s in ((x0, -1), (x0 + jw, 1)): t = [(x, jy0, jz), (x, jy1, jz), (x, ridge, jz + .85)]; b.poly(t[::-1] if s < 0 else t)

    # ---- the side wall at a street corner ----------------------------------------------------
    def flank(self, side):
        """shuttered windows, pipes, aircon units and vents on a side wall that no neighbour covers"""
        b, D, gh = self.b, self.D, self.gh; r = rng_of(self.spec['id'], 'flank ' + side); left = side == 'left'; far = self.far; kind = (self.spec.get('shutters') or {}).get('kind', 'louvred'); kind = 'louvred' if kind == 'none' else kind; ridge = min(D * .42, 7.0)
        # along the wall: t metres from the front; the wall faces local -y
        with b.at(0 if left else self.W, D if left else 0, 0, rz=-90 if left else 90):
            X = lambda t: D - t if left else t; n = max(1, int((min(D, 17) - self.ffw - 1.2) / r.uniform(2.7, 3.6))); T = self.ffw + .9 + (np.arange(n) + .5) * (min(D, 17) - self.ffw - 1.8) / n; z = gh; used = []
            for fl in range(self.floors - 1):
                h = self.fh[fl]; wh = min(1.75, h - 1.35)
                for k, t in enumerate(T):
                    if r.random() < (.24 if fl else .34): used.append((t, z)); continue
                    w = 1.05; x0 = X(t) - w / 2; z0 = z + .78
                    with b.using(mat='smooth plaster', tint=self.trim, streak=.6, grime=.35): b.box(x0 - .14, -.09, z0 - .12, x0 + w + .14, .02, z0 - .01, bevel=.012); b.box(x0 - .1, -.05, z0 + wh + .02, x0 + w + .1, .02, z0 + wh + .16, bevel=.01); b.boxes([(x0 - .05, -.02, z0 + wh / 2), (x0 + w + .05, -.02, z0 + wh / 2)], [(.1, .05, wh + .06)], bevel=.006)
                    b.quad((x0, -.006, z0), (x0 + w, -.006, z0), (x0 + w, -.006, z0 + wh), (x0, -.006, z0 + wh), mat='painted timber', tint=shade(self.shut, .25), light='vert')
                    for q in (0, 1):
                        a = 0 if r.random() < .8 else r.uniform(8, 26); lw = w / 2 - .006
                        if far: b.box(x0 + q * w / 2 + .01, -.05, z0 + .02, x0 + q * w / 2 + lw, -.012, z0 + wh - .02, mat='painted timber', tint=self.shut); continue
                        with b.at(m=translate(x0 + .004 if q == 0 else x0 + w - .004, -.036, z0 + .015) @ rotate('z', -a if q == 0 else a) @ (np.eye(4) if q == 0 else np.diag([-1., 1, 1, 1]))): self._shutter(lw, wh - .03, kind)
                z += h
            zt = self.top; pc = shade(self.trim, .85); t0 = float(r.uniform(ridge + 1.5, min(D - .8, 13)))
            with b.using(mat='painted metal', tint=pc, streak=.5, grime=.4):                                              # drainpipe and a bundle of cables beside it
                b.tube([(X(t0), -.075, zt - .1), (X(t0), -.075, .25), (X(t0), -.16, .12)], .048, 8 if not far else 5); q = np.arange(.7, zt - .4, 1.7); b.boxes([(X(t0), -.045, v) for v in q], [(.14, .1, .035)], bevel=.003, detail=1)
            zc = float(r.uniform(gh - .5, gh - .1)); b.tube([(X(t), -.03, zc - .05 * math.sin(i * 1.9)) for i, t in enumerate(np.linspace(self.ffw + .3, t0 - .12, 8))], .014, 5, mat='plastic', tint=(.12, .12, .12), detail=1)
            # aircon units where a window was left out, each with its white pipe up the wall
            for t, zz in used[:int(r.integers(1, 4))]:
                if not far:
                    props.prop(b, 'exterior_aircon_unit', X(t), -.36, zz + .55, rz=180, tint=(.95, .94, .9)); self._bracket(X(t), zz + .55)
                else: b.box(X(t) - .42, -.38, zz + .55, X(t) + .42, -.06, zz + 1.15, mat='painted metal', tint=(.8, .8, .77))
                b.tube([(X(t) + .3, -.14, zz + .7), (X(t) + .48, -.05, zz + .8), (X(t) + .48, -.05, min(zz + 2.7, zt - .2))], .035, 6, mat='plastic', tint=(.86, .85, .8), detail=0 if far else 1)
            with b.using(mat='painted metal', tint=(.22, .22, .21)): b.boxes([(X(t), -.012, 2.75) for t in T[::2]], [(.46, .03, .3)], detail=1)        # air vents of the shop
    # ---- the back wall along a service lane --------------------------------------------------
    def rear(self):
        """steel back door, meter box, kitchen duct, waste pipes, aircon units and cables, as in the lanes behind the rows"""
        b, W, gh = self.b, self.W, self.gh; r = rng_of(self.spec['id'], 'rear'); rf = self.spec.get('roof', {}); pitch = math.tan(math.radians(rf.get('pitch', 29))); ridge = min(self.D * .42, 7.0); zt = max(gh + 1.2, self.zc + (ridge + .62) * pitch - (self.D - ridge) * pitch * .8 - .25)
        with b.at(W, self.D, 0, rz=180):                                                                                  # the wall faces local -y, x runs 0..W
            flip = r.random() < .5; X = lambda x: W - x if flip else x; c = colour(['charcoal', 'dark green', 'teak', 'pale grey', 'faded teal', 'off white'][int(r.integers(6))], 'charcoal'); dx = X(.95 + r.uniform(0, .4)); dw = .95
            with b.using(mat='painted concrete', tint=(.62, .6, .57), grime=.7): b.box(dx - .75, -.55, 0, dx + .75, 0, .13, bevel=.015, skip='z-')                      # door step
            with b.using(mat='painted metal', tint=c, grime=.55, streak=.5):
                b.box(dx - dw / 2, -.03, .13, dx + dw / 2, .01, 2.2, bevel=.006); b.boxes([(dx, -.036, .62), (dx, -.036, 1.62)], [(dw - .26, .02, .72), (dw - .26, .02, .82)], bevel=.006, detail=1); b.box(dx + dw / 2 - .13, -.09, 1.08, dx + dw / 2 - .09, -.03, 1.24, bevel=.004, tint=(.7, .7, .68), detail=1)
                b.boxes([(dx - dw / 2 - .035, -.03, 1.18), (dx + dw / 2 + .035, -.03, 1.18), (dx, -.03, 2.235)], [(.07, .08, 2.12), (.07, .08, 2.12), (dw + .14, .08, .07)], bevel=.005)
            with b.using(mat='painted metal', tint=(.55, .56, .55), streak=.6, grime=.4): b.box(dx - .75, -.72, 2.42, dx + .75, 0, 2.46, bevel=.004); b.boxes([(dx - .6, -.3, 2.36), (dx + .6, -.3, 2.36)], [(.035, .6, .06)] * 2, detail=1)      # small canopy
            gx = X(W * .62); gw = min(1.25, W * .28)                                                                      # barred kitchen window with an extractor fan
            b.quad((gx - gw / 2, -.004, 1.5), (gx + gw / 2, -.004, 1.5), (gx + gw / 2, -.004, 2.35), (gx - gw / 2, -.004, 2.35), mat='window', tint=room('back office', 1 if r.random() < .45 else 0, float(r.random())), light='vert', step=9, uvoff=False, uv=[(0, 1.5), (gw, 1.5), (gw, 2.35), (0, 2.35)])
            with b.using(mat='painted metal', tint=(.8, .79, .75), streak=.5, grime=.5):
                b.boxes([(gx, -.03, 1.46), (gx, -.03, 2.39), (gx - gw / 2 - .03, -.03, 1.925), (gx + gw / 2 + .03, -.03, 1.925)], [(gw + .16, .09, .08), (gw + .16, .07, .08), (.06, .07, .9), (.06, .07, .9)], bevel=.004); n = int(gw / .13); b.boxes([(gx - gw / 2 + (i + .5) * gw / n, -.05, 1.925) for i in range(n)], [(.016, .016, .88)] * n, detail=1)
            mx = X(.95 + 1.35); b.box(mx - .19, -.17, 1.25, mx + .19, 0, 1.8, bevel=.008, mat='painted metal', tint=(.62, .64, .63), grime=.5)                       # meter box and its conduit
            b.tube([(mx, -.03, 1.8), (mx, -.03, gh + .1), (mx + (.9 if mx < W / 2 else -.9), -.03, gh + .16)], .016, 5, mat='plastic', tint=(.75, .74, .7), detail=1)
            for px, rad, col in ((X(W - .2), .055, (.80, .78, .72)), (X(W - .42), .038, (.62, .6, .56))):                 # waste pipes with their collars
                b.tube([(px, -.085, zt - .15), (px, -.085, .22), (px, -.2, .1)], rad, 8, mat='plastic', tint=col, streak=.6, grime=.5); q = np.arange(.8, zt - .3, 1.8); b.boxes([(px, -.05, v) for v in q], [(rad * 2 + .05, .1, .05)], bevel=.003, mat='plastic', tint=col, detail=1)
            if r.random() < .5:                                                                                           # galvanised kitchen duct up to the roof
                qx = X(W * .62 + gw / 2 + .42); s = .17; b.box(qx - s, -.42, 2.55, qx + s, -.08, zt + .5, bevel=.006, mat='painted metal', tint=(.66, .67, .67), streak=.7, grime=.35); b.boxes([(qx, -.25, v) for v in np.arange(3.3, zt + .3, 1.15)], [(2 * s + .05, .39, .035)], mat='painted metal', tint=(.55, .56, .56), detail=1)
            for k in range(int(r.integers(1, 4))):
                x = X(W * (.2 + .22 * k)); z = 2.75 + (k % 2) * .85 if gh > 3.6 else 2.7
                if abs(x - dx) < 1.0: z = max(z, 2.75)
                props.prop(b, 'exterior_aircon_unit', x, -.36, z, rz=180, tint=(.9, .89, .84)); self._bracket(x, z); b.tube([(x + .3, -.13, z + .15), (x + .47, -.05, z + .3), (x + .47, -.05, min(z + 2.2, zt - .1))], .03, 6, mat='plastic', tint=(.85, .84, .78), detail=1)
            for k in range(3): z = gh - .12 + .05 * k; b.tube([(W * t, -.045 - .012 * k, z - .06 * math.sin(math.pi * t * (2 + k)) * .5) for t in np.linspace(0, 1, 8)], .011, 4, mat='plastic', tint=(.1, .1, .1) if k != 1 else (.7, .69, .64), detail=1)
    # ---- pipes, units, plants --------------------------------------------------------------
    def extras(self):
        b, W, gh = self.b, self.W, self.gh; r = rng_of(self.spec['id'], 'extras'); zt = self.top
        for e in self.spec.get('extras', []):
            k = e if isinstance(e, str) else e['kind']; e = {} if isinstance(e, str) else e
            if k == 'downpipe':
                x = {'left': .09, 'right': W - .09}[e.get('side', 'right')]; y = -.1; c = colour(e.get('colour'), 'off white')
                with b.using(mat='painted metal', tint=c, streak=.4):
                    b.tube([(x, -.66, zt + .22), (x, -.60, zt + .05), (x, y - .02, zt - .28), (x, y, zt - .42), (x, y, gh - .7), (x, y - .06, gh - .9), (x, y - .06, .25)], .042, 10); zz = np.arange(.9, zt - .5, 1.55); b.boxes([(x, y + (-.06 if q < gh - .8 else 0) + .02, q) for q in zz], [(.12, .11, .035)], bevel=.003, detail=1)
            elif k == 'aircon': props.prop(b, 'exterior_aircon_unit', e.get('x', W * .5), -.36, gh + e.get('z', 0.35), rz=180, scale=e.get('scale', 1.0), tint=(.97, .96, .93)); self._bracket(e.get('x', W * .5), gh + e.get('z', .35))
            elif k == 'cables':
                zz = gh + e.get('z', .42); t = np.linspace(0, 1, 9)
                for q in range(e.get('count', 3)): b.tube([(W * a, -.045 - .012 * q, zz + .035 * q - .03 * math.sin(a * math.pi * (2 + q)) * .6) for a in t], .008 + .003 * (q % 2), 5, mat='plastic', tint=(.09, .09, .09) if q % 2 else (.75, .74, .7), detail=2)
            elif k == 'awning': props.awning(b, .15, W - .15, -.02, gh - .62, e.get('reach', 1.9), .75, colour(e.get('colour'), 'bottle green'), colour(e.get('stripe'), e.get('colour', 'bottle green')))
            elif k == 'plants':
                for x in np.linspace(.6, W - .6, e.get('count', 3)): props.prop(b, ['potted_plant_01', 'potted_plant_04', 'calathea_orbifolia_01'][int(r.integers(3))], x + r.uniform(-.1, .1), -.18 if e.get('level') else .62, gh + .12 if e.get('level') else self.step, rz=r.uniform(0, 360), scale=e.get('scale', 1.0))
            elif k == 'wall lamps':
                for x in (.0 + self.cw() / 2 + .0, W - self.cw() / 2): props.wall_lamp(b, x, -.0, gh - 1.25, colour(e.get('colour'), '#ffbe78'))
            elif k == 'festoon': props.festoon(b, (0.1, -.1, gh - .1), (W - .1, -.1, gh - .1), .25, 12)
    def _bracket(self, x, z):
        b = self.b
        with b.using(mat='painted metal', tint=(.35, .34, .32), detail=1): b.boxes([(x - .28, -.3, z - .02), (x + .28, -.3, z - .02), (x - .28, -.02, z - .18), (x + .28, -.02, z - .18)], [(.035, .62, .035), (.035, .62, .035), (.035, .035, .36), (.035, .035, .36)], bevel=.002)

def _half_pipe(W, r, seg=8, step=1.2):
    n = max(1, math.ceil(W / step)); xs = np.linspace(0, W, n + 1); a = np.linspace(math.pi, 0, seg + 1)
    P = np.array([(x, r * math.cos(q), r * math.sin(q)) for x in xs for q in a]); N = np.array([(0, math.cos(q), math.sin(q)) for x in xs for q in a]); U = np.array([(x, q * r) for x in xs for q in a]); F = []
    for i in range(n):
        for j in range(seg): p = i * (seg + 1) + j; F += [[p, p + seg + 1, p + seg + 2], [p, p + seg + 2, p + 1]]
    F = np.array(F); c = np.cross(P[F[0][1]] - P[F[0][0]], P[F[0][2]] - P[F[0][0]]); return P, N, U, (F if np.dot(c, N[F[0][0]]) > 0 else F[:, ::-1])
def _gutter(W, r, seg=7, step=1.0):
    n = max(1, math.ceil(W / step)); xs = np.linspace(0, W, n + 1); a = np.linspace(math.pi, 2 * math.pi, seg + 1)
    P = np.array([(x, r * math.cos(q), r * math.sin(q)) for x in xs for q in a]); N = np.array([(0, math.cos(q), math.sin(q)) for x in xs for q in a]); U = np.array([(x, q * r) for x in xs for q in a]); F = []
    for i in range(n):
        for j in range(seg): p = i * (seg + 1) + j; F += [[p, p + seg + 1, p + seg + 2], [p, p + seg + 2, p + 1]]
    F = np.array(F); c = np.cross(P[F[0][1]] - P[F[0][0]], P[F[0][2]] - P[F[0][0]]); return P, N, U, (F if np.dot(c, N[F[0][0]]) > 0 else F[:, ::-1])
def _tile_end(r, L, pitch, seg=6):
    """rounded cover tile at the eave, open end showing"""
    a = np.linspace(math.pi, 0, seg + 1); P, N, U, F = [], [], [], []
    for k, y in enumerate((0, L)):
        for q in a: P.append((r * math.cos(q), y, y * pitch + r * .75 * math.sin(q))); N.append((math.cos(q), 0, math.sin(q))); U.append((q * r, y))
    for j in range(seg): F += [[j, j + seg + 1, j + seg + 2], [j, j + seg + 2, j + 1]]
    b0 = len(P)
    for k, rr in enumerate((r, r * .72)):
        for q in a: P.append((rr * math.cos(q), 0, rr * .75 * math.sin(q))); N.append((0, -1, 0)); U.append((q * r, rr))
    for j in range(seg): p = b0 + j; F += [[p, p + 1, p + seg + 2], [p, p + seg + 2, p + seg + 1]]
    P, N, F = np.array(P), np.array(N, float), np.array(F); c = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); f = (c * N[F[:, 0]]).sum(1) < 0; F[f] = F[f][:, ::-1]; return P, N, np.array(U), F
