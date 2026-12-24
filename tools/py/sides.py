"""Which side and back walls of shophouses can be seen because nothing stands against them. Used by world:check to suggest "open_side" and "back"."""
import numpy as np
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from shapely import STRtree
import walkable as walk
def exposed(obs, foot, building):
    """{id: {open_side: left|right|both, back: lane}} for all shophouses, from the shapes around them"""
    H = [o for o in obs if o['type'] == 'shophouse']; O = [(o['id'], foot(o)) for o in obs if o['type'] in building]; T = STRtree([g for _, g in O]); W = [p for o in obs if o['type'] != 'shophouse' for p in map(_shape, walk.areas_of(o)) if p is not None]; WT = STRtree(W); out = {}
    def built(i, p): p = Point(p); return any(O[k][0] != i and O[k][1].contains(p) for k in T.query(p))
    def walked(p): p = Point(p); return any(W[k].contains(p) for k in WT.query(p))
    for o in H:
        a, c = (np.array(q[:2], float) for q in o['front']); u = (c - a) / np.linalg.norm(c - a); n = np.array([-u[1], u[0]]); D = o['depth']; i = o['id']; r = {}
        s = [k for k, p, e in (('left', a, -.9), ('right', c, .9)) if not any(built(i, p + u * e + n * t) for t in (3.2, min(6.5, D * .6), min(10, D * .85)))]
        if s: r['open_side'] = 'both' if len(s) == 2 else s[0]
        if o.get('detail') != 'far':
            for t in (1.2, 2.5, 4, 6):
                q = (a + c) / 2 + n * (D + t)
                if built(i, q): break
                if walked(q): r['back'] = 'lane'; break
        out[i] = r
    return out
def _shape(q): return Polygon(q['poly'], q.get('holes')).buffer(0) if len(q['poly']) > 2 else None
def bare(obs, foot, building):
    """houses with a visible wall that is still blank: [(object, {property: value to set})]"""
    X = exposed(obs, foot, building); out = []
    for o in obs:
        if o['type'] != 'shophouse': continue
        x = X[o['id']]; need = {}; has = {'both': {'left', 'right'}, None: set()}.get(o.get('open_side'), {o.get('open_side')}); want = {'both': {'left', 'right'}, None: set()}.get(x.get('open_side'), {x.get('open_side')})
        if want - has: need['open_side'] = 'both' if len(want | has) == 2 else next(iter(want))
        if x.get('back') and 'back' not in o: need['back'] = 'lane'
        if need: out.append((o, need))
    return out
