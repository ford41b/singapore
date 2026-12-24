"""Turns world objects into geometry. Results are cached per object, so only edited objects are rebuilt."""
import sys, os, re, json, hashlib, importlib, pickle, glob, time, traceback
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from world import ROOT, CITY, surfaces, surface_index
KIT = os.path.join(CITY, 'kit'); CACHE = os.path.join(CITY, 'build', 'cache', 'objects')
TYPES = {'floating stage': 'landmarks', 'footbridge': 'bridge', 'gopuram temple': 'temples', 'mosque': 'temples', 'tang temple': 'temples', 'bumboat': 'boat', 'shophouse': 'shophouse', 'pavilion': 'pavilion', 'classical': 'classical', 'merlion': 'merlion', 'chain bridge': 'bridge', 'road bridge': 'bridge', **{t: 'landmarks' for t in ('sands tower', 'sky park', 'lotus museum', 'observation wheel', 'spiked dome', 'helix bridge', 'arch bridge')}, **{t: 'ground' for t in ('cover', 'paving', 'road', 'lines', 'kerb', 'drain', 'tactile', 'river wall', 'steps', 'railing', 'bollards', 'water')}, **{t: 'street' for t in ('lamp post', 'bench', 'bin', 'planter', 'street sign', 'terrace', 'bus stop', 'string lights', 'prop', 'hedge', 'lantern string', 'market stall', 'traffic light', 'road sign')}}

def _digest(*parts): return hashlib.sha1('\0'.join(parts).encode()).hexdigest()[:16]
def _file(p): return open(p, encoding='utf8').read() if os.path.exists(p) else ''
_kit, _tab = {}, {}
def tables():
    """named things an object can refer to: colours, kinds of room, facades, props"""
    if not _tab:
        for f, k in (('colours', 'colours'), ('rooms', 'rooms'), ('facades', 'facades'), ('props', 'props')):
            d = json.loads(_file(os.path.join(CITY, f'world/materials/{f}.json')) or '{}'); d = d.get(k, d); order = {n: i for i, n in enumerate(d)} if f == 'rooms' else {}; _tab.update({(f, n): json.dumps([v, order.get(n)], sort_keys=True) for n, v in d.items()})
    return _tab
def words(text): return set(re.findall(r'"([^"\n]{2,60})"', text)) | set(re.findall(r"'([^'\n]{2,60})'", text))
def kit_hash(mod):
    """changes when the generator, the terrain or a colour or room named in the generator changes; not when an unrelated colour is added"""
    if mod not in _kit: src = [_file(os.path.join(KIT, f + '.py')) for f in ('mesh', 'props', 'world', 'terrain', 'ground', mod)]; w = words('\n'.join(src)); _kit[mod] = _digest(*src, _file(os.path.join(CITY, 'world/terrain.json')), *[k[1] + v for k, v in sorted(tables().items()) if k[1] in w])
    return _kit[mod]
def module_for(t):
    if t in TYPES: return TYPES[t]
    if os.path.exists(os.path.join(KIT, t.replace(' ', '_') + '.py')): return t.replace(' ', '_')
    raise ValueError(f'unknown type "{t}"')
def signs_for(o):
    p = os.path.join(CITY, 'build/signs.json'); d = json.load(open(p)) if os.path.exists(p) else {}; names = [(o.get('shop') or {}).get('name', '')] + ['text:' + q['text'] for q in o.get('signs', [])] + ['street:' + o.get('name', '')]
    return json.dumps([d.get(n) for n in names] + [d.get(n + '|blade') for n in names])
def object_hash(o):
    q = {k: v for k, v in o.items() if k not in ('description', 'source')}; t = json.dumps(q, sort_keys=True); w = words(t); return _digest(t, kit_hash(module_for(o['type'])), signs_for(o), *[k[1] + v for k, v in sorted(tables().items()) if k[1] in w])
