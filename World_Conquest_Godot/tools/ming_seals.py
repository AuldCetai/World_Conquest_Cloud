"""Bake the campaign's 17 heraldic counters from the command seal characters."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageColor
from ming_survey import HERE, REALMS
import sys
def seals(font):
    path=HERE/'assets/flags/countries'
    path.mkdir(parents=True,exist_ok=True)
    for i,(tag,title,capital,lon,lat,color,*_) in enumerate(REALMS):
        ink='#63201c' if i==0 else '#471d19'
        silk='#ffcf73' if i==0 else color
        gold='#fbe2a5'
        image=Image.new('RGB',(384,256),silk)
        pen=ImageDraw.Draw(image)
        for k in range(7):
            x=k*6+36
            pen.line((x,16,x+28,44,x,72,x+28,100,x,128,x+28,156,x,184,x+28,212,x,240), fill=ink,width=2)
            pen.line((384-x,16,356-x,44,384-x,72,356-x,100,384-x,128,356-x,156,384-x,184,356-x,212,384-x,240),fill=ink,width=2)
        pen.rectangle((0,0,383,255),outline=ink,width=9)
        pen.rectangle((13,13,370,242),outline=gold,width=4)
        pen.ellipse((87,23,297,233),fill=ink,outline=gold,width=6)
        glyph='明燕遼晉秦甘魯豫楚蜀滇黔桂粵贛閩吳'[i]
        face=ImageFont.truetype(font,145)
        x,y,u,v=pen.textbbox((0,0),glyph,font=face)
        pen.text((192-(x+u)/2,128-(y+v)/2),glyph,font=face,fill=gold)
        image.save(path/(tag+'.png'),optimize=True)
if __name__=='__main__':seals(sys.argv[1] if len(sys.argv)>1 else 'C:/Windows/Fonts/msyhbd.ttc')
