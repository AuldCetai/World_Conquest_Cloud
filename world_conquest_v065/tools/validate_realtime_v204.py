"""Scoped real-time/arrival/combat regression suite; does not run historical audits."""
import json,sys,unittest,py_compile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
PATTERNS=('test_realtime_v204.py','test_army_origin_v204.py','test_command_boundary_v204.py','test_campaign_combat.py','test_renderer_visibility.py','test_army_click_movement.py','test_movement.py','test_moving_overlays_v203.py','test_renderer_next.py')
def main():
 suite=unittest.TestSuite(unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern=p) for p in PATTERNS)
 result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
 files=['world_conquest_v065_game.py','core/realtime.py','core/campaign_combat.py','core/army_routes.py','core/battle_reports.py','core/turns.py','renderer_next/adapter.py','renderer_next/bridge.py','renderer_next/__main__.py']
 for p in files:py_compile.compile(str(ROOT/p),doraise=True)
 report=dict(passed=result.wasSuccessful(),tests_run=result.testsRun,failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],patterns=PATTERNS,compilation=True,compiled_files=files,
             pre_existing_failure='v203 army UI fixture omitted refresh_inline_army_details, reproduced in preserved v203; working fixture repaired.',
             updated_expectations='Replace old interpolated-army location and nine-phase battle assertions with current source-until-arrival and three daily phases.')
 (ROOT/'validation_current/focused_tests_v204.json').write_text(json.dumps(report,indent=2))
 if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
