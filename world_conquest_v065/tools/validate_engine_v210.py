"""Focused engine-only regressions and compilation; no obsolete geography suite."""
import json
import py_compile
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
NAMES=['test_engine_speed_v210','test_campaign_combat','test_nation_systems',
    'test_realtime_speed_v207','test_market_rebuild_cleanup',
    'test_areas_shared_markets.SharedMarketTests',
    'test_growth_reports_peace_open_market.OpenMarketTests',
    'test_diplomacy_departures_markets_japan.RegionalMarketTests',
    'test_war_declarations','test_realtime_v204','test_command_boundary_v204',
    'test_turn_runtime','test_turns','test_peace_returns']
def main():
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromNames(NAMES))
    files=['world_conquest_v065_game.py']+[f'core/{n}.py' for n in ('due_queue','market_inputs','market_topology',
        'regional_markets','nation_systems','nation_runtime','army_strategy','campaign_combat','war_runtime','realtime')]
    files += [str(p.relative_to(ROOT)) for folder in ('tools','tests') for p in (ROOT/folder).glob('*210.py')]
    for name in files:py_compile.compile(str(ROOT/name),doraise=True)
    report=dict(release='v210',passed=result.wasSuccessful(),tests_run=result.testsRun,scope=NAMES,
        compilation=True,compiled_files=files,failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],
        full_historical_suite_run=False,graphics_performance_tested=False)
    (ROOT/'validation_current/focused_tests_v210.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
