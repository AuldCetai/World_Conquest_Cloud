"""Native setup-only regression; no map renderer or simulation benchmark."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import tkinter as tk
from tkinter import ttk
from PIL import ImageGrab
source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig')
e={'__name__':'__main__','__file__':str(ROOT/'world_conquest_v065_game.py')}
def widgets(parent):
 for w in parent.winfo_children():yield w;yield from widgets(w)
def probe():
 root=e['root'];errors=[];root.report_callback_exception=lambda *args:errors.append(str(args));root.update()
 try:
  dialog=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and 'Setup' in w.title())
  allw=list(widgets(dialog));texts=[w.cget('text') for w in allw if isinstance(w,(tk.Label,tk.LabelFrame))]
  assert not any('Starting Military State' in text or 'Game Rules' in text for text in texts)
  country=next(w for w in allw if isinstance(w,ttk.Combobox) and any(str(v).startswith('SWED ') for v in w.cget('values')))
  box=country.master;flag=next(w for w in box.winfo_children() if isinstance(w,tk.Label) and w.grid_info().get('column')==3)
  color=next(w for w in box.winfo_children() if isinstance(w,tk.Button))
  for choice in list(country.cget('values'))[:2]:
   country.set(choice);country.event_generate('<<ComboboxSelected>>');root.update();tag=str(choice).split(' ')[0]
   assert flag.image==e['_location_flag_photo'](tag)
   assert color.cget('background')==e['COUNTRY_BY_TAG'][tag]['color']
   assert flag.winfo_rootx()>country.winfo_rootx() and color.winfo_rootx()>country.winfo_rootx()
  from core.graphics_lab_ui import apply_theme
  apply_theme(root,'Dark');root.update();assert color.cget('background')==e['COUNTRY_BY_TAG'][tag]['color']
  apply_theme(root);root.update()
  start=next(w for w in allw if isinstance(w,tk.Button) and w.cget('text')=='Start Game')
  assert start.master.winfo_rootx()>box.winfo_rootx()+box.winfo_width()
  assert len([w for w in start.master.winfo_children() if isinstance(w,tk.Button)])==4
  assert not errors,errors
  ImageGrab.grab(window=dialog.winfo_id()).save(ROOT/'validation_current/start_menu_v230_1.png')
  (ROOT/'validation_current/start_menu_v230_1.json').write_text(json.dumps({'passed':True,'native_tk':True,'tag_flag_and_color':True,'right_action_column':True,'rules_military_removed':True,'renderer_tested':False,'errors':errors},indent=2))
  print('Native setup layout, flag/color updates and theme preservation passed.')
 finally:root.destroy()
e['_setup_probe']=probe
exec(compile(source.replace('root.mainloop()','_setup_probe()'),str(ROOT/'world_conquest_v065_game.py'),'exec'),e)
