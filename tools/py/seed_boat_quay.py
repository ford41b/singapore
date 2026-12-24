"""One-off: turns the mapped Boat Quay fronts into editable world objects. Never overwrites an object that exists."""
import sys, os, re, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osm import Osm; from fronts import fronts; import worldio
from shapely.ops import unary_union
from mesh import rng_of
o = Osm('core'); river = unary_union([g for k, i, t, g in o.areas(lambda t: t.get('natural') == 'water') if g.area > 5000])
F = fronts(o, 'Boat Quay', river)
F['29'] = dict(osm='between 28 and 30', front=[F['28']['front'][1], F['30']['front'][0]], depth=21.8); F['33'] = dict(osm='between 32 and 34', front=[F['32']['front'][1], F['34']['front'][0]], depth=21.8)
NAMES = [('River Lantern','bar','船燈'),('Ah Seng Kopi','restaurant','阿成'),('The Tidewater','pub',None),('Golden Carp','restaurant','金鯉'),('Copper Still','bar',None),('Lotus & Lime','restaurant',None),('Bumboat Tavern','pub',None),('Nine Tigers','bar','九虎'),('Saffron Quay','restaurant',None),('Old Godown','bar','老棧'),('Harbour Moon','restaurant','海月'),('Tamarind House','restaurant',None),
 ('Kite & Anchor','pub',None),('Pearl River','restaurant','珠江'),('Monsoon Room','bar',None),('Teak & Tin','bar',None),('Lucky Pomelo','restaurant','吉柚'),('Seven Junks','bar','七帆'),('Mangrove','restaurant',None),('The Stevedore','pub',None),('Jade Rabbit','bar','玉兔'),('Spice Ledger','restaurant',None),('Blue Ginger Quay','restaurant',None),('Red Sampan','bar','紅舢'),
 ('Hup Lee','restaurant','合利'),('Night Heron','bar',None),('Tiger Lily','restaurant',None),('Quayside Nine','pub',None),('Salt & Rattan','restaurant',None),('Ember Yard','bar',None),('Wok & Wharf','restaurant','鑊氣'),('Paper Crane','bar','紙鶴'),('Mooring','pub',None),('Straits Table','restaurant',None),('Indigo Vat','bar',None),('Kampong Kitchen','restaurant',None),('Lion Gate','pub','獅門'),
 ('Orchid Tea','restaurant','蘭茶'),('Barge No. 5','bar',None),('Cinnabar','bar','朱砂'),('Nutmeg','restaurant',None),('Hawksbill','pub',None),('Eighth Bell','pub',None),('Rice & Reed','restaurant',None),('Vermilion','bar',None),('Lighterman','pub',None),('Moon Gate','restaurant','月門'),('Palm & Prow','bar',None),('Tin Dredger','bar',None),('Fishtail','restaurant','魚尾'),('Sago Lane Social','bar',None),('Betel Nut','bar',None),('Junk Rig','pub',None),('Five Foot Way','bar','五脚基'),('Longan','restaurant','龍眼'),('Belacan','restaurant',None),('Sea Almond','restaurant',None),('Kingfisher','pub',None),('Rattan Room','bar',None),('Gambier','bar',None)]
