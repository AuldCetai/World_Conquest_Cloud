"""Focused portable validation; no window, historical archive or GPU required."""
import compileall
import json
import os
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[1]
PRODUCT = REPO / 'world_conquest_v065'


def main():
    os.chdir(PRODUCT)
    sys.path[:0] = [str(PRODUCT), str(PRODUCT / 'tests')]
    from core.map_data import read_map_records, read_location_properties
    from core.province_names import load_names
    from core.map_editor_document import MapDocument
    summary = {}
    for map_id in ('world_1400', 'north_america', 'japan_1400'):
        path = PRODUCT / 'maps' / map_id / 'wc_world_map.txt'
        geometry = path.with_name('province_polygons.json')
        if geometry.read_bytes()[:43].startswith(b'version https://git-lfs.github.com/spec/'): 
            raise RuntimeError(f'{geometry}: Git LFS pointer; run git lfs pull before validation')
        records = read_map_records(path)[2]
        read_location_properties(path)
        names = load_names(PRODUCT / 'data', map_id)
        assert {r[0] for r in records} == set(names), map_id
        document = MapDocument(path)
        document.validate()
        summary[map_id] = dict(locations=len(records), editor_document_valid=True)
    for path in (PRODUCT / 'core', PRODUCT / 'renderer_next', PRODUCT / 'world_conquest_v065_game.py', PRODUCT / 'map_editor.py'):
        compiled = compileall.compile_file(str(path), quiet=1) if path.is_file() else compileall.compile_dir(str(path), quiet=1)
        if not compiled:
            raise RuntimeError(f'Compilation failed: {path}')
    modules = ['test_regional_pipeline']
    if (PRODUCT / 'core/trade_type1/integration.py').is_file():
        modules += ['test_trade_type1', 'test_save_compatibility',
                    'test_growth_reports_peace_open_market.SurrenderTests',
                    'test_peace_and_environment.PeaceTests']
    if (PRODUCT / 'tests/test_population_reference.py').is_file():
        modules += ['test_population_reference']
    results = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(modules))
    print(json.dumps(dict(maps=summary, tests=results.testsRun, failures=len(results.failures),
                         errors=len(results.errors), native_gui_tested=False), indent=2))
    return 0 if results.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
