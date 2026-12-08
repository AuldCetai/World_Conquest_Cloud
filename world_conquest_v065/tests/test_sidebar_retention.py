"""Focused native Tk checks for retained daily sidebar presentation."""
import ast
from datetime import date,timedelta
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tkinter import ttk

SOURCE=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
class SidebarRetention(unittest.TestCase):
 def setUp(self):
  self.root=tk.Tk();self.root.geometry('400x300')
  names={'_write_text_widget','_draw_demographic_pie','_sidebar_configure','_refresh_location_flags','_nation_tag','HoverTooltip','refresh_inline_army_details'}
  tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
  self.env={'tk':tk,'BG':'white','TEXT':'black','MUTED':'gray','timedelta':timedelta}
  exec(compile(ast.Module(body=[n for n in tree.body if getattr(n,'name',None) in names],type_ignores=[]),str(SOURCE),'exec'),self.env)
 def tearDown(self):self.root.destroy()
 def test_text_and_chart_unchanged(self):
  w=tk.Text(self.root,height=3);w.pack();write=self.env['_write_text_widget']
  write(w,[str(i) for i in range(100)]);self.root.update();w.yview_moveto(.5)
  before=w.yview();w.mark_set('sentinel','5.0');write(w,[str(i) for i in range(100)])
  self.assertEqual(w.index('sentinel'),'5.0');self.assertEqual(w.yview(),before)
  write(w,['changed']+[str(i) for i in range(100)])
  self.assertAlmostEqual(w.yview()[0],before[0],places=2)
  calls=[];self.env['draw_pie']=lambda *args:calls.append(args)
  c=tk.Canvas(self.root);draw=self.env['_draw_demographic_pie']
  draw(c,{'A':100});draw(c,{'A':100});self.assertEqual(len(calls),1)
  draw(c,{'A':50,'B':50});self.assertEqual(len(calls),2)
 def test_regiments_update_without_replacing_rows(self):
  tree=ttk.Treeview(self.root,columns=('unit','men','morale','fortitude'))
  regiment={'regiment_id':'r1','unit':'infantry','men':200,'morale':1.,'fortitude':1.}
  record=SimpleNamespace(owner=0,status='stationed',regiments=[regiment])
  self.env.update(INSPECTED_ARMY_ID='a',ARMY_SELECTION=SimpleNamespace(primary='a'),
   ARMY_REGISTRY=SimpleNamespace(records={'a':record}),PLAYER=0,army_is_visible=lambda key:True,army_regiment_tree=tree)
  refresh=self.env['refresh_inline_army_details'];refresh([])
  item=tree.get_children()[0];tree.selection_set(item)
  regiment['morale']=.8;refresh([])
  self.assertEqual(tree.get_children(),(item,));self.assertEqual(tree.selection(),(item,))
  self.assertEqual(tree.item(item,'values')[2],'80%')
  regiment['men']=0;refresh([]);self.assertEqual(tree.get_children(),())
 def test_daily_flags_retained_and_tooltips_current(self):
  panel=tk.Frame(self.root);panel.pack()
  photo=tk.PhotoImage(master=self.root,width=30,height=20)
  titles=SimpleNamespace(occupations={},active=lambda *args:{'A':{'since_day':1,'expires_day':None}})
  self.env.update(location_sovereignty_frame=panel,TERRITORIES={'p':1},LOCATION_TITLES=titles,
   territory_owner={'p':0},territory_controller={'p':0},COUNTRY_BY_INDEX={0:{'tag':'A'},1:{'tag':'B'}},
   START_DATE=date(1400,1,1),turn_number=1,territory_economy={'p':{}},
   _location_flag_photo=lambda tag:photo,_focus_diplomatic_country=lambda owner:None,bind_country_flag=lambda *a:None)
  refresh=self.env['_refresh_location_flags'];refresh('p');self.root.update()
  ids=tuple(str(w) for w in panel._sidebar_flag_widgets);size=(panel.winfo_width(),panel.winfo_height())
  for day in range(2,12):
   self.env['turn_number']=day;refresh('p');self.root.update()
   self.assertEqual(tuple(str(w) for w in panel._sidebar_flag_widgets),ids)
   self.assertEqual((panel.winfo_width(),panel.winfo_height()),size)
  self.assertIn('Held for 10 days',panel._sidebar_flag_widgets[2].tooltip.text)
  self.env['territory_owner']['p']=1;refresh('p')
  self.assertNotEqual(tuple(str(w) for w in panel._sidebar_flag_widgets),ids)

if __name__=='__main__':unittest.main()