COL = ['cream','pale mint','white','pale yellow','blush pink','pale blue','ivory','apricot','sage','butter yellow','off white','sky blue','peach','stone','rose','pale grey','ochre','lavender','terracotta','faded teal']
SH = ['dark green','teal','white','chocolate','faded teal','bottle green','slate blue','oxblood','jade','navy','grey','teak','olive','cream','brick red','dark brown']
ST = ['late','second transitional','first transitional','late','second transitional','art deco','first transitional','late','early','second transitional']
TL = ['terracotta floor','star tiles','concrete floor','flower tiles','terracotta floor','terrazzo','clay pavers']
FR = ['open bar','folding doors','open bar','glazed','folding doors','open bar','traditional','open bar','glazed']
FONT = ['serif','condensed','script','roman','round','clean','deco','brush']; GR = [('charcoal','cream'),('bottle green','gold'),('oxblood','cream'),('cream','oxblood'),('navy','white'),('black','mustard'),('teal','ivory'),('teak','cream'),('white','navy'),('chinese red','gold')]
keys = sorted(F, key=lambda s: int(re.match(r'\d+', s).group())); objs = []; lc = ls = None
for n, k in enumerate(keys):
    v = F[k]; r = rng_of('boat-quay', k); W = float(np.hypot(*(np.array(v['front'][1]) - v['front'][0])))
    def pick(L, last=None):
        while True:
            x = L[int(r.integers(len(L)))]
            if x != last: return x
    c = lc = pick(COL, lc); s = ls = pick(SH, ls); st = ST[int(r.integers(len(ST)))]; name, kind, zh = NAMES[n % len(NAMES)]; g, ink = GR[int(r.integers(len(GR)))]; fl = 3 if r.random() < .8 else 2
    front = pick(FR); nb = 3 if st in ('late', 'second transitional', 'art deco') and W > 4.4 else 2; lit = [[a, i] for a in range(fl - 1) for i in range(nb) if r.random() < .33]
    state = {f'{a}-{i}': ['ajar', 'open', 'half', 'open'][int(r.integers(4))] for a in range(fl - 1) for i in range(nb) if r.random() < .4 or [a, i] in lit}
    ob = dict(id=f'boat-quay/shophouse-{k}', type='shophouse', description=f'{fl}-storey {c} shophouse with {s} shutters, {name} on the ground floor', front=v['front'], depth=min(22, v['depth']), ground=1.75, floors=fl, style=st, colour=c, trim=pick(['white', 'cream', 'ivory', 'off white']), frames=pick(['cream', 'white', s]), wear=round(float(r.uniform(.25, .85)), 2),
      shutters=dict(colour=s, kind='louvred' if r.random() < .8 else 'panelled', default='closed', state=state), windows=dict(bays=nb, lit=lit, balustrade=pick(['ceramic', 'iron', 'plaster', 'ceramic']), baluster_colour=pick(['jade', 'teal', 'white', 'bottle green'])),
      five_foot_way=dict(depth=2.3, tiles=pick(TL), light=pick(['lantern', 'downlights', 'lantern', 'tube'])),
      shop=dict(name=name, kind=kind, front=front, walls=pick(['oxblood', 'dark green', 'warm grey', 'cream', 'slate blue', 'terracotta', 'charcoal']), ceiling=pick(['dark grey', 'charcoal', 'cream', 'teak']), accent=pick(['teak', 'dark brown', 'bottle green', 'navy']), floor=pick(['concrete floor', 'terrazzo', 'terracotta floor', 'star tiles']),
        sign=dict(ground=g, ink=ink, font=pick(FONT), lit=bool(r.random() < .55), place='beam' if r.random() < .75 else 'inner', aspect=.2, width=round(float(r.uniform(2.3, 3.4)), 1), **(dict(chinese=zh, chinese_font=pick(['chinese', 'chinese brush', 'chinese bold'])) if zh else {}), **(dict(blade=True) if r.random() < .5 else {}))),
      roof=dict(type='parapet' if st == 'art deco' else 'pitched', **(dict(year=str(int(r.integers(1924, 1938))), steps=2, height=.9) if st == 'art deco' else {}), **(dict(jack=True) if r.random() < .2 and st != 'art deco' else {})),
      extras=['downpipe'] + (['wall lamps'] if r.random() < .35 else []) + ([dict(kind='aircon', x=round(float(r.uniform(.8, W - .8)), 2), z=.3)] if r.random() < .3 else []) + ([dict(kind='cables', count=int(r.integers(2, 5)))] if r.random() < .6 else []) + ([dict(kind='awning', colour=pick(['bottle green', 'oxblood', 'navy', 'cream']), stripe='cream', reach=1.6)] if r.random() < .22 else []) + ([dict(kind='plants', count=2)] if r.random() < .3 else []), source=v['osm'])
    objs.append(ob)
p = worldio.path('boat-quay'); d = worldio.read('boat-quay') if os.path.exists(p) else dict(district='boat-quay', name='Boat Quay', description='The curved row of shophouses on the south bank of the Singapore River, from UOB Plaza to Elgin Bridge.', objects=[])
have = {x['id'] for x in d['objects']}; d['objects'] += [x for x in objs if x['id'] not in have]; worldio.write('boat-quay', d); print(len(d['objects']))
