"""Actual setup/camera zoom latency and exact full-reference pixels; v141."""
import ctypes,hashlib,json,os,random,sys,time,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tkinter as tk
from tkinter import messagebox,ttk
from PIL import ImageGrab,ImageChops
from types import SimpleNamespace
from core.image_uploads import snapshot,difference
from core import mask_requests
from core.mask_requests import MaskRequestAudit
ROOT=Path(__file__).resolve().parents[1]

def main():
    japan='--japan' in sys.argv;scenario='japan_1400' if japan else 'world_1401_1350';game=ROOT/'world_conquest_v065_game.py'
    result=dict(release='v141',scenario=scenario,scope='Actual complete application; Developer skip-cache setup, paused zooms/pan with real sight. Scripted first event options/info dialogs; not normal preload/manual balance play or controlled v140 comparison.',zooms=[],errors=[],core_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'core').glob('*.py')},main_sha256=hashlib.sha256(game.read_bytes()).hexdigest())
    env={'__file__':str(game),'__name__':'__main__'};original_loop=tk.Misc.mainloop
    original=(messagebox.showinfo,messagebox.showwarning,messagebox.showerror)
    messagebox.showinfo=lambda *a,**k:None;messagebox.showwarning=lambda *a,**k:result['errors'].append(str(a));messagebox.showerror=lambda *a,**k:result['errors'].append(str(a))
    def widgets(parent):
        for w in parent.winfo_children():yield w;yield from widgets(w)
    def drive():
        root=env['root'];root.report_callback_exception=lambda *a:result['errors'].append(str(a))
        try:
            def choose_events():
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                        button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if button:button.invoke()
                root.after(100,choose_events)
            root.after(100,choose_events)
            if japan:
                name=env['MAP_DEFINITIONS']['japan_1400']['name'];combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'));combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            audit=MaskRequestAudit();mask_requests.ACTIVE=audit
            env['INTELLIGENCE_CANVAS_LAYER'].chunk_layer.profile_stages=True
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke()
            root.after(500,root.quit);original_loop(root);env['set_game_speed']('Paused');root.update_idletasks()
            result['startup_mask_audit']=audit.snapshot();mask_requests.ACTIVE=None
            result['project_labels']=[w.cget('text') for w in env['location_project_buttons'].winfo_children() if isinstance(w,tk.Button)]
            assert f"Fabricate claim ({env['NATION_RULES']['claim_days']} days)" in result['project_labels'] and f"Core location ({env['NATION_RULES']['coring_days']} days)" in result['project_labels']
            assert env['NATION_RUNTIME'].province_changed in env['PROVINCE_CHANGE_FEED'].listeners
            result['project_listener_registered']=True
            canvas=env['canvas']
            def flush():root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
            def shot():flush();return ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
            def counters():
                chunks={id(p['border_chunks']):p['border_chunks'] for p in env.get('RASTER_MAP_PACKAGE_CACHE',{}).values() if 'border_chunks' in p}
                return dict(samples=sum(c.sample_calls for c in chunks.values()),bitmap_hits=sum(c.bitmaps.hits for c in chunks.values()),bitmap_bytes=sum(c.bitmaps.bytes for c in chunks.values()),sample_ms=sum(c.sample_ms for c in chunks.values()),decode_ms=sum(c.bitmaps.decode_ms for c in chunks.values()))
            fog=env['INTELLIGENCE_CANVAS_LAYER'].chunk_layer
            result['starting_sight']=dict(known=len(env['INTELLIGENCE'].known),visible=len(env['INTELLIGENCE'].visible),fog_entries=len(fog.entries),fog_cumulative=fog.diagnostics())
            for zoom in (3.75,3.,1.5,3.):
                audit=MaskRequestAudit();mask_requests.ACTIVE=audit
                phase_before=fog.diagnostics();before=counters();uploads=snapshot();started=time.perf_counter();env['set_map_zoom'](zoom);submitted=time.perf_counter();flush();paint_ms=(time.perf_counter()-submitted)*1000;phase_after=fog.diagnostics();ms=(time.perf_counter()-started)*1000;after=counters();delta=difference(uploads,snapshot())
                mask_report=audit.snapshot();mask_requests.ACTIVE=None
                actual=shot();env['_MAP_GLOBAL_RENDER_KEY']=None;env['draw_map']();expected=shot();assert ImageChops.difference(actual,expected).getbbox() is None,(scenario,zoom,'full pixels differ')
                assert all(c['border_chunks'].bitmaps.bytes<=c['border_chunks'].bitmaps.limit for c in env.get('RASTER_MAP_PACKAGE_CACHE',{}).values() if 'border_chunks' in c)
                result['zooms'].append(dict(mask_audit=mask_report,fog_phases={k:phase_after[k]-phase_before[k] for k in phase_before},paint_flush_ms=paint_ms,zoom=zoom,ms=ms,bitmap_hits=after['bitmap_hits']-before['bitmap_hits'],samples=after['samples']-before['samples'],bitmap_bytes=after['bitmap_bytes'],sample_ms=after['sample_ms']-before['sample_ms'],decode_ms=after['decode_ms']-before['decode_ms'],uploads=delta,pixels_equal=True))
            audit=MaskRequestAudit();mask_requests.ACTIVE=audit
            phase_before=fog.diagnostics();retained=set(canvas.find_withtag('province_raster'));uploads=snapshot();started=time.perf_counter()
            env['on_map_pan_start'](SimpleNamespace(x=100,y=100));env['on_map_pan_motion'](SimpleNamespace(x=164,y=124));env['on_map_pan_end']();flush();elapsed=(time.perf_counter()-started)*1000;delta=difference(uploads,snapshot());actual=shot();pan_ids_retained=bool(retained & set(canvas.find_withtag('province_raster')));pan_phases={k:fog.diagnostics()[k]-phase_before[k] for k in phase_before};pan_audit=audit.snapshot();mask_requests.ACTIVE=None;env['_MAP_GLOBAL_RENDER_KEY']=None;env['draw_map']()
            assert ImageChops.difference(actual,shot()).getbbox() is None,'Pan/full pixels differ'
            assert pan_ids_retained
            assert delta.get('border',{}).get('calls',0)==0
            assert any(row['bitmap_hits'] for row in result['zooms']),'No actual application CPU bitmap reuse'
            result['pan']=dict(mask_audit=pan_audit,fog_phases=pan_phases,ms=elapsed,pixels_equal=True,province_ids_retained=True,border_uploads=0)
        except Exception:result['errors'].append(traceback.format_exc())
        finally:
            mask_requests.ACTIVE=None
            (ROOT/f'validation_current/engine_zoom_probe_v141_{scenario}.json').write_text(json.dumps(result,indent=2));root.destroy()
    random.seed(0);env['_engine_zoom_probe']=drive
    program=game.read_text(encoding='utf-8').replace('root.mainloop()','_engine_zoom_probe()');result['executed_source_sha256']=hashlib.sha256(program.encode()).hexdigest()
    try:exec(compile(program,str(game),'exec'),env)
    finally:messagebox.showinfo,messagebox.showwarning,messagebox.showerror=original
    print(scenario+' full application probe '+('FAILED' if result['errors'] else 'passed'),flush=True)
    if result['errors']:print(result['errors']);raise SystemExit(1)
if __name__=='__main__':main()
