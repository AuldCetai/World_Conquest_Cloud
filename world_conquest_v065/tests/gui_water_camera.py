"""Native maintained-campaign smoke at the supported 1.5x/3x/4.5x cameras."""
import json
import sys
import time
import traceback
from pathlib import Path


def main():
    import tkinter as tk
    from tkinter import ttk, messagebox
    from PIL import ImageGrab
    game=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
    sys.path.insert(0,str(game.parent))
    scenario='japan_1400' if '--japan' in sys.argv else 'world_1401_1350'
    env={'__file__':str(game),'__name__':'__main__'};errors=[];result={'release':'v114','scenario':scenario}
    original_loop=tk.Misc.mainloop
    saved={name:getattr(messagebox,name) for name in ('showinfo','showwarning','showerror')}
    messagebox.showinfo=lambda *a,**k:None
    messagebox.showwarning=messagebox.showerror=lambda *a,**k:errors.append(str(a))
    def widgets(parent):
        for w in parent.winfo_children():yield w;yield from widgets(w)
    def drive():
        root=env['root'];root.report_callback_exception=lambda *args:errors.append(str(args))
        folder=game.parent/'validation_current'
        try:
            def events():
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                        button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if button:button.invoke()
                root.after(100,events)
            root.after(100,events)
            name=env['MAP_DEFINITIONS'][scenario]['name']
            combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
            combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke()
            root.after(400,root.quit);original_loop(root);env['set_game_speed']('Paused');root.update_idletasks()
            assert env['MAP_ZOOM']==3.
            env['ensure_intelligence']();state=env['INTELLIGENCE']
            oceans={p for p,r in env['TERRITORIES'].items() if r[2]=='Ocean'}
            assert oceans and not oceans & state.known
            result['initial_oceans_unknown']=len(oceans)
            if scenario=='world_1401_1350':
                changes=json.loads((game.parent/'data/scenarios/geography_changes_v111.json').read_text())
                assert not set(changes['removed_provinces']) & env['TERRITORIES'].keys()
                assert env['WORLD_BACKGROUND_BASE'].getpixel((2616,1023))==(16,38,56)
                result['australia_locations_removed']=len(changes['removed_provinces'])
                env['WORLD_BACKGROUND_BASE'].resize((1000,540)).save(folder/'world_background_without_australia_v111.png')
            result['camera_checks']=[]
            for zoom in (1.5,3.,4.5,3.):
                started=time.perf_counter();env['set_map_zoom'](zoom);root.update_idletasks()
                assert env['MAP_ZOOM']==zoom
                active=env['RASTER_MAP_LAYER_PHOTO']
                # Unknown on-camera terrain still has base tiles beneath fog.
                unknown=set(active['tiles'])-state.known
                assert unknown <= set(env['PROVINCE_CANVAS_ITEMS'].items)
                assert len(env['WORLD_BACKGROUND_RESIZED_CACHE'])<=48
                result['camera_checks'].append(dict(zoom=zoom,elapsed_ms=(time.perf_counter()-started)*1000,tiles=len(active['tiles']),unknown_base_tiles=len(unknown)))
            assert env['MAP_ZOOM_MIN']==1.5 and env['MAP_ZOOM_MAX']==4.5
            assert not errors,errors
            ImageGrab.grab(window=root.winfo_id()).save(folder/f'{scenario}_water_camera_v114.png')
            result['scope']='Actual full application; developer cache bypass, real setup and supported cameras. Native info dialogs stubbed and first event choices automated. No manual campaign or balance test.'
        except Exception:errors.append(traceback.format_exc())
        finally:
            result['errors']=errors
            (folder/f'{scenario}_water_gui_v114.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
            root.destroy()
    env['_water_validation']=drive
    try:exec(compile(game.read_text(encoding='utf-8').replace('root.mainloop()','_water_validation()'),str(game),'exec'),env)
    finally:
        for name,value in saved.items():setattr(messagebox,name,value)
    print(json.dumps(result,indent=2))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
