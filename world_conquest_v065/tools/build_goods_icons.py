"""Reproducible code-native commodity and workshop assets, no font dependency."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.goods_visuals import icon,COLORS
from core.goods_market import RECIPES
from PIL import Image,ImageDraw

def build():
    goods=ROOT/'assets/ui/goods';buildings=ROOT/'assets/ui/buildings'
    goods.mkdir(parents=True,exist_ok=True);buildings.mkdir(parents=True,exist_ok=True)
    for g in COLORS:icon(g,64).save(goods/f'{g}.png')
    for g in RECIPES:
        im=Image.new('RGBA',(40,36));d=ImageDraw.Draw(im)
        d.rectangle((4,14,36,34),fill='#9a8d72',outline='#d7d4c5',width=1)
        d.polygon([(2,15),(20,4),(38,15)],fill='#735044',outline='#d7d4c5')
        d.rectangle((29,2,34,10),fill='#9a8d72');d.rectangle((17,24,23,34),fill='#22333e')
        product=icon(g,20);im.alpha_composite(product,(10,12));im.save(buildings/f'{g}.png')
if __name__=='__main__':build()
