"""Ground height in metres above the river, blended from the points in world/terrain.json. The browser uses the same grid."""
import json, os, functools
import numpy as np
from world import WORLD
@functools.lru_cache(None)
def grid():
    d = json.load(open(os.path.join(WORLD, 'terrain.json'))); p = np.array(d['points'], float); x0, y0, x1, y1 = d['bounds']; c = d['cell']; X, Y = np.meshgrid(np.arange(x0, x1 + c, c), np.arange(y0, y1 + c, c)); D2 = (X[..., None] - p[:, 0]) ** 2 + (Y[..., None] - p[:, 1]) ** 2; w = 1 / (D2 + d.get('soften', 12) ** 2) ** 2; Z = (w * p[:, 2]).sum(-1) / w.sum(-1)
    for q in d.get('level', []):                                             # level ground under large buildings, with a soft edge
        from shapely import points, distance; from shapely.geometry import Polygon
        t = np.clip(1 - distance(points(X, Y), Polygon(q['outline'])) / q.get('margin', 14), 0, 1); t = t * t * (3 - 2 * t); h = q.get('height')
        if 'slope' in q: (ax, ay, ah), (bx, by, bh) = q['slope']; h = ah + (bh - ah) * np.clip(((X - ax) * (bx - ax) + (Y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)     # an even slope from one point to another
        Z = Z * (1 - t) + h * t
    return x0, y0, c, np.round(Z, 3)
def height(x, y):
    x0, y0, c, Z = grid(); u = np.clip((np.asarray(x, float) - x0) / c, 0, Z.shape[1] - 1.001); v = np.clip((np.asarray(y, float) - y0) / c, 0, Z.shape[0] - 1.001); i, j = np.floor(u).astype(int), np.floor(v).astype(int); a, b = u - i, v - j; return (Z[j, i] * (1 - a) + Z[j, i + 1] * a) * (1 - b) + (Z[j + 1, i] * (1 - a) + Z[j + 1, i + 1] * a) * b
