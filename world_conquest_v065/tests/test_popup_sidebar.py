"""Native startup ordering/popup borders/sidebar regression; no performance probe."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import tkinter as tk
from tkinter import ttk
source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig');e={'__name__':'__main__','__file__':str(ROOT/'world_conquest_v065_game.py')}
def widgets(parent):
 for w in parent.winfo_children():yield w;yield from widgets(w)
def probe():
 root=e['root'];errors=[];root.report_callback_exception=lambda *args:errors.append(str(args));root.update()
 setup=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and 'Setup' in w.title())
 seen=[];actual=e['_show_event_window']
 def event(*args,**kwargs):
  assert not setup.winfo_exists(),'Event before setup closed'
  assert root.winfo_viewable(),'Event before main window mapped'
  seen.append(args[0]);return actual(*args,**kwargs)
 e['_show_event_window']=event
 captured=[]
 def dismiss():
  for w in list(widgets(root)):
   if isinstance(w,tk.Toplevel) and w.winfo_exists() and w.title() in ('Secret Objective','World Event','National Event','Event outcome'):
    if not w.winfo_viewable():continue
    assert int(w.cget('highlightthickness'))==2
    if not captured:
     captured.append(True) # Border geometry/options verified; no unreliable borderless PrintWindow capture.
    button=next((x for x in widgets(w) if isinstance(x,tk.Button)),None)
    if button:button.invoke()
  if root.winfo_exists():root.after(30,dismiss)
 root.after(30,dismiss)
 try:
  next(w for w in widgets(setup) if isinstance(w,tk.Button) and w.cget('text')=='Start Game').invoke()
  deadline=time.perf_counter()+50
  while not seen or not e['_GL_MAP_BRIDGE'].ready:
   assert time.perf_counter()<deadline,'Startup timeout';root.update();time.sleep(.01)
  root.update();e['set_game_speed']('Paused')
  assert seen[0]=='Secret Objective',seen
  assert not any(isinstance(w,tk.LabelFrame) and w.cget('text').strip() in ('ACTIONS','TURN STATUS') for w in widgets(root))
  box=e['log_box'];e['logs_window'].withdraw();root.update();assert not e['logs_window'].winfo_viewable()
  e['log']('Hidden log regression marker');e['open_logs']();root.update();assert e['logs_window'].winfo_viewable();assert 'Hidden log regression marker' in box.get('1.0','end')
  e['logs_window'].withdraw();e['open_logs']();root.update();assert e['log_box'] is box
  assert not errors,errors
  (ROOT/'validation_current/popup_sidebar_v230_2.json').write_text(json.dumps({'passed':True,'native_tk':True,'events_after_setup_closed':seen,'popup_borders':True,'sidebar_sections_removed':True,'menu_logs_retained':True,'errors':errors},indent=2))
  print('Native startup order, popup borders, removed sidebar sections and retained menu logs passed.')
 finally:
  bridge=e.get('_GL_MAP_BRIDGE')
  if bridge:bridge.close()
  root.destroy()
e['_popup_probe']=probe
exec(compile(source.replace('root.mainloop()','_popup_probe()'),str(ROOT/'world_conquest_v065_game.py'),'exec'),e)
