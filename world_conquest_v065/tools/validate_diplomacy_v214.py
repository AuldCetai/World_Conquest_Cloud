"""Input/navigation only; no rendering speed or unrelated simulation benchmarks."""
import json,py_compile,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
def main():
    names=['test_diplomacy_input_v214','test_renderer_stream_input']
    result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(names))
    files=['world_conquest_v065_game.py','renderer_next/__main__.py','renderer_next/native_host.py','renderer_next/pointer_input.py','core/flag_navigation.py','core/diplomacy_details.py','core/war_builder.py','tests/native_areas_markets.py']+[str(p.relative_to(ROOT)) for f in ('tests','tools') for p in (ROOT/f).glob('*214.py')]
    for name in files:py_compile.compile(str(ROOT/name),doraise=True)
    report=dict(release='v214',passed=result.wasSuccessful(),tests_run=result.testsRun,scope=names,compilation=True,compiled_files=files,failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],performance_benchmarks_run=False)
    (ROOT/'validation_current/focused_tests_v214.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
