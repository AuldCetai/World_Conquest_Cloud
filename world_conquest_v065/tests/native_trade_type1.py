"""Actual campaign economy UI, monthly receipts and save/load interaction probe."""
import json
from pathlib import Path
import tempfile
import time
import sys
from unittest.mock import patch


def exercise(e,root,bridge,report):
    r=e['TRADE_TYPE_1'];owner=e['PLAYER'];p=e['country_capital'](owner)[1]
    assert r and p and e['SAVE_FORMAT_VERSION']==80
    r.invalidate();started=time.perf_counter();r.view();report['isolated_economy_snapshot_ms']=(time.perf_counter()-started)*1000
    e['inspected_territory']=p;e['update_location_sidebar']();root.update()
    assert 'Population: urban' in e['location_economy_label'].get('1.0','end')
    e['open_management_window']();root.update()
    assert e.get('finance_text') and 'ducats' in e['finance_text'].get('1.0','end')
    assert not any(e['MARKET_ENGINE'].listings.values())
    assert not any(value for stock in e['player_resources'].values() for value in stock.values())
    assert not any(name.startswith('prototypes.trade_population') for name in sys.modules)
    r.collect(owner);first=e['player_treasury'][str(owner)];r.collect(owner)
    assert e['player_treasury'][str(owner)]==first
    e['player_treasury'][str(owner)]=1000.125
    e['build_in_inspected_location']('Smithy');root.update()
    assert e['BUILDING_PROJECTS'].pending(p,'Smithy')
    e['ensure_economy_state']();assert e['player_treasury'][str(owner)]==920.12
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'type1.wcgame'
        with patch.object(e['filedialog'],'asksaveasfilename',return_value=str(path)):e['save_game']()
        assert path.exists();state=json.loads(path.read_text(encoding='utf-8'));assert state['trade_type']=='trade_type_1'
        e['player_treasury'][str(owner)]=12
        # Test deliberately injects money. Suppress content/objective rewards
        # after load so they cannot change the measured accounting roundtrip.
        callbacks={name:e[name] for name in ('process_global_event','process_player_event','check_secret_objective')}
        try:
            for name in callbacks:e[name]=lambda *a:None
            with patch.object(e['filedialog'],'askopenfilename',return_value=str(path)):e['load_game']()
        finally:
            for name,callback in callbacks.items():e[name]=callback
        assert e['player_treasury'][str(owner)]==920.12,(e['player_treasury'][str(owner)],e['log_box'].get('1.0','end'))
        assert e['BUILDING_PROJECTS'].pending(p,'Smithy')
        assert e['TRADE_TYPE_1'].payload()==state['trade_type_1']
    day=e['turn_number'];e['end_turn']();root.update();assert e['turn_number']==day+1
    assert e['BUILDING_PROJECTS'].pending(p,'Smithy')['progress']==1
    e['inspected_territory']=p
    before=e['territory_economy'][p]['trade_type_1']['levels']['Farm']
    e['remove_economic_level']('Farm');e['build_in_inspected_location']('Mine');root.update()
    assert e['territory_economy'][p]['trade_type_1']['levels']['Farm']==before-1
    assert e['BUILDING_PROJECTS'].pending(p,'Mine')
    report.update(value_economy=True,population_ui=True,finance_ui=True,fractional_money_preserved=True,
                  monthly_duplicate_payment_blocked=True,save_load_roundtrip=True,construction_day_checked=True,
                  workforce_reallocation_checked=True,prototype_imported=False,simulation_mutated=True,manual_gameplay=False)

