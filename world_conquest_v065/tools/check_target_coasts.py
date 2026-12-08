"""Reproducible native England/Iceland overlays; source coordinates are untouched."""
import sys,json
from pathlib import Path
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from renderer_next.source import load_map

def main():
    geometry,_,background=load_map('world_1401_1350')
    Image.MAX_IMAGE_PIXELS=None
    with Image.open(background) as native:
        scale=native.width/geometry.size[0]
        regions={'England':(1435,300,1530,375),'Iceland':(1270,190,1380,255),
                 'Ireland':(1400,310,1460,355),'Sardinia_Corsica':(1555,375,1605,455),
                 'Sicily':(1590,445,1640,495),'Madagascar':(1850,915,1930,1050),
                 'Japan':(2540,365,2715,560),'Newfoundland':(1000,300,1100,415)}
        previews=[]
        for name,bounds in regions.items():
            box=tuple(round(v*scale) for v in bounds)
            crop=native.crop(box).convert('RGB');draw=ImageDraw.Draw(crop)
            ids=[]
            for province in geometry.provinces:
                if not province.land:continue
                if bounds[0]<province.center[0]<bounds[2] and bounds[1]<province.center[1]<bounds[3]:ids.append(province.id)
                for ring in province.rings:
                    draw.line([(x*scale-box[0],y*scale-box[1]) for x,y in (*ring,ring[0])],fill='#ffff00',width=1)
            crop.save(ROOT/f'validation_current/island_target_v144_{name}.png')
            preview=crop.copy();preview.thumbnail((360,240))
            panel=Image.new('RGB',(380,270),'#152531');panel.paste(preview,(10,25))
            ImageDraw.Draw(panel).text((10,7),name,fill='white');previews.append(panel)
            print(name,ids)
        montage=Image.new('RGB',(380*4,270*2))
        for i,panel in enumerate(previews):montage.paste(panel,((i%4)*380,(i//4)*270))
        montage.save(ROOT/'validation_current/coast_review_v145.png')

if __name__=='__main__':main()
