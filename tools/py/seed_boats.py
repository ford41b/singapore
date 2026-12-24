"""One-time helper: traces a loop up and down the river and writes four bumboats into city/world/districts/water.json"""
import sys, os, heapq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
U = unary_union([Polygon(o['outline'], o.get('holes')).buffer(.6) for d in worldio.districts() for o in worldio.read(d)['objects'] if o['type'] == 'water']); B = U.boundary
c = 6.0; X = np.arange(-660, 300, c); Y = np.arange(-140, 460, c); D = np.array([[B.distance(Point(x, y)) if U.contains(Point(x, y)) else 0 for x in X] for y in Y])
def path(a, b):
    """cheapest way over water that keeps to the middle"""
    ia, ib = [(round((p[1] - Y[0]) / c), round((p[0] - X[0]) / c)) for p in (a, b)]; Q = [(0, ia)]; best = {ia: 0}; prev = {}
    while Q:
        d, p = heapq.heappop(Q)
        if p == ib: break
        if d > best[p]: continue
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                q = (p[0] + dy, p[1] + dx)
                if not (0 <= q[0] < len(Y) and 0 <= q[1] < len(X)) or D[q] < 4: continue
                n = d + np.hypot(dx, dy) * (1 + (22 / D[q]) ** 2)
                if n < best.get(q, 1e18): best[q] = n; prev[q] = p; heapq.heappush(Q, (n, q))
    r = [ib]
    while r[-1] != ia: r.append(prev[r[-1]])
    return [(float(X[i]), float(Y[j])) for j, i in r[::-1]]
l = LineString(path((-612, 268), (190, 60))); q = np.array([l.interpolate(s).coords[0] for s in np.arange(0, l.length, 22)])
for _ in range(3): q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
t = np.gradient(q, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); n = np.column_stack([-t[:, 1], t[:, 0]]); w = np.array([min(8.5, max(3.2, B.distance(Point(p)) - 5)) for p in q])[:, None]; R = np.vstack([q + n * w, q[-1:] + t[-1:] * 9, (q - n * w)[::-1], q[:1] - t[:1] * 9]); R = [[round(float(x), 1), round(float(y), 1)] for x, y in R]
print(len(R), 'points, nearest bank', round(min(B.distance(Point(p)) for p in R), 1), 'm')
W = worldio.read('water'); W['objects'] = [o for o in W['objects'] if o['type'] != 'bumboat']
for i, (h, a, r) in enumerate([('dark brown', 'brick red', 'bottle green'), ('navy', 'cream', 'brick red'), ('dark brown', 'mustard', 'navy'), ('bottle green', 'cream', 'brick red')]):
    k = i * len(R) // 4; W['objects'].append(dict(id=f'water/bumboat-{i + 1}', type='bumboat', description=f'{h} bumboat with a {r} roof, sailing up and down the river', route=R[k:] + R[:k], speed=1.7, colour=h, trim=a, roof=r))
worldio.write('water', W)
