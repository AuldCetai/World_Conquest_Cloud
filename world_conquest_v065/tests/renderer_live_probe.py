"""Opt-in native game + live GL smoke and narrowly scoped pan measurements.

Not a full manual gameplay/fidelity acceptance test. Uses real Tk/GL windows.
"""
import sys,time,json,traceback,ctypes,hashlib,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def main():
    import tkinter as tk
    from tkinter import ttk,messagebox
    from renderer_next.diagnostics import describe,memory
    from renderer_next.bridge import dispatch_action
    from renderer_next.source import load_map,save_snapshot
    from renderer_next.adapter import game_snapshot
    from PIL import ImageGrab
    import faulthandler
    faulthandler.dump_traceback_later(90,repeat=True)
    japan='--japan' in sys.argv;scenario='japan_1400' if japan else 'world_1401_1350'
    automatic='--auto-gl' in sys.argv
    if automatic:os.environ['WORLD_CONQUEST_RENDERER']='gl'
    result=dict(release='v143',map=scenario,errors=[],desktop_gui_tested=True,manual_gameplay_tested=False,
                scope='Actual paused game, experimental map lifecycle/callbacks and warm3x pan at same requested viewport. Separate windows and different edge/overlay styles; not full fidelity acceptance.')
    env={'__file__':str(ROOT/'world_conquest_v065_game.py'),'__name__':'__main__'}
    old_info,old_warn,old_error=messagebox.showinfo,messagebox.showwarning,messagebox.showerror
    messagebox.showinfo=lambda *a,**k:None
    messagebox.showwarning=lambda *a,**k:result['errors'].append(str(a))
    messagebox.showerror=lambda *a,**k:result['errors'].append(str(a))
    def widgets(parent):
        for widget in parent.winfo_children():yield widget;yield from widgets(widget)
    def drive():
        root=env['root'];root.report_callback_exception=lambda *args:result['errors'].append(str(args))
        def wait(predicate,timeout=100):
            end=time.perf_counter()+timeout
            while not predicate():
                if time.perf_counter()>end:raise TimeoutError('Native probe timed out')
                root.update();time.sleep(.01)
        def fingerprint():
            values=(env['turn_number'],dict(env['territory_owner']),dict(env['territory_controller']),
                    env['ARMY_REGISTRY'].to_payload(),env['pending_movement_orders'])
            return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()
        def choose_events():
            for window in root.winfo_children():
                if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                    button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                    if button:button.invoke()
            root.after(100,choose_events)
        root.after(100,choose_events)
        try:
            if japan:
                name=env['MAP_DEFINITIONS'][scenario]['name']
                combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
                combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke()
            env['set_game_speed']('Paused');wait(lambda:env['INTELLIGENCE'].initialized)
            root.update();time.sleep(.4);root.update()
            canvas=env['canvas'];base=(env['MAP_PAN_X'],env['MAP_PAN_Y']);measurements=[]
            for index in range(0 if automatic else 5):
                for label,delta in (('pan_out',(64,24)),('pan_back',(0,0))):
                    env['MAP_PAN_X']=base[0]+delta[0];env['MAP_PAN_Y']=base[1]+delta[1]
                    started=time.perf_counter();env['draw_map']();root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
                    measurements.append(dict(action=label,ms=(time.perf_counter()-started)*1000))
            result['legacy_frames']=measurements
            result['legacy_summary']={label:describe([r['ms'] for r in measurements if r['action']==label]) for label in ('pan_out','pan_back')} if measurements else {}
            result['legacy_process_memory']=memory();result['legacy_viewport']=[canvas.winfo_width(),canvas.winfo_height()]
            before=fingerprint();started=time.perf_counter()
            if not automatic:env['toggle_experimental_map']()
            else:result['automatic_gl_launch']=True
            bridge=env.get('_GL_MAP_BRIDGE');assert bridge is not None
            wait(lambda:bridge.ready or bridge.closed)
            assert bridge.ready and not bridge.closed
            result['live_startup_to_ready_ms']=(time.perf_counter()-started)*1000
            assert before==fingerprint();result['opening_does_not_mutate_simulation']=True
            # Preserve an actual observer-filtered live scene for replay and independent checks.
            geometry,_,_=load_map(scenario)
            scene=game_snapshot(env,geometry.revision,bridge.revision+1)
            save_snapshot(ROOT/f'validation_current/live_scene_v143_{scenario}.json',geometry,scene)
            result['scene_known']=sum(v>0 for v in scene.visibility.values());result['scene_visible']=sum(v==2 for v in scene.visibility.values())
            result['scene_overlays']=len(scene.overlays);result['snapshot_capture_ms']=bridge.capture_ms
            bridge.command(dict(type='benchmark',request='pan',samples=5,zooms='--zooms' in sys.argv))
            wait(lambda:'pan' in bridge.benchmarks)
            result['gl']=bridge.benchmarks['pan']
            result['same_viewport']=result['legacy_viewport']==result['gl']['viewport']
            result['pan_median_reduction_percent']={label:100*(1-result['gl']['summary'][label]['median_ms']/result['legacy_summary'][label]['median_ms']) for label in ('pan_out','pan_back')} if measurements else {}
            own=next(a for a in env['ARMY_REGISTRY'].records.values() if a.owner==env['PLAYER'] and a.status=='stationed' and a.province in env['INTELLIGENCE'].visible)
            point=list(env['territory_center'](own.province))
            dispatch_action(env,dict(button='left',point=point,armies=[own.army_id]))
            assert own.army_id in env['ARMY_SELECTION'].ids
            dispatch_action(env,dict(button='left',point=point))
            assert env['inspected_territory']==own.province
            result['existing_select_and_inspect_callbacks']=True
            old_revision=bridge.revision
            modes=tuple(env['map_mode_combo'].cget('values')) if '--all-modes' in sys.argv else ('Infrastructure','Connections','Political')
            for mode in modes:
                env['map_mode_var'].set(mode);env['on_map_mode_change']();root.update()
                wait(lambda:bridge.applied_revision>=bridge.scene.revision)
            assert bridge.revision>old_revision
            result['map_mode_scene_updates']=True;result['modes_checked']=list(modes)
            if env['map_mode_var'].get()!='Political':
                env['map_mode_var'].set('Political');env['on_map_mode_change']()
                wait(lambda:bridge.applied_revision>=bridge.scene.revision)
            # Normal window close path must restore existing renderer, not stop the game.
            bridge.command(dict(type='close'));wait(lambda:env.get('_GL_MAP_BRIDGE') is None)
            assert bridge.process.returncode==0,bridge.process.returncode
            result['normal_gl_exit_code']=bridge.process.returncode
            assert canvas.find_withtag('province_raster');result['child_exit_restores_tk']=True
            assert before==fingerprint();result['simulation_unchanged_by_rendering_and_selection']=True
            ImageGrab.grab(window=root.winfo_id()).save(ROOT/f'validation_current/live_fallback_v143_{scenario}.png')
            assert not result['errors'],result['errors']
        except Exception:result['errors'].append(traceback.format_exc())
        finally:
            bridge=env.get('_GL_MAP_BRIDGE')
            if bridge:bridge.close()
            (ROOT/f'validation_current/live_{"auto_" if automatic else ""}probe_v143_{scenario}.json').write_text(json.dumps(result,indent=2))
            root.destroy()
    env['_renderer_probe_loop']=drive
    try:
        source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        exec(compile(source.replace('root.mainloop()','_renderer_probe_loop()'),str(ROOT/'world_conquest_v065_game.py'),'exec'),env)
    finally:
        messagebox.showinfo,messagebox.showwarning,messagebox.showerror=old_info,old_warn,old_error
        faulthandler.cancel_dump_traceback_later()
    print(json.dumps(result,indent=2))
    if result['errors']:raise SystemExit(1)

if __name__=='__main__':main()
