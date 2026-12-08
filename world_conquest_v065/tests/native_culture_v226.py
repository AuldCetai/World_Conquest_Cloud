"""Native Castilian reproduction, pixel proportions and embedded marker checks."""
import json,time,zipfile,shutil
from pathlib import Path
import numpy as np
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parents[1]
def exercise(env,root,bridge,report):
 import core.society_ui as society
 from core.pie_chart import PALETTE,draw_pie
 from renderer_next.overlays import size
 def wait(pred):
  end=time.perf_counter()+60
  while not pred():
   assert time.perf_counter()<end and not bridge.closed
   root.update();time.sleep(.01)
 with zipfile.ZipFile(ROOT.parent/'World_Conquest_v225.zip') as z:
  old={};exec(z.read('World_Conquest_v225/core/pie_chart.py'),old)
 env['open_management_window']();root.update();ui=env['SOCIETY_UI'];win=env['management_window'];env['management_notebook'].select(ui.parent);ui.notebook.select(0);root.update()
 results={}
 for label,fn in [('before',old['draw_pie']),('after',draw_pie)]:
  society.draw_pie=fn;ui.signature=None;ui.refresh();root.update();image=ImageGrab.grab(window=win.winfo_id());image.save(ROOT/f'validation_current/culture_chart_v226_{label}.png')
  pie=ui.pies['cultures'];x=pie.winfo_rootx()-win.winfo_rootx();y=pie.winfo_rooty()-win.winfo_rooty();pixels=np.asarray(image.crop((x,y,x+pie.winfo_width(),y+pie.winfo_height())))[:,:,:3]
  counts=[int(np.all(pixels==tuple(int(c[j:j+2],16) for j in (1,3,5)),axis=2).sum()) for c in PALETTE];total=sum(counts);assert total>10000
  expected=[0.]*len(PALETTE)
  for i,rec in enumerate(ui.shares().values()):expected[i%len(PALETTE)]+=rec['percentage']/100
  results[label]=dict(maximum_error=max(abs(c/total-e) for c,e in zip(counts,expected)),pixel_counts=counts,expected=expected)
 society.draw_pie=draw_pie
 assert results['before']['maximum_error']>.2,('Castile regression not reproduced',results)
 assert results['after']['maximum_error']<.015,results
 # Same sensitive almost-zero distribution in the religion chart drawer.
 draw_pie(ui.pies['religions'],{'Majority':54.69,'Second':21.69,'Third':18.86,'Fourth':2.85,'Fifth':1.9,'Tiny':.01,'Trace':1e-14},(12,8,152,148),env['BG'],env['MUTED'])
 assert all(ui.pies['religions'].type(i)!='arc' for i in ui.pies['religions'].find_all())
 win.withdraw();root.update();bridge.publish();rev=bridge.scene.revision;wait(lambda:bridge.applied_revision>=rev)
 markers=[o for o in bridge.scene.overlays if o.kind=='army'];assert markers
 for o in markers:
  dims=(10+max(24,6*len(o.text))+1.75,10.5) if o.text else (22,12)
  assert all(abs(n-d*.8*.75)<1e-8 for n,d in zip(size(o,None),dims))
 request='v226-markers';bridge.command(dict(type='benchmark',request=request,samples=1));wait(lambda:request in bridge.benchmarks);shutil.copyfile(ROOT/'validation_current/live_gl_v177_world_1400.png',ROOT/'validation_current/army_markers_v226.png')
 report['castile_chart_comparison']=results;report['native_polygon_chart_verified']=True;report['army_markers_25_percent_smaller']=True
 report['russian_core_tags_dormant']=all(not env['owned_by'](env['COUNTRY_INDEX_BY_TAG'][tag]) for tag in ('YARO','ROST','SUZD','BELO','UGLI','GALI'));assert report['russian_core_tags_dormant']
