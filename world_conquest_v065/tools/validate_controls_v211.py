"""Focused current controls/render contracts, route, recruitment and clock tests."""
import json,py_compile,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
NAMES=['test_controls_v211','test_renderer_visibility','test_renderer_stream_input',
    'test_country_labels','test_moving_overlays_v203','test_routes_strategy_and_reserves',
    'test_separate_recruitment','test_command_boundary_v204','test_realtime_v204']
def main():
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromNames(NAMES))
    files=['world_conquest_v065_game.py','core/construction.py','core/army_routes.py','core/nation_runtime.py',
        'renderer_next/adapter.py','renderer_next/contracts.py','renderer_next/overlays.py','renderer_next/route_paths.py',
        'tests/native_areas_markets.py','tests/test_renderer_visibility.py']
    files += [str(p.relative_to(ROOT)) for f in ('tools','tests') for p in (ROOT/f).glob('*211.py')]
    for name in files:py_compile.compile(str(ROOT/name),doraise=True)
    report=dict(release='v211',passed=result.wasSuccessful(),tests_run=result.testsRun,scope=NAMES,
        compilation=True,compiled_files=files,failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],
        full_historical_suite_run=False)
    (ROOT/'validation_current/focused_tests_v211.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
