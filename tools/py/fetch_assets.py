"""Downloads every CC0 asset listed in city/source/assets.json (Poly Haven) once, and records it.

    python tools/py/fetch_assets.py            fetch anything missing
"""
import json, os, sys, hashlib
from concurrent.futures import ThreadPoolExecutor
import requests
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'city', 'source')
S = requests.Session(); S.headers['User-Agent'] = 'singapore-walk-build/1.0'

def files(aid):
    r = S.get(f'https://api.polyhaven.com/files/{aid}', timeout=60); r.raise_for_status(); return r.json()

def save(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    r = S.get(url, timeout=180); r.raise_for_status()
    open(path + '.part', 'wb').write(r.content); os.replace(path + '.part', path); return len(r.content)

def texture(aid, res):
    d = os.path.join(SRC, 'textures', aid)
    if os.path.exists(os.path.join(d, 'done')): return aid, 0
    f = files(aid); n = 0
    for key, name in (('Diffuse', 'color'), ('nor_gl', 'normal'), ('arm', 'arm'), ('Displacement', 'height')):
        if key in f and res in f[key]: n += save(f[key][res]['jpg']['url'], os.path.join(d, name + '.jpg'))
        elif key == 'arm':
            for k2, n2 in (('Rough', 'rough'), ('AO', 'ao')):
                if k2 in f: n += save(f[k2][res]['jpg']['url'], os.path.join(d, n2 + '.jpg'))
    open(os.path.join(d, 'done'), 'w').write(res); return aid, n

def model(aid, res):
    d = os.path.join(SRC, 'models', aid)
    if os.path.exists(os.path.join(d, 'done')): return aid, 0
    g = files(aid)['gltf'][res]['gltf']; n = save(g['url'], os.path.join(d, aid + '.gltf'))
    for rel, inc in g['include'].items(): n += save(inc['url'], os.path.join(d, rel))
    open(os.path.join(d, 'done'), 'w').write(res); return aid, n

def sky(aid, res):
    return aid, save(files(aid)['hdri'][res]['hdr']['url'], os.path.join(SRC, 'skies', aid + '.hdr'))

if __name__ == '__main__':
    L = json.load(open(os.path.join(SRC, 'assets.json')))
    jobs = [(texture, a, r) for a, r in L['textures'].items()] + [(model, a, r) for a, r in L['models'].items()] + [(sky, a, r) for a, r in L['skies'].items()]
    def go(j):
        try: return j[0](j[1], j[2])
        except Exception as e: return j[1], repr(e)[:160]
    with ThreadPoolExecutor(6) as ex:
        for a, n in ex.map(go, jobs):
            if n: print(a, n if isinstance(n, str) else f'{n/1e6:.1f} MB', flush=True)
