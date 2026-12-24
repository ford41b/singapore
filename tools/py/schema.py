"""Checks world files and explains mistakes in plain words: file, object, property, what is wrong, what would be right."""
import os, sys, json, difflib, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from world import WORLD, CITY
def _load(p):
    f = os.path.join(WORLD, p)
    try: return json.load(open(f))
    except json.JSONDecodeError as e: raise SystemExit(f'{os.path.relpath(f, worldio.ROOT)}, line {e.lineno}: not valid JSON ({e.msg}). Look for a missing comma, quote or bracket just before this place.')
class Names:
    def __init__(self):
        self.schema = _load('schema/objects.json'); self.colours = _load('materials/colours.json')['colours']; self.surfaces = _load('materials/surfaces.json')['surfaces']; self.facades = _load('materials/facades.json')['facades']; self.rooms = _load('materials/rooms.json')['rooms']; self.models = set(os.listdir(os.path.join(CITY, 'source/models')))
def near(v, options): m = difflib.get_close_matches(str(v), [str(o) for o in options], 1, .55); return f' Did you mean "{m[0]}"?' if m else ''
def some(options): o = list(options); return ', '.join(o[:12]) + (f' and {len(o) - 12} more' if len(o) > 12 else '')
# always: loaded wherever you are. distant: never seen from close by, so its light is made in one pass instead of four. always_areas: the same for some areas. seen_from: from how far away its areas are loaded (260 m if left out). probe_spacing: metres between reflection points
DISTRICT = dict(district='text', name='text', description='text', objects='list', places='list', always='yes or no', always_areas='list', distant='yes or no', seen_from='number', probe_spacing='number')
num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
def check_value(v, r, n):
    """returns a list of problems, each (path, text)"""
    k = r['is']; bad = lambda t: [('', t)]
    if k == 'anything': return []
    if k == 'text': return [] if isinstance(v, str) else bad(f'should be text in quotes, not {json.dumps(v)[:40]}')
    if k == 'yes or no': return [] if isinstance(v, bool) else bad(f'should be true or false, not {json.dumps(v)[:40]}')
    if k in ('number', 'whole number'):
        if not num(v): return bad(f'should be a number, not {json.dumps(v)[:40]}')
        if k == 'whole number' and v != int(v): return bad(f'should be a whole number, not {v}')
        return [] if r['min'] <= v <= r['max'] else bad(f'is {v}, but should be between {r["min"]} and {r["max"]}')
    if k == 'one of': return [] if v in r['options'] else bad(f'is "{v}", which is not one of: {some(r["options"])}.{near(v, r["options"])}')
    if k == 'colour':
        if isinstance(v, str) and (v in n.colours or re.fullmatch(r'#[0-9a-fA-F]{6}', v)): return []
        return [] if isinstance(v, list) and len(v) == 3 and all(num(x) for x in v) else bad(f'is "{v}", which is not a known colour.{near(v, n.colours)} Use a name from materials/colours.json or a code like "#c04030".')
    if k in ('surface', 'facade'): o = n.surfaces if k == 'surface' else n.facades; return [] if v in o else bad(f'is "{v}", which is not in materials/{k}s.json.{near(v, o)}')
    if k == 'point': return [] if isinstance(v, list) and len(v) in (2, 3) and all(num(x) for x in v) else bad('should be a position like [12.5, -40.0]')
    if k in ('line', 'outline'):
        m = 2 if k == 'line' else 3
        if not isinstance(v, list) or len(v) < m or not all(isinstance(p, list) and len(p) >= 2 and all(num(x) for x in p) for p in v): return bad(f'should be a list of at least {m} positions like [[0, 0], [5, 0]]')
        if k == 'outline':
            from shapely.geometry import Polygon
            from shapely.validation import explain_validity
            g = Polygon([p[:2] for p in v]); return [] if g.is_valid and g.area > .01 else bad(f'crosses itself or has no area ({explain_validity(g)})')
        return []
    if k == 'list': return [(f'[{i}]' + p, t) for i, x in enumerate(v) for p, t in check_value(x, r['of'], n)] if isinstance(v, list) else bad('should be a list in [ ]')
    if k == 'group':
        if not isinstance(v, dict): return bad('should be a group in { }')
        out = []
        for a, x in v.items(): out += [('.' + a, f'is not a known property here.{near(a, r["properties"])} Known: {some(r["properties"])}')] if a not in r['properties'] else [('.' + a + p, t) for p, t in check_value(x, r['properties'][a], n)]
        return out
    return []
