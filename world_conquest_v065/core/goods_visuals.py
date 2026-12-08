"""Shared, cached commodity pictograms for Tk, editor and retained GL atlas."""
import json
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CATALOG=json.loads((ROOT/'data/content/trade_goods.json').read_text(encoding='utf-8'))
COLORS=CATALOG['colors']

def label(good):return good.replace('_',' ').title()

def tooltip(good):
    return label(good)+('\n'+CATALOG['descriptions'][good] if good in CATALOG.get('descriptions',{}) else '')

@lru_cache(maxsize=96)
def icon(good,size=32):
    from PIL import Image,ImageDraw
    if good not in COLORS:raise ValueError('Unknown commodity')
    im=Image.new('RGBA',(64,64));d=ImageDraw.Draw(im);c=COLORS[good];ink='#15222b'
    d.rounded_rectangle((2,2,62,62),radius=12,fill=ink,outline=c,width=2)
    if good in ('gold','silver','iron','copper'):
        d.polygon([(12,43),(20,25),(45,25),(53,43)],fill=c,outline='white');d.line((20,25,27,34,53,43),fill=ink,width=2)
    elif good in ('gems','jewelry'):
        d.polygon([(13,25),(23,15),(43,15),(53,25),(33,51)],fill=c,outline='white');d.line((13,25,53,25,33,51,23,15),fill='white',width=2)
        if good=='jewelry':d.arc((17,28,47,55),0,180,fill='#edc85a',width=4)
    elif good in ('cloth','fine_cloth','silk','cotton','wool'):
        if good in ('cotton','wool'):
            for x,y in ((23,31),(34,23),(43,33)):d.ellipse((x-10,y-10,x+10,y+10),fill=c,outline='white')
            d.line((32,39,32,51),fill='#90ac67',width=3)
        else:
            d.polygon([(13,19),(47,14),(51,44),(19,51)],fill=c,outline='white');d.line((24,18,29,47),fill=ink,width=3)
            if good=='fine_cloth':d.line((34,18,39,46),fill='#f1ce69',width=4)
    elif good=='livestock':
        d.rectangle((16,26,46,44),fill=c,outline='white');d.ellipse((39,20,54,38),fill=c,outline='white')
        d.line((42,24,38,15),fill='white',width=3);d.line((49,23,54,15),fill='white',width=3)
        for x in (20,40):d.rectangle((x,41,x+4,53),fill=c)
        d.ellipse((47,26,50,29),fill=ink)
    elif good=='fruit':
        for x,y in ((25,23),(37,23),(19,33),(31,33),(43,33),(25,43),(37,43),(31,51)):
            d.ellipse((x-6,y-6,x+6,y+6),fill=c,outline='#eecce0')
        d.line((31,17,34,9),fill='#87b865',width=3);d.polygon([(33,12),(43,8),(46,16)],fill='#87b865')
    elif good=='wine':
        d.polygon([(18,13),(46,13),(43,33),(32,39),(21,33)],fill='#e3d4cd',outline='white')
        d.polygon([(21,23),(43,23),(40,32),(32,36),(24,32)],fill=c)
        d.line((32,38,32,51),fill='white',width=3);d.line((22,52,42,52),fill='white',width=3)
    elif good in ('paper','tools','weapons'):
        if good=='paper':
            d.polygon([(17,12),(42,12),(50,20),(50,51),(17,51)],fill=c,outline='white')
            for y in (27,34,41):d.line((23,y,43,y),fill=ink,width=2)
        elif good=='weapons':
            d.polygon([(19,48),(23,40),(43,13),(49,12),(48,20),(28,44)],fill=c,outline='white');d.line((17,35,34,48),fill='#c89a52',width=4)
        else:d.line((19,48,42,20),fill=c,width=8);d.arc((31,11,51,31),10,280,fill='white',width=5)
    elif good in ('clay','porcelain','glass','dyes','incense'):
        d.polygon([(23,15),(41,15),(38,25),(48,35),(45,50),(19,50),(16,35),(26,25)],fill=c,outline='white')
        if good=='porcelain':d.line((19,36,45,36),fill='#4387c3',width=4)
        if good=='incense':
            for x in (24,33,42):d.arc((x-3,5,x+3,22),70,250,fill='#dbd9cf',width=2)
    elif good=='wood':
        d.rectangle((28,37,36,52),fill='#b68451');d.polygon([(32,10),(13,41),(51,41)],fill=c,outline='white')
    elif good=='food':
        d.line((32,13,32,53),fill=c,width=3)
        for y in (21,31,41):
            d.ellipse((18,y-9,31,y),fill=c);d.ellipse((33,y-9,46,y),fill=c)
    elif good=='salt':d.polygon([(22,16),(42,16),(51,36),(40,49),(22,49),(13,36)],fill=c,outline='white')
    else:
        d.polygon([(18,20),(41,21),(47,31),(34,44),(16,48),(29,34)],fill=c,outline='white');d.line((18,20,23,12,34,12),fill='#79af64',width=3)
    return im.resize((size,size),Image.Resampling.LANCZOS)

_photos={}
@lru_cache(maxsize=96)
def load_icon(good,size=32):
    from PIL import Image
    if good not in COLORS:raise ValueError('Unknown commodity')
    with Image.open(ROOT/f'assets/ui/goods/{good}.png') as source:
        return source.convert('RGBA').resize((size,size),Image.Resampling.LANCZOS)

def photo(master,good,size=24):
    from PIL import ImageTk
    key=(id(master.tk),good,size)
    if key not in _photos:_photos[key]=ImageTk.PhotoImage(load_icon(good,size),master=master)
    return _photos[key]

def workshop_photo(master,good):
    from PIL import ImageTk,Image
    key=(id(master.tk),'workshop',good)
    if key not in _photos:
        with Image.open(ROOT/f'assets/ui/buildings/{good}.png') as source:
            _photos[key]=ImageTk.PhotoImage(source.copy(),master=master)
    return _photos[key]
