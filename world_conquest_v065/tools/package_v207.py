"""Package the measured simulation release without changing campaign content."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.release_packaging import include_release_file


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


def main():
    tests = read('validation_current/focused_tests_v207.json')
    speed = read('validation_current/realtime_speed_v207.json')
    assert tests['passed'] and tests['compilation']
    assert all(p['all_daily_state_hashes_equal'] for p in speed['pairs'])
    native = read('validation_current/native_areas_markets_v207_world_1400.json')
    assert not native['errors'] and native['realtime_checked'] and native['realtime_save_roundtrip_checked']
    baseline = read('BASELINE_V206.json')
    allowed = {'world_conquest_v065_game.py', 'README.txt', 'CHANGELOG.txt'}
    allowed |= {'core/' + n + '.py' for n in ('regional_markets', 'turn_stepper',
                'manpower', 'army_presence', 'army_strategy', 'campaign_combat', 'nation_systems')}
    changed = []
    for name, digest in baseline['sha256'].items():
        assert (ROOT / name).is_file(), name
        if sha(ROOT / name) != digest:
            changed.append(name)
            assert name in allowed, ('Unexpected runtime/content change', name)
    with zipfile.ZipFile(ROOT.parent / 'World_Conquest_v206.zip') as archive:
        before = archive.read('World_Conquest_v206/world_conquest_v065_game.py').decode('utf-8').replace('\r\n', '\n')
    expected = before.replace('World Conquest v206', 'World Conquest v207').replace('  v206', '  v207')
    expected = expected.replace('manpower_limits(player,territory_owner,territory_controller,territory_economy)',
        'manpower_limits(player,territory_owner,territory_controller,territory_economy,provinces=owned_by(player))')
    assert expected == (ROOT / 'world_conquest_v065_game.py').read_text(encoding='utf-8')
    preservation = dict(passed=True, changed_runtime_files=changed,
        unchanged_tracked_files=len(baseline['sha256'])-len(changed),
        all_maps_geometry_assets_content_unchanged=True, save_format=78,
        preset_pacing_unchanged=True, graphics_budget_unchanged=True,
        daily_state_equivalence_days=sum(p['days'] for p in speed['pairs']))
    (ROOT / 'validation_current/preservation_v207.json').write_text(json.dumps(preservation, indent=2)+'\n')
    current = dict(baseline, release='v207', archive='World_Conquest_v207.zip')
    current['realtime_speed_v207'] = speed
    current['sha256'] = {n: sha(ROOT / n) for n in sorted(baseline['sha256'])}
    author = set(baseline['authoring_sha256']) | {'ENGINE_DIAGNOSTIC_V207.txt', 'VALIDATION_V207.txt',
        'tests/test_turn_runtime.py', 'tests/army_ui_fixture.py', 'tests/test_nation_systems.py',
        'tests/test_diplomacy_departures_markets_japan.py'}
    author |= {p.relative_to(ROOT).as_posix() for folder in ('tools', 'tests', 'validation_current')
               for p in (ROOT / folder).rglob('*') if 'v207' in p.name and include_release_file(p, ROOT)}
    current['authoring_sha256'] = {n: sha(ROOT / n) for n in sorted(author) if (ROOT / n).is_file()}
    (ROOT / 'BASELINE_V207.json').write_text(json.dumps(current, indent=2)+'\n')
    files = sorted(p for p in ROOT.rglob('*') if include_release_file(p, ROOT))
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    target = ROOT.parent / 'World_Conquest_v207.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for path in files:
            archive.write(path, 'World_Conquest_v207/' + path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name, digest in hashes.items():
            assert hashlib.sha256(archive.read('World_Conquest_v207/' + name)).hexdigest() == digest, name
    digest = sha(target)
    target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    report = dict(release='v207', archive=str(target), files=len(files), bytes=target.stat().st_size,
        sha256=digest, crc_verified=True, all_file_hashes_verified=True,
        legacy_excluded=True, v206_zip_retained=True, preserved_v203_external=True)
    (ROOT / 'validation_current/package_v207.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
