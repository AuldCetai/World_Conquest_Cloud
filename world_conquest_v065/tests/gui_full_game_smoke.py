"""Launch the complete program, invoke real setup/army/save callbacks, then close.
Native file dialogs are replaced by a temporary file; no manual campaign claim.
"""
import json,sys,tempfile,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    import tkinter as tk
    from tkinter import messagebox,filedialog
    from PIL import ImageGrab
    game=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
    env={'__file__':str(game),'__name__':'__main__'};errors=[];result={}
    original_loop=tk.Misc.mainloop
    original_info,original_error=messagebox.showinfo,messagebox.showerror
    original_warning=messagebox.showwarning
    original_save,original_open=filedialog.asksaveasfilename,filedialog.askopenfilename
    temporary=tempfile.TemporaryDirectory();save=Path(temporary.name)/'smoke.wcgame'
    messagebox.showinfo=lambda *a,**k:None
    messagebox.showerror=lambda *a,**k:errors.append(str(a))
    messagebox.showwarning=lambda *a,**k:errors.append(str(a))
    filedialog.asksaveasfilename=lambda **kw:str(save)
    filedialog.askopenfilename=lambda **kw:str(save)
    def widgets(parent):
        for widget in parent.winfo_children():
            yield widget;yield from widgets(widget)
    def drive():
        root=env['root']
        try:
            # All 16 zooms are covered by the independent renderer harness.
            # Bound this complete-application smoke's startup cache workload.
            env['MAP_ZOOM_LEVELS']=(0.25,0.5,1.0)
            def bounded_camera():
                env['MAP_ZOOM']=.5;env['MAP_PAN_X']=0;env['MAP_PAN_Y']=0;env['draw_map']()
            env['_start_at_player_capital']=bounded_camera
            # Start-of-campaign events are modal gameplay dialogs. Choose their
            # first available option without replacing the event implementation.
            def choose_events():
                for window in root.winfo_children():
                    if isinstance(window,tk.Toplevel) and window.title() in ('World Event','National Event'):
                        choice=next((w for w in widgets(window) if isinstance(w,tk.Button)),None)
                        if choice:choice.invoke()
                root.after(100,choose_events)
            root.after(100,choose_events)
            start=next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Start Game')
            start.invoke();root.update()
            root.after(400,root.quit);original_loop(root)
            env['set_game_speed']('Paused')
            findings,diagnostic_errors,diagnostic_warnings=env['build_validation_report']()
            result['program_diagnostic']=dict(errors=diagnostic_errors,warnings=diagnostic_warnings,findings=findings)
            assert diagnostic_errors==0,findings
            result['new_game_active_ai_count']=env['ACTIVE_AI_COUNT']
            assert env['management_opener'].image.width()==100 and env['management_opener'].image.height()==40
            assert env['PLAYER_COUNTRY_TAG'] in env['management_opener'].flag_key[0]
            assert env['country_capital'](env['PLAYER'])[1] in env['TERRITORIES']
            assert env['MAP_FILE'].parent.name=='world_1401_1350'
            state=env['INTELLIGENCE'];assert state.initialized and 0<len(state.known)<len(env['TERRITORIES']);assert env['canvas'].find_withtag('terra_incognita')
            # Current sight, not permanent exploration, controls all location metadata.
            for province,roles in env['PROVINCE_CANVAS_ITEMS'].items.items():
                if province not in state.visible:
                    for role in ('marker','owner_ring','label'):
                        assert all(env['canvas'].itemcget(i,'state')=='hidden' for i in roles.get(role,()))
            assert any(env['TERRITORIES'][p][2]=='Sea Zone' for p in state.visible)
            assert any(env['TERRITORIES'][p][2]=='Sea Zone' for p in set(env['TERRITORIES'])-state.known)
            import time,statistics
            ensure=env['ensure_intelligence'];known_before=set(state.known);sight_before=set(state.visible)
            env['ensure_intelligence']=lambda:None
            performance={}
            for setting in ('omniscient','campaign_fog'):
                state.known=set(env['TERRITORIES']) if setting=='omniscient' else set(known_before)
                state.visible=set(env['TERRITORIES']) if setting=='omniscient' else set(sight_before)
                samples=[]
                for sample in range(4):
                    env['_MAP_GLOBAL_RENDER_KEY']=None;t=time.perf_counter();env['draw_map']();root.update_idletasks()
                    if sample:samples.append((time.perf_counter()-t)*1000)
                performance[setting]=dict(median_render_and_paint_ms=statistics.median(samples),samples_ms=samples,canvas_items=len(env['canvas'].find_all()),tiles=len(env['RASTER_MAP_LAYER_PHOTO']['tiles']),fog_masks=len(env['INTELLIGENCE_CANVAS_LAYER'].entries))
            state.known=known_before;state.visible=sight_before;env['ensure_intelligence']=ensure
            env['_MAP_GLOBAL_RENDER_KEY']=None;env['draw_map']();root.update()
            result['visibility_performance']=performance
            assert 'Trade network' not in env['map_mode_combo'].cget('values')
            unknown=next(p for p in env['TERRITORIES'] if p not in state.known);assert env['location_display_name'](unknown)=='Terra Incognita'
            for tag,country,province in env['capital_locations_on_map']():
                if province not in state.known:
                    assert all(env['canvas'].itemcget(i,'state')=='hidden' for i in env['canvas'].find_withtag('capital_province_'+province))
            remote=next(a for a in env['ARMY_REGISTRY'].records.values() if a.owner!=env['PLAYER'] and a.province not in state.visible)
            assert not env['army_is_visible'](remote.army_id);assert not env['canvas'].find_withtag('army_id_'+remote.army_id)
            registry_before=env['ARMY_REGISTRY'].to_payload();base_ids=tuple(env['canvas'].find_withtag('province_raster'));full_count=env['_MAP_RENDER_STATS']['full_redraws'];old=env['territory_controller'][unknown]
            env['territory_controller'][unknown]=env['PLAYER'];env['_draw_map_impl']();root.update()
            assert {unknown,*env['NEIGHBORS'][unknown]}<=state.visible;assert unknown in state.known;assert env['ARMY_REGISTRY'].to_payload()==registry_before
            assert env['_MAP_RENDER_STATS']['full_redraws']==full_count;assert set(base_ids)<=set(env['canvas'].find_withtag('province_raster'))
            import ctypes
            from PIL import ImageChops
            ctypes.windll.dwmapi.DwmFlush();partial=ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB');env['_MAP_GLOBAL_RENDER_KEY']=None;env['_draw_map_impl']();root.update();ctypes.windll.dwmapi.DwmFlush();full=ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB');partial.save(game.parent/'validation_current/visibility_partial.png');full.save(game.parent/'validation_current/visibility_full.png');ImageChops.difference(partial,full).save(game.parent/'validation_current/visibility_diff.png');assert ImageChops.difference(partial,full).getbbox() is None
            partial.save(game.parent/'validation_current/terra_incognita.png')
            env['territory_controller'][unknown]=old;env['_draw_map_impl']();root.update();assert unknown in state.known
            known=set(state.known);env['save_game']();env['load_game']();root.update();assert not errors,errors;assert known<=env['INTELLIGENCE'].known
            result['terra_incognita_occupation_fog_pixels_ids_and_save']=True
            if '--visibility-only' in sys.argv:
                result.update(errors=errors,scope='Native World1401 visibility-only check: fog markers, coast sight, render timings, occupation reveal, exact local/full pixels and exploration save/load; bounded0.5 camera and three startup cache zooms.')
                return
            mode_borders={}
            for mode in env['map_mode_combo'].cget('values'):
                env['map_mode_var'].set(mode);env['_draw_map_impl']();root.update_idletasks()
                mode_borders[mode]=len(env['canvas'].find_withtag('country_border'))
                assert mode_borders[mode]>0,(mode,'missing international borders')
                assert bool(env['canvas'].find_withtag('market_marker'))==(mode=='Markets')
                layer=env['COUNTRY_BORDER_LAYER']
                assert all(all(env['TERRITORIES'][p][2]!='Sea Zone' for p in layer.segments[edge]) for edge in layer.items)
            env['map_mode_var'].set('Political');env['_draw_map_impl']()
            result['all_map_modes_land_borders']=mode_borders
            owner=env['PLAYER'];registry=env['ARMY_REGISTRY']
            source=next(p for p in env['TERRITORIES'] if env['territory_owner'][p]==owner
                and any(env['territory_owner'][n]==owner for n in env['NEIGHBORS'][p]))
            target=next(n for n in env['NEIGHBORS'][source] if env['territory_owner'][n]==owner)
            # Initial monthly economy/events can consume recruitment supplies.
            # Provide a recorded minimum budget for this interaction smoke.
            key=str(owner)
            result['resources_before_fixture']=dict(env['player_resources'][key])
            assert sum(env['player_resources'][key].values())>0,'Monthly production was lost during normalization'
            assert all(type(v) is int for v in env['player_resources'][key].values())
            env['player_treasury'][key]=max(100,env['player_treasury'][key])
            env['player_manpower'][key]=max(1000,env['player_manpower'][key])
            for unit in ('food','iron'):
                env['player_resources'][key][unit]=max(5,env['player_resources'][key].get(unit,0))
            env['inspected_territory']=source
            previous_ids=set(registry.stationed.get(source,()))
            original_regiments=sum(sum(registry.records[k].composition.values()) for k in previous_ids)
            env['recruit_unit']('Infantry');env['recruit_unit']('Cavalry');root.update()
            result['recruitment_state']=dict(source=source,inspected=env['inspected_territory'],
                same_registry=registry is env['ARMY_REGISTRY'],armies=env['armies'].get(source),
                records=registry.to_payload(),log=env['log_box'].get('1.0','end')[-3000:])
            ids=list(registry.stationed[source]);assert len(ids)==1
            env['select_army'](ids[0]);assert env['split_selected_army']({'cavalry':1})
            env['army_action_buttons']['merge'].invoke();root.update()
            first=env['ARMY_SELECTION'].primary
            assert sum(registry.records[first].composition.values())==original_regiments+2
            env['army_action_buttons']['split'].invoke();root.update()
            dialog=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and hasattr(w,'unit_variables'))
            dialog.unit_variables['cavalry'].set('1');dialog.confirm_split();root.update()
            child=env['ARMY_SELECTION'].ids[1];env['select_army'](child)
            regiment_window=env['open_army_regiments']();root.update()
            assert regiment_window.regiment_tree.get_children();regiment_window.destroy()
            formation_window=env['open_army_formation']();formation_window.formation_variable.set('wedge')
            formation_window.apply_formation();assert registry.records[child].formation=='wedge'
            details=env['open_army_details'](child);root.update()
            assert details.army_id==child and details.regiment_tree.get_children();details.destroy()
            assert 'Manpower' in env['manpower_topbar_value'].cget('text')
            tooltip_texts={}
            for key in ('stability','treasury','manpower'):
                widget=env[f'{key}_topbar_value'];widget.event_generate('<Enter>');root.update()
                labels=[w.cget('text') for w in widgets(root) if isinstance(w,tk.Label) and 'Projected monthly change' in str(w.cget('text'))]
                assert labels,(key,'missing monthly tooltip');tooltip_texts[key]=labels[-1]
                widget.event_generate('<Leave>');root.update()
            assert '/turn' not in env['manpower_topbar_value'].cget('text')
            env['open_management_window']();root.update();env['management_notebook'].select(2);root.update()
            finance=env['management_notebook'].nametowidget(env['management_notebook'].tabs()[2]);market=finance.market_frame
            engine=env['ensure_market_state']();local=env['selected_market'](owner)
            foreign=next(key for key in sorted(engine.neighbouring_markets(local,env['NEIGHBORS'])) if engine.markets[key]['owner'] in env['AI_PLAYERS'])
            other=engine.markets[foreign]['owner'];engine.markets[foreign]['stock']['food']=40;engine.project(env['player_resources'])
            env['player_treasury'][str(owner)]=max(1000,env['player_treasury'][str(owner)])
            ok,listing=engine.post_offer(foreign,'food',2,3,other,env['turn_number']);assert ok,listing
            money=env['player_treasury'][str(owner)]+env['player_treasury'][str(other)]
            food=env['player_resources'][str(owner)]['food']+env['player_resources'][str(other)]['food']
            market.refresh_market();market.offer_tree.selection_set(listing);market.offer_variables['quantity'].set('2');market.buy_selected_offer();root.update()
            assert env['player_treasury'][str(owner)]+env['player_treasury'][str(other)]==money
            assert env['player_resources'][str(owner)]['food']+env['player_resources'][str(other)]['food']==food
            assert env['player_trade_history'][str(owner)][-1]['partner']==other
            env['territory_economy'][source]['buildings'].append('Market')
            for item in ('wood','iron'):env['player_resources'][str(owner)][item]=max(3,env['player_resources'][str(owner)].get(item,0))
            tools=env['player_resources'][str(owner)].get('tools',0)
            next(w for w in widgets(market) if isinstance(w,tk.Button) and w.cget('text')=='Make Tools').invoke();root.update()
            assert env['player_resources'][str(owner)]['tools']==tools+1
            assert hasattr(finance,'finance_body') and not hasattr(finance,'finance_notebook')
            assert len(market.market_ledger.get_children())==len(env['RESOURCE_TYPES'])
            assert int(market.market_ledger.item('food','values')[1])==env['MARKET_ENGINE'].markets[env['selected_market'](owner)]['stock']['food']
            finance.finance_scroll.yview_moveto(1);root.update()
            ImageGrab.grab(window=env['management_window'].winfo_id()).save(game.parent/'validation_current/finance_trade.png')
            result['unified_finance_and_posted_market']=True
            env['management_window'].withdraw();result['monthly_tooltips']=tooltip_texts;result['finite_market_and_tools_workshop']=True
            opponent=other
            env['set_relation'](owner,opponent,'war')
            env['selected_diplomacy_target']=lambda:opponent
            occupied=next(p for p in env['TERRITORIES'] if env['territory_owner'].get(p)==opponent and p not in (source,target) and env['province_explored'](p))
            env['territory_controller'][occupied]=owner
            env['WAR_CAMPAIGN'].adjust(owner,opponent,80,env['turn_number'],receipt='peace smoke setup')
            snapshot=(dict(env['territory_owner']),dict(env['territory_controller']),dict(env['player_treasury']))
            peace=env['negotiate_peace_deal']();root.update()
            assert env['_game_speed_name']=='Paused'
            env['set_game_speed']('Normal');assert env['_game_speed_name']=='Paused'
            peace.destroy();root.update()
            assert snapshot==(env['territory_owner'],env['territory_controller'],env['player_treasury'])
            peace=env['negotiate_peace_deal']();root.update()
            peace.offer_variables[opponent]['gold'].set('5')
            peace.province_lists[opponent].selection_set(0)
            preview=peace.preview_offer();assert preview['accepted'],peace.offer_status.get();root.update()
            ImageGrab.grab(window=peace.winfo_id()).save(game.parent/'validation_current/peace_builder.png')
            before_men=sum(r['men'] for a in env['ARMY_REGISTRY'].records.values() for r in a.regiments)+sum(r['men'] for g in env['COMBAT_ENGINE'].garrisons.values() for r in g['regiments'])
            assert peace.confirm_offer();root.update()
            assert env['territory_owner'][occupied]==owner
            assert env['relation_between'](owner,opponent)=='neutral' and env['truce_active'](owner,opponent)
            assert env['set_relation'](owner,opponent,'war') is False
            assert env['relation_between'](owner,opponent)=='neutral'
            assert before_men==sum(r['men'] for a in env['ARMY_REGISTRY'].records.values() for r in a.regiments)+sum(r['men'] for g in env['COMBAT_ENGINE'].garrisons.values() for r in g['regiments'])
            registry=env['ARMY_REGISTRY'];result['peace_cancel_preview_confirm_truce_personnel_conservation']=True

            result['regiment_formation_army_details_windows']=True
            ok,data=env['move_army_by_id'](child,target);assert ok,data
            env['update_ui']();root.update()
            env['save_game']();assert save.is_file() and not errors,errors
            before=registry.to_payload();orders=list(env['pending_movement_orders'])
            env['load_game']();root.update();assert not errors,errors
            assert env['ARMY_REGISTRY'].to_payload()==before
            assert env['pending_movement_orders']==orders and env['ARMY_SELECTION'].ids==[child]
            env['turn_number']=orders[0]['arrival_turn'];env['process_pending_movement_orders']()
            env['update_ui']();root.update()
            assert env['ARMY_REGISTRY'].records[child].province==target
            payload=json.loads(save.read_text(encoding='utf-8'))
            assert payload['format_version']==39
            result['current_format37_roundtrip']=True
            result.pop('recruitment_state',None)
            folder=game.parent/'validation_current';folder.mkdir(exist_ok=True)
            ImageGrab.grab(window=root.winfo_id()).save(folder/'full_game_smoke.png')
            result.update(startup=True,setup_button=True,provinces=len(env['TERRITORIES']),
                country_flag_100x40=True,capital_resolves=True,recruit=True,merge_button=True,split_dialog=True,exact_id_dispatch=True,
                real_file_save_load=True,moving_selection_restored=True,arrival=True,errors=errors,
                scope='Complete application with actual setup, UI, world data, renderer and save/load callbacks; three startup cache zooms, bounded0.5 camera (3x startup tested separately), controlled recruitment/market resources, first event options, native file/info dialogs stubbed; automated smoke, not manual campaign play.')
        except Exception:
            errors.append(traceback.format_exc());result.update(errors=errors)
        finally:
            folder=game.parent/'validation_current';folder.mkdir(exist_ok=True)
            latest=(game.parent/'world_conquest_startup.log').read_text(encoding='utf-8',errors='replace').rsplit('Starting World Conquest v110',1)[-1]
            result['loading_timings']=[line for line in latest.splitlines() if 'Map cache preload complete' in line or 'Map preload zoom |' in line]
            result['render_statistics']=dict(env['_MAP_RENDER_STATS'])
            (folder/('visibility_gui_results.json' if '--visibility-only' in sys.argv else 'full_game_smoke_results.json')).write_text(json.dumps(result,indent=2))
            root.destroy()
    env['_validation_mainloop']=drive
    try:exec(compile(game.read_text(encoding='utf-8').replace('root.mainloop()','_validation_mainloop()'),str(game),'exec'),env)
    finally:
        messagebox.showinfo,messagebox.showerror=original_info,original_error
        messagebox.showwarning=original_warning
        filedialog.asksaveasfilename,filedialog.askopenfilename=original_save,original_open
        temporary.cleanup()
    print(json.dumps(result,indent=2))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