def flatten(b):
    """concatenate a Builder's parts into arrays"""
    si = surface_index(); p = b.parts
    if not p: return None
    miss = {q['mat'] for q in p} - set(si)
    if miss: raise ValueError(f'{b.obj}: no such surface: {", ".join(sorted(miss))}')
    A = {k: np.concatenate([q[k] for q in p]) for k in ('P', 'N', 'UV', 'T', 'G', 'S', 'B', 'D', 'L', 'C')}
    A['M'] = np.concatenate([np.full(q['n'], si[q['mat']]) for q in p]).astype(np.uint8); A['F'] = np.concatenate([q['F'] for q in p]).astype(np.int32)
    A['P'] = A['P'].astype(np.float32); A['N'] = A['N'].astype(np.float32); A['UV'] = A['UV'].astype(np.float32); A['T'] = np.clip(A['T'], 0, 1).astype(np.float32); A['charts'] = np.array(b.charts, float).reshape(-1, 3)
    for k in ('G', 'S', 'B'): A[k] = A[k].astype(np.float32).ravel()
    A['D'] = A['D'].astype(np.uint8); A['L'] = A['L'].astype(np.float32); A['C'] = A['C'].astype(np.int32)
    return A
def build_object(o, ctx=None):
    os.makedirs(CACHE, exist_ok=True); h = object_hash(o); f = os.path.join(CACHE, o['id'].replace('/', '__') + '.' + h + '.pkl')
    if os.path.exists(f):
        r = pickle.load(open(f, 'rb'))
        if 'light_key' in r: return r
    m = importlib.import_module(module_for(o['type'])); b = m.build(o, ctx); g = flatten(b); r = dict(id=o['id'], hash=h, light_key=light_key(g), geo=g, colliders=b.colliders, lamps=b.lamps, extra=getattr(b, 'extra', {}))
    for old in glob.glob(os.path.join(CACHE, o['id'].replace('/', '__') + '.*.pkl')):
        try:
            if time.time() - os.path.getmtime(old) > 1.5 * 3600: os.remove(old)      # another build may still be reading a recent one
        except OSError: pass
    t = f + f'.{os.getpid()}.new'; pickle.dump(r, open(t, 'wb')); os.replace(t, f); return r
def light_key(g):
    """changes only when something that light can notice changes: shape, colour, material, brightness"""
    if g is None: return ''
    N = list(surfaces()); win = g['M'] == N.index('window'); T = g['T'].copy(); T[win, 1:] = 0; h = hashlib.sha1()
    for a in (np.round(g['P'], 3), np.round(g['N'], 2), np.round(T, 3), np.round(g['S'], 2), g['F']): h.update(np.ascontiguousarray(a).tobytes())
    h.update(' '.join(N[i] for i in np.unique(g['M'])).encode()); return h.hexdigest()[:16]
def build_all(objs, procs=None):
    """build many objects at once; errors name the object"""
    todo = [o for o in objs if not os.path.exists(_cached(o))]
    if len(todo) > 6:
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing as mp
        with ProcessPoolExecutor(procs or os.cpu_count(), mp_context=mp.get_context('fork')) as ex: bad = [e for e in ex.map(_try, todo, chunksize=2) if e]
    else: bad = [e for e in map(_try, todo) if e]
    if bad: raise SystemExit('\n'.join(bad) + f'\n{len(bad)} object(s) could not be built. Nothing was changed.')
    return [build_object(o) for o in objs]
def _cached(o): return os.path.join(CACHE, o['id'].replace('/', '__') + '.' + object_hash(o) + '.pkl')
def _try(o):
    try: build_object(o); return None
    except Exception as e:
        import traceback; f = traceback.extract_tb(e.__traceback__)[-1]; t = str(e); return f'city/world/districts/{o["id"].split("/")[0]}.json, {o["id"]}: ' + (t if o['id'] in t or 'unknown' in t else f'{type(e).__name__}: {t} (in {os.path.basename(f.filename)} line {f.lineno})')
def join(rs):
    """merge object geometry, keeping one lightmap chart numbering and an object index per triangle"""
    rs = [r for r in rs if r['geo'] is not None]; out = {}; nv = nc = 0; F, C, O = [], [], []
    for i, r in enumerate(rs):
        g = r['geo']; F.append(g['F'] + nv); C.append(np.where(g['C'] >= 0, g['C'] + nc, -1)); O.append(np.full(len(g['F']), i, np.int32)); nv += len(g['P']); nc += len(g['charts'])
    for k in ('P', 'N', 'UV', 'T', 'G', 'S', 'B', 'D', 'L', 'M', 'charts'): out[k] = np.concatenate([r['geo'][k] for r in rs])
    out['F'], out['C'], out['O'] = np.concatenate(F), np.concatenate(C), np.concatenate(O); out['ids'] = [r['id'] for r in rs]; return out
