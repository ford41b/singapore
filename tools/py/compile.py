"""Turns world objects into geometry. Results are cached per object, so only edited objects are rebuilt."""
import sys, os, json, hashlib, importlib, pickle, glob, traceback
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from world import ROOT, CITY, surfaces, surface_index
KIT = os.path.join(CITY, 'kit'); CACHE = os.path.join(CITY, 'build', 'cache', 'objects')
TYPES = {'shophouse': 'shophouse'}

def _digest(*parts): return hashlib.sha1('\0'.join(parts).encode()).hexdigest()[:16]
def _file(p): return open(p, encoding='utf8').read() if os.path.exists(p) else ''
_kit = {}
def kit_hash(mod):
    if mod not in _kit: _kit[mod] = _digest(*[_file(os.path.join(KIT, f + '.py')) for f in ('mesh', 'props', 'world', mod)], _file(os.path.join(CITY, 'world/materials/colours.json')), _file(os.path.join(CITY, 'world/materials/props.json')), ' '.join(surfaces()))
    return _kit[mod]
def module_for(t):
    if t in TYPES: return TYPES[t]
    if os.path.exists(os.path.join(KIT, t.replace(' ', '_') + '.py')): return t.replace(' ', '_')
    raise ValueError(f'unknown type "{t}"')
def signs_for(o):
    p = os.path.join(CITY, 'build/cache/signs.json'); d = json.load(open(p)) if os.path.exists(p) else {}; names = [(o.get('shop') or {}).get('name', '')] + ['text:' + q['text'] for q in o.get('signs', [])] + ['street:' + o.get('name', '')]
    return json.dumps([d.get(n) for n in names] + [d.get(n + '|blade') for n in names])
def object_hash(o):
    q = {k: v for k, v in o.items() if k not in ('description', 'source')}; return _digest(json.dumps(q, sort_keys=True), kit_hash(module_for(o['type'])), signs_for(o))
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
    if os.path.exists(f): return pickle.load(open(f, 'rb'))
    m = importlib.import_module(module_for(o['type'])); b = m.build(o, ctx); r = dict(id=o['id'], hash=h, geo=flatten(b), colliders=b.colliders, lamps=b.lamps, extra=getattr(b, 'extra', {}))
    for old in glob.glob(os.path.join(CACHE, o['id'].replace('/', '__') + '.*.pkl')): os.remove(old)
    pickle.dump(r, open(f, 'wb')); return r
def join(rs):
    """merge object geometry, keeping one lightmap chart numbering and an object index per triangle"""
    rs = [r for r in rs if r['geo'] is not None]; out = {}; nv = nc = 0; F, C, O = [], [], []
    for i, r in enumerate(rs):
        g = r['geo']; F.append(g['F'] + nv); C.append(np.where(g['C'] >= 0, g['C'] + nc, -1)); O.append(np.full(len(g['F']), i, np.int32)); nv += len(g['P']); nc += len(g['charts'])
    for k in ('P', 'N', 'UV', 'T', 'G', 'S', 'B', 'D', 'L', 'M', 'charts'): out[k] = np.concatenate([r['geo'][k] for r in rs])
    out['F'], out['C'], out['O'] = np.concatenate(F), np.concatenate(C), np.concatenate(O); out['ids'] = [r['id'] for r in rs]; return out
