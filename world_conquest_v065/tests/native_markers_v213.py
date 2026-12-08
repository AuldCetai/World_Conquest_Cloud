"""Real embedded-game starting nations/army order publication; no user save writes."""
import json,time
from pathlib import Path
def exercise(e,root,bridge,report):
    from renderer_next.adapter import game_snapshot
    from renderer_next.overlays import size
    data=json.loads((Path(e['__file__']).parent/'data/scenarios/neutral_ownership_1400_v213.json').read_text(encoding='utf-8'))
    checks={}
    for item in data['new_tags']:
        country=item['record'];tag=country['tag'];owner=e['COUNTRY_INDEX_BY_TAG'][tag];p=country['capital_provinces']['world_1400']
        assert e['territory_owner'][p]==owner and e['country_capital'](owner)[1]==p
        armies=[r for r in e['ARMY_REGISTRY'].records.values() if r.owner==owner and r.status not in ('destroyed','merged')]
        assert sum(r.composition.get('infantry',0) for r in armies)==3
        checks[tag]=dict(capital=p,men=sum(sum(rg['men'] for rg in r.regiments) for r in armies))
    owner=e['PLAYER'];p=e['country_capital'](owner)[1];key=e['ARMY_REGISTRY'].primary_id(p)
    targets=[q for q in e['NEIGHBORS'][p] if e['territory_owner'].get(q)==owner and e['entry_permission'](e['_movement_state'](),q,owner)]
    assert targets and key
    e['select_army'](key);assert e['order_selected_army_to'](targets[0])
    scene=game_snapshot(e,bridge.geometry_revision,30000);route=next(o for o in scene.overlays if o.id=='route:'+key);army=next(o for o in scene.overlays if o.id=='army:'+key)
    assert route.points[-1]==tuple(e['TERRITORIES'][targets[0]][:2]) and route.asset!='continuation'
    assert army.moving and army.text and army.point==tuple(e['TERRITORIES'][p][:2])
    assert abs(size(army,None)[1]-8.4)<1e-8
    bridge.publish();revision=bridge.scene.revision;deadline=time.perf_counter()+40
    while bridge.applied_revision<revision:
        assert not bridge.closed and time.perf_counter()<deadline
        root.update();time.sleep(.01)
    report.update(starting_tags_v213=checks,live_route_and_small_plaque_checked=True,order_scene_applied=True,orders_mutated_for_probe=True,simulation_days_advanced=0)
