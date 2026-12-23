"""Offline geometry evidence, not a game screenshot or GUI performance test."""
from pathlib import Path
from PIL import Image,ImageDraw
import shapely as g
from regional_density_rebuild import ROOT,read,shape,parts
from test_seaways_v273 import CoastalRestoration

def draw(w,land,water,crop,path):
    image=Image.new('RGB',(1400,950),'#122c3a');pen=ImageDraw.Draw(image)
    x,y,width,height=crop
    def project(p):return ((p[0]-x)*1400/width,(p[1]-y)*950/height)
    window=g.box(x,y,x+width,y+height)
    for shapes,color in [(water,'#245467'),(land,'#8e9b65')]:
        for i,s in shapes.items():
            if not s.intersects(window):continue
            for poly in parts(s.intersection(window)):
                pen.polygon([project(p) for p in poly.exterior.coords],fill=color,outline='#506a72' if shapes is water else '#343f35',width=1)
                for hole in poly.interiors:pen.polygon([project(p) for p in hole.coords],fill='#122c3a')
    for i,s in land.items():
        if not s.intersects(window):continue
        for n in w['provinces'][i].get('neighbors',[]):
            if n not in land or i>=n or w['provinces'][i]['owner']==w['provinces'][n]['owner']:continue
            lines=g.intersection(s.boundary,land[n].boundary)
            for line in g.get_parts(lines):
                if line.geom_type=='LineString':pen.line([project(p) for p in line.coords],fill='#121b21',width=3)
    pen.rectangle((0,0,1400,32),fill='#17232b');pen.text((10,10),path.stem.replace('_',' ')+' | offline geometry view',fill='white')
    image.save(path)

def main():
    CoastalRestoration.setUpClass();current=CoastalRestoration
    backup=Path('C:/Riski/backups/before_v273_seaways');old=read(backup/'data/scenarios/japan_1400/campaign_frontier.json')
    src=read(ROOT/'data/scenarios/japan_1400/polygons.json')['polygons']
    for m in old['region_modules']:src.update(read(backup/m['geometry'].removeprefix('res://'))['polygons'])
    water={i:shape(src[i]) for i,p in old['provinces'].items() if p.get('water')}
    folder=ROOT/'reports/seaways_v273'
    for region,crop in [('east_asia',(-2300,300,5500,4600)),('north_pacific',(1500,-2200,8000,5500))]:
        draw(old,current.land,water,crop,folder/(region+'_before.png'))
        draw(current.w,current.land,current.water,crop,folder/(region+'_after.png'))
if __name__=='__main__':main()
