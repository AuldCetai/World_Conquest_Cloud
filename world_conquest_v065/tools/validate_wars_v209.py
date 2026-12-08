"""Focused declaration, province identity, peace, editor and clock regressions."""
import json
import py_compile
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
NAMES=['test_war_declarations','test_province_identity',
    'test_goods_wars_and_attrition.WarCampaignTests','test_peace_returns',
    'test_nation_runtime.NationRuntimeTests.test_vassals_join_both_sides_tributaries_do_not_and_peace_returns_occupations',
    'test_nation_runtime.NationRuntimeTests.test_claims_reduce_penalty_and_expanded_truce_is_atomic',
    'test_editor_memberships','test_realtime_v204','test_command_boundary_v204','test_turn_runtime','test_turns']
def main():
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromNames(NAMES))
    files=['world_conquest_v065_game.py']+[str(p.relative_to(ROOT)) for p in (ROOT/'core').glob('*.py') if p.stem in
        ('province_names','war_declaration','war_runtime','war_builder','war_campaign','nation_runtime','peace_deals','map_editor_document','world_editor_ui','editor_division')]
    files += [str(p.relative_to(ROOT)) for folder in ('tests','tools') for p in (ROOT/folder).glob('*209.py')]
    files += ['tests/test_war_declarations.py','tests/test_province_identity.py','tests/native_areas_markets.py']
    for name in files:py_compile.compile(str(ROOT/name),doraise=True)
    report=dict(release='v209',passed=result.wasSuccessful(),tests_run=result.testsRun,compilation=True,compiled_files=files,scope=NAMES,
        failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],full_historical_suite_run=False)
    (ROOT/'validation_current/focused_tests_v209.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
