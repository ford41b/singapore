"""Finds objects from a plain description.
   npm run world:find "red shophouse near the bridge"      words match ids, names, descriptions and properties; near/by/next to/behind looks around other objects
   "tallest", "lowest" and "largest" sort what matches; objects marked "hidden" are only listed when the words include "hidden"
   an ID or the start of one works too: "boat-quay/shophouse-44", "boat-quay/lamp-south"
   --district boat-quay   --type tree   --n 30   --full (print the whole record)"""
import sys, os, json, re, signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, worldio
FAMILY = dict(red=['red', 'chinese red', 'brick red', 'oxblood', 'rust', 'coral'], blue=['pale blue', 'sky blue', 'slate blue', 'navy', 'royal blue'], green=['mint', 'pale mint', 'sage', 'jade', 'bottle green', 'dark green', 'olive', 'leaf green'], yellow=['pale yellow', 'butter yellow', 'ochre', 'mustard'], pink=['blush pink', 'rose', 'coral', 'peach'], purple=['plum', 'lavender'], orange=['apricot', 'terracotta', 'rust', 'peach'], brown=['teak', 'dark brown', 'chocolate', 'tan'], grey=['pale grey', 'warm grey', 'charcoal', 'granite grey', 'slate blue'], white=['white', 'cream', 'ivory', 'off white'], teal=['faded teal', 'teal', 'turquoise'])
SAME = dict(house='shophouse', houses='shophouse', shop='shophouse', shops='shophouse', shophouses='shophouse', trees='tree', palms='palm', lamps='lamp', lamppost='lamp', light='lamp', lights='lamp', building='tower', skyscraper='tower', street='road', sidewalk='paving', pavement='paving', umbrella='terrace', umbrellas='terrace', parasol='terrace', parasols='terrace', fence='railing', statue='merlion', river='water', wheel='wheel')
CLOSE = dict(red=['rose', 'terracotta', 'blush pink', 'plum'], blue=['lavender', 'faded teal'], green=['faded teal'], pink=['lavender'], orange=['ochre', 'mustard'], brown=['terracotta', 'sand'])      # second best
STOP = set('the a an of in on at with and is are that which one some any all to for from its it there'.split())
SPLIT = re.compile(r'\b(?:near|nearest to|closest to|next to|by|beside|behind|opposite|around|close to|in front of)\b', re.I)
def where(o):
    P = [o['at']] if 'at' in o and np.ndim(o['at']) == 1 else o.get('at') or o.get('front') or o.get('outline') or o.get('path') or (o['parts'][0]['outline'] if o.get('parts') else None)
    return None if P is None else np.mean([p[:2] for p in P], 0)
def texts(o):
    head = f"{o['type']} {o.get('name', '')} {(o.get('shop') or {}).get('name', '')}".lower(); body = f"{o.get('description', '')} {o.get('area', '')} {o.get('species', '')} {o.get('kind', '')} {o.get('style', '')}".lower(); return head, body, str(o.get('colour', '')).lower(), json.dumps({k: v for k, v in o.items() if k not in ('outline', 'path', 'front', 'holes', 'parts')}).lower()
def score(o, words):
    head, body, col, rest = texts(o); s = 0
    for w, part in zip(words, words[1:]):                                    # "green shutters": the shutters, not the house
        if w in FAMILY and part.rstrip('s') in ('shutter', 'door', 'roof', 'awning', 'sign'): words = [q for q in words if q not in (w, part)]; s += 6 if any(re.search(rf"{c}\w* {part.rstrip('s')}", o.get('description', '').lower()) for c in FAMILY[w]) else -3
    for w in words:
        w = SAME.get(w, w)
        if w in FAMILY: s += 4 if col in FAMILY[w] or col == w else 2.5 if col in CLOSE.get(w, []) else 1 if any(c in rest for c in FAMILY[w]) else -2; continue
        d, i = o['id'].split('/'); word = rf'\b{re.escape(w)}' + (r'\b' if w.isdigit() else '')
        if re.search(word, o['type']): s += 6 if o['type'] == w or o['type'].endswith(w) else 5
        elif re.search(word, head): s += 4
        elif re.search(word, i.replace('-', ' ')): s += 3.5
        elif re.search(word, d): s += 1.5
        elif re.search(rf'\b{re.escape(w)}', body): s += 3
        elif w in rest: s += 1
        else: s -= 2
    if words and sorted(re.split(r'[-/]', o['id'])) == sorted(words): s += 4             # "shophouse 44 boat quay" is an ID in other words
    return s
STREET = re.compile(r'([a-z]+(?:-[a-z]+)?-(?:street|road|quay|lane|hill))(?:-|$)')
def streets(obs):
    """streets and districts by name, with the places of what stands there"""
    S = {}
    for o in obs:
        p = where(o)
        if p is None: continue
        if (m := STREET.match(o['id'].split('/')[1])) and o['type'] == 'shophouse': S.setdefault(m[1].replace('-', ' '), []).append(p)
    return S
