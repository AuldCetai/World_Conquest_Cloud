"""Actual paused Tk declaration, live calls, day commit and legacy-ID save roundtrip."""
import json
import re
import tempfile
import time
from pathlib import Path


def exercise(e,root,bridge,report):
    def wait(predicate):
        deadline=time.perf_counter()+120
        while not predicate():
            assert time.perf_counter()<deadline
            root.update();time.sleep(.01)
    e['set_game_speed']('Paused');a=e['PLAYER'];system=e['NATION_SYSTEMS']
    independent=[p for p in range(e['ACTIVE_AI_COUNT']+1) if p!=a and e['owned_by'](p)
                 and str(p) not in system.subjects and not system.war_participants(p)-{p}]
    b,ally,defender=independent[:3]
    e['set_relation'](a,ally,'alliance');e['set_relation'](b,defender,'alliance')
    from core.war_builder import open_builder
    window=open_builder(e,b);root.update()
    window._war_cb.set('No casus belli');window._war_refresh(True)
    assert window._war_state[0]['valid'],window._war_state[0]
    window._war_calls[ally].set(True);window._war_refresh()
    plan=window._war_state[0];assert ally in plan['attackers'] and defender in plan['defenders']
    before=e['turn_number'];assert not e['request_end_turn']()
    e['set_game_speed']('Uncapped');assert e['_game_speed_name']=='Paused'
    window._war_confirm();root.update();assert not window.winfo_exists()
    assert all(e['at_war'](x,y) for x in plan['attackers'] for y in plan['defenders'])
    assert e['turn_number']==before
    assert e['request_end_turn']();wait(lambda:not e['TURN_RESOLUTION_ACTIVE'])
    assert not e['TURN_RESOLUTION_FAILED'] and e['turn_number']==before+1
    province=e['country_capital'](a)[1]
    assert province.startswith(('WLD-','JPN-','NAM-')) and e['location_display_name'](province)!=province
    from renderer_next.adapter import game_snapshot
    scene=game_snapshot(e,bridge.geometry_revision,18000)
    assert province in scene.appearances and any(o.id=='capital:'+e['_nation_tag'](a) for o in scene.overlays)
    e['inspected_territory']=province;e['update_location_sidebar']()
    assert e['location_display_name'](province) in e['location_details_label'].get('1.0','end')
    with tempfile.NamedTemporaryFile(suffix='.wcgame',prefix='wc_v209_',dir=str(Path(e['__file__']).parent.parent),delete=False) as file:path=Path(file.name)
    dialogs=e['filedialog'];old_save,old_load=dialogs.asksaveasfilename,dialogs.askopenfilename
    try:
        dialogs.asksaveasfilename=lambda **kw:str(path);dialogs.askopenfilename=lambda **kw:str(path)
        e['save_game']();payload=json.loads(path.read_text());old_goals=payload['war_campaign']
        assert old_goals['schema_version']==2 and old_goals['declarations']
        e['load_game']();assert e['WAR_CAMPAIGN'].to_payload()==old_goals
        aliases=json.loads((e['DATA_DIR']/'content/province_id_aliases.json').read_text())['maps'][bridge.map_id]
        reverse={v:k for k,v in aliases.items()}
        pattern=re.compile(r'(?<![^:|])(?:WLD|JPN|NAM)-\d{6}(?=[:|]|$)')
        def text(value):
            return reverse.get(value,pattern.sub(lambda m:reverse.get(m.group(),m.group()),value) if ':' in value or '|' in value else value)
        def old(value):
            if isinstance(value,str):return text(value)
            if isinstance(value,list):return [old(v) for v in value]
            if isinstance(value,dict):return {text(k):old(v) for k,v in value.items()}
            return value
        legacy=old(payload);path.write_text(json.dumps(legacy))
        e['load_game']();assert set(e['territory_owner'])==set(payload['territory_owner'])
        assert e['WAR_CAMPAIGN'].to_payload()==old_goals
        assert e['turn_number']==before+1
    finally:
        dialogs.asksaveasfilename,dialogs.askopenfilename=old_save,old_load;path.unlink(missing_ok=True)
    from core.peace_deals import empty_offer
    acceptance=e['testing_peace_acceptance'];e['testing_peace_acceptance']=lambda a,b:True
    try:e['settle_peace_offer'](empty_offer(a,b),refresh=False)
    finally:e['testing_peace_acceptance']=acceptance
    assert not any(e['at_war'](x,y) for x in plan['attackers'] for y in plan['defenders'])
    assert e['relation_between'](a,ally)=='alliance'
    report.update(war_builder_checked=True,optional_ally_call_checked=True,defensive_ally_checked=True,
        modal_blocks_day_and_speed=True,new_war_day_resolved=True,war_metadata_roundtrip=True,
        legacy_id_save_roundtrip=True,standard_ids_and_geographic_names_checked=True,
        coalition_leader_peace_checked=True,simulation_mutated=True,
        participants=[plan['attackers'],plan['defenders']])
