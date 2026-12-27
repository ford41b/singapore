"""Draws every invented shop sign named in the world files into one 2048 sheet.
Cells are remembered in city/build/signs.json so adding a sign never moves the others."""
import json, os, sys, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'city', 'kit'))
from world import ROOT, CITY, WORLD, colour
F = os.path.join(CITY, 'source/fonts'); OUT = os.path.join(CITY, 'build/cache'); SIZE = 2048
FONTS = {'serif': 'Abril', 'condensed': 'Bebas', 'script': 'Lobster', 'brush': 'Pacifico', 'roman': 'Cinzel', 'chinese': 'XiaoWei', 'chinese brush': 'MaShan', 'chinese bold': 'HuangYou', 'round': 'Righteous', 'clean': 'Josefin', 'thin': 'Poiret', 'deco': 'Limelight', 'road': 'Overpass'}
import functools
from fontTools.ttLib import TTFont
FONTS['traditional'] = 'TCSerif'
@functools.lru_cache(None)
def cmap(n): return set(TTFont(f'{F}/{FONTS[n]}.ttf').getBestCmap())
def covers(n, text):
    """use the traditional serif when a font has no glyph for a character"""
    return n if all(ord(c) in cmap(n) for c in text if c != ' ') else 'traditional'
def font(n, s): return ImageFont.truetype(f'{F}/{FONTS[n]}.ttf', s)
def rgb(c): return tuple(int(v * 255) for v in colour(c))
def cjk(s): return any('\u3000' <= c <= '\u9fff' for c in s)
def fit(d, text, name, w, h):
    s = int(h * 1.4)
    while s > 8:
        f = font(name, s); x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
        if x1 - x0 <= w and y1 - y0 <= h: return f, (x0, y0, x1, y1)
        s = int(s * .95)
    return f, (x0, y0, x1, y1)
def put(d, text, name, box, fill):
    name = covers(name, text)
    x, y, w, h = box; f, (a, b, c, e) = fit(d, text, name, w, h); d.text((x + (w - (c - a)) / 2 - a, y + (h - (e - b)) / 2 - b), text, font=f, fill=fill, stroke_width=max(1, int(f.size * .02)) if name in ('clean', 'deco') else 0, stroke_fill=fill)          # hairline letters drown in the glow of a lit sign
def board(sg, name, w, h):
    im = Image.new('RGB', (w * 2, h * 2), rgb(sg.get('ground', 'charcoal'))); d = ImageDraw.Draw(im); ink = rgb(sg.get('ink', 'cream')); W, H = im.size
    text = sg.get('text', name); zh = sg.get('chinese'); sub = sg.get('line'); m = H * .12; fn = sg.get('font', 'serif')
    if sg.get('border', True): d.rounded_rectangle((H * .05, H * .05, W - H * .05, H - H * .05), H * .08 if sg.get('rounded') else 2, outline=ink, width=max(3, int(H * .018)))
    if zh and sg.get('layout') != 'stack':
        zw = min(W * .34, H * .72 * len(zh)); put(d, zh, sg.get('chinese_font', 'chinese'), (m * 1.4, m * 1.5, zw, H - 3 * m), ink); x = m * 2 + zw
        put(d, text, fn, (x, m * 1.5, W - x - m * 1.5, H * (.46 if sub else .7) ), ink)
        if sub: put(d, sub, 'clean', (x, H * .68, W - x - m * 1.5, H * .15), ink)
    else:
        put(d, text, fn, (m * 1.5, m * 1.3, W - 3 * m, H * (.52 if sub or zh else .74)), ink)
        if zh: put(d, zh, sg.get('chinese_font', 'chinese'), (m * 1.5, H * .68, W - 3 * m, H * .19), ink)
        elif sub: put(d, sub, 'clean', (m * 1.5, H * .7, W - 3 * m, H * .14), ink)
    return im.resize((w, h), Image.LANCZOS)
def blade(sg, name, w, h):
    im = Image.new('RGB', (w * 2, h * 2), rgb(sg.get('ground', 'charcoal'))); d = ImageDraw.Draw(im); ink = rgb(sg.get('ink', 'cream')); W, H = im.size
    d.rectangle((W * .05, W * .05, W - W * .05, H - W * .05), outline=ink, width=4)
    zh = sg.get('chinese')
    if zh:
        n = len(zh); s = min(W * .72, (H - W * .4) / n * .92)
        cf = covers(sg.get('chinese_font', 'chinese'), zh)
        for i, c in enumerate(zh): put(d, c, cf, ((W - s) / 2, W * .2 + i * (H - W * .4) / n + ((H - W * .4) / n - s) / 2, s, s), ink)
    else:
        t = Image.new('RGB', (H, W), rgb(sg.get('ground', 'charcoal'))); put(ImageDraw.Draw(t), sg.get('text', name.split('|')[0]), sg.get('font', 'serif'), (H * .07, W * .2, H * .86, W * .6), ink); t = t.rotate(-90, expand=True); im.paste(t.crop((int(W * .1), int(W * .1), W - int(W * .1), H - int(W * .1))), (int(W * .1), int(W * .1)))
    return im.resize((w, h), Image.LANCZOS)
