"""Before/after offline geography views, with identical land and map frames."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import shapely as g
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'reports/seazones_v265'
def read(path):return json.loads(path.read_bytes())
def water(root):return {i:g.from_wkb(bytes.fromhex(value)) for i,value in json.loads(zlib.decompress((root/'data/regions/seaways/water_geometry.json.z').read_bytes())).items()}
def parts(s):
    if s.geom_type=='Polygon':yield s
    else:
        for p in getattr(s,'geoms',[]):yield from parts(p)
def draw(snapshot):
    world=read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json');ps=world['provinces']
    land=read(ROOT/'data/scenarios/japan_1400/polygons_current.json')['polygons']
    for spec in world['region_modules']:
        if spec['id']!='seaways':land.update(read(ROOT/spec['geometry'].removeprefix('res://'))['polygons'])
    old,new=water(snapshot),water(ROOT)
    x,y,width,height=world['world_rect']
    views={'expanded_coast':(x,y,x+width,y+height),'japan':(-85,-30,2950,2355)}
    for view,(x0,y0,x1,y1) in views.items():
        scale=min(1000/(x1-x0),760/(y1-y0))
        def xy(coords):return [(20+(a-x0)*scale,48+(b-y0)*scale) for a,b in coords]
        for phase,shapes in [('before',old),('after',new)]:
            image=Image.new('RGB',(1040,830),'#163542');canvas=ImageDraw.Draw(image)
            for i,s in sorted(shapes.items(),key=lambda kv:kv[1].area,reverse=True):
                raw=hashlib.sha256(i.encode()).digest();color=(25+raw[0]%15,60+raw[1]%22,74+raw[2]%22)
                for p in parts(s):canvas.polygon(xy(p.exterior.coords),fill=color,outline='#75a0a9',width=1)
            for rings in land.values():
                for ring in rings:canvas.polygon(xy(ring),fill='#b9b08a',outline='#565d51',width=1)
            canvas.rectangle((0,0,1040,42),fill='#163542')
            canvas.text((12,8),f'{view.replace("_"," ").title()} - {phase}: {len(shapes)} water locations',fill='white')
            canvas.text((12,24),'Offline geometry view; same land/frame. Arctic retained.',fill='white')
            image.save(REPORT/f'{view}_{phase}.png')
        pair=Image.new('RGB',(2080,830));pair.paste(Image.open(REPORT/f'{view}_before.png'),(0,0));pair.paste(Image.open(REPORT/f'{view}_after.png'),(1040,0));pair.save(REPORT/f'{view}_comparison.png')
    print('Saved expanded-coast and Japan comparisons')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--snapshot',type=Path,required=True);draw(parser.parse_args().snapshot)
