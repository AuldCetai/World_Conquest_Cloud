"""Native GL label correctness, retained uploads, and paired on/off costs."""
import json,time,sys,argparse
from pathlib import Path
from dataclasses import replace
import numpy as np,moderngl
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from renderer_next.source import load_map
from renderer_next.contracts import Camera
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer
from geographic_pixels_v166 import Background

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--map',default='world_1400');parser.add_argument('--release',default='v201');args=parser.parse_args();mid=args.map
 g,s,_=load_map(mid);p=prepare(g);ctx=moderngl.create_standalone_context(require=330);target=ctx.simple_framebuffer((1000,700),components=4)
 # Name layouts use existing observed ownership, not additional simulation state.
 s=replace(s,visibility={p.id:2 for p in g.provinces},options={'country_labels':False})
 renderer=GLRenderer(ctx,p,s,Background(),target=target)
 from renderer_next.diagnostics import memory
 memory_before=memory();begin=time.perf_counter()
 enabled=replace(s,revision=1,options={'country_labels':True});renderer.set_snapshot(enabled);layer=renderer.country_label_layer
 try:
  while layer.cache.future or layer.cache.pending:
   renderer.poll_labels();time.sleep(.005)
   assert time.perf_counter()-begin<240,'Country layout timeout'
  initial_ms=(time.perf_counter()-begin)*1000;initial_worker_max=max(layer.cache.timings);initial_worker_total=sum(layer.cache.timings);memory_after=memory()
  initial_label_count=sum(len(v) for v in layer.cache.labels.values());initial_owner_count=len(layer.cache.labels)
  assert not layer.cache.error,layer.cache.error
  assert layer.count>0,'No country glyphs'
  tag='AUST' if mid=='world_1400' else 'JASH' if mid=='japan_1400' else next(iter(layer.cache.labels))
  choices=layer.cache.labels.get(tag) or next(ls for ls in layer.cache.labels.values() if ls)
  centre=choices[0].anchor;camera=Camera(10.).centered(centre,(1000,700))
  renderer.draw(camera,(1000,700));ctx.finish();on=np.frombuffer(target.read(components=3),dtype='u1').reshape(700,1000,3)[::-1].copy()
  Image.fromarray(on).save(ROOT/f'validation_current/labels_{args.release}_{mid}.png')
  counters=(layer.atlas_uploads,layer.buffer_uploads,layer.cache.builds)
  for z in (1.5,3.,10.):
   for i in range(8):renderer.draw(Camera(z).centered(centre,(1000,700)).moved(i*17,i*9),(1000,700))
  assert counters==(layer.atlas_uploads,layer.buffer_uploads,layer.cache.builds),'Pan/zoom changed layout or uploads'
  # Disable without a snapshot/layout rebuild to isolate draw overhead.
  counts=layer.count;cameras=[Camera(z).centered(centre,(1000,700)).moved(i*19,i*11) for z in (1.5,3.,10.) for i in range(8)]
  samples={'off':[],'on':[]}
  for mode in ('off','on'):
   layer.count=counts if mode=='on' else 0
   for c in cameras:renderer.draw(c,(1000,700));ctx.finish()
  for mode in ('off','on','on','off','on','off','off','on'):
   layer.count=counts if mode=='on' else 0
   for c in cameras:
    start=time.perf_counter();renderer.draw(c,(1000,700));ctx.finish();samples[mode].append((time.perf_counter()-start)*1000)
  layer.count=0;renderer.draw(camera,(1000,700));ctx.finish();off=np.frombuffer(target.read(components=3),dtype='u1').reshape(700,1000,3)[::-1].copy()
  assert np.any(on!=off),'Labels did not render'
  layer.count=counts
  # One visible province changing owner invalidates that owner only.
  candidates=[p for p,a in enabled.appearances.items() if a.owner==tag and p in layer.cache.provinces]
  before_builds=layer.cache.builds;transfer_start=time.perf_counter();target_id=candidates[-1]
  changed=replace(enabled,revision=2,appearances={**enabled.appearances,target_id:replace(enabled.appearances[target_id],owner='Neutral',controller='Neutral')})
  renderer.set_snapshot(changed);assert tag not in layer.cache.labels,'Stale transferred-territory label retained'
  while layer.cache.future or layer.cache.pending:renderer.poll_labels();time.sleep(.005)
  transfer_ms=(time.perf_counter()-transfer_start)*1000;expected_builds=0 if len(candidates)==1 else 1;assert layer.cache.builds==before_builds+expected_builds,'Unchanged owners rebuilt'
  transfer_worker_ms=layer.cache.timings[-1] if expected_builds else 0.
  renderer.set_snapshot(enabled)
  while layer.cache.future or layer.cache.pending:renderer.poll_labels();time.sleep(.005)
  renderer.set_snapshot(replace(enabled,revision=3,visibility={p.id:0 for p in g.provinces}));assert layer.count==0,'TI leaked labels'
  renderer.set_snapshot(enabled)
  while layer.cache.future or layer.cache.pending:renderer.poll_labels();time.sleep(.005)
  assert layer.count>0,'Re-enable lost cached labels'
  renderer.set_snapshot(replace(enabled,revision=3,options={'country_labels':False}));assert layer.count==0
  renderer.draw(camera,(1000,700));ctx.finish();disabled=np.frombuffer(target.read(components=3),dtype='u1').reshape(700,1000,3)[::-1]
  assert np.array_equal(disabled,off),'Disabled labels changed other rendering'
  times={k:dict(samples=len(v),median_ms=float(np.median(v)),p95_ms=float(np.percentile(v,95)),maximum_ms=max(v),values_ms=v) for k,v in samples.items()}
  r=dict(passed=True,map=mid,device=ctx.info['GL_RENDERER'],labels=initial_label_count,owners=initial_owner_count,memory_before=memory_before,memory_after=memory_after,glyphs=counts,atlas_uploads=counters[0],buffer_uploads=counters[1],pan_zoom_uploads=0,initial_layout_wall_ms=initial_ms,worker_max_ms=initial_worker_max,worker_total_ms=initial_worker_total,atlas_bytes=2048*2048*4,instance_buffer_bytes=layer.buffer.size,timings=times,one_owner_transfer_wall_ms=transfer_ms,one_owner_transfer_worker_ms=transfer_worker_ms,owner_transfer_rebuilds=expected_builds,transfer_eliminated_owner=len(candidates)==1,one_owner_only_rebuilt=True,ti_no_labels=True,disabled_pixels_exact=True,manual_gui_tested=False)
  (ROOT/f'validation_current/labels_{args.release}_{mid}.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='timings'}),flush=True)
 finally:renderer.close();target.release();ctx.release()
if __name__=='__main__':main()