def search(q, obs):
    """[(score, metres from what was named, object)], best first"""
    q = q.lower(); S = streets(obs); front, back = (SPLIT.split(q, maxsplit=1) + [''])[:2]; link = q[len(front):len(q) - len(back)] if back else ''; named = next((k for k in sorted(S, key=len, reverse=True) if re.search(rf'\b{k}\b', front)), None)
    if named:                                                                # "street lamps on Pagoda Street": only what stands in that street
        A = np.array(S[named]); obs = [o for o in obs if (p := where(o)) is not None and (named in o['id'].replace('-', ' ') or named in o.get('description', '').lower() or (o['type'] != 'shophouse' and np.linalg.norm(A - p, axis=1).min() < 13))]; q = re.sub(rf'(?:\b(?:on|in|along|of)\s+(?:the\s+)?)?\b{named}\b', ' ', front) + link + back
        if not re.findall(r'[a-z]', q): return [(1, 0.0, o) for o in obs]
    parts = SPLIT.split(q); W = lambda t: [w for w in re.findall(r"[a-z0-9&'-]+", t) if w not in STOP]; first = [(score(o, W(parts[0])), 0.0, o) for o in obs]; top = max((s for s, _, _ in first), default=0); hits = [h for h in first if h[0] > 0 and h[0] >= top - (1 if len(W(parts[0])) > 1 else 0)]
    if len(parts) > 1 and W(parts[1]):
        a = [(score(o, W(parts[1])), o) for o in obs]; m = max(s for s, _ in a); A = [where(o) for s, o in a if s == m and s > 0 and where(o) is not None]
        if A: hits = [(s, float(min(np.linalg.norm(where(o) - p) for p in A)), o) for s, _, o in hits if where(o) is not None]
    return sorted(hits, key=lambda h: (h[1] // 25 if len(parts) > 1 else 0, -h[0], h[1], h[2]['id']))
SIZE = [(r'tallest|highest', lambda o: -(o.get('height') or 3.6 * (o.get('floors') or 0))), (r'lowest|shortest', lambda o: o.get('height') or 3.6 * (o.get('floors') or 0) or 1e9), (r'largest|biggest', lambda o: -area(o))]
def area(o):
    P = o.get('outline') or (o['parts'][0].get('outline') if o.get('parts') else None)
    if not P: return 0
    x, y = np.array([p[:2] for p in P], float).T; return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2
def main():
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)                            # "| head" may stop reading early
    a = sys.argv[1:]; opt = {}; q = []
    while a:
        if a[0] == '--full': opt['full'] = 1; a = a[1:]
        elif a[0].startswith('--'): opt[a[0][2:]] = a[1]; a = a[2:]
        else: q.append(a[0]); a = a[1:]
    obs = [o for d in worldio.districts() if opt.get('district') in (None, d) for o in worldio.read(d)['objects'] if opt.get('type') in (None, o['type'])]; q = ' '.join(q); gone = bool(re.search(r'\bhidden\b', q, re.I)); q = re.sub(r'\bhidden\b', ' ', q, flags=re.I); obs = [o for o in obs if bool(o.get('hidden')) == gone]
    if re.fullmatch(r'[a-z0-9-]+/[a-z0-9-]*', q.strip()):                      # an ID, whole or cut short
        i = q.strip(); H = [o for o in obs if o['id'] == i] or [o for o in obs if o['id'].startswith(i)]; stem = re.sub(r'-?\d+$', '', i); kin = [o['id'] for o in obs if re.sub(r'-?\d+$', '', o['id']) == stem]
        if not H: print(f'There is no {i}.' + (f" With that name there are {', '.join(sorted(kin, key=lambda k: int(re.search(r'(\d+)$', k)[1]) if re.search(r'\d$', k) else 0))}" if kin else f" Districts: {', '.join(worldio.districts())}")); sys.exit(1)
        show([(0, 0, o) for o in H], opt); return
    by = next(((r, f) for r, f in SIZE if re.search(rf'\b(?:{r})\b', q, re.I)), None); q = re.sub(rf'\b(?:{by[0]})\b', ' ', q, flags=re.I) if by else q; H = search(q, obs) if q.strip() else [(0, 0, o) for o in obs]
    if by: m = min((h[1] for h in H), default=0); H = sorted((h for h in H if h[1] <= m + 150), key=lambda h: by[1](h[2]))      # "near" still counts
    if not H: print('Nothing matches. Types in the city: ' + ', '.join(sorted({o['type'] for o in obs}))); sys.exit(1)
    show(H, opt)
def show(H, opt):
    n = int(opt.get('n', 12))
    for s, d, o in H[:n]:
        p = where(o); print(f"{o['id']}   {o['name'] + ' - ' if o.get('name') and o['name'] not in o['description'] else ''}{o['description']}" + (f'   at [{p[0]:.0f}, {p[1]:.0f}]' if p is not None else '') + (f', {d:.0f} m away' if d else ''))
        if 'full' in opt: print(worldio.dumps(o))
    if len(H) > n: print(f'... and {len(H) - n} more (use --n {len(H)} to see all)')
if __name__ == '__main__': main()
