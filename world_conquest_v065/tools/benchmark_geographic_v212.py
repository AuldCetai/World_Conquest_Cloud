"""Native isolated label-layer cost; not whole-map FPS or release-to-frame time."""
import json,statistics,sys,time
from pathlib import Path
from dataclasses import replace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
def main():
    import moderngl
    from renderer_next.source import load_map
    from renderer_next.country_label_layer import CountryLabelLayer
    from renderer_next.geographic_labels import GeographicLayoutCache
    from renderer_next.contracts import Camera
    ctx=moderngl.create_standalone_context(require=330);frame=ctx.simple_framebuffer((1024,768),components=4);frame.use();ctx.viewport=(0,0,1024,768)
    names=json.loads((ROOT/'data/scenarios/province_names.json').read_text(encoding='utf-8'))['maps'];areas=json.loads((ROOT/'data/scenarios/areas.json').read_text(encoding='utf-8'))['maps'];results={}
    for m in ('world_1400','japan_1400','north_america'):
        geometry,scene,_=load_map(m);layer=CountryLabelLayer(ctx,geometry,GeographicLayoutCache);modes={}
        try:
            for mode in ('Provinces','Areas'):
                groups={'province:'+p.id:(names[m][p.id],(p.id,)) for p in geometry.provinces} if mode=='Provinces' else {'area:'+k:(a['name'],tuple(a['provinces'])) for k,a in areas[m]['areas'].items()}
                scene=replace(scene,geographic_labels=groups);start=time.perf_counter();layer.sync(scene)
                while layer.cache.future or layer.cache.pending:
                    layer.poll();time.sleep(.001)
                    if time.perf_counter()-start>240:raise TimeoutError('Geographic layout exceeds four minutes')
                layer.poll();cold=(time.perf_counter()-start)*1000
                assert not layer.cache.error
                labels=sum(bool(v) for v in layer.cache.labels.values());uploads=(layer.buffer_uploads,layer.atlas_uploads);builds=layer.cache.builds
                samples=[]
                camera=Camera(3.,(512-geometry.size[0]*1.5,384-geometry.size[1]*1.5))
                for repeat in range(5):
                    start=time.perf_counter()
                    for n in range(30):frame.clear();layer.draw(camera.moved(n*2,n),(1024,768));ctx.finish()
                    samples.append((time.perf_counter()-start)*1000/30)
                assert uploads==(layer.buffer_uploads,layer.atlas_uploads) and builds==layer.cache.builds
                pixels=frame.read();assert any(pixels)
                modes[mode]=dict(groups=len(groups),fitted_groups=labels,glyph_instances=layer.count,cold_layout_and_upload_ms=cold,median_label_frame_ms=statistics.median(samples),samples_ms=samples,buffer_bytes=layer.buffer.size,atlas_bytes=2048*2048*4,panning_uploads_and_layout_unchanged=True)
                print(m,mode,json.dumps(modes[mode]),flush=True)
            results[m]=modes
        finally:layer.close()
    frame.release();ctx.release()
    (ROOT/'validation_current/geographic_speed_v212.json').write_text(json.dumps(dict(release='v212',scope=__doc__,maps=results),indent=2)+'\n')
if __name__=='__main__':main()
