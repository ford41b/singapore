"""Reading and writing district files in a compact, hand-editable layout."""
import json, os, sys, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'city', 'kit'))
from world import WORLD, CITY, ROOT
def dumps(v, ind=0, width=118):
    flat = json.dumps(v, ensure_ascii=False)
    if len(flat) + ind <= width or not isinstance(v, (dict, list)) or not v: return flat
    pad = ' ' * (ind + 2)
    if isinstance(v, dict): body = [f'{pad}{json.dumps(k, ensure_ascii=False)}: {dumps(x, ind + 2 + len(k) * 0, width)}' for k, x in v.items()]; return '{\n' + ',\n'.join(body) + '\n' + ' ' * ind + '}'
    if all(not isinstance(x, (dict,)) for x in v):
        lines, cur = [], ''
        for x in v:
            s = json.dumps(x, ensure_ascii=False)
            if cur and len(cur) + len(s) + ind + 4 > width: lines.append(cur); cur = s
            else: cur = cur + ', ' + s if cur else s
        return '[\n' + ',\n'.join(pad + l for l in lines + [cur]) + '\n' + ' ' * ind + ']'
    return '[\n' + ',\n'.join(pad + dumps(x, ind + 2, width) for x in v) + '\n' + ' ' * ind + ']'
def path(d): return os.path.join(WORLD, 'districts', d + '.json')
def read(d): return json.load(open(path(d)))
def shown(d):
    """the objects that are really there: everything but those marked "hidden": true"""
    return [o for o in read(d)['objects'] if not o.get('hidden')]
def write(d, data): os.makedirs(os.path.dirname(path(d)), exist_ok=True); open(path(d), 'w').write(dumps(data) + '\n')
def districts(): return sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(WORLD, 'districts', '*.json')))
