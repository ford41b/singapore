"""Draws a labelled plan of the saved map data. plot.py x0 y0 x1 y1 scale out.png"""
import sys
from PIL import Image, ImageDraw, ImageFont
from osm import Osm
x0,y0,x1,y1,s=map(float,sys.argv[1:6]); out=sys.argv[6]
o=Osm('core'); W,H=int((x1-x0)*s),int((y1-y0)*s)
im=Image.new('RGB',(W,H),(245,243,236)); d=ImageDraw.Draw(im)
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',11)
P=lambda p:((p[0]-x0)*s,(y1-p[1])*s)
def poly(g,**k):
    for q in (g.geoms if hasattr(g,'geoms') else [g]):
        if q.geom_type=='Polygon': d.polygon([P(p) for p in q.exterior.coords],**k)
for k,i,t,g in o.areas(lambda t:t.get('natural')=='water' or t.get('waterway')=='riverbank'): poly(g,fill=(160,200,230))
for k,i,t,g in o.areas(lambda t:t.get('leisure') in('park','garden') or t.get('landuse')=='grass'): poly(g,fill=(210,232,200))
for k,i,t,g in o.areas(lambda t:t.get('highway')=='pedestrian' or t.get('place')=='square' or t.get('area:highway')): poly(g,fill=(232,225,240),outline=(180,170,200))
for i,t,p in o.lines(lambda t:'highway' in t):
    w={'primary':8,'secondary':7,'tertiary':6,'residential':5,'unclassified':5,'service':3}.get(t['highway'],1)
    d.line([P(q) for q in p],fill=(150,150,150) if w>1 else (200,120,120),width=w)
for k,i,t,g in o.areas(lambda t:'building' in t or 'building:part' in t):
    poly(g,fill=(225,200,170) if 'building' in t else None,outline=(120,80,50))
for k,i,t,g in o.areas(lambda t:'building' in t):
    c=g.representative_point(); lab=(t.get('name') or t.get('addr:housenumber') or '')[:26]
    if t.get('building:levels') : lab+=' L'+t['building:levels']
    if t.get('height'): lab+=' H'+t['height']
    if g.area>30 and lab.strip(): d.text(P((c.x,c.y)),lab,fill=(60,20,0),font=f,anchor='mm')
for i,t,p in o.points(lambda t:t.get('natural')=='tree'): x,y=P(p); d.ellipse((x-3,y-3,x+3,y+3),fill=(40,140,50))
for i,t,p in o.points(lambda t:t.get('highway')=='street_lamp'): x,y=P(p); d.ellipse((x-2,y-2,x+2,y+2),fill=(230,160,0))
for i,t,p in o.lines(lambda t:'highway' in t and 'name' in t):
    m=p[len(p)//2]; d.text(P(m),t['name'],fill=(20,20,160),font=f,anchor='mm')
im.save(out); print(W,H)
