"""Portable paired GPU comparison; deterministic scene, no campaign/saves."""
import sys,json,time,types,importlib
from pathlib import Path
from dataclasses import replace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import moderngl,numpy as np
from PIL import Image,ImageDraw
from renderer_next.source import load_map,capital_province
from renderer_next.geometry import prepare
from renderer_next.contracts import Camera,Overlay
from renderer_next.background import Background
from renderer_next.gl_backend import GLRenderer
from renderer_next.diagnostics import describe

def main(mid='japan_1400'):
 pkg=types.ModuleType('baseline_renderer');pkg.__path__=[str(ROOT/'comparison_baseline/renderer_next')];sys.modules['baseline_renderer']=pkg
 Old=importlib.import_module('baseline_renderer.gl_backend').GLRenderer;importlib.import_module('baseline_renderer.overlays').ROOT=ROOT
 g,s,bg=load_map(mid);p=prepare(g);names=[v.id for v in g.provinces];capital=next(v for v in g.provinces if v.id==capital_province(mid,'JASH' if mid=='japan_1400' else 'SWED' if mid=='world_1400' else 'AZTE'));ctx=moderngl.create_standalone_context(require=330);fbo=ctx.simple_framebuffer((1200,760),components=4)
 # Equal scene and maps: only presentation/assets differ.
 overlays=(Overlay('capital','capital',capital.id,capital.center,color=(1.,.88,.5,1.)),Overlay('army','army',capital.id,capital.center,text='0,6k',asset='JASH' if mid=='japan_1400' else 'SWED' if mid=='world_1400' else 'AZTE',offset=(22.,-18.),army_ids=('fixture',),color=(.2,.9,.3,1.),layer=40))
 s=replace(s,visibility=dict.fromkeys(names,2),overlays=overlays,options={'borders':True})
 old_path=ROOT/'comparison_baseline'/json.loads((ROOT/'comparison_baseline/backgrounds_v228.json').read_text())[mid]
 old_manifest=json.loads((old_path.parent/'tiles'/old_path.stem/'manifest.json').read_text())
 assert tuple(old_manifest['logical_size'])==tuple(g.size)
 old_background=Background(old_path,g.size)
 renderers={'before':Old(ctx,p,s,old_background,target=fbo),'after':GLRenderer(ctx,p,s,Background(bg,g.size),target=fbo)}
 camera=Camera(3.).centered(capital.center,(1200,760));times={k:[] for k in renderers};captures={}
 try:
  for key,r in renderers.items():
   for _ in range(2):r.draw(camera,(1200,760));ctx.finish()
   captures[key]=Image.frombytes('RGB',(1200,760),fbo.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM);captures[key].save(ROOT/f'validation_current/{mid}_graphics_{key}_v230.png')
  # Warm all measured views; counterbalance old/new across identical pan/zoom cameras.
  cameras=[Camera(z).centered(capital.center,(1200,760)).moved(i*11.,i*7.) for z in (1.5,3.,6.,12.) for i in range(4)]
  for r in renderers.values():
   for view in cameras:r.draw(view,(1200,760));ctx.finish()
  for key in ('before','after','after','before','after','before','before','after'):
   for view in cameras:
    begin=time.perf_counter();renderers[key].draw(view,(1200,760));ctx.finish();times[key].append((time.perf_counter()-begin)*1000)
  r=renderers['after'];id_before=fbo.read(components=3);assert r.prepared.pick(capital.center)==capital.id
  uploads=r.uploads;palette=r.palette_uploads;overlay=r.overlay_layer.buffer_uploads
  for _ in range(3):r.draw(camera,(1200,760));ctx.finish()
  # Once the camera's tiles are loaded, unchanged draws perform no GPU uploads.
  uploads=r.uploads
  for _ in range(3):r.draw(camera,(1200,760));ctx.finish()
  assert (r.uploads,r.palette_uploads,r.overlay_layer.buffer_uploads)==(uploads,palette,overlay)
  plain=fbo.read(components=3);r.set_snapshot(replace(s,inspected=capital.id));r.draw(camera,(1200,760));ctx.finish();assert fbo.read(components=3)!=plain
  r.set_snapshot(replace(s,visibility=dict.fromkeys(names,0),overlays=()));r.draw(camera,(1200,760));ctx.finish();hidden=np.frombuffer(fbo.read(components=3),dtype='u1').reshape(760,1200,3);assert np.max(np.abs(hidden[380,600].astype(int)-np.array([8,15,24])))<=1
  r.set_snapshot(replace(s,visibility=dict.fromkeys(names,1),overlays=()));r.draw(camera,(1200,760));ctx.finish();fog=fbo.read(components=3);assert fog!=plain
  r.set_snapshot(replace(s,options={'borders':True,'graphics_profile':'Detail'}));assert r.profile['target_fps']==60
  for z in (1.5,12.):r.draw(Camera(z).centered(capital.center,(1200,760)),(1200,760));ctx.finish()
  r.set_snapshot(replace(s,options={'graphics_profile':'Flat','visual_relief':False}));r.draw(camera,(1200,760));ctx.finish();assert not r.relief_enabled
  result=dict(passed=True,device=ctx.info['GL_RENDERER'],version=ctx.info['GL_VERSION'],viewport=[1200,760],before=describe(times['before']),after=describe(times['after']),samples_per_version=len(times['after']),gpu_completion_wait=True,target_gt510_tested='GT 510' in ctx.info['GL_RENDERER'],framebuffers_bytes=1200*760*12,office_tile_budget_mib=32,distant_border_edges=len(r.lod_rows),full_border_edges=len(p.borders),geometry_arrays_bytes=p.stats['array_bytes'],ti_fow_selection=True,stable_camera_no_uploads=True,live_profiles=True,simulation_tested=False)
  result['baseline_background_extent']=old_manifest['logical_size']
  result['current_background_extent']=list(g.size)
  result['office_30fps_gpu_budget_met']=result['after']['p95_ms']<=1000/30
  result['budget_note']='GPU frame probe only: excludes simulation, UI scheduling and presentation; not guaranteed application FPS.'
  (ROOT/f'validation_current/graphics_comparison_{mid}_v230.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
  im=Image.new('RGB',(2400,800),'#182630');d=ImageDraw.Draw(im)
  for i,key in enumerate(('before','after')):im.paste(captures[key],(i*1200,40));d.text((i*1200+15,14),'v228 baseline' if key=='before' else 'v230 natural graphics / Office',fill='white')
  im.save(ROOT/f'validation_current/{mid}_graphics_before_after_v230.png')
 finally:
  for r in renderers.values():r.close()
  fbo.release();ctx.release()
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'japan_1400')
