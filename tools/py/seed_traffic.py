"""One-time helper: main roads from the map become lines of distant car lights in city/world/traffic.json"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'city', 'kit'))
from osm import Osm
from shapely.geometry import LineString, box
from world import WORLD
import terrain
L = []; near = box(-1300, -1300, 1500, 1300); seen = set()
for src in ('core', 'skyline'):
    for i, t, pts in Osm(src).lines(lambda t: t.get('highway') in ('motorway', 'trunk', 'primary', 'secondary')):
        g = LineString(pts)
        if i in seen or t.get('tunnel') or not g.intersects(near): continue
        seen.add(i); g = g.intersection(near)
        for q in (g.geoms if hasattr(g, 'geoms') else [g]):
            if q.length < 60: continue
            p = np.array(q.simplify(1.5).coords); up = 9 if t.get('highway') in ('motorway', 'trunk') and t.get('bridge') else 5.2 if t.get('bridge') else 0
            L.append(dict(id=f"{(t.get('name') or 'road').lower().replace(' ', '-')}-{i}", path=[[round(float(x), 1), round(float(y), 1)] for x, y in p], height=round(up if up else float(np.median([terrain.height(*a) for a in p])), 1), speed=18 if up == 9 else 11, one_way=t.get('oneway') == 'yes', lanes=int(t.get('lanes', 2)) if str(t.get('lanes', 2)).isdigit() else 2, length=round(q.length)))
L.sort(key=lambda r: -r['length']); json.dump(dict(about='Car lights seen from a distance. height: metres above the river. speed: metres a second. cars_per_km applies to every lane and is multiplied by "traffic" of the lighting state. Lights within hide_within metres of the walker are not drawn.', cars_per_km=11, hide_within=55, roads=L), open(os.path.join(WORLD, 'traffic.json'), 'w'), indent=1); print(len(L), 'roads', sum(r['length'] for r in L) / 1000, 'km')