def plate(text, w, h):
    """LTA street-name plate: white on green"""
    im = Image.new('RGB', (w * 2, h * 2), (0, 92, 62)); d = ImageDraw.Draw(im); W, H = im.size; d.rounded_rectangle((H * .05, H * .05, W - H * .05, H * .95), H * .12, outline=(240, 240, 236), width=int(H * .035)); put(d, text, 'road', (H * .28, H * .27, W - H * .56, H * .46), (244, 244, 240)); return im.resize((w, h), Image.LANCZOS)
def collect():
    out = {}
    for p in sorted(glob.glob(f'{WORLD}/districts/*.json')):
        for o in json.load(open(p))['objects']:
            sh = o.get('shop') or {}; sg = sh.get('sign')
            if sg:
                out[sh['name']] = ('board', sg, 512, int(512 * sg.get('aspect', .2)))
                if sg.get('blade'): out[sh['name'] + '|blade'] = ('blade', sg, 72, 256)
            for q in ([o] if o.get('type') in ('street sign', 'bus stop') and o.get('name') else []): out['street:' + q['name']] = ('plate', q, 512, 84)
            for q in o.get('signs', []): out['text:' + q['text']] = ('board', q, 512, int(512 * q.get('aspect', .2)))
    return out
def main():
    os.makedirs(f'{OUT}/sheets', exist_ok=True); p = f'{OUT}/../signs.json'; old = json.load(open(p)) if os.path.exists(p) else {}; want = collect()
    used = {k: v for k, v in old.items() if k in want and v['px'][2:] == list(want[k][2:])}; G = 4; N = SIZE // 4; occ = []
    def cells(x, y, w, h): return slice(y // 4, (y + h + G) // 4), slice(x // 4, (x + w + G) // 4)
    def sheet(i):
        while len(occ) <= i: occ.append(np.zeros((N + 2, N + 2), bool))
        return occ[i]
    for v in used.values(): sheet(v['sheet'])[cells(*v['px'])] = True
    for k, (_, sg, w, h) in sorted(want.items(), key=lambda t: (-t[1][3], t[0])):
        if k in used: continue
        cw, ch = (w + G) // 4, (h + G) // 4; i = 0
        while True:
            o = sheet(i); c = np.pad(o[:N, :N].astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0))); free = (c[ch:, cw:] - c[:-ch, cw:] - c[ch:, :-cw] + c[:-ch, :-cw]) == 0
            if free.any(): y, x = np.argwhere(free)[0]; break
            i += 1
        used[k] = dict(px=[int(x) * 4, int(y) * 4, w, h], sheet=i); sheet(i)[cells(*used[k]['px'])] = True
    ims = [Image.new('RGBA', (SIZE, SIZE), (90, 90, 90, 255)) for _ in range(max(1, len(occ)))]
    for k, v in used.items():
        kind, sg, w, h = want[k]; x, y = v['px'][:2]
        t = board(sg, k, w, h) if kind == 'board' else blade(sg, k, w, h) if kind == 'blade' else plate(sg['name'].upper(), w, h)
        ims[v['sheet']].paste(t.convert('RGBA'), (x, y)); v.update(u0=(x + 1) / SIZE, u1=(x + w - 1) / SIZE, v1=1 - (y + 1) / SIZE, v0=1 - (y + h - 1) / SIZE, aspect=h / w)
    rn = np.random.default_rng(5); from scipy.ndimage import gaussian_filter
    for i, im in enumerate(ims):
        a = np.asarray(im).astype(float); n = gaussian_filter(rn.normal(size=(SIZE, SIZE)), 1.2) * 3 + gaussian_filter(rn.normal(size=(SIZE, SIZE)), 14) * 55 + gaussian_filter(rn.normal(size=(SIZE, SIZE)), (40, 2)) * 40
        a[..., :3] = np.clip(a[..., :3] * (1 + np.clip(n, -14, 10)[..., None] / 100), 0, 255); ims[i] = Image.fromarray(a.astype(np.uint8))
    for i, im in enumerate(ims): im.save(f'{OUT}/sheets/signs_{i}_color.png')
    s = json.dumps(used, indent=0, sort_keys=True)
    if not os.path.exists(p) or open(p).read() != s: open(p, 'w').write(s)
    q = f'{OUT}/sheets/signs_count.json'; open(q, 'w').write(str(len(ims))); print(len(used), 'signs on', len(ims), 'sheets')
if __name__ == '__main__': main()
