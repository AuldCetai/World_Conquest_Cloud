"""Build the four replaceable location image badges (no gameplay data)."""
from pathlib import Path
from PIL import Image,ImageDraw

def build():
    folder=Path(__file__).resolve().parents[1]/'assets/ui/location_icons'
    folder.mkdir(parents=True,exist_ok=True)
    for role in ('terrain','vegetation','weather','climate'):
        image=Image.new('RGBA',(128,128));d=ImageDraw.Draw(image)
        d.rounded_rectangle((2,2,125,125),radius=22,fill='#eee5d3',outline='#695e50',width=5)
        if role=='terrain':
            d.polygon([(15,102),(54,26),(76,66),(91,48),(114,102)],fill='#827263')
            d.polygon([(43,48),(54,26),(66,48),(55,44)],fill='#fff9eb')
        elif role=='vegetation':
            d.line((64,56,64,108),fill='#77583b',width=12)
            d.ellipse((26,20,102,88),fill='#557646')
            d.ellipse((18,44,70,94),fill='#638653');d.ellipse((62,38,110,92),fill='#638653')
        elif role=='weather':
            d.ellipse((26,24,76,74),fill='#cd9b36')
            d.line((51,12,51,19),fill='#cd9b36',width=6)
            d.ellipse((34,55,83,100),fill='#91a5b2');d.ellipse((63,44,108,100),fill='#91a5b2')
            d.rounded_rectangle((23,76,112,103),radius=12,fill='#91a5b2')
        else:
            d.rounded_rectangle((50,17,78,88),radius=13,fill='#fdf9ed',outline='#715f51',width=6)
            d.ellipse((40,72,88,116),fill='#b36b51')
            d.line((64,42,64,92),fill='#b36b51',width=10)
            for y in (30,46,62):d.line((83,y,99,y),fill='#715f51',width=5)
        image.resize((32,32),Image.Resampling.LANCZOS).save(folder/f'{role}.png')
if __name__=='__main__':build()
