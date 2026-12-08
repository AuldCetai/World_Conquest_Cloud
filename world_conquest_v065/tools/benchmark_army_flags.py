"""Opt-in native moving-flag microbenchmark; no game state or runtime edits."""
import json, sys, time
from pathlib import Path
from dataclasses import replace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import moderngl
from renderer_next.contracts import Overlay,Camera
from renderer_next.overlays import OverlayLayer
from renderer_next.diagnostics import describe,memory

def main():
    ctx=moderngl.create_standalone_context(require=330)
    frame=ctx.simple_framebuffer((1000,700),components=4);frame.use();ctx.viewport=(0,0,1000,700)
    camera=Camera(3.)
    tags=[p.stem for p in sorted((ROOT/'assets/flags/countries').glob('*.png'))][:20]
    report={'date':'2026-11-29','gpu':ctx.info,'samples':120,'viewport':[1000,700],'zoom':3,
        'scope':'Synthetic visible moving armies using production OverlayLayer, flags, relationship frames and one route/arrow per army. Sync excludes snapshot construction, simulation, stream transport, full-map rendering and UI. Draw includes driver submission and GPU completion; not total turn time. No manual GUI verification.',
        'cases':[],'memory_before':memory()}
    for background_count in (0,1500):
      for count in (1,10,100,500):
        layer=OverlayLayer(ctx)
        static=tuple(Overlay('location:'+str(i),'location','P',(float(i%100)*3,float(i//100)*3),layer=10) for i in range(background_count))
        moving=[]
        for i in range(count):
            point=(float(i%25)*12+10,float(i//25)*10+10);tag=tags[i%len(tags)]
            moving.extend((Overlay('army:'+str(i),'army','P',point,asset=tag,layer=40),
                Overlay('flag:'+str(i),'flag','P',point,asset=tag,layer=41),
                Overlay('route:'+str(i),'route','P',point,end=(point[0]+10,point[1]+10),layer=25),
                Overlay('arrow:'+str(i),'arrow','P',point,end=(point[0]+10,point[1]+10),layer=26)))
        original=static+tuple(moving)
        shifted=static+tuple(replace(o,point=(o.point[0]+.1,o.point[1]+.1)) if o.kind in ('army','flag') else o for o in moving)
        ctx.finish();start=time.perf_counter();layer.sync(original,{});ctx.finish();cold=(time.perf_counter()-start)*1000
        initial_atlas=layer.atlas_uploads;initial_buffers=layer.buffer_uploads
        for _ in range(10):layer.draw(camera,(1000,700));ctx.finish()
        unchanged=[];changed=[];draw=[];cpu=[]
        for i in range(120):
            start=time.perf_counter();layer.sync(original if i%2==0 else shifted,{});ctx.finish();changed.append((time.perf_counter()-start)*1000)
            start=time.perf_counter();layer.sync(original if i%2==0 else shifted,{});unchanged.append((time.perf_counter()-start)*1000)
            start=time.perf_counter();c=time.process_time();layer.draw(camera,(1000,700));ctx.finish();cpu.append((time.process_time()-c)*1000);draw.append((time.perf_counter()-start)*1000)
        assert layer.atlas_uploads==initial_atlas,'Movement unexpectedly uploaded sprites'
        assert layer.buffer_uploads-initial_buffers==238,'Unexpected changed batch uploads'
        case={'static_locations':background_count,'armies':count,'unique_tags':min(count,len(tags)),
            'cold_sync_ms':cold,'unchanged_sync':describe(unchanged),'moving_sync':describe(changed),'overlay_draw_finish':describe(draw),'draw_process_cpu':describe(cpu),
            'warm_sprite_uploads':layer.atlas_uploads-initial_atlas,'warm_buffer_uploads':layer.buffer_uploads-initial_buffers,
            'instance_bytes_per_changed_sync':count*2*68,'atlas_allocated_bytes':2048*2048*4,'instance_buffer_reserved_bytes':layer.instance_buffer_bytes,'cold_sprite_uploads':initial_atlas}
        report['cases'].append(case);print(background_count,count,round(case['moving_sync']['median_ms'],3),round(case['overlay_draw_finish']['median_ms'],3),flush=True)
        layer.close()
    report['memory_after']=memory();frame.release();ctx.release()
    out=ROOT/'validation_current/army_flags_v203.json';out.write_text(json.dumps(report,indent=2),encoding='utf-8');print(out)
if __name__=='__main__':main()
