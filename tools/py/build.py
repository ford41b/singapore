"""Builds the city: geometry, light and textures. Only what changed since last time is redone.

    build.py [--draft|--final] [--district name] [--state name] [--no-light]"""
import contextlib, functools, sys, os, json, time, glob, hashlib, argparse, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BAKE_VERSION = 'light 9'      # raise this when bake.py changes the way light looks
def version(state): return BAKE_VERSION + ('' if state['sky']['lux'] > 2000 else ', windows 2')          # windows shine in their room's colour; by day that light does not count
import worldio, compile as comp, atlas, export_bin as ex
import walkable as walk
from world import CITY, WORLD, surfaces, load, colour, to_linear
B = os.path.join(CITY, 'build'); LIGHT_RADIUS = 45.0; FORMAT = 1      # raise FORMAT when the shape files are written in another way
# draft: quick light for the areas that changed. final: clean light, also for neighbours and for areas still at draft quality
Q = {'draft': dict(spp=8, dir=0, size=1024), 'final': dict(spp=48, dir=16, size=1024), 'rough': dict(spp=3, dir=0, size=1024)}
def sha(*p): return hashlib.sha1('\0'.join(map(str, p)).encode()).hexdigest()[:14]
@contextlib.contextmanager
def only_one():
    """two builds may run side by side, for example on different districts: they take turns when they write the shared files"""
    os.makedirs(os.path.join(B, 'cache'), exist_ok=True)
    with open(os.path.join(B, 'cache/lock'), 'w') as f:
        try: import fcntl; fcntl.flock(f, fcntl.LOCK_EX)
        except ImportError: pass
        yield
def save_manifest(man, mine, alive, done=True):
    """mine: {area: lighting states made by this build}. Everything else is taken from the file as it is now, because another build may have added areas or light meanwhile.
    alive: areas that exist in the world. done=False: in the middle of a long build only the finished area is written, so settings changed meanwhile are not rolled back"""
    with only_one():
        p = os.path.join(B, 'manifest.json'); old = J(p, dict(chunks={}, states={})); ch = {k: v for k, v in old['chunks'].items() if k in alive}
        for k, states in mine.items():
            new, was = man['chunks'][k], ch.get(k, {}); others = {s: l for s, l in was.get('light', {}).items() if s not in states} if was.get('shape') == new.get('shape') else {}; ch[k] = dict(new, light={**new.get('light', {}), **others})
        save(p, dict(old, chunks=ch) if not done else dict(old, **dict(man, chunks=ch, states=dict(old.get('states', {}), **man['states']))))
