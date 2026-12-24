"""Builds the city: geometry, light and textures. Only what changed since last time is redone.

    build.py [--draft|--final] [--district name] [--state name] [--no-light]"""
import sys, os, json, time, glob, hashlib, argparse, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BAKE_VERSION = 'light 5'      # raise this when bake.py changes the way light looks
import worldio, compile as comp, atlas, export_bin as ex
import walkable as walk
from world import CITY, WORLD, surfaces, load, colour, to_linear
B = os.path.join(CITY, 'build'); LIGHT_RADIUS = 45.0
# draft: quick light for the areas that changed. final: clean light, also for neighbours and for areas still at draft quality
Q = {'draft': dict(spp=8, dir=3, size=1024), 'final': dict(spp=48, dir=16, size=1024), 'rough': dict(spp=3, dir=2, size=1024)}
def sha(*p): return hashlib.sha1('\0'.join(map(str, p)).encode()).hexdigest()[:14]
def save_manifest(man, mine):
    p = os.path.join(B, 'manifest.json'); old = J(p, dict(chunks={}, states={})); ch = {k: (man['chunks'][k] if k in mine or k not in old['chunks'] else old['chunks'][k]) for k in man['chunks']}; save(p, dict(old, **dict(man, chunks=ch, states=dict(old.get('states', {}), **man['states'])))); man['chunks'] = ch
def J(p, d=None): return json.load(open(p)) if os.path.exists(p) else d
def save(p, d): os.makedirs(os.path.dirname(p), exist_ok=True); t = json.dumps(d, indent=1); (None if os.path.exists(p) and open(p).read() == t else open(p, 'w').write(t))
def chunks_of(d):
    """objects grouped by their 'area' (default: one per district); each area is one download"""
    out = {}
    for o in worldio.read(d)['objects']: out.setdefault(d + '/' + ('moving-' + o['id'].split('/')[1] if o.get('route') else o.get('area', 'main')), []).append(o)       # things that move are downloads of their own
    return out
def solid_shape(i, c):
    if c[0] == 'line': _, a, d, w, z, h = c; a, d = np.array(a[:2], float), np.array(d[:2], float); n = (d - a) / max(np.linalg.norm(d - a), 1e-6) * w; r = np.array([n[1], -n[0]]); return dict(id=i, poly=np.round([a - n + r, d + n + r, d + n - r, a - n - r], 2).tolist(), z0=round(z, 2), z1=round(z + h, 2))
    if c[0] == 'poly': return dict(id=i, poly=np.round(np.array(c[1], float)[:, :2], 2).tolist(), z0=round(c[2], 2), z1=round(c[3], 2))
    kind, M, lo, hi = c; q = [M @ np.array([x, y, 0, 1.]) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]; z = float(q[0][2]); return dict(id=i, poly=[[round(float(p[0]), 2), round(float(p[1]), 2)] for p in q], z0=round(z + lo[2], 2), z1=round(z + hi[2], 2))
def rain_exposure(P, tops, N=None):
    """1 where rain can land: compares each point with a height map of everything above it"""
    X0, Y0, cell, H = tops; o = np.zeros(len(P)); K = [(0, 0), (.25, 0), (-.25, 0), (0, .25), (0, -.25), (.5, .5), (-.5, .5), (.5, -.5), (-.5, -.5)]
    for dx, dy in K: i = np.clip(((P[:, 1] + dy - Y0) / cell).astype(int), 0, H.shape[0] - 1); j = np.clip(((P[:, 0] + dx - X0) / cell).astype(int), 0, H.shape[1] - 1); o += H[i, j] <= P[:, 2] + .07
    return (o / len(K)).astype(np.float32)
