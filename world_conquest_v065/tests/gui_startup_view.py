"""Actual setup buttons and capital viewport; native event/info dialogs stubbed."""
import sys,json,traceback,ctypes
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def main():
    import faulthandler
    if '--diagnose' in sys.argv:faulthandler.dump_traceback_later(30,repeat=True)
    import tkinter as tk
    from tkinter import messagebox,ttk
    from PIL import ImageGrab,ImageChops
    from types import SimpleNamespace
    developer='--developer' in sys.argv;japan='--japan' in sys.argv
    game=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
    env={'__file__':str(game),'__name__':'__main__'};errors=[];result={'release':'v133'};preloads=[];preload_scales=[]
    original_loop=tk.Misc.mainloop
    original_info,original_warning,original_error=messagebox.showinfo,messagebox.showwarning,messagebox.showerror
    messagebox.showinfo=lambda *a,**k:None
    messagebox.showwarning=lambda *a,**k:errors.append(str(a))
    messagebox.showerror=lambda *a,**k:errors.append(str(a))
    def widgets(parent):
        for w in parent.winfo_children():yield w;yield from widgets(w)
    def drive():
        root=env['root'];root.report_callback_exception=lambda *args:errors.append(str(args))
        try:
            # Use the real supported camera levels and actual normal preload.
            original_preload=env['preload_map_caches']
            def preload(**kw):
                preloads.append(True);background=env['_get_background_photo']
                def record(level,*args,**kwargs):
                    preload_scales.append(level);return background(level,*args,**kwargs)
                env['_get_background_photo']=record
                try:return original_preload(**kw)
                finally:env['_get_background_photo']=background
            env['preload_map_caches']=preload
            def choose_events():
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                        button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if button:button.invoke()
                root.after(100,choose_events)
            root.after(100,choose_events)
            if japan:
                name=env['MAP_DEFINITIONS']['japan_1400']['name']
                combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
                combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            text='Developer: skip map cache' if developer else 'Start Game'
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')==text).invoke()
            root.after(500,root.quit);original_loop(root)
            env['set_game_speed']('Paused');root.update_idletasks()
            capital=env['country_capital'](env['PLAYER'])[1];x,y=env['territory_center'](capital)
            canvas=env['canvas'];dx=x*env['MAP_ZOOM']+env['MAP_PAN_X']-canvas.winfo_width()/2
            dy=y*env['MAP_ZOOM']+env['MAP_PAN_Y']-canvas.winfo_height()/2
            assert env['MAP_ZOOM']==3.,env['MAP_ZOOM']
            expected=(round(env['WIDTH']*4.5),round(env['HEIGHT']*4.5))
            assert env['WORLD_BACKGROUND_BASE'].size==expected,env['WORLD_BACKGROUND_BASE'].size
            assert len(env['_BACKGROUND_CHUNKS'].cache)<=env['_BACKGROUND_CHUNKS'].limit
            result['native_background_source_pixels']=expected
            result['bounded_background_cache_bytes']=env['_BACKGROUND_CHUNKS'].bytes
            assert abs(dx)<1 and abs(dy)<1,(dx,dy)
            assert len(preloads)==(0 if developer else 1),preloads
            if not developer:assert set(env['MAP_ZOOM_LEVELS']).issubset(preload_scales),preload_scales
            result['preload_scales']=sorted(set(preload_scales))
            assert canvas.find_withtag('province_raster')
            env['set_map_zoom'](1.5);env['MAP_PAN_X']+=137;env['MAP_PAN_Y']-=93
            env['reset_map_view']();root.update()
            assert env['MAP_ZOOM']==3.0
            assert abs(x*3+env['MAP_PAN_X']-canvas.winfo_width()/2)<1
            assert abs(y*3+env['MAP_PAN_Y']-canvas.winfo_height()/2)<1
            result['reset_restores_capital']=True
            retained=set(canvas.find_withtag('province_raster'));clears=env['_MAP_RENDER_STATS']['canvas_clear_all_calls']
            env['on_map_pan_start'](SimpleNamespace(x=100,y=100))
            env['on_map_pan_motion'](SimpleNamespace(x=164,y=124))
            env['on_map_pan_end']();root.update_idletasks()
            ctypes.windll.dwmapi.DwmFlush()
            partial=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
            assert retained & set(canvas.find_withtag('province_raster'))
            assert clears==env['_MAP_RENDER_STATS']['canvas_clear_all_calls']
            env['_MAP_GLOBAL_RENDER_KEY']=None;env['draw_map']();root.update_idletasks()
            ctypes.windll.dwmapi.DwmFlush()
            full=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
            assert ImageChops.difference(partial,full).getbbox() is None
            result['drag_pan_matches_full_and_retains_items']=True
            env['reset_map_view']();root.update_idletasks()

            startup_preloads=len(preloads)
            if '--systems' in sys.argv:
                from native_nation_checks import check
                result['nation_systems']=check(env,root,widgets)

            assert not errors,errors
            folder=game.parent/'validation_current';folder.mkdir(exist_ok=True)
            name=('developer' if developer else 'normal')+('_japan' if japan else '')
            ImageGrab.grab(window=root.winfo_id()).save(folder/f'startup_{name}.png')
            result.update(path=name,zoom=env['MAP_ZOOM'],capital=capital,center_error_pixels=[dx,dy],preload_calls=startup_preloads,on_demand_map_visible=True,
                scope='Complete application and real setup callback. Normal preload prepares all six configured zoom levels; bounded caches may evict entries. First event options and native info dialogs automated; not manual play.')
        except Exception:errors.append(traceback.format_exc())
        finally:
            result['errors']=errors
            folder=game.parent/'validation_current';folder.mkdir(exist_ok=True)
            name=('developer' if developer else 'normal')+('_japan' if japan else '')
            (folder/f'startup_{name}.json').write_text(json.dumps(result,indent=2))
            root.destroy()
    env['_startup_validation_loop']=drive
    try:exec(compile(game.read_text(encoding='utf-8').replace('root.mainloop()','_startup_validation_loop()'),str(game),'exec'),env)
    finally:messagebox.showinfo,messagebox.showwarning,messagebox.showerror=original_info,original_warning,original_error
    faulthandler.cancel_dump_traceback_later()
    print(json.dumps(result,indent=2))
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
