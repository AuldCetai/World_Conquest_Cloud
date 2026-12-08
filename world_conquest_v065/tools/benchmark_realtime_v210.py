"""Deterministic real-game CPU/outcome capture. Never saves a live user game."""
import sys,os,ast,json,time,random,hashlib,zipfile,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'validation_current/realtime_v209_candidate'
baseline='--baseline' in sys.argv
if baseline:
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v209.zip') as archive:
        for name in archive.namelist():
            rel=name.split('/',1)[-1]
            if (rel.startswith('core/') and rel.endswith('.py')) or rel.startswith(('data/','assets/')):
                target=BASE/rel
                assert target.resolve().is_relative_to(BASE.resolve())
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(name))
        source=archive.read('World_Conquest_v209/world_conquest_v065_game.py').decode('utf-8')
else:source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8')
sys.path.insert(0,str(ROOT))
if baseline:sys.path.insert(0,str(BASE))


def main():
    import tkinter as tk
    from tkinter import ttk,messagebox
    os.environ.pop('WORLD_CONQUEST_RENDERER',None)
    scenario='japan_1400' if '--japan' in sys.argv else 'world_1400'
    if '--map' in sys.argv:scenario=sys.argv[sys.argv.index('--map')+1]
    days=int(sys.argv[sys.argv.index('--days')+1]) if '--days' in sys.argv else 35
    war='--war' in sys.argv
    label=('baseline' if baseline else 'current')+('_war' if war else '')
    asynchronous='--async' in sys.argv
    continuous='--continuous' in sys.argv
    scaled='--scale4000' in sys.argv
    release='v210'
    seed=int(sys.argv[sys.argv.index('--seed')+1]) if '--seed' in sys.argv else 146
    if scaled:label+='_4000'
    if asynchronous:label+='_async'
    if continuous:label+='_continuous'
    if '--label' in sys.argv:label+='_'+sys.argv[sys.argv.index('--label')+1]
    env={'__file__':str(ROOT/'world_conquest_v065_game.py'),'__name__':'__main__'}
    tree=ast.parse(source);save=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='save_game')
    state=next(n.value for n in ast.walk(save) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='state' for t in n.targets))
    state_code=compile(ast.Expression(state),'<simulation snapshot>','eval')
    report=dict(scenario=scenario,label=label,seed=seed,errors=[],days=[],initially_wartime=war,graphics_tested=False)
    for name in ('showinfo','showwarning','showerror'):setattr(messagebox,name,lambda *a,**k:None)
    def widgets(parent):
        for w in parent.winfo_children():yield w;yield from widgets(w)
    def drive():
        root=env['root']
        try:
            def events():
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event','War declared'):
                        button=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if button:button.invoke()
                root.after(20,events)
            root.after(20,events)
            env['draw_map']=lambda:None;env['_paint_map_immediately']=lambda:None
            env['toggle_experimental_map']=lambda:None  # CPU-only probe; baseline startup normally opens GL.
            if scenario!='world_1401_1350':
                name=env['MAP_DEFINITIONS'][scenario]['name']
                combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
                combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            random.seed(seed)
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke()
            env['set_game_speed']('Paused');root.update()
            env['_paint_ui_immediately']=lambda *a,**k:None
            if '--scale-benchmark' in sys.argv:
                if scaled:
                    from scale_fixture import inject
                    inject(env)
                random.seed(seed);env['turn_number']=1;env['game_over']=False;env['turn_history']=[]
                env['setup_game']();env['start_turn']()
            report['total_locations']=len(env['TERRITORIES'])
            report['land_provinces']=sum(r[2] not in ('Sea Zone','Ocean') for r in env['TERRITORIES'].values())
            if war:
                # Synthetic ongoing fronts using real rules, both observers identical.
                from core.movement import dispatch_army
                pairs=[]
                for a in sorted(env['TERRITORIES']):
                    for b in sorted(env['NEIGHBORS'].get(a,())):
                        x,y=env['territory_owner'][a],env['territory_owner'][b]
                        if x!=y and x in env['AI_PLAYERS'] and y in env['AI_PLAYERS'] and (x,y) not in pairs and (y,x) not in pairs:
                            keys=[next((k for k,r in env['ARMY_REGISTRY'].records.items() if r.owner==owner and r.status=='stationed'),None) for owner in (x,y)]
                            if not all(keys):continue
                            env['set_relation'](x,y,'war')
                            for key,province,owner in zip(keys,(a,b),(x,y)):
                                env['ARMY_REGISTRY'].land(key,province,owner,merge=False)
                            env['ARMY_REGISTRY'].project(env['TERRITORIES'],env['armies'],env['army_composition'],env['territory_controller'])
                            ok,_=dispatch_army(env['_movement_state'](),keys[0],b,owner=x,turn=env['turn_number'],unit_days=env['UNIT_MOVEMENT_DAYS'])
                            if not ok:continue
                            order=next(o for o in env['pending_movement_orders'] if o['army_id']==keys[0])
                            order['arrival_turn']=env['turn_number']+1
                            pairs.append((x,y));break
                    if len(pairs)>=4:break
                report['war_pairs']=pairs
            def capture():
                env['ensure_intelligence']()
                payload=eval(state_code,env)
                payload.pop('game',None)
                payload['turn_history']=[{k:v for k,v in item.items() if k!='time'} for item in payload['turn_history']]
                # Only wall-clock presentation fields excluded; RNG and all save mechanics included.
                def canonical(value):
                    if isinstance(value,dict):return {k:canonical(v) for k,v in value.items()}
                    if isinstance(value,(list,tuple)):return [canonical(v) for v in value]
                    if type(value) is float and value.is_integer():return int(value)
                    return value
                encoded=json.dumps(canonical(payload),sort_keys=True,separators=(',',':')).encode()
                return hashlib.sha256(encoded).hexdigest(),payload
            import cProfile,pstats
            profiler=cProfile.Profile();profiled='--profile' in sys.argv
            initial,payload=capture();report['initial']=initial
            for i in range(1 if continuous else days):
                env['_AI_REFRESH_BATCH_ACTIVE']=True
                start=time.perf_counter()
                if profiled:profiler.enable()
                if continuous:
                    before=env['turn_number'];env['_auto_test_turn_limit']=days
                    env['game_speed_test_var'].set(True);env['_auto_test_turns_completed']=0
                    env['set_game_speed']('Uncapped')
                    deadline=time.perf_counter()+120
                    while env['_game_speed_name']!='Paused' or env.get('TURN_RESOLUTION_ACTIVE',False):
                        assert time.perf_counter()<deadline
                        root.update();time.sleep(.001)
                    assert env['turn_number']==before+days
                    assert env['_auto_test_turns_completed']==days
                    report['continuous_days_completed']=days
                elif asynchronous:
                    before=env['turn_number'];generation=env['_auto_turn_generation']
                    assert env['request_end_turn'](automatic=False)
                    assert env['TURN_RESOLUTION_ACTIVE']
                    beats=[0]
                    def heartbeat():
                        beats[0]+=1
                        if env['TURN_RESOLUTION_ACTIVE']:root.after(1,heartbeat)
                    root.after(1,heartbeat)
                    deadline=time.perf_counter()+30
                    while env['TURN_RESOLUTION_ACTIVE']:
                        assert time.perf_counter()<deadline
                        root.update();time.sleep(.001)
                    assert env['turn_number']==before+1 and env['_game_speed_name']=='Paused'
                    assert beats[0]>0 and env['_TURN_STEPPER'].slices>1
                    report.setdefault('cooperative_checks',[]).append(dict(heartbeat_callbacks=beats[0],**env['TURN_EXECUTION_STATS'][-1]))
                else:env['end_turn']()
                elapsed=(time.perf_counter()-start)*1000
                if profiled:profiler.disable()
                env['_AI_REFRESH_BATCH_ACTIVE']=False
                fingerprint,payload=capture()
                report['days'].append(dict(day=env['turn_number'],ms=elapsed,sha256=fingerprint))
                report['days'][-1]['section_hashes']={k:hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in payload.items()}
                if '--capture-days' in sys.argv:
                    selected=sys.argv[sys.argv.index('--capture-days')+1].split(',')
                    if str(env['turn_number']) in selected:
                        (ROOT/f'validation_current/turn_state_{release}_{scenario}_{label}_day{env["turn_number"]}.json').write_text(json.dumps(payload,sort_keys=True))
                if '--scale-benchmark' in sys.argv:
                    from renderer_next.adapter import game_snapshot
                    started=time.perf_counter();scene=game_snapshot(env,'scale-test',env['turn_number'])
                    report['days'][-1]['scene_capture_ms']=(time.perf_counter()-started)*1000
                    report['scene_roles']=len(scene.overlays)
                root.update();print(label,scenario,i+1,round(elapsed,2),flush=True)
            report['stages']=env.get('SIMULATION_PROFILE',{})
            if profiled:
                stats=pstats.Stats(profiler).stats
                rows=[dict(file=f,line=l,function=n,calls=v[1],self_ms=v[2]*1000,cumulative_ms=v[3]*1000) for (f,l,n),v in stats.items()]
                report['profile']=sorted(rows,key=lambda r:r['cumulative_ms'],reverse=True)[:65]
            (ROOT/f'validation_current/turn_state_{release}_{scenario}_{label}.json').write_text(json.dumps(payload,sort_keys=True))
        except Exception:report['errors'].append(traceback.format_exc())
        finally:
            (ROOT/f'validation_current/turn_compare_{release}_{scenario}_{label}.json').write_text(json.dumps(report,indent=2))
            root.destroy()
    env['_turn_compare_loop']=drive;random.seed(seed)
    exec(compile(source.replace('root.mainloop()','_turn_compare_loop()'),env['__file__'],'exec'),env)
    if report['errors']:print(report['errors']);raise SystemExit(1)

if __name__=='__main__':main()
