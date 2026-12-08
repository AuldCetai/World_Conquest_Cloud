"""Native Tk chunk seams versus one independently composited image, including fractional pans."""
import sys,json,ctypes
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from PIL import Image,ImageDraw,ImageTk,ImageGrab,ImageChops
root=tk.Tk();root.geometry('1040x810+5+5');root.title('Chunk seam diagnostic');canvases=[tk.Canvas(root,width=512,height=768,highlightthickness=0,bg='#537349') for _ in range(2)]
for c in canvases:c.pack(side='left')
source=Image.new('RGBA',(1050,1560));d=ImageDraw.Draw(source)
for y in range(source.height):d.line((0,y,source.width,y),fill=(y%256,(y*3)%256,(y*7)%256,255 if y%7 else 128))
for x in range(0,1050,37):d.line((x,0,x+400,1559),fill='#8d4bad',width=2)
photo=ImageTk.PhotoImage(source);tiles=[]
for y in range(0,source.height,512):
 for x in range(0,source.width,512):tiles.append(((x,y),ImageTk.PhotoImage(source.crop((x,y,min(x+512,source.width),min(y+512,source.height))))))
results=[];errors=[]
try:
 for raw in ((0,0),(.5,.5),(-.5,-.5),(0,-.5),(0,-256.5),(0,-512.5),(-128.5,-256.5),(-256.49,-511.51),(13.25,29.75)):
  for snapped in (False,True):
   pan=tuple(round(v) for v in raw) if snapped else raw
   for c in canvases:c.delete('all')
   canvases[0].create_image(*pan,anchor='nw',image=photo)
   for (x,y),tile in tiles:canvases[1].create_image(x+pan[0],y+pan[1],anchor='nw',image=tile)
   root.update();ctypes.windll.dwmapi.DwmFlush()
   images=[ImageGrab.grab(window=c.winfo_id()).convert('RGB') for c in canvases];diff=ImageChops.difference(*images);box=diff.getbbox()
   rows=[y for y in range(diff.height) if diff.crop((0,y,diff.width,y+1)).getbbox()]
   results.append(dict(input_pan=raw,snapped=snapped,pan=pan,bbox=box,different_rows=rows[:30],row_count=len(rows)))
   if snapped and box:errors.append((raw,box))
   if box and not snapped:diff.save(Path(__file__).resolve().parents[1]/'validation_current/chunk_seam_native_diff.png')
finally:root.destroy()
path=Path(__file__).resolve().parents[1]/'validation_current/chunk_seam_native.json';path.write_text(json.dumps(results,indent=2));print(json.dumps(results));assert not errors,errors
