"""Focused native fog renderer comparison; real map polygons, not full gameplay."""
import ctypes,gc,hashlib,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from PIL import ImageGrab,ImageChops,ImageTk
from core.fog_chunks import FogChunks
from core.zoom_photos import ZoomPhotos
ROOT=Path(__file__).resolve().parents[1]

def main():
    report={'release':'v138','scope':'Native FogChunks only, real polygons and synthetic deterministic sight; not complete application/manual gameplay','maps':{},'errors':[],'core_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'core').glob('*.py')}}
    root=tk.Tk();root.geometry('820x540+20+20');canvas=tk.Canvas(root,width=800,height=500,bg='#698092',highlightthickness=0);canvas.pack();root.update()
    try:
        for scenario,view in [('world_1401_1350',(800,200,1920,1320)),('japan_1400',(650,850,1770,1970))]:
            geometry=json.loads((ROOT/f'maps/{scenario}/province_polygons.json').read_text())['polygons']
            geometry={p:rings for p,rings in geometry.items() if rings and any(len(r)>=3 for r in rings)}
            names=sorted(geometry);known={p for i,p in enumerate(names) if i%3};visible={p for i,p in enumerate(names) if i%5==1 and p in known}
            frames=[(3,known,visible),(3.75,known,visible),(3,known,visible),(3.75,known,visible),(3,known,visible),(3,known,set(names)),(3,set(names),set()),(3,known,visible)]
            reference=[];results={}
            for enabled in (False,True):
                layer=FogChunks();layer.zoom_photos=ZoomPhotos(32*1024*1024 if enabled else 1,64)
                canvas.delete('all');root.update_idletasks();rows=[]
                for index,(zoom,k,v) in enumerate(frames):
                    before=layer.diagnostics();start=time.perf_counter();uploads=layer.uploads;upload_ms=layer.upload_ms;hits=layer.zoom_photos.hits
                    layer.refresh(canvas,geometry,k,v,zoom,(-view[0]*zoom,-view[1]*zoom),view=view,photo_factory=ImageTk.PhotoImage)
                    submitted=time.perf_counter();root.update_idletasks();ctypes.windll.dwmapi.DwmFlush();paint_ms=(time.perf_counter()-submitted)*1000;elapsed=(time.perf_counter()-start)*1000
                    image=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
                    if not enabled:reference.append(image)
                    else:assert ImageChops.difference(reference[index],image).getbbox() is None,(scenario,index,'fog pixels differ')
                    assert layer.zoom_photos.bytes<=layer.zoom_photos.limit and len(layer.zoom_photos.entries)<=layer.zoom_photos.count
                    rows.append(dict(phases={k:layer.diagnostics()[k]-before[k] for k in before},paint_flush_ms=paint_ms,zoom=zoom,ms=elapsed,uploads=layer.uploads-uploads,upload_ms=layer.upload_ms-upload_ms,photo_hits=layer.zoom_photos.hits-hits,retained_bytes=layer.zoom_photos.bytes,pixels_equal=True if enabled else None))
                results['retained' if enabled else 'baseline']=rows
                canvas.delete('all');del layer;gc.collect()
            assert any(r['photo_hits'] for r in results['retained']),scenario
            assert sum(r['uploads'] for r in results['retained'])<sum(r['uploads'] for r in results['baseline']),scenario
            report['maps'][scenario]=results;print(scenario+' native probe passed',flush=True)
    except Exception:
        import traceback
        report['errors'].append(traceback.format_exc())
    finally:
        root.destroy();(ROOT/'validation_current/fog_profile_v138.json').write_text(json.dumps(report,indent=2))
    if report['errors']:print(report['errors']);raise SystemExit(1)
if __name__=='__main__':main()
