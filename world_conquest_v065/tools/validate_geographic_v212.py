"""Only naming/label/stream/visibility contracts and changed Python compilation."""
import json,py_compile,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
def main():
    names=['test_geographic_labels_v212','test_country_labels','test_renderer_stream_input','test_renderer_visibility']
    result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(names))
    files=['world_conquest_v065_game.py','core/editor_map_modes.py','core/world_editor_ui.py',
        'renderer_next/bridge.py','renderer_next/adapter.py','renderer_next/contracts.py','renderer_next/stream.py','renderer_next/source.py',
        'renderer_next/gl_backend.py','renderer_next/country_label_layer.py','renderer_next/geographic_labels.py',
        'tests/native_areas_markets.py']
    files += [str(p.relative_to(ROOT)) for f in ('tests','tools') for p in (ROOT/f).glob('*212.py')]
    for name in files:py_compile.compile(str(ROOT/name),doraise=True)
    report=dict(release='v212',passed=result.wasSuccessful(),tests_run=result.testsRun,scope=names,compilation=True,compiled_files=files,full_historical_suite_run=False,failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors])
    (ROOT/'validation_current/focused_tests_v212.json').write_text(json.dumps(report,indent=2)+'\n')
    if not result.wasSuccessful():raise SystemExit(1)
if __name__=='__main__':main()
