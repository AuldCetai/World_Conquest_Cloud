"""Focused theme and own/foreign war intelligence checks."""
import sys,unittest,tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.graphics_lab_ui import apply_theme,palette,skin_widget
from core.war_presentation import participant_details
class Tests(unittest.TestCase):
 def test_own_details_foreign_privacy(self):
  e=dict(PLAYER=0,WAR_CAMPAIGN=SimpleNamespace(exhaustion={'0':12.5,'1':99}),player_manpower={'0':3400},national_manpower_limits=lambda p:(5000,50),ARMY_REGISTRY=SimpleNamespace(records={'a':SimpleNamespace(owner=0,men=600),'b':SimpleNamespace(owner=1,men=800)}),army_men=lambda r:r.men)
  self.assertEqual(participant_details(e,0),dict(exhaustion='12.5%',manpower='3,400 / 5,000',armies='1 army | 600 men'))
  self.assertEqual(participant_details(e,1),dict(exhaustion='??',manpower='??',armies='??'))
 def test_internal_tcl_widget_paths(self):
  skin_widget('.!combobox.popdown.f.l');skin_widget(None)
 def test_live_theme_future_widgets_and_semantic_colors(self):
  root=tk.Tk()
  try:
   apply_theme(root,'Brown–Silver');panel=tk.Frame(root,bg='#17212b');panel.pack();text=tk.Label(panel,text='Panel',bg='#17212b',fg='white');text.pack();swatch=tk.Label(panel,bg='#ff0000');swatch.pack();combo=ttk.Combobox(panel,state='readonly',values=['One']);combo.pack();root.update();errors=[];root.report_callback_exception=lambda *args:errors.append(args);root.tk.call('ttk::combobox::Post',combo);root.update();root.tk.call('ttk::combobox::Unpost',combo);self.assertEqual(errors,[])
   self.assertEqual(text.cget('foreground'),palette(root)['text']);self.assertEqual(text.cget('background'),palette(root)['bg']);self.assertEqual(swatch.cget('background'),'#ff0000')
   apply_theme(root,'Dark');self.assertEqual(text.cget('background'),'#17212b')
   apply_theme(root,'Brown–Silver');later=tk.Label(panel,bg='#17212b',fg='white');later.pack();root.update();self.assertEqual(later.cget('foreground'),palette(root)['text'])
  finally:root.destroy()
if __name__=='__main__':unittest.main()
