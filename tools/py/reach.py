"""Walks the whole city in thought: every spot a person can stand on, linked to its neighbours by steps of at most 45 cm, with everything solid in the way. The same rules as viewer/walk.js."""
import math, os, sys, numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../city/kit')]
from shapely import contains_xy, prepare
from shapely.geometry import Polygon
import terrain, walkable as walk
CELL, STEP, BODY, RADIUS, LAYERS = .4, .45, 1.7, .27, 4
class Reach:
    def __init__(self, floors, solids):
        P = [walk.shape(w) for w in floors]; P = [(g, w) for g, w in zip(P, floors) if not g.is_empty]; b = np.array([g.bounds for g, _ in P]); self.x0, self.y0 = b[:, 0].min() - 2, b[:, 1].min() - 2; self.w = int((b[:, 2].max() + 2 - self.x0) / CELL) + 1; self.h = int((b[:, 3].max() + 2 - self.y0) / CELL) + 1; self.Z = np.full((LAYERS, self.h, self.w), np.nan, np.float32)
        for g, w in P:
            q = self.window(g)
            if q is None: continue
            s, X, Y, m = q; z = (w['z'] + (w['slope'][0] * (X - w['slope'][2]) + w['slope'][1] * (Y - w['slope'][3]) if w.get('slope') else 0) + 0 * X) if 'z' in w else terrain.height(X, Y) + w.get('raised', 0); left = m.copy()
            for l in range(LAYERS):
                L = self.Z[l][s]; same = left & (np.abs(L - z) < .25); L[same] = np.maximum(L[same], z[same]); left &= ~same
            for l in range(LAYERS): L = self.Z[l][s]; free = left & np.isnan(L); L[free] = z[free]; left &= ~free
        for c in solids:
            q = self.window(Polygon(c['poly']).buffer(RADIUS))
            if q is None: continue
            s, X, Y, m = q
            for l in range(LAYERS): L = self.Z[l][s]; L[m & (L + BODY >= c['z0']) & (L + .35 <= c['z1'])] = np.nan
        self.link()
    def window(self, g):
        x0, y0, x1, y1 = g.bounds; i0, i1 = max(0, math.floor((x0 - self.x0) / CELL)), min(self.w, math.ceil((x1 - self.x0) / CELL) + 1); j0, j1 = max(0, math.floor((y0 - self.y0) / CELL)), min(self.h, math.ceil((y1 - self.y0) / CELL) + 1)
        if i0 >= i1 or j0 >= j1: return None
        X, Y = np.meshgrid(self.x0 + (np.arange(i0, i1) + .5) * CELL, self.y0 + (np.arange(j0, j1) + .5) * CELL); prepare(g); return (slice(j0, j1), slice(i0, i1)), X, Y, contains_xy(g, X, Y)
    def link(self):
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
        n = self.h * self.w; ids = np.arange(n).reshape(self.h, self.w); A, B = [], []
        for dj, di in ((0, 1), (1, 0), (1, 1), (1, -1)):
            a = (slice(0, self.h - dj), slice(max(0, -di), self.w - max(0, di))); b = (slice(dj, self.h), slice(max(0, di), self.w + min(0, di)))
            for l in range(LAYERS):
                for k in range(LAYERS): m = np.abs(self.Z[l][a] - self.Z[k][b]) <= STEP; A.append(ids[a][m] + l * n); B.append(ids[b][m] + k * n)
        A, B = np.concatenate(A), np.concatenate(B); u, inv = np.unique(np.concatenate([A, B]), return_inverse=True); c, lab = connected_components(coo_matrix((np.ones(len(A), bool), (inv[:len(A)], inv[len(A):])), shape=(len(u), len(u))), directed=False); self.label = np.full((LAYERS, self.h, self.w), -1, np.int32); self.label.reshape(-1)[u] = lab; self.size = np.bincount(lab) * CELL * CELL
    def at(self, x, y, r=1.0):
        """number of the connected region nearest to a spot, or None"""
        i, j = (x - self.x0) / CELL - .5, (y - self.y0) / CELL - .5; k = int(r / CELL) + 1; best = None
        for b in range(max(0, round(j) - k), min(self.h, round(j) + k + 1)):
            for a in range(max(0, round(i) - k), min(self.w, round(i) + k + 1)):
                d = math.hypot(a - i, b - j) * CELL
                for l in range(LAYERS):
                    if self.label[l, b, a] >= 0 and d <= r and (best is None or (d, -self.Z[l, b, a]) < best[0]): best = ((d, -self.Z[l, b, a]), int(self.label[l, b, a]))
        return best and best[1]
    def nearest(self, x, y, r=40):
        """the closest spot where a person can stand, or None"""
        l, j, i = np.nonzero(self.label >= 0); d = np.hypot(self.x0 + (i + .5) * CELL - x, self.y0 + (j + .5) * CELL - y); k = int(np.argmin(d)) if len(d) else -1
        return None if k < 0 or d[k] > r else [round(float(self.x0 + (i[k] + .5) * CELL), 1), round(float(self.y0 + (j[k] + .5) * CELL), 1)]
    def regions(self, least=20):
        """connected regions, largest first: number, square metres, one spot inside"""
        out = []
        for k in np.argsort(-self.size):
            if self.size[k] < least: break
            l, j, i = np.argwhere(self.label == k)[0]; J, I = np.nonzero((self.label == k).any(0)); m = len(J) // 2; out.append((int(k), round(float(self.size[k])), (round(self.x0 + (I[m] + .5) * CELL, 1), round(self.y0 + (J[m] + .5) * CELL, 1))))
        return out
def of_city(objects):
    import build, compile as comp
    comp.build_all(objects); return Reach([w for o in objects for w in walk.areas_of(o)] + walk.edges(objects), [build.solid_shape(o['id'], c) for o in objects for c in comp.build_object(o)['colliders']])
if __name__ == '__main__':
    import worldio, time; t = time.time(); D = {d: worldio.read(d) for d in worldio.districts()}; R = of_city([o for d in D for o in D[d]['objects'] if not o.get('hidden')]); print(R.Z.shape, round(time.time() - t), 's')
    for d in D: print(d, [(p['id'], R.at(*p['at'][:2])) for p in D[d].get('places', [])])
    for q in R.regions()[:30]: print(*q)