def check_object(o, n):
    t = n.schema['types'].get(o.get('type'))
    if not t: return [('type', f'is "{o.get("type")}", which is not a known type.{near(o.get("type"), n.schema["types"])} Known: {some(n.schema["types"])}')]
    out = [(q, f'is missing. A {o["type"]} needs it: {t["properties"].get(q, {}).get("about", "")}') for q in t['required'] if q not in o]
    for k, v in o.items():
        r = t['properties'].get(k) or n.schema['common'].get(k)
        if r is None: out.append((k, f'is not a known property of a {o["type"]}.{near(k, list(t["properties"]) + list(n.schema["common"]))}')); continue
        out += [(k + p, x) for p, x in check_value(v, r, n)]
    if o.get('type') == 'prop' and o.get('model') not in n.models: out.append(('model', f'is "{o.get("model")}", which is not in city/source/models.{near(o.get("model"), n.models)}'))
    if len(o.get('description', '')) < 4: out.append(('description', 'is missing. Add one short plain sentence, so the object can be found by name'))
    return out
def check(only=None):
    """list of plain messages for every world file"""
    n = Names(); out = []; seen = {}
    for d in worldio.districts():
        f = f'city/world/districts/{d}.json'; D = _load(f'districts/{d}.json')
        for k in ('district', 'name', 'description', 'objects'): k in D or out.append(f'{f}: "{k}" is missing')
        for k, v in D.items():                                             # settings of the district itself
            if k not in DISTRICT: out.append(f'{f}: "{k}" is not a setting of a district.{near(k, DISTRICT)} Known: {", ".join(DISTRICT)}')
            elif DISTRICT[k] == 'number' and not (num(v) and 1 <= v <= 5000): out.append(f'{f}: "{k}" should be a number of metres between 1 and 5000, not {json.dumps(v)[:40]}')
        if D.get('district') != d: out.append(f'{f}: "district" is "{D.get("district")}" but the file is called {d}.json. They must match')
        for i, o in enumerate(D.get('objects', [])):
            q = o.get('id')
            if not q: out.append(f'{f}: object number {i + 1} has no "id"'); continue
            if not re.fullmatch(re.escape(d) + r'/[a-z0-9][a-z0-9-]*', q): out.append(f'{f}, {q}: "id" must look like "{d}/some-name" with small letters, digits and dashes')
            if q in seen: out.append(f'{f}, {q}: this id is used twice (also in {seen[q]}). Every object needs its own')
            seen[q] = f
            if not only or q in only: out += [f'{f}, {q}: "{p}" {t}' for p, t in check_object(o, n)]
        for i, p in enumerate(D.get('places', [])):
            for k in ('id', 'name', 'at', 'heading'): k in p or out.append(f'{f}: place number {i + 1} has no "{k}"')
    for s in ('surfaces', 'colours', 'facades', 'rooms'): _load(f'materials/{s}.json')
    for l in sorted(os.listdir(os.path.join(WORLD, 'lighting'))):
        L = _load('lighting/' + l); f = 'city/world/lighting/' + l
        for k in ('id', 'name', 'sky', 'glow', 'wetness', 'puddles', 'haze', 'exposure', 'wind'): k in L or out.append(f'{f}: "{k}" is missing')
        for k, lo, hi in (('wetness', 0, 1), ('puddles', 0, 1), ('wind', 0, 3), ('office_lit', 0, 1)):
            if k in L and not (num(L[k]) and lo <= L[k] <= hi): out.append(f'{f}: "{k}" is {L[k]}, but should be between {lo} and {hi}')
        for k, v in (L.get('grade') or {}).items():
            if k == 'tint':
                if not (isinstance(v, list) and len(v) == 3 and all(num(x) and .3 <= x <= 3 for x in v)): out.append(f'{f}: "grade.tint" is {v}, but should be three numbers for red, green and blue around 1')
            elif k not in ('contrast', 'saturation'): out.append(f'{f}: "grade" has "{k}", but only "contrast", "saturation" and "tint" exist')
            elif not (num(v) and 0 <= v <= 3): out.append(f'{f}: "grade.{k}" is {v}, but should be between 0 and 3 (1 = neutral)')
        if L.get('id') != l[:-5]: out.append(f'{f}: "id" must be "{l[:-5]}"')
    return out
if __name__ == '__main__':
    p = check(); print('\n'.join(p) or 'All world files are valid.'); sys.exit(1 if p else 0)
