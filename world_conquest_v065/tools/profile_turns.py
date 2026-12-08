"""Opt-in real-game turn diagnosis; no camera benchmark or gameplay mutations saved."""
import os,sys,time,json,cProfile,pstats,traceback,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def main():
    import tkinter as tk
    from tkinter import ttk,messagebox
    scenario='japan_1400' if '--japan' in sys.argv else 'world_1401_1350'
    days=int(sys.argv[sys.argv.index('--days')+1]) if '--days' in sys.argv else 35
    timing_only='--timing-only' in sys.argv
    os.environ.pop('WORLD_CONQUEST_RENDERER',None)
    env={'__file__':str(ROOT/'world_conquest_v065_game.py'),'__name__':'__main__'}
    report=dict(map=scenario,seed=20261118,seed_stage='After initial scenario setup; initial random economy not controlled',days_requested=days,errors=[],turns=[],scope='Sequential actual-game daily turns; map/sidebar paint suppressed, history/logging retained, event choices automatic first option; initially peaceful scenario, not wartime stress or graphics benchmark.')
    for name in ('showinfo','showwarning','showerror'):setattr(messagebox,name,lambda *a,**k:None)
    def widgets(parent):
        for widget in parent.winfo_children():yield widget;yield from widgets(widget)
    def drive():
        root=env['root']
        try:
            def choose_events():
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                        button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if button:button.invoke()
                root.after(30,choose_events)
            root.after(30,choose_events)
            env['draw_map']=lambda:None
            env['_paint_map_immediately']=lambda:None
            if scenario=='japan_1400':
                name=env['MAP_DEFINITIONS'][scenario]['name']
                combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
                combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke()
            env['set_game_speed']('Paused');root.update();random.seed(20261118)
            # Simulation runs unchanged. Explicitly omit renderer/sidebar workload
            # so its costs cannot be mistaken for AI/economy CPU time.
            env['_paint_map_immediately']=lambda:None
            env['_paint_ui_immediately']=lambda *a,**k:None
            env['SIMULATION_PROFILE']={}
            totals={}
            if timing_only:
                def timed(name,callback):
                    def call(*a,**k):
                        started=time.perf_counter()
                        try:return callback(*a,**k)
                        finally:
                            row=totals.setdefault(name,dict(calls=0,ms=0.))
                            row['calls']+=1;row['ms']+=(time.perf_counter()-started)*1000
                    return call
                for name in ('ensure_economy_state','ensure_military_state','process_recruitment_queue','refresh_manpower','refresh_history_view'):
                    env[name]=timed(name,env[name])
            profiler=cProfile.Profile();profiled_days=[]
            for index in range(days):
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                        button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if button:button.invoke()
                root.update()
                env['_AI_REFRESH_BATCH_ACTIVE']=True
                before=env['turn_number'];measured=not timing_only and index in (0,1,28,29,30)
                if measured:profiler.enable();profiled_days.append(before)
                start=time.perf_counter();env['end_turn']();elapsed=(time.perf_counter()-start)*1000
                if measured:profiler.disable()
                env['_AI_REFRESH_BATCH_ACTIVE']=False
                report['turns'].append(dict(day=before,next_day=env['turn_number'],ms=elapsed,profiled=measured))
                if before==env['turn_number']:break
                print(scenario,before,round(elapsed,2),'ms',flush=True)
            stats=pstats.Stats(profiler).stats if profiled_days else {}
            rows=[]
            for (file,line,function),(primitive,calls,self_s,cumulative,callers) in stats.items():
                if 'Riski' not in file:continue
                rows.append(dict(file=file,line=line,function=function,calls=calls,self_ms=self_s*1000,cumulative_ms=cumulative*1000))
            report.update(timing_only=timing_only,timed_functions=totals,profiled_days=profiled_days,top_cumulative=sorted(rows,key=lambda r:r['cumulative_ms'],reverse=True)[:60],
                          top_self=sorted(rows,key=lambda r:r['self_ms'],reverse=True)[:40],stages=env['SIMULATION_PROFILE'],
                          province_count=len(env['TERRITORIES']),ai_tags=len(env['AI_PLAYERS']),armies=len(env['ARMY_REGISTRY'].records))
        except Exception:report['errors'].append(traceback.format_exc())
        finally:
            suffix='_timers' if timing_only else ''
            (ROOT/f'validation_current/turn_profile_v146_{scenario}{suffix}.json').write_text(json.dumps(report,indent=2))
            root.destroy()
    env['_turn_diagnostic_loop']=drive
    source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8')
    exec(compile(source.replace('root.mainloop()','_turn_diagnostic_loop()'),env['__file__'],'exec'),env)
    if report['errors']:print(report['errors']);raise SystemExit(1)

if __name__=='__main__':main()