def height_map(gs, lo, hi, cell=.1):
    cell = max(cell, float(max(hi[0] - lo[0], hi[1] - lo[1])) / 2400)
    import bpy, bscene; s = bscene.reset(); s.render.engine = 'CYCLES'; s.cycles.samples = 1; s.cycles.use_denoising = False; m = bscene.material()
    for i, g in enumerate(gs): bscene.mesh(f'h{i}', g['P'], g['F'], None, np.ones((len(g['P']), 3)) * .5, np.zeros((len(g['P']), 3)), mat=m)
    W, H = [int(np.ceil((hi[k] - lo[k]) / cell)) for k in (0, 1)]; W, H = max(W, 4), max(H, 4); c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.ortho_scale = max(W, H) * cell; c.clip_end = 2000; o = bpy.data.objects.new('c', c); s.collection.objects.link(o); o.location = (lo[0] + W * cell / 2, lo[1] + H * cell / 2, 900); s.camera = o; s.render.resolution_x, s.render.resolution_y = W, H; s.view_layers[0].use_pass_z = True
    p = os.path.join(B, 'cache', 'top.exr'); s.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'; s.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'; s.render.image_settings.color_depth = '32'; s.render.filepath = p; bpy.ops.render.render(write_still=True)
    sys.path += glob.glob(os.path.join(bpy.utils.resource_path('LOCAL'), 'python/lib/python3*/site-packages')) + glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(bpy.utils.script_paths()[0]))), '*/python/lib/python3*/site-packages')); import OpenImageIO as oiio  # ships inside bpy
    i = oiio.ImageInput.open(p); a = None
    while True:
        n = i.spec().channelnames; z = [k for k, q in enumerate(n) if q.endswith('.Z') or q.endswith('Depth.V') or q == 'Z' or q.endswith('Depth.Z')]
        if z: a = i.read_image(format='float')[..., z[0]]; break
        if not i.seek_subimage(i.current_subimage() + 1, 0): break
    if a is None: raise RuntimeError('no depth pass')
    return (lo[0], lo[1], cell, (900 - a)[::-1])
