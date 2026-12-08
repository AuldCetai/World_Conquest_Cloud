"""Focused marker rendering, source-adapter and European starting-data checks."""
import json,py_compile,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
def main():
    names=['test_markers_ownership_v213','test_renderer_visibility','test_moving_overlays_v203','test_renderer_stream_input']
    result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(names))
    files=['world_conquest_v065_game.py','renderer_next/overlays.py','renderer_next/adapter.py','tests/native_areas_markets.py']+[str(p.relative_to(ROOT)) for f in ('tests','tools') for p in (ROOT/f).glob('*213.py')]
    for name in files:py_compile.compile(str(ROOT/name),doraise=True)
    report=dict(release='v213',passed=result.wasSuccessful(),tests_run=result.testsRun,scope=names,compilation=True,compiled_files=files,failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],full_historical_suite_run=False)
    (ROOT/'validation_current/focused_tests_v213.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
