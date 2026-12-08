"""Compile current sources and run the focused zoom/rendering regressions."""
import json,re,sys,time,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
SCOPES=['test_mask_requests','test_fog_alpha','test_fog_diagnostics','test_fog_zoom_photos','test_full_map_fog','test_fog_regions','test_fog_preparation','test_image_uploads','test_province_raster_tiles','test_zoom_training_supply.ZoomCacheTests']


def main():
    release=re.search(r'WORLD CONQUEST - (v[0-9]+)',(ROOT/'README.txt').read_text(encoding='utf-8')).group(1)
    sources=list(ROOT.rglob('*.py'))
    for path in sources:compile(path.read_text(encoding='utf-8-sig'),str(path),'exec')
    started=time.perf_counter()
    result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(SCOPES))
    report=dict(release=release,compiled_sources=len(sources),scope=SCOPES,run=result.testsRun,
                failures=[(test.id(),detail) for test,detail in result.failures],
                errors=[(test.id(),detail) for test,detail in result.errors],seconds=time.perf_counter()-started)
    target=ROOT/'validation_current';target.mkdir(exist_ok=True)
    (target/('focused_results_'+release+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':raise SystemExit(main())
