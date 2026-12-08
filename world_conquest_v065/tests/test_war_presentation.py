"""Focused war presentation and native Tk widget checks."""
import sys,unittest,tkinter as tk
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.war_campaign import WarCampaign
from core.war_presentation import player_wars,recorded_losses,retain_losses,retained_losses,WarBanners
class Tests(unittest.TestCase):
 def setUp(self):
  self.c=WarCampaign();self.w=self.c.begin(0,1,2)
 def test_no_peacetime_banner(self):
  self.assertEqual(len(player_wars(self.c,0)),1);self.c.finish(0,1);self.assertEqual(player_wars(self.c,0),[])
 def test_coalition_grouping(self):
  self.c.declarations['x']={'attackers':[0,2],'defenders':[1,3]}
  for a,b in [(0,1),(0,3),(2,1)]:self.c.begin(a,b,2)['declaration_id']='x'
  entries=player_wars(self.c,0);self.assertEqual(len(entries),1);self.assertEqual(entries[0]['target'],1)
 def test_exact_persistent_losses_no_duplicates(self):
  b=dict(battle_id='b1',start_turn=3,total_losses={'0':13,'1':29},total_inflicted={'0':29,'1':13})
  retain_losses(self.c,[b]);retain_losses(self.c,[b]);entry=player_wars(self.c,0)[0]
  self.assertEqual(retained_losses(entry),{0:13,1:29})
  b['total_losses']['0']=20;retain_losses(self.c,[b]);self.assertEqual(retained_losses(entry)[0],20)
  b['start_turn']=1;self.assertEqual(recorded_losses(entry,[b]),{0:0,1:0})
 def test_native_banners_and_actions(self):
  root=tk.Tk();root.geometry('900x400');calls=[]
  photo=tk.PhotoImage(width=24,height=16)
  e=dict(root=root,WAR_CAMPAIGN=self.c,PLAYER=0,PLAYER_NAMES=['Own','Enemy'],
    _nation_tag=lambda x:str(x),_location_flag_photo=lambda x:photo,
    run_province_diplomacy=lambda t,action:calls.append(('peace',t)),negotiate_peace_deal=lambda:None,
    set_game_speed=lambda x:None,bind_country_flag=lambda w,o:None)
  try:
   banners=WarBanners(e,root);banners.refresh();root.update();button=banners.frame.winfo_children()[0]
   button.invoke();root.update();self.assertTrue(any(isinstance(w,tk.Toplevel) for w in root.winfo_children()))
   button.event_generate('<Button-3>');root.update();self.assertEqual(calls,[('peace',1)])
   old=button;banners.refresh();self.assertIs(banners.frame.winfo_children()[0],old)
   self.c.finish(0,1);banners.refresh();self.assertEqual(banners.frame.winfo_children(),[])
  finally:root.destroy()
 def test_native_event_choices(self):
  import ast
  source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
  tree=ast.parse(source);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_show_event_window')
  root=tk.Tk();root.geometry('900x600');root.update()
  e=dict(tk=tk,root=root,load_event_photo=lambda key:None,HoverTooltip=lambda *a:None,_describe_event_option=lambda option:'')
  exec(compile(ast.Module(body=[node],type_ignores=[]),'event','exec'),e)
  def choose():
   for window in root.winfo_children():
    if isinstance(window,tk.Toplevel):
     self.assertTrue(window.overrideredirect())
     def walk(parent):
      for child in parent.winfo_children():
       if isinstance(child,tk.Button) and child.cget('text')=='Second':child.invoke();return True
       if walk(child):return True
     walk(window)
  try:
   root.after(100,choose)
   self.assertEqual(e['_show_event_window']('Event','Heading','Body',options=[{'label':'First'},{'label':'Second'}]),1)
  finally:root.destroy()
 def test_event_during_hidden_root_setup(self):
  import ast
  source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
  node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='_show_event_window')
  root=tk.Tk();root.withdraw();setup=tk.Toplevel(root);setup.geometry('600x400+80+80');root.update();setup.grab_set()
  e=dict(tk=tk,root=root,load_event_photo=lambda key:None,HoverTooltip=lambda *a:None,_describe_event_option=lambda option:'')
  exec(compile(ast.Module(body=[node],type_ignores=[]),'event','exec'),e)
  checked=[]
  def inspect():
   windows=[w for w in setup.winfo_children() if isinstance(w,tk.Toplevel)]
   if not windows:root.after(20,inspect);return
   window=windows[0]
   if not window.winfo_viewable():root.after(20,inspect);return
   checked.append((window.winfo_viewable(),str(window.transient())==str(setup)))
   def close(parent):
    for child in parent.winfo_children():
     if isinstance(child,tk.Button):child.invoke();return True
     if close(child):return True
   close(window)
  try:
   root.after(100,inspect)
   e['_show_event_window']('Secret Objective','Objective','Startup objective')
   self.assertEqual(checked,[(1,True)])
   self.assertEqual(root.grab_current(),setup)
   self.assertFalse(root.winfo_viewable())
  finally:root.destroy()
if __name__=='__main__':unittest.main()
