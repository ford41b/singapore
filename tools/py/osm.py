"""Reads the saved OpenStreetMap extracts and gives shapes in local metres.

Local frame: SVY21 (EPSG:3414) minus the origin at the Merlion. x = east, y = north.
"""
import json, os, functools
from pyproj import Transformer
from shapely.geometry import Polygon, LineString, Point, MultiPolygon
from shapely.ops import polygonize, unary_union, linemerge

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'city', 'source', 'osm')
_T = Transformer.from_crs('EPSG:4326', 'EPSG:3414', always_xy=True)
ORIGIN_LONLAT = (103.854500, 1.286830)          # the Merlion statue
OX, OY = _T.transform(*ORIGIN_LONLAT)

def to_local(lon, lat):
    x, y = _T.transform(lon, lat)
    return x - OX, y - OY

class Osm:
    def __init__(self, name):
        d = json.load(open(os.path.join(SRC, name + '.json')))
        self.nodes, self.ways, self.rels = {}, {}, {}
        for e in d['elements']:
            t = e['type']
            if t == 'node':
                old = self.nodes.get(e['id'])
                if old is None or e.get('tags'): self.nodes[e['id']] = e
            elif t == 'way':
                old = self.ways.get(e['id'])
                if old is None or e.get('tags'): self.ways[e['id']] = e
            else: self.rels[e['id']] = e
        self._xy = {}
    def xy(self, nid):
        p = self._xy.get(nid)
        if p is None:
            n = self.nodes[nid]; p = self._xy[nid] = to_local(n['lon'], n['lat'])
        return p
    def way_pts(self, w):
        return [self.xy(n) for n in w['nodes'] if n in self.nodes]
    def way_poly(self, w):
        p = self.way_pts(w)
        if len(p) < 4 or w['nodes'][0] != w['nodes'][-1]: return None
        g = Polygon(p)
        return g if g.is_valid else g.buffer(0)
    def rel_poly(self, r):
        outer, inner = [], []
        for m in r['members']:
            if m['type'] != 'way' or m['ref'] not in self.ways: continue
            pts = self.way_pts(self.ways[m['ref']])
            if len(pts) < 2: continue
            (inner if m.get('role') == 'inner' else outer).append(LineString(pts))
        o = unary_union(list(polygonize(unary_union(outer)))) if outer else None
        if o is None or o.is_empty: return None
        if inner:
            i = unary_union(list(polygonize(unary_union(inner))))
            o = o.difference(i)
        return o
    def areas(self, pred):
        """yields (kind, id, tags, polygon) for closed ways and multipolygons matching pred(tags)"""
        for w in self.ways.values():
            t = w.get('tags') or {}
            if t and pred(t):
                g = self.way_poly(w)
                if g is not None and not g.is_empty: yield 'way', w['id'], t, g
        for r in self.rels.values():
            t = r.get('tags') or {}
            if t and pred(t) and t.get('type') in ('multipolygon', 'building'):
                g = self.rel_poly(r)
                if g is not None and not g.is_empty: yield 'rel', r['id'], t, g
    def lines(self, pred):
        for w in self.ways.values():
            t = w.get('tags') or {}
            if t and pred(t):
                p = self.way_pts(w)
                if len(p) > 1: yield w['id'], t, p
    def points(self, pred):
        for n in self.nodes.values():
            t = n.get('tags') or {}
            if t and pred(t): yield n['id'], t, self.xy(n['id'])