def texel_positions(g, sh):
    """world position of every lightmap texel (raster of the charts), nan where empty"""
    W, H = sh['w'], sh['h']; F = g['F'][g['C'][g['F'][:, 0]] >= 0]; out = np.full((H, W, 3), np.nan, np.float32)
    for f in F:
        u = g['LUV'][f] * [W, H]; p = g['P'][f]; a, b = np.maximum(np.floor(u.min(0)).astype(int) - 1, 0), np.minimum(np.ceil(u.max(0)).astype(int) + 1, [W, H]); X, Y = np.meshgrid(np.arange(a[0], b[0]) + .5, np.arange(a[1], b[1]) + .5); d = (u[1, 1] - u[2, 1]) * (u[0, 0] - u[2, 0]) + (u[2, 0] - u[1, 0]) * (u[0, 1] - u[2, 1])
        if abs(d) < 1e-9: continue
        l0 = ((u[1, 1] - u[2, 1]) * (X - u[2, 0]) + (u[2, 0] - u[1, 0]) * (Y - u[2, 1])) / d; l1 = ((u[2, 1] - u[0, 1]) * (X - u[2, 0]) + (u[0, 0] - u[2, 0]) * (Y - u[2, 1])) / d; l2 = 1 - l0 - l1; e = -.6 / max(1, np.sqrt(abs(d))); m = (l0 >= e) & (l1 >= e) & (l2 >= e); q = l0[..., None] * p[0] + l1[..., None] * p[1] + l2[..., None] * p[2]; v = out[a[1]:b[1], a[0]:b[0]]; v[m] = q[m]
    return out
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--draft', action='store_true'); ap.add_argument('--final', action='store_true'); ap.add_argument('--district'); ap.add_argument('--area'); ap.add_argument('--only', nargs='+', help='areas to build, such as boat-quay/south boat-quay/north'); ap.add_argument('--state', action='append'); ap.add_argument('--no-light', action='store_true'); ap.add_argument('--spp', type=int); a = ap.parse_args(); q = q0 = dict(Q['final' if a.final else 'draft']); t0 = time.time(); later = []
    if a.spp: q['spp'] = a.spp; q['dir'] = max(3, a.spp // 3)
    import schema; problems = schema.check()
    if problems: print('\n'.join(problems)); print(f'\n{len(problems)} mistake(s) in the world files. Nothing was built.'); sys.exit(1)
    import signs; signs.main(); man = J(os.path.join(B, 'manifest.json'), dict(chunks={}, states={})); G, info = {}, {}; geo_hash = {}; light_hash = {}
    for d in worldio.districts():
        for cid, obs in chunks_of(d).items():
            rs = comp.build_all(obs); h = sha(*[r['hash'] for r in rs], q['size'], open(atlas.__file__).read(), open(ex.__file__).read()); g = comp.join(rs)
            if g['P'] is None: continue
            G[cid] = g; geo_hash[cid] = h; light_hash[cid] = sha(*[r['light_key'] for r in rs]); info[cid] = dict(lo=g['P'].min(0), hi=g['P'].max(0), colliders=[solid_shape(r['id'], c) for r in rs for c in r['colliders']], walkable=[w for o in obs for w in walk.areas_of(o)], eaves=[q for o in obs for q in eaves_of(o)], route=obs[0].get('route'), speed=obs[0].get('speed', 1.6))
    for k in [k for k in man['chunks'] if k not in G]: del man['chunks'][k]
    states = a.state or [s for s in ('blue-hour', 'afternoon', 'night') if os.path.exists(os.path.join(WORLD, 'lighting', s + '.json'))]
    from bscene import light_state, average_albedo; average_albedo()
    for cid, g in G.items():
        if (a.district and not cid.startswith(a.district + '/')) or (a.area and not cid.endswith('/' + a.area)) or (a.only and cid not in a.only): continue
        c = man['chunks'].setdefault(cid, {}); size = c['size'] = max(q['size'], c.get('size', 0)); f = 'chunks/' + cid.replace('/', '.'); sh = atlas.layout(g, size); lo, hi = info[cid]['lo'] - LIGHT_RADIUS, info[cid]['hi'] + LIGHT_RADIUS; far = lambda k: always(k); near = [k for k in G if k != cid and not moving(k) and not moving(cid) and (far(k) or not far(cid)) and (info[k]['lo'][:2] < hi[:2]).all() and (info[k]['hi'][:2] > lo[:2]).all()]
        geo = os.path.join(B, f + '.geo.gz'); near_geo = os.path.join(B, f + '.close.geo.gz'); perm, meta = ex.geometry(geo + '.new', ex.part(g, False), dict(id=cid, sheet=[sh['w'], sh['h']])); g2 = ex.part(g, True); perm2, meta2 = ex.geometry(near_geo + '.new', g2, dict(id=cid)) if len(g2['F']) else (None, None); c.pop('close', None); meta2 and c.update(close=dict(file=f + '.close.geo.gz', bytes=meta2['bytes'], tris=meta2['tris'])); c.update(meta, always=far(cid) or moving(cid), **({'route': info[cid]['route'], 'speed': info[cid]['speed']} if moving(cid) else {}), colliders=info[cid]['colliders'], walkable=info[cid]['walkable'], eaves=info[cid]['eaves'], file=f + '.geo.gz', geometry=geo_hash[cid], sheet=[sh['w'], sh['h']], light=c.get('light', {})); print(cid, f"{meta['tris']} + {meta2['tris'] if meta2 else 0} close-up tris, {meta['bytes'] / 1e6:.1f} MB, sheet {sh}", flush=True)
        put = lambda: [os.replace(q + '.new', q) for q in (geo, near_geo) if os.path.exists(q + '.new')]      # new shape and new light appear together
        shape = sha(g['F'].tobytes(), g['LUV'].tobytes(), g['D'].tobytes(), g['M'].tobytes(), len(g['P'])); fits = c.get('shape') == shape; q = dict(Q['rough']) if a.no_light else q0
        if a.no_light and fits: put(); continue
        if a.no_light and c['light']: print('  the shape changed, so it gets a quick rough light')
        tops = None
        for st in states:
            S = light_state(st); own = sha(light_hash[cid], json.dumps({k: S.get(k) for k in ('sky', 'sun', 'glow', 'office_lit', 'wetness')}, sort_keys=True), size, BAKE_VERSION, json.dumps({k: [round(x, 3) for x in v] for k, v in average_albedo().items()})); lh = sha(own, *[light_hash[k] for k in sorted(near)]); had = c['light'].get(st, {}); ok = fits and os.path.exists(os.path.join(B, had.get('map', '?')))
            if ok and had.get('hash') == lh and not (a.final and had.get('quality') != 'final'): print(' ', st, 'unchanged'); put(); continue
            if ok and had.get('own') == own and not a.final: later.append(f'{cid} ({st})'); put(); continue
            import bake
            if tops is None: tops = height_map([g] + [G[k] for k in near], info[cid]['lo'], info[cid]['hi']); tp = texel_positions(g, sh); ok = ~np.isnan(tp[..., 0]); rt = np.zeros(ok.shape, np.float32); rt[ok] = rain_exposure(tp[ok], tops); rv = rain_exposure(g['P'], tops); ok.any() or ok.__setitem__(slice(None), False)
            r = bake.bake(g, sh, S, [G[k] for k in near], q['spp'], q['dir']); p = f'light/{st}/' + cid.replace('/', '.'); ex.ktx_hdr(r['map'], os.path.join(B, p + '.map.ktx2')); ex.ktx_ldr(np.dstack([r['map_dir'], bake.fill(rt, ok)]), os.path.join(B, p + '.dir.ktx2')); ex.vertex_light(os.path.join(B, p + '.light.gz'), perm, r, rv); perm2 is not None and ex.vertex_light(os.path.join(B, p + '.close.light.gz'), perm2, r, rv)
            c['light'][st] = dict(hash=lh, own=own, quality='final' if a.final else 'draft', map=p + '.map.ktx2', dir=p + '.dir.ktx2', vert=p + '.light.gz', **({'close': p + '.close.light.gz'} if perm2 is not None else {})); put(); c['shape'] = shape; save_manifest(man, {cid}); print(' ', st, 'done', round(time.time() - t0), 's', flush=True)
    from textures import layers; man['textures'] = [t.replace(':', '_') for t in layers()]; man['rooms'] = [dict({k: v for k, v in r.items()}, name=n) for n, r in load('materials/rooms.json')['rooms'].items()]
    man['probes'] = J(os.path.join(B, 'probes/layout.json'), dict(list=[], grid=None)); man['terrain'] = terrain_table(); man['sounds'] = sound_table(); man['viewpoints'] = J(os.path.join(WORLD, 'viewpoints.json'), {}).get('viewpoints', []); man['traffic'] = J(os.path.join(WORLD, 'traffic.json'))
    man['surfaces'] = surface_table(); man['districts'] = {d: {k: v for k, v in worldio.read(d).items() if k != 'objects'} for d in worldio.districts()}
    for st in states: man['states'][st] = state_table(light_state(st))
    save_manifest(man, set()); later and print('Light from the change has not reached these neighbours yet (npm run world:build -- --final does that):\n  ' + '\n  '.join(later)); print('built in', round(time.time() - t0), 's')
def sound_table():
    """where water laps (banks, every 12 m) and where insects sing (trees, thinned out)"""
    import terrain; W, T = [], []
    for d in worldio.districts():
        for o in worldio.read(d)['objects']:
            if o['type'] == 'water':
                from shapely.geometry import LineString; l = LineString([*o['outline'], o['outline'][0]]); W += [[round(c) for c in l.interpolate(s).coords[0]] for s in np.arange(0, l.length, 12)]
            if o['type'] == 'tree' and all(abs(o['at'][0] - q[0]) + abs(o['at'][1] - q[1]) > 14 for q in T): T.append([round(v) for v in o['at'][:2]])
    return dict(water=W, insects=T)
def eaves_of(o):
    if o['type'] != 'shophouse': return []
    import terrain; a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([d[1], -d[0]]) * .62; c = comp.build_object(o)['colliders']; z = next((float(q[1][2, 3]) for q in c if q[0] == 'box'), 2.0); top = max((q[3][2] for q in c if q[0] == 'box'), default=9); return [[round(float(v), 2) for v in (*(a + n), *(b + n), z + top - .25, z)]]
def moving(cid): return cid.split('/')[1].startswith('moving-')
def always(cid):
    """areas that stay loaded wherever you are: a whole district with "always": true, or the areas it lists in "always_areas" """
    d, a = cid.split('/'); D = worldio.read(d); return bool(D.get('always')) or a in D.get('always_areas', [])
def terrain_table():
    import terrain, base64; x0, y0, c, Z = terrain.grid(); return dict(x=x0, y=y0, cell=c, w=Z.shape[1], h=Z.shape[0], data=base64.b64encode(np.round(Z * 100).astype(np.int16).tobytes()).decode())
def surface_table():
    from textures import layers; L = layers(); return [dict(name=k, layer=L[s['texture']], tile=s['tile'], paint=int(bool(s.get('paint'))), rough=s['roughness'], bump=s['bump'], bright=s.get('brightness', 1), metal=s.get('metal', 0), grime=s['grime'], streaks=s['streaks'], variation=s['variation'], wet=s['wet'], ground=int(bool(s.get('ground'))), atlas=int(bool(s.get('atlas'))), glow=s.get('glow'), leaf=int(bool(s.get('leaf')))) for k, s in surfaces().items()]
def probe_table(S):
    """probe 0 is the sky; the rest come from the last run of tools/probes.mjs"""
    import probes; f = f"probes/{S['id']}.sky.ktx2"; os.makedirs(os.path.join(B, 'probes'), exist_ok=True); m = probes.sky_probe(S, os.path.join(B, f)); local = J(os.path.join(B, 'probes', S['id'] + '.json'), dict(files=[], light=[])); return dict(probes=[f] + local['files'], probe_light=[m] + local['light'])
def state_table(S):
    import sky, bake; p = f"sky/{S['id']}.ktx2"; key = os.path.basename(sky.prepare(S)); mark = os.path.join(B, 'sky', S['id'] + '.key'); a = None
    if not os.path.exists(os.path.join(B, p)) or not os.path.exists(mark) or open(mark).read() != key: a = sky.load_array(S); ex.ktx_hdr(a[:a.shape[0] * 9 // 16], os.path.join(B, p)); open(mark, 'w').write(key)
    return dict({k: v for k, v in S.items() if k != 'about'}, sky_file=p, sky_cover=.5625, **probe_table(S))
if __name__ == '__main__': main()