def J(p, d=None): return json.load(open(p)) if os.path.exists(p) else d
def save(p, d): os.makedirs(os.path.dirname(p), exist_ok=True); t = json.dumps(d, indent=1); t = t if len(t) < 1e6 else json.dumps(d, separators=(',', ':')); (None if os.path.exists(p) and open(p).read() == t else (open(p + f'.{os.getpid()}.new', 'w').write(t), os.replace(p + f'.{os.getpid()}.new', p)))
def chunks_of(d):
    """objects grouped by their 'area' (default: one per district); each area is one download"""
    out = {}
    for o in worldio.shown(d): out.setdefault(d + '/' + ('moving-' + o['id'].split('/')[1] if o.get('route') else o.get('area', 'main')), []).append(o)       # things that move are downloads of their own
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
def chunk_file(cid): return 'chunks/' + cid.replace('/', '.')
def main():
    ap = argparse.ArgumentParser(description='Builds the city. Only what changed since last time is redone.')
    ap.add_argument('--draft', action='store_true', help='quick light, only for areas that changed (default)'); ap.add_argument('--final', action='store_true', help='clean light, also for the neighbours of what changed'); ap.add_argument('--no-light', action='store_true', help='shapes and colours only')
    ap.add_argument('--district'); ap.add_argument('--area'); ap.add_argument('--only', nargs='+', help='areas to build, such as boat-quay/south boat-quay/north'); ap.add_argument('--state', action='append', help='lighting state; can be given more than once'); ap.add_argument('--spp', type=int, help='light samples')
    ap.add_argument('--keep-light', action='store_true', help='call the light of unchanged areas good although something next to them changed a little')
    ap.add_argument('--list', action='store_true', help='only say which areas would get a new shape or new light')
    a = ap.parse_args(); t0 = time.time(); q0 = dict(Q['final' if a.final else 'draft'])
    if a.spp: q0['spp'] = a.spp; q0['dir'] = max(3, a.spp // 3)
    import schema; problems = schema.check()
    if problems: print('\n'.join(problems)); print(f'\n{len(problems)} mistake(s) in the world files. Nothing was built.'); sys.exit(1)
    import signs, textures
    with only_one(): signs.main(); textures.main((512, 1024))
    man = J(os.path.join(B, 'manifest.json'), dict(chunks={}, states={})); C = man['chunks']; where = J(os.path.join(B, 'objects.json'), {})
    save(os.path.join(B, 'surface-order.json'), list(surfaces()))
    areas = {cid: obs for d in worldio.districts() for cid, obs in chunks_of(d).items()}; code = sha(FORMAT, open(atlas.__file__).read(), open(ex.__file__).read()); defs = {cid: sha(code, *[comp.object_hash(o) for o in obs]) for cid, obs in areas.items()}
    for k in [k for k in C if k not in areas]: del C[k]
    where = {k: v for k, v in where.items() if v[0] in areas}; states = a.state or [s for s in ('blue-hour', 'afternoon', 'night') if os.path.exists(os.path.join(WORLD, 'lighting', s + '.json'))]
    # An area whose text did not change is not touched, whatever computer it was built on. Shapes are only made when they are needed.
    made = {}; same = lambda cid: C.get(cid, {}).get('defs') == defs[cid] and os.path.exists(os.path.join(B, chunk_file(cid) + '.geo.gz'))
    def shape_of(cid):
        if cid not in made:
            rs = comp.build_all(areas[cid]); made[cid] = (comp.join(rs), rs)
            for k in list(made)[:-14]: del made[k]
        return made[cid]
    def facts(cid):
        """(low corner, high corner, light key) or None for an area without anything to see"""
        c = C.get(cid, {})
        if same(cid) and 'light_key' in c and 'uses' in c: return np.array(c['lo']), np.array(c['hi']), c['light_key'], c['uses']
        if defs[cid] in seen: f = seen[defs[cid]]; return f and (np.array(f[0]), np.array(f[1]), f[2], f[3])
        g, rs = shape_of(cid); f = None if g['P'] is None else ([round(float(v), 2) for v in g['P'].min(0)], [round(float(v), 2) for v in g['P'].max(0)], sha(*[r['light_key'] for r in rs]), sorted(int(i) for i in np.unique(g['M']))); seen[defs[cid]] = f
        return f and (np.array(f[0]), np.array(f[1]), f[2], f[3])
    book = os.path.join(B, 'cache/facts.json'); seen = J(book, {}); known = len(seen)                # measurements of shapes that were made before
    fresh = [cid for cid in areas if not (same(cid) and 'light_key' in C[cid] and 'uses' in C[cid]) and defs[cid] not in seen]
    if len(fresh) > 5: print(f'measuring {len(fresh)} areas anew: the generators in city/kit changed since they were built. This happens once and takes a few minutes', flush=True)
    F = {cid: f for cid in areas if (f := facts(cid)) is not None}
    if len(seen) > known: os.makedirs(os.path.dirname(book), exist_ok=True); save(book, dict(list({**J(book, {}), **seen}.items())[-1500:]))
    from bscene import light_state, average_albedo; far = always; later, quiet, mine = [], 0, {}; todo = [k for k in F if (not a.district or k.startswith(a.district + '/')) and (not a.area or k.endswith('/' + a.area)) and (not a.only or k in a.only)]
    surf = list(surfaces().items()); mean = average_albedo()
    def looks(*use): return json.dumps([[surf[i][0], [surf[i][1].get(x) for x in ('texture', 'paint', 'brightness', 'metal', 'window', 'glow')], [round(x, 3) for x in mean[surf[i][0]]]] for i in sorted(set().union(*use))])      # only the surfaces that are really there: a new surface elsewhere changes nothing here
    for cid in todo:
        c = C.setdefault(cid, {}); light = c.setdefault('light', {}); size = max(q0['size'], c.get('size', 0)); lo, hi = F[cid][0] - LIGHT_RADIUS, F[cid][1] + LIGHT_RADIUS
        near = sorted(k for k in F if k != cid and not moving(k) and not moving(cid) and (far(k) or not far(cid)) and (F[k][0][:2] < hi[:2]).all() and (F[k][1][:2] > lo[:2]).all()); work, notes = {}, {}
        for st in states:
            S = json.dumps({k: light_state(st).get(k) for k in ('sky', 'sun', 'glow', 'office_lit', 'wetness')}, sort_keys=True); had = light.get(st, {}); there = os.path.exists(os.path.join(B, had.get('map', '?'))); text = sha(defs[cid], *[defs[k] for k in near], S, size, version(light_state(st)), looks(F[cid][3], *[F[k][3] for k in near]))
            own = sha(F[cid][2], S, size, version(light_state(st)), looks(F[cid][3])); full = sha(own, *[F[k][2] for k in near], looks(*[F[k][3] for k in near])); good = there and not (a.final and had.get('quality') != 'final'); notes[st] = dict(hash=full, own=own, text=text, quality='final' if a.final else 'draft')
            if good and (had.get('text') == text or had.get('hash') == full): (had.get('text') != text and mine.setdefault(cid, set()).add(st)); had['text'] = text; continue
            if a.keep_light and there and had.get('own') == own and had.get('quality') == 'final': had.update(hash=full, text=text); mine.setdefault(cid, set()).add(st); continue
            if there and had.get('own') == own and not a.final: later.append(f'{cid} ({st})'); continue
            work[st] = notes[st]
        if a.list:
            if work or not same(cid): print(cid.ljust(34), 'new shape,' if not same(cid) else '          ', 'light: ' + ', '.join(work) if work else '')
            else: quiet += 1
            continue
        if same(cid) and (a.no_light or not work): quiet += 1; continue
        g, rs = shape_of(cid); sh = atlas.layout(g, size); f = chunk_file(cid); geo = os.path.join(B, f + '.geo.gz'); near_geo = os.path.join(B, f + '.close.geo.gz'); shape = sha(g['F'].tobytes(), g['LUV'].tobytes(), g['D'].tobytes(), g['M'].tobytes(), len(g['P'])); fits = c.get('shape') == shape       # a state that is merely missing says nothing about the light of the others
        if not fits: work = {st: n for st, n in notes.items() if st in work or st in light}                                               # light is stored corner by corner, so a new order of corners needs it again even when nothing looks different
        perm, meta = ex.geometry(geo + '.new', ex.part(g, False), dict(id=cid, sheet=[sh['w'], sh['h']])); g2 = ex.part(g, True); perm2, meta2 = ex.geometry(near_geo + '.new', g2, dict(id=cid)) if len(g2['F']) else (None, None); print(cid, f"{meta['tris']} + {meta2['tris'] if meta2 else 0} close-up triangles, {meta['bytes'] / 1e6:.1f} MB", flush=True)
        entry = dict(meta, size=size, file=f + '.geo.gz', sheet=[sh['w'], sh['h']], defs=defs[cid], shape=shape, light_key=F[cid][2], uses=F[cid][3], always=far(cid) or moving(cid), colliders=[solid_shape(r['id'], x) for r in rs for x in r['colliders']], walkable=[w for o in areas[cid] for w in walk.areas_of(o)], eaves=[e for o in areas[cid] for e in eaves_of(o)])
        jets = [j for r in rs for j in r.get('extra', {}).get('jets', [])]
        if jets: entry['jets'] = jets
        if moving(cid): entry.update(route=areas[cid][0]['route'], speed=areas[cid][0].get('speed', 1.6))
        if meta2: entry['close'] = dict(file=f + '.close.geo.gz', bytes=meta2['bytes'], tris=meta2['tris'])
        for r in rs:
            if r['geo'] is not None and len(r['geo']['P']): where[r['id']] = [cid, *[[round(float(v), 1) for v in e] for e in (r['geo']['P'].min(0), r['geo']['P'].max(0))]]
        lit = set()
        def put():
            """new shape and new light appear together"""
            for z in (geo, near_geo):
                if os.path.exists(z + '.new'): os.replace(z + '.new', z)
            c.clear(); c.update(entry, light=light); mine.setdefault(cid, set()).update(lit); save_manifest(man, {cid: mine[cid]}, areas, done=False)
        if fits and a.no_light: work = {st: n for st, n in work.items() if st not in light}
        if fits and a.no_light and not work: put(); continue
        for st in [st for st in light if not fits and st not in states]: print(f'  {st} needs new light too, because the shape changed: run world:build without --state'); del light[st]          # light is stored per corner
        if a.no_light: print('  new shape or a state without light: it gets a quick rough light'); work = {st: dict(hash='', own='', text='', quality='rough') for st in work}
        q = dict(Q['rough']) if a.no_light else q0; lit |= set(work)
        for st in work:
            if st in light: stash(light[st], c.get('shape'))
        for st in list(work):                                                      # the same place with the same surroundings was lit before
            p = f'light/{st}/' + cid.replace('/', '.'); files = dict(map=p + '.map.ktx2', dir=p + '.dir.ktx2', vert=p + '.light.gz', **({'close': p + '.close.light.gz'} if perm2 is not None else {}))
            if unstash(work[st], shape, files): light[st] = dict(work.pop(st), **files, quality='final'); print(' ', st, 'light taken from the cache')
        if work:
            import bake
            N = [shape_of(k)[0] for k in near]; tops = height_map([g] + N, F[cid][0], F[cid][1]); tp = texel_positions(g, sh); ok = ~np.isnan(tp[..., 0]); rt = np.zeros(ok.shape, np.float32); rt[ok] = rain_exposure(tp[ok], tops); rv = rain_exposure(g['P'], tops); ok.any() or ok.__setitem__(slice(None), False)
        for st, note in work.items():
            r = bake.bake(g, sh, light_state(st), N, q['spp'], 0 if distant(cid, areas[cid]) else q['dir']); p = f'light/{st}/' + cid.replace('/', '.'); ex.ktx_hdr(r['map'], os.path.join(B, p + '.map.ktx2')); ex.ktx_ldr(np.dstack([r['map_dir'], bake.fill(rt, ok)]), os.path.join(B, p + '.dir.ktx2')); ex.vertex_light(os.path.join(B, p + '.light.gz'), perm, r, rv); perm2 is not None and ex.vertex_light(os.path.join(B, p + '.close.light.gz'), perm2, r, rv)
            light[st] = dict(note, map=p + '.map.ktx2', dir=p + '.dir.ktx2', vert=p + '.light.gz', **({'close': p + '.close.light.gz'} if perm2 is not None else {})); print(' ', st, 'done', round(time.time() - t0), 's', flush=True)
        put()
    if a.list: print(f'{quiet} area(s) up to date'); return
    man['textures'] = [t.replace(':', '_') for t in textures.layers()]; man['rooms'] = [dict({k: v for k, v in r.items()}, name=n) for n, r in load('materials/rooms.json')['rooms'].items()]
    man.pop('probes', None); man['terrain'] = terrain_table(); man['edges'] = walk.edges([o for d in worldio.districts() for o in worldio.shown(d) if o['type'] in ('paving', 'road')]); man['sounds'] = sound_table(); man['viewpoints'] = J(os.path.join(WORLD, 'viewpoints.json'), {}).get('viewpoints', []); man['benchmark'] = J(os.path.join(WORLD, 'viewpoints.json'), {}).get('benchmark'); man['traffic'] = J(os.path.join(WORLD, 'traffic.json'))
    man['surfaces'] = surface_table(); man['districts'] = {d: {k: v for k, v in worldio.read(d).items() if k != 'objects'} for d in worldio.districts()}
    for st in states: man['states'][st] = state_table(light_state(st))
    with only_one():
        p = os.path.join(B, 'objects.json'); built = {o['id'] for cid in todo for o in areas[cid]}; every = {o['id'] for obs in areas.values() for o in obs}; now = {k: v for k, v in {**where, **J(p, {}), **{k: v for k, v in where.items() if k in built}}.items() if k in every}
        open(p + '.new', 'w').write(json.dumps(now, separators=(',', ':'))); os.replace(p + '.new', p)
    save_manifest(man, mine, areas); sweep(J(os.path.join(B, 'manifest.json')))
    if quiet: print(f'{quiet} area(s) unchanged')
    if later: print('Light from the change has not reached these neighbours yet (npm run world:build -- --final does that):\n  ' + '\n  '.join(later))
    print('built in', round(time.time() - t0), 's')
    if a.final and not (a.only or a.district or a.area): import visible; sys.argv = sys.argv[:1]; visible.main()                   # what can be seen from where, only after a full build
def sweep(man):
    """remove files of areas that no longer exist"""
    keep = {os.path.normpath(os.path.join(B, f)) for c in man['chunks'].values() for f in [c.get('file', ''), c.get('close', {}).get('file', '')] + [v for l in c.get('light', {}).values() for k, v in l.items() if k in ('map', 'dir', 'vert', 'close')]}
    for f in glob.glob(os.path.join(B, 'chunks/*.gz')) + glob.glob(os.path.join(B, 'light/*/*')):
        if os.path.normpath(f) not in keep and time.time() - os.path.getmtime(f) > 6 * 3600: os.remove(f)
def sound_table():
    """where water laps (banks, every 12 m) and where insects sing (trees, thinned out)"""
    import terrain; W, T = [], []
    for d in worldio.districts():
        for o in worldio.shown(d):
            if o['type'] == 'water':
                from shapely.geometry import LineString; l = LineString([*o['outline'], o['outline'][0]]); W += [[round(c) for c in l.interpolate(s).coords[0]] for s in np.arange(0, l.length, 12)]
            if o['type'] == 'tree' and all(abs(o['at'][0] - q[0]) + abs(o['at'][1] - q[1]) > 14 for q in T): T.append([round(v) for v in o['at'][:2]])
    return dict(water=W, insects=T)
def eaves_of(o):
    if o['type'] != 'shophouse': return []
    import terrain; a, b = np.array(o['front'], float); d = (b - a) / np.linalg.norm(b - a); n = np.array([d[1], -d[0]]) * .62; c = comp.build_object(o)['colliders']; z = next((float(q[1][2, 3]) for q in c if q[0] == 'box'), 2.0); top = max((q[3][2] for q in c if q[0] == 'box'), default=9); return [[round(float(v), 2) for v in (*(a + n), *(b + n), z + top - .25, z)]]
STASH = os.path.join(B, 'cache', 'light')
def stash(entry, shape, keep=60):
    """keeps finished light that is about to be replaced, so undoing a change brings it back in seconds"""
    if entry.get('quality') != 'final' or not entry.get('hash') or not shape: return
    d = os.path.join(STASH, sha(entry['hash'], shape)); os.makedirs(d, exist_ok=True)
    for k in ('map', 'dir', 'vert', 'close'):
        f = entry.get(k) and os.path.join(B, entry[k])
        if f and os.path.exists(f): shutil.copyfile(f, os.path.join(d, k))
    for old in sorted((os.path.join(STASH, x) for x in os.listdir(STASH)), key=os.path.getmtime)[:-keep]: shutil.rmtree(old, ignore_errors=True)
def unstash(note, shape, files):
    d = os.path.join(STASH, sha(note['hash'], shape))
    if not note['hash'] or not all(os.path.exists(os.path.join(d, k)) for k in files): return False
    for k, f in files.items(): shutil.copyfile(os.path.join(d, k), os.path.join(B, f))
    os.utime(d); return True
def distant(cid, obs):
    """never seen from close by: a district with "distant": true, or an area made only of things with "detail": "far". One light pass is enough there"""
    return bool(worldio.read(cid.split('/')[0]).get('distant')) or all(o.get('detail') == 'far' for o in obs)
def moving(cid): return cid.split('/')[1].startswith('moving-')
@functools.lru_cache(None)
def always(cid):
    """areas that stay loaded wherever you are: a whole district with "always": true, or the areas it lists in "always_areas" """
    d, a = cid.split('/'); D = worldio.read(d); return bool(D.get('always')) or a in D.get('always_areas', [])
def terrain_table():
    import terrain, base64; x0, y0, c, Z = terrain.grid(); return dict(x=x0, y=y0, cell=c, w=Z.shape[1], h=Z.shape[0], data=base64.b64encode(np.round(Z * 100).astype(np.int16).tobytes()).decode())
def surface_table():
    from textures import layers; L = layers(); return [dict(name=k, layer=L[s['texture']], tile=s['tile'], paint=int(bool(s.get('paint'))), rough=s['roughness'], bump=s['bump'], bright=s.get('brightness', 1), metal=s.get('metal', 0), grime=s['grime'], streaks=s['streaks'], variation=s['variation'], wet=s['wet'], ground=int(bool(s.get('ground'))), atlas=int(bool(s.get('atlas'))), glow=s.get('glow'), leaf=int(bool(s.get('leaf'))), blades=s.get('blades', 0), **({'shade': s['shade']} if 'shade' in s else {})) for k, s in surfaces().items()]
def probe_table(S):
    """probe 0 is the sky; the rest come from the last run of tools/probes.mjs"""
    import probes; f = f"probes/{S['id']}.sky.ktx2"; os.makedirs(os.path.join(B, 'probes'), exist_ok=True); m = probes.sky_probe(S, os.path.join(B, f)); return dict(probes=dict(sky=f, sky_light=round(m, 4), local=J(os.path.join(B, 'probes', S['id'] + '.json'), {}).get('probes', [])))
def state_table(S):
    import sky, bake; p = f"sky/{S['id']}.ktx2"; key = os.path.basename(sky.prepare(S)); mark = os.path.join(B, 'sky', S['id'] + '.key'); a = None
    if not os.path.exists(os.path.join(B, p)) or not os.path.exists(mark) or open(mark).read() != key: a = sky.load_array(S); ex.ktx_hdr(a[:a.shape[0] * 9 // 16], os.path.join(B, p)); open(mark, 'w').write(key)
    return dict({k: v for k, v in S.items() if k != 'about'}, sky_file=p, sky_cover=.5625, **probe_table(S))
if __name__ == '__main__': main()
