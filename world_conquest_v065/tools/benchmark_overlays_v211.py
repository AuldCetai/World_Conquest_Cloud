"""Native GL overlay-only comparison; no whole-map FPS/turn-speed claim."""
import json,statistics,sys,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
def main():
    import moderngl
    from renderer_next.contracts import Overlay,Camera
    from renderer_next.overlays import OverlayLayer
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v210.zip') as archive:
        source=archive.read('World_Conquest_v210/renderer_next/overlays.py')
    namespace={'__name__':'renderer_next.reference_v210','__package__':'renderer_next','__file__':str(ROOT/'renderer_next/overlays.py')}
    exec(compile(source,'<v210 overlays>','exec'),namespace)
    ctx=moderngl.create_standalone_context(require=330);frame=ctx.simple_framebuffer((960,640),components=4)
    frame.use();ctx.viewport=(0,0,960,640)
    layers=[namespace['OverlayLayer'](ctx),OverlayLayer(ctx)];scenes=[[],[]]
    for i in range(100):
        x=10+(i%10)*28;y=12+(i//10)*19;points=tuple((x+j*9,y+(j%2)*4) for j in range(4));key=str(i)
        for j,(a,b) in enumerate(zip(points,points[1:])):
            scenes[0].extend((Overlay(f'route:{key}:{j}','route','P',a,end=b,layer=25),Overlay(f'arrow:{key}:{j}','arrow','P',a,end=b,layer=26)))
        scenes[0].extend((Overlay('army:'+key,'army','P',points[0],asset='UNKN',army_ids=(key,),layer=40),Overlay('flag:'+key,'flag','P',points[0],asset='UNKN',layer=41)))
        scenes[1].extend((Overlay('route:'+key,'route','P',points[0],end=points[-1],points=points,layer=25),Overlay('army:'+key,'army','P',points[0],asset='UNKN',text='0,6k',moving=True,army_ids=(key,),layer=40)))
    try:
        uploads=[];cold=[]
        for layer,scene in zip(layers,scenes):
            start=time.perf_counter();layer.sync(scene,{});ctx.finish();cold.append((time.perf_counter()-start)*1000)
            uploads.append(layer.buffer_uploads)
        samples=[[],[]]
        for repeat in range(9):
            for index in ((0,1) if repeat%2==0 else (1,0)):
                layer=layers[index]
                for _ in range(5):layer.draw(Camera(3.),(960,640))
                ctx.finish();start=time.perf_counter()
                for n in range(30):
                    frame.clear();layer.draw(Camera(3.,(-n%5,-n%7)),(960,640));ctx.finish()
                samples[index].append((time.perf_counter()-start)*1000/30)
        assert all(layer.buffer_uploads==count for layer,count in zip(layers,uploads))
        report=dict(release='v211',scope='100 synthetic moving armies with three legs,960x640; overlay-only native GL. Nine alternating30-frame batches. Not whole-map FPS or end-to-end latency.',
            cold_sync_ms=cold,baseline_frame_ms=samples[0],current_frame_ms=samples[1],
            median_baseline_frame_ms=statistics.median(samples[0]),median_current_frame_ms=statistics.median(samples[1]),
            baseline_instances=layers[0].count,current_instances=layers[1].count,
            current_instance_buffer_bytes=layers[1].instance_buffer_bytes,panning_uploads_unchanged=True,
            tessellation='Eight segments per leg; generated only when route content changes.')
        (ROOT/'validation_current/overlay_speed_v211.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
    finally:
        for layer in layers:layer.close()
        frame.release();ctx.release()
if __name__=='__main__':main()
