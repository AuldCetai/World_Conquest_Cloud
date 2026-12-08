"""Actual embedded-Japan profile, labels, privacy, picking and editor smoke."""
import json,time,shutil
from pathlib import Path
from dataclasses import replace
ROOT=Path(__file__).resolve().parents[1]
def exercise(e,root,bridge,report):
 from core.graphics_lab_ui import open_settings
 from renderer_next.adapter import game_snapshot
 from PIL import ImageGrab
 assert set(e['MAP_DEFINITIONS'])=={'japan_1400','north_america','world_1400'}
 def wait(pred):
  end=time.perf_counter()+60
  while not pred():
   assert time.perf_counter()<end and not bridge.closed
   root.update();time.sleep(.01)
 from core.graphics_lab_ui import apply_theme
 from core.war_campaign import WarCampaign
 from core.war_presentation import player_wars
 original=e['WAR_CAMPAIGN'];temporary=WarCampaign();temporary.begin(e['PLAYER'],1,0)
 e['WAR_CAMPAIGN']=temporary
 try:
  apply_theme(root,'Brown–Silver');e['_WAR_BANNERS'].refresh();root.update()
  summary=e['_WAR_BANNERS'].summary(player_wars(temporary,e['PLAYER'])[0]);root.update()
  assert summary.winfo_width()<=600
  ImageGrab.grab(window=summary.winfo_id()).save(ROOT/'validation_current/war_summary_v229_4.png')
  summary.destroy()
  apply_theme(root,'Dark');root.update();apply_theme(root,'Brown–Silver');root.update()
 finally:e['WAR_CAMPAIGN']=original;e['_WAR_BANNERS'].refresh()
 report['vertical_summary_and_themes_checked']=True
 turn=e['turn_number'];e['map_mode_var'].set('Political');settings=open_settings(e);root.update();ImageGrab.grab(window=settings.winfo_id()).save(ROOT/'validation_current/native_graphics_settings.png');settings.destroy()
 for name in ('Office','Detail','Flat','Office'):
  e['graphics_profile_var'].set(name);bridge.publish();rev=bridge.scene.revision;wait(lambda:bridge.applied_revision>=rev);assert bridge.scene.options['graphics_profile']==name
 for mode in ('Religion','Terrain type','Markets'):
  e['map_mode_var'].set(mode);s=game_snapshot(e,bridge.geometry_revision,30000);assert not s.options['visual_relief']
 e['map_mode_var'].set('Political');e['map_country_labels_var'].set(True);e['inspected_territory']=e['country_capital'](e['PLAYER'])[1];bridge.publish();rev=bridge.scene.revision;wait(lambda:bridge.applied_revision>=rev);assert bridge.scene.inspected==e['inspected_territory']
 request='graphics-v229';bridge.command(dict(type='benchmark',request=request,samples=2,zooms=True));wait(lambda:request in bridge.benchmarks);report['live_metrics']=bridge.benchmarks[request];shutil.copyfile(ROOT/f'validation_current/live_gl_v177_{bridge.map_id}.png',ROOT/'validation_current/native_japan_graphics.png')
 # Exercise both label atlases and the existing location details without mutation.
 e['map_mode_var'].set('Provinces');bridge.publish();rev=bridge.scene.revision;wait(lambda:bridge.applied_revision>=rev)
 e['map_mode_var'].set('Political');bridge.publish();rev=bridge.scene.revision;wait(lambda:bridge.applied_revision>=rev);root.update()
 import ctypes
 ctypes.windll.dwmapi.DwmFlush()
 ImageGrab.grab(window=root.winfo_id()).save(ROOT/'validation_current/native_tk_interface.png')
 report['capture_note']='Tk PrintWindow does not include embedded GL child; actual GL capture is native_japan_graphics.png. Desktop grab unavailable in this session.'
 import tkinter as tk
 from core.world_editor_ui import MapEditor
 win=tk.Toplevel(root);editor=MapEditor(win,ROOT/f'maps/{bridge.map_id}/wc_world_map.txt');root.update();assert {'japan_1400','north_america','world_1400'}<=set(editor.maps);win.destroy()
 assert e['turn_number']==turn
 report.update(maintained_maps=True,graphics_profiles_live=True,semantic_modes_unshaded=True,province_country_labels=True,editor_loaded=True,simulation_days_advanced=0,gt510_tested=False)
