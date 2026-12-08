"""Actual Tk chart pixels, acceptance snapshots and embedded GPU captures."""
import copy,json,time,shutil
from pathlib import Path
import numpy as np
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parents[1]
def exercise(env,root,bridge,report):
 from core.pie_chart import PALETTE,draw_pie
 from core.culture_visuals import COLORS,OUTSIDE
 from renderer_next.adapter import game_snapshot,rgba
 def wait(pred):
  end=time.perf_counter()+60
  while not pred():
   assert time.perf_counter()<end and not bridge.closed
   root.update();time.sleep(.01)
 def publish():
  bridge.publish();rev=bridge.scene.revision;wait(lambda:bridge.applied_revision>=rev)
 env['open_management_window']();root.update();ui=env['SOCIETY_UI'];win=env['management_window']
 env['management_notebook'].select(ui.parent);ui.notebook.select(0);root.update();ui.refresh();root.update()
 image=ImageGrab.grab(window=win.winfo_id());image.save(ROOT/'validation_current/culture_chart_v225.png')
 pie=ui.pies['cultures'];x=pie.winfo_rootx()-win.winfo_rootx();y=pie.winfo_rooty()-win.winfo_rooty();pixels=np.asarray(image.crop((x,y,x+pie.winfo_width(),y+pie.winfo_height())))[:,:,:3]
 counts=[int(np.all(pixels==tuple(int(c[j:j+2],16) for j in (1,3,5)),axis=2).sum()) for c in PALETTE]
 shares=ui.shares();total=sum(counts);assert total>10000,(total,x,y)
 errors=[]
 for i,(culture,rec) in enumerate(shares.items()):
  actual=counts[i]/total;expected=rec['percentage']/100;errors.append(abs(actual-expected));assert abs(actual-expected)<.015,(culture,actual,expected)
 # Near-full slice regression, on actual native Tk rather than a mock Canvas.
 draw_pie(pie,{'Large':99.9999,'Small':.0001},(12,8,152,148),env['BG'],env['MUTED']);root.update()
 image=ImageGrab.grab(window=win.winfo_id());pixels=np.asarray(image.crop((x,y,x+pie.winfo_width(),y+pie.winfo_height())))[:,:,:3];color=tuple(int(PALETTE[0][j:j+2],16) for j in (1,3,5));assert np.all(pixels==color,axis=2).sum()>14000
 ui.signature=None;ui.refresh();root.update();report['chart_proportion_max_error']=max(errors);report['chart_native_pixels_checked']=True
 win.withdraw();root.update();env['map_mode_var'].set('Primary Culture')
 # Capture old national-culture behavior and the new mode at the same camera.
 original=env['territory_map_color']
 def old_color(p,mode=None):
  if mode!='Primary Culture':return original(p,mode)
  if env['TERRITORIES'][p][2] in ('Sea Zone','Ocean'):return '#26495d'
  if p in env.get('_IMPASSABLE_PROVINCES',()):return '#50524e'
  key=env['PRIMARY_CULTURES'].get(str(env['map_observed_owner'](p)),'Unknown');palette=['#d97706','#0d9488','#7c3aed','#dc2626','#2563eb','#65a30d'];return palette[sum(map(ord,key))%len(palette)]
 for name,fn in [('before',old_color),('after',original)]:
  env['territory_map_color']=fn;publish();request='culture-v225-'+name;bridge.command(dict(type='benchmark',request=request,samples=1));wait(lambda:request in bridge.benchmarks);shutil.copyfile(ROOT/'validation_current/live_gl_v177_world_1400.png',ROOT/f'validation_current/culture_map_v225_{name}.png')
 env['territory_map_color']=original
 owner=env['PLAYER'];system=env['NATION_SYSTEMS'];key=str(owner);own=list(env['owned_by'](owner))[:6];saved={p:copy.deepcopy(env['territory_economy'][p]['demographics']['cultures']) for p in own};primary=system.culture_primary[key];acceptance=copy.deepcopy(system.culture_acceptance[key])
 try:
  for i,(p,status) in enumerate(zip(own,COLORS)):
   culture='TEST'+str(i);env['territory_economy'][p]['demographics']['cultures']={culture:100}
   if status=='Primary':system.culture_primary[key]=culture
   else:system.culture_acceptance[key][culture]=status
  scene=game_snapshot(env,bridge.geometry_revision,99901)
  for p,status in zip(own,COLORS):assert scene.appearances[p].color==rgba(COLORS[status],.62),(p,status)
  foreign=[p for p,v in scene.visibility.items() if v and env['territory_owner'].get(p)!=owner and env['TERRITORIES'][p][2] not in ('Sea Zone','Ocean') and p not in env.get('_IMPASSABLE_PROVINCES',())]
  assert foreign and all(scene.appearances[p].color==rgba(OUTSIDE,.62) for p in foreign)
  assert all(env['territory_owner'].get(o.province)==owner for o in scene.overlays if o.kind in ('location','label','capital'))
  publish();system.culture_acceptance[key]['TEST1']='Hostile';publish();assert bridge.scene.appearances[own[1]].color==rgba(COLORS['Hostile'],.62)
 finally:
  system.culture_primary[key]=primary;system.culture_acceptance[key]=acceptance
  for p,v in saved.items():env['territory_economy'][p]['demographics']['cultures']=v
  publish()
 report['acceptance_levels_and_immediate_invalidation']=True;report['foreign_culture_suppressed']=True
 report['core_tags_dormant']=all(not env['owned_by'](env['COUNTRY_INDEX_BY_TAG'][tag]) for tag in ('FINL','BULG'))
 assert report['core_tags_dormant']
