"""Focused scheduler, market, manpower, unrest and combat checks only."""
import json
import py_compile
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
NAMES = [
    'test_realtime_speed_v207', 'test_realtime_v204', 'test_command_boundary_v204',
    'test_turn_runtime', 'test_campaign_combat', 'test_nation_systems',
    'test_areas_shared_markets.SharedMarketTests',
    'test_growth_reports_peace_open_market.OpenMarketTests',
    'test_diplomacy_departures_markets_japan.RegionalMarketTests',
    'test_routes_strategy_and_reserves.RoutesStrategyReserveTests.test_infrastructure_sets_reserve_capacity_and_daily_regeneration',
    'test_routes_strategy_and_reserves.RoutesStrategyReserveTests.test_actual_daily_manpower_callback_caps_and_uses_infrastructure',
    'test_routes_strategy_and_reserves.RoutesStrategyReserveTests.test_ai_merges_before_attacking_and_requires_actual_1000_men_for_fort',
    'test_routes_strategy_and_reserves.RoutesStrategyReserveTests.test_ai_does_not_attack_fort_with_999_men',
    'test_routes_strategy_and_reserves.RoutesStrategyReserveTests.test_ai_can_rally_more_armies_than_its_daily_order_budget',
]


def main():
    suite = unittest.defaultTestLoader.loadTestsFromNames(NAMES)
    result = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(suite)
    files = ['world_conquest_v065_game.py', 'core/regional_markets.py', 'core/turn_stepper.py',
             'core/manpower.py', 'core/army_presence.py', 'core/army_strategy.py',
             'core/campaign_combat.py', 'core/nation_systems.py',
             'tests/test_realtime_speed_v207.py', 'tools/benchmark_realtime_v207.py',
             'tests/test_nation_systems.py', 'tests/test_turn_runtime.py', 'tests/army_ui_fixture.py',
             'tests/test_diplomacy_departures_markets_japan.py',
             'tools/run_realtime_trials_v207.py', 'tools/validate_realtime_v207.py', 'tools/package_v207.py']
    for name in files: py_compile.compile(str(ROOT / name), doraise=True)
    report = dict(release='v207', passed=result.wasSuccessful(), tests_run=result.testsRun,
                  failures=[str(t) for t, _ in result.failures], errors=[str(t) for t, _ in result.errors],
                  compilation=True, compiled_files=files, scope=NAMES,
                  initial_failures=dict(new='Army UI fixture needed owned_by after the indexed manpower adapter change; repaired.',
                      existing='Old automatic-callback fixture omitted real-time clock/queue globals; repaired. Estate assertion counted inactive clansmen as an ordinary estate (also reproduced with v206 core); now checks active estates and unchanged inactive clansmen. Four frozen Japan-v105/v109 scenario assertions assumed720 provinces, old geometry fields/IDs and universal world capitals; removed as obsolete. v206 map/core evidence retained in archive; geography unchanged.'),
                  manual_gui_verified=False, graphics_performance_benchmarked=False)
    (ROOT / 'validation_current/focused_tests_v207.json').write_text(json.dumps(report, indent=2) + '\n')
    if not result.wasSuccessful(): raise SystemExit(1)


if __name__ == '__main__': main()
