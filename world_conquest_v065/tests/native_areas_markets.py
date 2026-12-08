"""Opt-in actual Tk/GL baseline startup, input, popup and short-turn probe.
No user saves, manual gameplay or historical accuracy acceptance implied.
"""
import argparse,ast,hashlib,json,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def main():
    import tkinter as tk
    from tkinter import ttk,messagebox
    parser=argparse.ArgumentParser();parser.add_argument('--normal-start',action='store_true');parser.add_argument('--map',required=True);parser.add_argument('--release',default='v197');parser.add_argument('--graphics-only',action='store_true');parser.add_argument('--player-tag');parser.add_argument('--inspect-only',action='store_true');parser.add_argument('--seed',type=int);parser.add_argument('--country-labels',action='store_true');parser.add_argument('--realtime',action='store_true');parser.add_argument('--war-declaration',action='store_true');args=parser.parse_args()
    scenario=args.map;report=dict(release=args.release,map=scenario,errors=[],native_windows=True,manual_gameplay=False)
    env={'__file__':str(ROOT/'world_conquest_v065_game.py'),'__name__':'__main__'}
    source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig')
    old={name:getattr(messagebox,name) for name in ('showinfo','showwarning','showerror')}
    messagebox.showinfo=lambda *a,**kw:None
    messagebox.showwarning=lambda *a,**kw:report['errors'].append(str(a))
    messagebox.showerror=lambda *a,**kw:report['errors'].append(str(a))
    def widgets(parent):
        for w in parent.winfo_children():yield w;yield from widgets(w)
    def drive():
        root=env['root'];root.report_callback_exception=lambda *a:report['errors'].append(str(a))
        def wait(predicate,timeout=100):
            end=time.perf_counter()+timeout
            while not predicate():
                if time.perf_counter()>end:raise TimeoutError('Native baseline timeout')
                root.update();time.sleep(.01)
        def events():
            for w in list(widgets(root)):
                if isinstance(w,tk.Toplevel) and w.winfo_exists() and w.title() in ('World Event','National Event','War declared','Secret Objective','Secret Objective Completed','Event outcome'):
                    if w.title()=='War declared':report.setdefault('war_popups',[]).append(env['_WAR_NOTICE_LABEL'].cget('text'))
                    button=next((b for b in widgets(w) if isinstance(b,tk.Button)),None)
                    if button:button.invoke()
            root.after(50,events)
        root.after(50,events)
        try:
            name=env['MAP_DEFINITIONS'][scenario]['name']
            combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
            combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            if args.player_tag:
                choices=[(w,value) for w in widgets(root) if isinstance(w,ttk.Combobox) and w.winfo_toplevel()!=root for value in w.cget('values') if str(value).startswith(args.player_tag+' ')]
                assert len(choices)==1,choices
                choices[0][0].set(choices[0][1]);choices[0][0].event_generate('<<ComboboxSelected>>');root.update()
                report['fixed_player_tag']=args.player_tag
            if args.seed is not None:
                import random
                random.seed(args.seed);report['seed']=args.seed
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')==('Start Game' if args.normal_start else 'Developer: skip map cache')).invoke()
            env['set_game_speed']('Paused');bridge=env['_GL_MAP_BRIDGE'];wait(lambda:bridge.ready or bridge.closed)
            assert bridge.ready and not bridge.closed
            assert bridge.map_id==scenario
            if args.inspect_only:
                from renderer_next.adapter import game_snapshot
                turn=env['turn_number'];modes={}
                for index,mode in enumerate(('Areas','Markets','Terrain type')):
                    env['map_mode_var'].set(mode);env['ensure_market_state']();env['ensure_intelligence']()
                    scene=game_snapshot(env,bridge.geometry_revision,11000+index)
                    assert scene.appearances
                    for p,visible in scene.visibility.items():
                        if not visible:assert scene.appearances[p].color==(0.,0.,0.,0.)
                    assert len({o.province for o in scene.overlays if o.id.startswith('market:')})==len([o for o in scene.overlays if o.id.startswith('market:')])
                    bridge.publish();root.update();modes[mode]=dict(appearances=len(scene.appearances),overlays=len(scene.overlays))
                if args.country_labels:
                    assert env['map_country_labels_var'].get()
                    env['map_country_labels_var'].set(True);env['map_country_label_size_var'].set('Large')
                    for mode in ('Political','Connections','Ownership (polygons)','Religion'):
                        env['map_mode_var'].set(mode);scene=game_snapshot(env,bridge.geometry_revision,12000)
                        assert scene.options['country_labels']==(mode!='Religion')
                        assert scene.label_scale==1.25 and all(scene.country_names.values())
                        bridge.publish();root.update()
                    env['map_country_labels_var'].set(False);bridge.publish();root.update()
                    report['country_label_controls_modes_checked']=True
                p=env['country_capital'](env['PLAYER'])[1];env['inspected_territory']=p;env['update_location_sidebar']()
                assert 'Area: '+env['AREA_CATALOG'].name(p) in env['location_details_label'].get('1.0','end')
                assert env['turn_number']==turn
                assert not any(o.id.startswith('capital-name:') for o in scene.overlays)
                if scenario=='world_1400' and args.release=='v201':
                    entries=json.loads((ROOT/'data/scenarios/historical_tags_v201.json').read_text())['entries']
                    for entry in entries:
                        owner=env['COUNTRY_INDEX_BY_TAG'][entry['tag']]
                        armies=[a for a in env['ARMY_REGISTRY'].records.values() if a.owner==owner and a.status not in ('destroyed','merged')]
                        capital=env['country_capital'](owner)[1]
                        if entry['active']:
                            assert capital==entry['province'],(entry['tag'],capital)
                            assert sum(a.composition.get('infantry',0) for a in armies)==3,(entry['tag'],armies)
                        else:assert not capital and not armies,(entry['tag'],capital,armies)
                    report['new_tag_capitals_armies_and_inactive_cores_checked']=True
                report.update(embedded_startup_checked=True,live_snapshot_checked=True,simulation_mutated=False,modes=modes,area_details_checked=True,capital_text_removed=True)
                if args.release=='v214':
                    from native_diplomacy_v214 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v215':
                    from native_anatolia_v215 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v216':
                    from native_southward_v216 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v217':
                    from native_national_fronts_v217 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v218':
                    from native_regions_v218 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v219':
                    from native_regions_v219 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v220':
                    from native_regions_v220 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v221':
                    from native_cleanup_v221 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v222':
                    from native_german_v222 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v231':
                    from native_rebuild_ui import exercise
                    exercise(env,root,bridge,report)
                if args.release in ('v232','v233'):
                    from native_trade_type1 import exercise
                    exercise(env,root,bridge,report)
                if args.release in ('v229','v230'):
                    from native_graphics import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v228':
                    from native_east_v228 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v227':
                    from native_peace_v227 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v226':
                    from native_culture_v226 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v225':
                    from native_culture_v225 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v224':
                    from native_north_v224 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v223':
                    from native_europe_v223 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v213':
                    from native_markers_v213 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v212':
                    from native_geographic_v212 import exercise
                    exercise(env,root,bridge,report)
                if args.release=='v211':
                    from native_controls_v211 import exercise
                    exercise(env,root,bridge,report)
                if args.war_declaration:
                    from war_native_probe_v209 import exercise
                    exercise(env,root,bridge,report)
                if args.realtime:
                    from realtime_native_probe import exercise
                    exercise(env,root,bridge,report)
            else:
                owner=env['COUNTRY_INDEX_BY_TAG']['AUST'];enemy=env['PLAYER_NAMES'].index('Neutral')
                old=env['country_capital'](owner)[1];owned=env['owned_by'](owner)
                candidates=[p for p in owned if p!=old and p not in env['impassable_provinces']() and p not in env.get('_UNINHABITED_PROVINCES',())]
                assert candidates
                target=min(candidates,key=lambda p:(-sum(env['territory_economy'][p]['development'].values()),p))
                env['territory_owner'][old]=enemy
                assert env['country_capital'](owner)[1]==target
                intel=env['INTELLIGENCE'];intel.visible.update(owned);intel.known.update(owned)
                from renderer_next.adapter import game_snapshot
                scene=game_snapshot(env,bridge.geometry_revision,10001)
                marker=next(o for o in scene.overlays if o.id=='capital:AUST')
                assert marker.province==target
                bridge.publish();root.update()
                for p in list(env['owned_by'](owner)):env['territory_owner'][p]=enemy
                scene=game_snapshot(env,bridge.geometry_revision,10002)
                assert not any(o.id in ('capital:AUST','capital-name:AUST') for o in scene.overlays)
                bridge.publish();root.update()
                report.update(capital_before=old,capital_after=target,eliminated_marker_removed=True,live_snapshot_checked=True)
        except Exception:report['errors'].append(traceback.format_exc())
        finally:
            bridge=env.get('_GL_MAP_BRIDGE')
            if bridge:bridge.close()
            (ROOT/f'validation_current/native_areas_markets_{args.release}_{scenario}.json').write_text(json.dumps(report,indent=2))
            root.destroy()
    env['_baseline_probe']=drive
    try:exec(compile(source.replace('root.mainloop()','_baseline_probe()'),str(ROOT/'world_conquest_v065_game.py'),'exec'),env)
    finally:
        for name,fn in old.items():setattr(messagebox,name,fn)
    print(json.dumps({k:v for k,v in report.items() if k!='camera'},indent=2))
    if report['errors']:raise SystemExit(1)

if __name__=='__main__':main()

