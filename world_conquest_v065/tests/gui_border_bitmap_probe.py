"""Native canonical border CPU-cache on/off probe after Tk-photo eviction."""
import ctypes,gc,hashlib,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from PIL import ImageGrab,ImageChops,ImageTk
from core.geometry_display import GeometryBorderSource
from core.raster_chunks import BackgroundChunks,chunk_keys
from core.border_retention import explored_source
from core.zoom_photos import ZoomPhotos
ROOT=Path(__file__).resolve().parents[1]

def main():
    report=dict(release='v137',scope='Native border CPU cache only; real polygons, synthetic exploration, fixed regions, extra Tk retention disabled in both modes; not whole-game performance',maps={},errors=[],core_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'core').glob('*.py')},main_sha256=hashlib.sha256((ROOT/'world_conquest_v065_game.py').read_bytes()).hexdigest())
    root=tk.Tk();root.geometry('820x540+20+20');canvas=tk.Canvas(root,width=800,height=500,bg='#698092',highlightthickness=0);canvas.pack();root.update()
    try:
        for scenario,view in [('world_1401_1350',(1100,300,1700,700)),('japan_1400',(1000,1100,1600,1500))]:
            data=json.loads((ROOT/f'maps/{scenario}/province_polygons.json').read_text());geometry={p:r for p,r in data['polygons'].items() if r and any(len(ring)>=3 for ring in r)}
            territories={}
            for line in (ROOT/f'maps/{scenario}/wc_world_map.txt').read_text(encoding='utf-8').splitlines():
                if '|' in line:
                    fields=[v.strip() for v in line.split('|')];territories[fields[0]]=(0,0,fields[1])
            geometry={p:r for p,r in geometry.items() if p in territories};size=(data['width'],data['height'])
            base=GeometryBorderSource(geometry,territories,size);land=sorted(base.geometry);known={p for i,p in enumerate(land) if i%5}
            pan=tuple(v+20 for v in view)
            frames=[(3,known,True,view),(3.75,known,True,view),(3,known,True,view),(1.5,known,True,view),(3,known,True,view),(3,known,True,pan),(3,set(land),True,view),(3,set(land),False,view),(3,set(land),True,view)]
            references=[];results={}
            for enabled in (False,True):
                package={'precise_borders':base};cache=BackgroundChunks(size=256,limit=64,role='border',upload_size=128);cache.zoom_photos=ZoomPhotos(1,128);cache.bitmaps.limit=16*1024*1024 if enabled else 0
                canvas.delete('all');root.update_idletasks();rows=[];old_context=None;source=None
                for index,(zoom,k,borders,probe_view) in enumerate(frames):
                    started=time.perf_counter();context=(zoom,frozenset(k),borders);source_started=time.perf_counter()
                    source=explored_source(package,k,borders,territories,size)
                    old_context=context;source_ms=(time.perf_counter()-source_started)*1000
                    cpu_before=(cache.bitmaps.hits,cache.bitmaps.encode_ms,cache.bitmaps.decode_ms)
                    photo_cache_before=cache.zoom_photos
                    before=(cache.sample_calls,cache.sample_ms,cache.split_ms,cache.upload_ms,cache.uploads,cache.zoom_photos.hits)
                    tiles=cache.prepare(source,zoom,probe_view,ImageTk.PhotoImage,keys=chunk_keys(probe_view,zoom,256) if borders else ())
                    canvas.delete('all')
                    for (x,y),photo in tiles:
                        if photo is not cache.empty_photo:canvas.create_image(x-probe_view[0]*zoom,y-probe_view[1]*zoom,anchor='nw',image=photo)
                    root.update_idletasks();ctypes.windll.dwmapi.DwmFlush();elapsed=(time.perf_counter()-started)*1000
                    image=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
                    if not enabled:references.append(image)
                    else:assert ImageChops.difference(references[index],image).getbbox() is None,(scenario,index,'border pixels differ')
                    assert cache.zoom_photos.bytes<=cache.zoom_photos.limit and len(cache.zoom_photos.entries)<=cache.zoom_photos.count
                    rows.append(dict(zoom=zoom,source_ms=source_ms,sample_calls=cache.sample_calls-before[0],sample_ms=cache.sample_ms-before[1],split_ms=cache.split_ms-before[2],upload_ms=cache.upload_ms-before[3],uploads=cache.uploads-before[4],photo_hits=cache.zoom_photos.hits-(before[5] if cache.zoom_photos is photo_cache_before else 0),cpu_hits=cache.bitmaps.hits-cpu_before[0],encode_ms=cache.bitmaps.encode_ms-cpu_before[1],decode_ms=cache.bitmaps.decode_ms-cpu_before[2],bitmap_bytes=cache.bitmaps.bytes,retained_bytes=cache.zoom_photos.bytes,ms=elapsed,pixels_equal=True if enabled else None))
                results['cached' if enabled else 'baseline']=rows
                canvas.delete('all');del cache,tiles;gc.collect()
            assert any(row['cpu_hits'] for row in results['cached']),scenario
            assert sum(r['sample_calls'] for r in results['cached'])<sum(r['sample_calls'] for r in results['baseline'])
            assert all(r['bitmap_bytes']<=16*1024*1024 for r in results['cached']),scenario
            report['maps'][scenario]=results;print(scenario+' native border probe passed',flush=True)
    except Exception:
        import traceback
        report['errors'].append(traceback.format_exc())
    finally:
        root.destroy();(ROOT/'validation_current/border_bitmap_probe_v137.json').write_text(json.dumps(report,indent=2))
    if report['errors']:print(report['errors']);raise SystemExit(1)
if __name__=='__main__':main()
