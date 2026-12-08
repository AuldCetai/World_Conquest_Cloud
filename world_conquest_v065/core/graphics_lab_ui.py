"""Selectable laboratory skins. Applied at widget creation/map, never per frame."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk
SETTINGS=Path(__file__).resolve().parents[1]/'graphics_ui_settings.json'
PALETTES={
 'Brown–Silver':dict(bg='#ded6c9',panel='#cec5b6',field='#f3eee6',text='#302d29',muted='#625c53',accent='#78634c',button='#c0b9ad',hover='#ece6db',selected='#a89d8b'),
 'Dark':dict(bg='#1b2832',panel='#263945',field='#14232d',text='#eee9dd',muted='#bac4c6',accent='#e8d2a3',button='#314955',hover='#47616b',selected='#3a505b')}
NEUTRALS={'#1b2832','#1b2832','#202733','#17212b','#17202c','#111820','#1b2832','#15222c','#202f39','#14232d','#263945','#202833','#1c2430','#202b38','#18212c','#1f2937','#111827','#17212b'}

def palette(root):return PALETTES[getattr(root,'_lab_theme','Brown–Silver')]

def skin_widget(widget):
 if not isinstance(widget,tk.Misc) or getattr(widget,'_lab_semantic',False):return
 root=widget._root();p=palette(root)
 if isinstance(widget,(ttk.Widget,tk.Tk)):return
 try:
  opts=widget.configure()
  if not hasattr(widget,'_lab_original'):
   widget._lab_original={k:str(widget.cget(k)) for k in ('background','foreground','activebackground','activeforeground','selectcolor','insertbackground') if k in opts}
  original=widget._lab_original;light=root._lab_theme!='Dark';changes={}
  for key,value in original.items():
   if not light:
    if key=='background' and value in {v[k] for v in PALETTES.values() for k in ('bg','panel','field')}:changes[key]=p['bg']
    elif key=='foreground' and value in {v[k] for v in PALETTES.values() for k in ('text','muted','accent')}:changes[key]=p['text']
    else:changes[key]=value
    continue
   if key=='background' and (str(value).lower() in NEUTRALS or str(value).lower() in {v[k] for v in PALETTES.values() for k in ('bg','panel','field')} or isinstance(widget,(tk.Button,tk.Menubutton,tk.Menu,tk.Entry,tk.Listbox,tk.Checkbutton,tk.Radiobutton,tk.Spinbox,tk.Toplevel,tk.Frame))):changes[key]=p['field'] if isinstance(widget,(tk.Entry,tk.Listbox,tk.Spinbox)) else p['bg']
   elif key=='foreground' and str(value).lower() in {'white','#ffffff','#eee9dd','#f0f3f8','#f2e5d5','#cbd5e1','#ffd166','#aab8ca','#e8d2a3','#bac4c6','#c7c7bc','#f3ead4','#f1dba9','#aab7ca','#e8c994','#302d29','#625c53','#78634c'}:changes[key]=p['text']
   elif key=='activebackground':changes[key]=p['hover']
   elif key=='activeforeground':changes[key]=p['text']
   elif key=='selectcolor':changes[key]=p['field']
   elif key=='insertbackground':changes[key]=p['text']
  if light and 'foreground' in original and 'foreground' not in changes:
   # Preserve semantic hue while making pastel status text readable on parchment.
   try:
    rgb=widget.winfo_rgb(original['foreground'])
    if max(rgb)>40000:
     changes['foreground']='#'+''.join(f'{int(c/65535*100):02x}' for c in rgb)
   except tk.TclError:pass
  widget.configure(**changes)
  if isinstance(widget,tk.Toplevel):
   widget.configure(highlightthickness=2,highlightbackground=p['accent'],highlightcolor=p['accent'],borderwidth=1,relief='solid')
  if isinstance(widget,(tk.Button,tk.Entry,tk.Spinbox)):
   widget.configure(highlightthickness=1,highlightbackground=p['panel'],highlightcolor=p['accent'])
 except (tk.TclError,AttributeError):pass

def apply_theme(root,name=None,persist=False):
 if name is None:
  try:name=json.loads(SETTINGS.read_text(encoding='utf-8')).get('theme')
  except (OSError,ValueError):pass
 name=name if name in PALETTES else 'Brown–Silver';root._lab_theme=name;p=palette(root)
 root.option_add('*Font',('Segoe UI',10));style=ttk.Style(root);style.theme_use('clam')
 style.configure('.',background=p['bg'],foreground=p['text'],font=('Segoe UI',10))
 for cls in ('TEntry','TSpinbox','TCombobox'):
  style.configure(cls,fieldbackground=p['field'],background=p['button'],foreground=p['text'],insertcolor=p['text'],arrowcolor=p['accent'])
  style.map(cls,fieldbackground=[('readonly',p['field'])],foreground=[('readonly',p['text'])],selectbackground=[('readonly',p['selected'])],selectforeground=[('readonly',p['text'])])
 root.option_add('*TCombobox*Listbox.background',p['field']);root.option_add('*TCombobox*Listbox.foreground',p['text'])
 style.configure('TNotebook',background=p['bg'],borderwidth=0)
 style.configure('TNotebook.Tab',padding=(12,7),background=p['panel'],foreground=p['text'])
 style.map('TNotebook.Tab',background=[('selected',p['field'])],foreground=[('selected',p['text'])])
 style.configure('TButton',padding=(10,6),background=p['button'],foreground=p['text'])
 style.map('TButton',background=[('active',p['hover'])])
 style.configure('Treeview',background=p['field'],fieldbackground=p['field'],foreground=p['text'],rowheight=25)
 style.configure('Treeview.Heading',background=p['panel'],foreground=p['text'],padding=(5,6))
 style.map('Treeview',background=[('selected',p['selected'])],foreground=[('selected',p['text'])])
 root.configure(bg=p['bg'])
 def walk(w):
  skin_widget(w)
  for child in w.winfo_children():walk(child)
 walk(root)
 if not getattr(root,'_lab_theme_binding',False):
  root.bind_all('<Map>',lambda event:skin_widget(event.widget),add='+');root._lab_theme_binding=True
 if persist:SETTINGS.write_text(json.dumps({'theme':name},indent=2),encoding='utf-8')
 return name

def open_settings(e):
 from renderer_next.visual_profile import profiles
 win=tk.Toplevel(e['root']);win.title('Graphics settings');win.geometry('520x350')
 ttk.Label(win,text='MAP GRAPHICS',font=('Segoe UI',16,'bold')).pack(pady=14)
 def apply():
  bridge=e.get('_GL_MAP_BRIDGE')
  if bridge and not bridge.closed:bridge.publish()
 for name,settings in profiles().items():
  ttk.Radiobutton(win,text=f"{name} — {settings['target_fps']} FPS target, {settings['texture_mib']} MiB tile budget",variable=e['graphics_profile_var'],value=name,command=apply).pack(anchor='w',padx=24,pady=7)
 ttk.Label(win,text='Terrain and water artwork is baked. GT 510 performance\nrequires testing on the actual PC. Simulation pacing unchanged.').pack(padx=24,pady=14)
 return win

def add_theme_menu(menu,e):
 submenu=tk.Menu(menu,tearoff=0);var=tk.StringVar(e['root'],value=e['root']._lab_theme)
 def choose():
  apply_theme(e['root'],var.get(),persist=True)
  p=palette(e['root']);e.update(BG=p['bg'],TEXT=p['text'],MUTED=p['muted'],ACCENT=p['accent'])
 for name in PALETTES:submenu.add_radiobutton(label=name,variable=var,value=name,command=choose)
 menu.add_cascade(label='Interface theme',menu=submenu);menu._theme_var=var
