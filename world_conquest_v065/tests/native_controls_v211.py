"""Native current-game controls, redacted details and in-progress construction saves."""
import json,tempfile,time
from pathlib import Path
def exercise(e,root,bridge,report):
    import tkinter as tk
    from renderer_next.adapter import game_snapshot
    def widgets(w):
        for child in w.winfo_children():yield child;yield from widgets(child)
    checks={w.cget('text'):w for w in widgets(root) if isinstance(w,tk.Checkbutton)}
    assert checks['Country names'].master is checks['Province labels'].master
    assert not any(isinstance(w,tk.Button) and w.cget('text') in ('+ Infantry','+ Cavalry','+ Artillery') for w in widgets(root))
    owner=e['PLAYER'];p=e['country_capital'](owner)[1];key=e['ARMY_REGISTRY'].primary_id(p)
    assert key;e['inspected_territory']=p;e['player_treasury'][str(owner)]=max(1000,e['player_treasury'][str(owner)])
    e['building_buttons']['Farm'].invoke();assert e['BUILDING_PROJECTS'].pending(p,'Farm')
    assert 'Farm' not in e['territory_economy'][p]['buildings']
    warning=e['messagebox'].showwarning;e['messagebox'].showwarning=lambda *a,**kw:None
    try:
        for _ in range(6):e['recruit_unit']('Infantry')
    finally:e['messagebox'].showwarning=warning
    assert sum(j['remaining'] for j in e['recruitment_queues'][str(owner)])==5
    targets=[q for q in e['NEIGHBORS'][p] if e['territory_owner'].get(q)==owner and e['entry_permission'](e['_movement_state'](),q,owner)]
    assert targets;e['select_army'](key);assert e['order_selected_army_to'](targets[0])
    scene=game_snapshot(e,bridge.geometry_revision,22000)
    army=next(o for o in scene.overlays if o.id=='army:'+key)
    assert army.text and army.moving and army.point==tuple(e['TERRITORIES'][p][:2])
    assert len([o for o in scene.overlays if o.id=='route:'+key])==1
    assert not any(o.kind=='arrow' and key in o.id for o in scene.overlays)
    e['inspect_map_province'](p);assert not e['ARMY_SELECTION'].ids and e['selected_army_id'] is None
    e['developer_visibility_var'].set(True);e['toggle_developer_visibility']();root.update()
    from core.intelligence import related
    foreign=next(r for r in e['ARMY_REGISTRY'].records.values() if r.status=='stationed' and not related(r.owner,owner,e['is_allied'],e['SUBJECTS']))
    e['open_army_details'](foreign.army_id);root.update()
    assert 'Unknown details' in e['army_details_label'].cget('text')
    assert not e['army_regiment_tree'].get_children()
    scene=game_snapshot(e,bridge.geometry_revision,22001)
    assert next(o for o in scene.overlays if o.id=='army:'+foreign.army_id).text=='??'
    assert not any(a.owner==str(e['PLAYER_NAMES'].index('Neutral')) for a in scene.appearances.values())
    before=e['turn_number'];assert e['request_end_turn']()
    deadline=time.perf_counter()+60
    while e['TURN_RESOLUTION_ACTIVE']:
        assert time.perf_counter()<deadline;root.update();time.sleep(.01)
    assert not e['TURN_RESOLUTION_FAILED'] and e['turn_number']==before+1
    assert e['BUILDING_PROJECTS'].pending(p,'Farm')['progress']==1
    dialogs=e['filedialog'];oldsave,oldload=dialogs.asksaveasfilename,dialogs.askopenfilename
    with tempfile.TemporaryDirectory(prefix='wc_v211_') as tmp:
        path=Path(tmp)/'probe.wcgame';dialogs.asksaveasfilename=lambda **kw:str(path);dialogs.askopenfilename=lambda **kw:str(path)
        try:
            e['save_game']();payload=json.loads(path.read_text());assert payload['building_projects']
            e['load_game']();assert e['BUILDING_PROJECTS'].to_payload()==payload['building_projects']
        finally:dialogs.asksaveasfilename,dialogs.askopenfilename=oldsave,oldload
    report.update(controls_checked=True,queue_cap_checked=True,construction_day_and_roundtrip=True,
        foreign_details_redacted=True,moving_plaque_and_single_route=True,province_deselects_army=True,simulation_mutated=True)
