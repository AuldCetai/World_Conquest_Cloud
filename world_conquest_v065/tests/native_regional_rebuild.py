"""Opt-in paired v231 GPU pixels/picks and isolated warm rendering timings."""
import argparse,ctypes,gc,hashlib,json,sys,time
from dataclasses import replace
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
import moderngl,numpy as np
from PIL import Image
from tests.map_render_probe import geometry,rows
from geographic_pixels_v166 import audit,Background
from renderer_next.contracts import Appearance,Snapshot,Camera
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer
from tools.regional_rebuild_v231 import stage_for
from tools.us_states_v186 import geometry as polygon

def main(map_id,output=None):
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 output=Path(output) if output else ROOT/'validation_current'
 release=report['release']
 assert hashlib.sha256((ROOT/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256'],'Paired comparison requires the unmodified pre-release source'
 source=json.loads((ROOT/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'));target_data=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 records={'before':rows((ROOT/f'maps/{map_id}/wc_world_map.txt').read_text(encoding='utf-8')),'after':rows((stage/f'maps/{map_id}/wc_world_map.txt').read_text(encoding='utf-8'))}
 views=[]
 for region in report['budgets']:
  ids=sorted(p for p,label in report['states'].items() if label.split('@')[0]==region)
  for p in (ids[len(ids)//3],ids[len(ids)*2//3]):
   point=polygon(target_data['polygons'][p]).representative_point();views.append((region,p,(point.x,point.y)))
 ctx=moderngl.create_standalone_context(require=330);framebuffer=ctx.simple_framebuffer((800,600),components=4)
 precision=ctypes.c_int();ctypes.windll.opengl32.glGetIntegerv(0x0D50,ctypes.byref(precision));assert precision.value>=4
 renderers={};prepared={};scenes={};captures={};checks=0;rounding=[]
 try:
  for label,payload in [('before',source),('after',target_data)]:
   g=geometry(map_id,payload,records[label]);prepared[label]=prepare(g);names=[p.id for p in g.provinces];land=np.array([p.land for p in g.provinces])
   app={p.id:Appearance('same','same',(.4,.35,.25,1) if p.land else (.08,.14,.19,1),(.4,.35,.25,1)) for p in g.provinces}
   scene=Snapshot(g.revision,0,app,dict.fromkeys(app,2),(),{});scenes[label]=scene
   renderer=GLRenderer(ctx,prepared[label],scene,Background(),target=framebuffer);renderers[label]=renderer
   for index,(region,p,point) in enumerate(views):
    for zoom in (1.5,12.):
     camera=Camera(zoom).centered(point,(800,600)).moved(.5,.5)
     raster,_,missing,rgb=audit(renderer,ctx,framebuffer,scene,camera,land);covered=raster>=0;mask=covered&land[np.maximum(0,raster)]
     if label=='before':captures[index,zoom]=(covered.copy(),mask.copy())
     else:
      old_coverage,old_mask=captures[index,zoom]
      assert not np.any((raster<0)&old_coverage),(region,zoom,'new fill gap')
      assert not len(missing),(region,zoom,'water border missing')
      if not np.array_equal(mask,old_mask):
       differences=np.argwhere(mask!=old_mask)
       assert len(rounding)+len(differences)<=25,'Exceeds the existing v228 boundary-pixel budget'
       from raster_rounding import diagnostic
       proof=diagnostic((source,target_data),camera,differences,precision.value)
       assert all(v['independently_verified_rounding'] for v in proof),(region,zoom,'substantive land pixels changed',proof)
       rounding.extend(dict(region=region,zoom=zoom,**v) for v in proof)
      self_id=prepared[label].pick(point);assert self_id==p,(region,'authoritative pick',self_id,p)
      if polygon(target_data['polygons'][p]).boundary.distance(polygon(target_data['polygons'][p]).representative_point())>.005:
       assert names[int(raster[300,400])]==p,(region,zoom,'GPU pick')
      checks+=1
     if zoom==12. and index%2==0:Image.fromarray(rgb).save(output/f'{release}_gpu_{map_id}_{region.lower()}_{label}.png')
   if label=='after':
    region,p,point=views[0];camera=Camera(10.).centered(point,(800,600)).moved(.5,.5)
    renderer.set_snapshot(replace(scene,visibility=dict.fromkeys(app,0)));renderer.draw(camera,(800,600));ctx.finish()
    hidden=np.frombuffer(framebuffer.read(components=3),dtype='u1').reshape(600,800,3)[::-1]
    assert np.max(np.abs(hidden[300,400].astype(int)-np.array([8,15,24])))<=1
    _,_,missing,_=audit(renderer,ctx,framebuffer,replace(scene,visibility=dict.fromkeys(app,1)),camera,land);assert not len(missing)
    renderer.set_snapshot(scene);renderer.draw(camera,(800,600));ctx.finish();plain=framebuffer.read(components=3)
    renderer.set_snapshot(replace(scene,inspected=p));renderer.draw(camera,(800,600));ctx.finish();assert framebuffer.read(components=3)!=plain
   renderer.set_snapshot(scene)
  cameras=[Camera(z).centered(views[i%len(views)][2],(800,600)).moved(i*11.5,i*6.5) for z in (1.5,3.,12.) for i in range(6)]
  timings={'before':[],'after':[]}
  for renderer in renderers.values():
   for camera in cameras:renderer.draw(camera,(800,600));ctx.finish()
  for label in ('before','after','after','before','after','before','before','after'):
   for camera in cameras:
    begin=time.perf_counter();renderers[label].draw(camera,(800,600));ctx.finish();timings[label].append((time.perf_counter()-begin)*1000)
  result=dict(passed=True,map=map_id,source_sha256=report['source_sha256'],candidate_sha256=hashlib.sha256((stage/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest(),device=ctx.info['GL_RENDERER'],viewport=[800,600],views=checks,exact_land_pixels=not rounding,boundary_rounding_pixels=rounding,raster_subpixel_bits=precision.value,boundary_policy='Existing v228 policy: at most25 independently proven coast pixels; local support area/distance errors <=1e-8, same analytical classification, no interior gaps',no_new_gaps=True,no_missing_water_strokes=True,ti_fow_selection_checks=True,manual_gui=False,
   workload={label:dict(p.stats) for label,p in prepared.items()},timings={label:dict(samples=len(v),median_ms=float(np.median(v)),p95_ms=float(np.percentile(v,95)),maximum_ms=max(v),values_ms=v) for label,v in timings.items()},scope='Isolated warm renderer with ctx.finish, synthetic colors and no background tiles; not application responsiveness or turn speed')
  (output/f'pixels_{release}_{map_id}.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
 finally:
  for renderer in renderers.values():renderer.close()
  framebuffer.release();ctx.release()
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--map',default='world_1400');args=parser.parse_args();main(args.map)
