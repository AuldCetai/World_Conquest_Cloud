"""Generate small, deterministic privilege glyphs; no background assets change."""
from pathlib import Path
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[1]


def build():
    folder=ROOT/'assets/ui/privileges';folder.mkdir(parents=True,exist_ok=True)
    names=('land_rights','hereditary_offices','chartered_towns','guild_rights',
           'temple_endowments','religious_autonomy','village_councils','customary_rights')
    for name in names:
        image=Image.new('RGBA',(128,128));draw=ImageDraw.Draw(image)
        gold='#efd18a';blue='#76bec8';white='#ece8dc'
        def line(points,color=gold,width=6):draw.line(points,fill=color,width=width,joint='curve')
        if name=='land_rights':
            draw.polygon([(18,58),(64,40),(110,58),(64,82)],outline=gold,width=6)
            line([(18,78),(64,102),(110,78)],blue);line([(64,60),(64,14)],white)
            draw.polygon([(67,14),(101,22),(67,35)],fill=gold)
        elif name=='hereditary_offices':
            draw.polygon([(22,35),(43,54),(64,22),(85,54),(106,35),(96,88),(32,88)],outline=gold,width=6)
            line([(32,103),(96,103)],white)
            for x in (43,64,85):draw.ellipse((x-4,66,x+4,74),fill=blue)
        elif name=='chartered_towns':
            draw.rectangle((28,49,100,105),outline=gold,width=6)
            draw.polygon([(18,49),(64,16),(110,49)],outline=white,width=6)
            draw.rectangle((53,76,75,105),outline=blue,width=5)
            for x in (39,84):draw.rectangle((x-5,60,x+5,70),fill=gold)
        elif name=='guild_rights':
            line([(30,103),(91,25)],gold,12)
            draw.polygon([(69,14),(107,44),(95,59),(57,29)],fill=white)
            line([(28,42),(92,102)],blue,9)
        elif name=='temple_endowments':
            draw.polygon([(16,40),(64,14),(112,40)],outline=gold,width=6)
            for x in (32,64,96):line([(x,50),(x,98)],white,7)
            line([(18,105),(110,105)],gold,8)
        elif name=='religious_autonomy':
            draw.ellipse((37,37,91,91),outline=gold,width=6)
            for a,b in [((64,12),(64,28)),((64,100),(64,116)),((12,64),(28,64)),((100,64),(116,64)),((25,25),(37,37)),((91,91),(103,103)),((25,103),(37,91)),((91,37),(103,25))]:line([a,b],white,5)
            line([(50,64),(60,75),(79,51)],blue,6)
        elif name=='village_councils':
            for x,y in ((34,40),(94,40),(64,25)):
                draw.ellipse((x-10,y-10,x+10,y+10),outline=gold,width=5)
                draw.arc((x-18,y+16,x+18,y+55),180,360,fill=white,width=6)
            draw.ellipse((20,83,108,111),outline=blue,width=6)
        else:
            draw.rounded_rectangle((29,19,100,110),radius=8,outline=gold,width=6)
            draw.ellipse((20,19,43,39),outline=white,width=5)
            for y in (49,66,83):line([(44,y),(85,y)],blue,5)
        image.resize((32,32),Image.Resampling.LANCZOS).save(folder/(name+'.png'))


if __name__=='__main__':build()
