"""Focused market, live clock, startup and editor-dependency checks."""
import json
import py_compile
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
NAMES = ['test_market_rebuild_cleanup', 'test_realtime_speed_v207',
    'test_realtime_v204', 'test_command_boundary_v204', 'test_turn_runtime', 'test_turns',
    'test_areas_shared_markets.SharedMarketTests',
    'test_growth_reports_peace_open_market.OpenMarketTests',
    'test_diplomacy_departures_markets_japan.RegionalMarketTests',
    'test_world_conquest.TurnPerformanceProfilingTests', 'test_editor_memberships.MembershipTests.test_divide_inherits_explicit_market', 'test_editor_memberships.MembershipTests.test_regional_author_respects_modern_and_historical_cuts']


def main():
    result = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(
        unittest.defaultTestLoader.loadTestsFromNames(NAMES))
    files = ['world_conquest_v065_game.py', 'core/turns.py', 'core/regional_markets.py',
        'tests/test_market_rebuild_cleanup.py', 'tests/test_turns.py', 'tests/test_world_conquest.py',
        'tools/retire_history_v208.py', 'tools/benchmark_realtime_v208.py', 'tools/validate_engine_v208.py',
        'tools/run_engine_trials_v208.py', 'tools/package_v208.py']
    for name in files: py_compile.compile(str(ROOT / name), doraise=True)
    report = dict(release='v208', passed=result.wasSuccessful(), tests_run=result.testsRun,
        compilation=True, scope=NAMES, compiled_files=files,
        failures=[str(t) for t, _ in result.failures], errors=[str(t) for t, _ in result.errors],
        manual_gui_verified=False, graphics_performance_benchmarked=False)
    (ROOT / 'validation_current/focused_tests_v208.json').write_text(json.dumps(report, indent=2)+'\n')
    if not result.wasSuccessful(): raise SystemExit(1)


if __name__ == '__main__': main()
