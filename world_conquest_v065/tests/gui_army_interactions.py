"""Current Tk army inspection and tactical marker smoke."""
import json,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_separate_recruitment import recruitment_fixture
from core.campaign_combat import CampaignCombat
from core.movement import dispatch_army

def main():
    import tkinter as tk
    from PIL import ImageGrab
    root=tk.Tk();root.title('World Conquest tactical markers');root.geometry('760x560+50+50')
    canvas=tk.Canvas(root,width=730,height=290,bg='#223344');canvas.pack()
    env,tmp,warnings=recruitment_fixture(canvas);errors=[]
    root.report_callback_exception=lambda *args:errors.append(str(args))
    env.update(tk=tk,root=root,COMBAT_ENGINE=CampaignCombat(),at_war=lambda a,b:a!=b,
        random=SimpleNamespace(randint=lambda a,b:1),record_stat=lambda *a:None,
        adjust_war_score=lambda *a,**kw:None,change_stability=lambda *a:None,STABILITY_CAPTURE_PENALTY=1)
    countries=json.loads((Path(__file__).resolve().parents[1]/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'))['countries']
    env['FLAGS_DIR']=Path(__file__).resolve().parents[1]/'assets/flags/countries'
    env['COUNTRY_BY_INDEX']={1:countries[0],2:countries[1]}
    env['territory_owner']['B']=env['territory_controller']['B']=2
    env['ensure_military_state']();registry=env['ARMY_REGISTRY']
    first=registry.primary_id('A');enemy=registry.primary_id('B')
    frame,label,buttons=env['build_army_controls'](root);env.update(army_details_label=label,army_action_buttons=buttons)
    def refresh(**options):env['_draw_map_impl']();env['_refresh_army_selection']();root.update_idletasks()
    env['update_ui']=refresh;canvas.bind('<Button-1>',env['on_map_click'])
    try:
        root.update();env['territory_economy']['A']={'buildings':['Fort']};refresh()
        assert canvas.find_withtag('fort_marker')
        assert dispatch_army(env['_movement_state'](),enemy,'A',owner=2,turn=1,unit_days=env['UNIT_MOVEMENT_DAYS'])[0]
        refresh();entry=env['MOVEMENT_CANVAS_LAYER'].entries[enemy]
        assert canvas.itemcget(entry['ids']['marker'],'fill')=='#ef4444'
        assert canvas.itemcget(entry['ids']['line'],'fill')=='#ef4444'
        assert canvas.find_withtag('expected_battle_marker')
        env['select_army'](first)
        x1,y1,x2,y2=canvas.coords(entry['ids']['marker'])
        canvas.event_generate('<Button-1>',x=round((x1+x2)/2),y=round((y1+y2)/2));root.update()
        dialog=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and getattr(w,'army_id',None)==enemy)
        assert len(dialog.regiment_tree.get_children())==2;dialog.destroy()
        assert env['ARMY_SELECTION'].ids==[first]
        roster=env['open_all_armies']();root.update()
        row=next(i for i in range(roster.army_list.size()) if f'[{enemy}]' in roster.army_list.get(i))
        roster.army_list.selection_set(row);roster.confirm_selection();root.update()
        dialog=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and getattr(w,'army_id',None)==enemy)
        dialog.destroy();assert env['ARMY_SELECTION'].ids==[first]
        env['turn_number']=11;env['process_pending_movement_orders']();refresh()
        assert canvas.find_withtag('battle_marker')
        env['map_mode_var'].value='Infrastructure';refresh();assert canvas.find_withtag('fort_marker')
        env['map_mode_var'].value='Political';refresh()
        child=registry.create_army(1,dict(infantry=1),'A');registry.project(env['TERRITORIES'],env['armies'],env['army_composition'],env['territory_controller']);refresh()
        assert canvas.find_withtag('army_stack')
        picker=env['open_army_picker']([first,child]);root.update();assert picker.army_list.size()==2;picker.destroy()
        env['inspected_territory']='A';buttons['select_all'].invoke();root.update()
        assert set(env['ARMY_SELECTION'].ids)=={first,child}
        before_ids=list(registry.stationed['A']);before_men=sum(r['men'] for r in registry.records[first].regiments)
        env['recruit_unit']('Infantry');root.update()
        assert registry.stationed['A']==before_ids
        assert sum(r['men'] for r in registry.records[first].regiments)==before_men+200
        assert not errors and not warnings
        output=Path(__file__).resolve().parents[1]/'validation_current';output.mkdir(exist_ok=True)
        ImageGrab.grab(window=root.winfo_id()).save(output/'army_interactions.png')
        # Fresh peaceful state exercises an actual distant right-click route.
        from core.army_identity import ArmyRegistry
        env['TERRITORIES']['C']=(110,65,'Europe')
        env['NEIGHBORS']={'A':['B'],'B':['A','C'],'C':['B']}
        env.update(ARMY_REGISTRY=ArmyRegistry(),COMBAT_ENGINE=CampaignCombat(),pending_movement_orders=[],
            army_composition={p:dict(infantry=3 if p=='A' else 0,cavalry=0,artillery=0) for p in 'ABC'})
        env['territory_owner'].update(A=1,B=1,C=1);env['territory_controller'].update(A=1,B=1,C=1)
        env['armies'].update(A=3,B=0,C=0);env['ARMY_SELECTION'].clear();env['ensure_military_state']()
        registry=env['ARMY_REGISTRY'];key=registry.primary_id('A');env['select_army'](key)
        env['territory_at_canvas_event']=lambda event:'C';env['_RIGHT_CLICK_ORIGIN']=(400,80)
        canvas.bind('<ButtonRelease-3>',env['on_map_right_release'])
        canvas.event_generate('<ButtonRelease-3>',x=400,y=80);root.update()
        assert env['pending_movement_orders'][0]['waypoints']==['C']
        entry=env['MOVEMENT_CANVAS_LAYER'].entries[key];assert len(canvas.coords(entry['ids']['line']))==6
        assert canvas.type(entry['ids']['flag'])=='image' and canvas.itemcget(entry['ids']['flag'],'image')
        assert canvas.itemcget(entry['ids']['marker'],'fill')=='#20d65a'
        assert not any(canvas.type(i)=='text' for i in entry['ids'].values())
        ImageGrab.grab(window=root.winfo_id()).save(output/'route_order.png')
        arrival=env['pending_movement_orders'][0]['arrival_turn'];buttons['cancel_route'].invoke();root.update()
        assert env['pending_movement_orders'][0]['route_cancelled']
        env['turn_number']=arrival;env['process_pending_movement_orders']();refresh()
        assert registry.records[key].province=='B' and not env['pending_movement_orders']
        assert not errors
        result=dict(right_click_multileg_route=True,movement_flags_without_text=True,friendly_green_bubble=True,select_all_here=True,recruits_join_local_army=True,stop_after_current_leg=True,hostile_transit_red=True,hostile_arrows_red=True,enemy_regiments_inspectable=True,
            inspection_grants_no_control=True,foreign_inspection_preserves_player_selection=True,all_armies_roster=True,expected_and_active_battle_markers=True,
            fort_markers_political_and_infrastructure=True,expandable_stack_picker=True,callback_errors=errors,
            scope='Real Tk controls/current renderer on controlled state; automated smoke, not manual campaign play.')
        (output/'gui_army_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
    finally:root.destroy();tmp.cleanup()

if __name__=='__main__':main()
