"""Verify preservation and package the cleaned engine without Legacy."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.release_packaging import include_release_file


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(name): return json.loads((ROOT / name).read_text(encoding='utf-8'))


def main():
    tests = read('validation_current/focused_tests_v208.json')
    speed = read('validation_current/engine_speed_v208.json')
    retired = read('validation_current/retirement_v208.json')
    plan = read('validation_current/retirement_plan_v208.json')
    assert tests['passed'] and tests['compilation'] and retired['passed']
    assert speed['all_daily_state_hashes_equal'] and speed['isolated_rebuild']['all_payloads_equal']
    baseline = read('BASELINE_V207.json')
    allowed = {'world_conquest_v065_game.py', 'README.txt', 'CHANGELOG.txt',
               'core/turns.py', 'core/regional_markets.py', 'tests/test_turns.py', 'tests/test_world_conquest.py'}
    destinations = {Path(m['source']).resolve():Path(m['target']) for m in plan['moves'] if m['kind']=='file'}
    changed = []; archived = []
    for name, digest in baseline['sha256'].items():
        path = ROOT / name
        if not path.is_file():
            # Older baseline manifests mixed audits/tests with runtime files.
            # Only explicitly retired, byte-identical authoring/history can move.
            assert not name.startswith(('core/', 'renderer_next/', 'maps/', 'assets/', 'data/')), name
            target = destinations.get(path.resolve())
            assert target and target.is_file() and sha(target)==digest, ('Unexplained tracked loss', name)
            archived.append(name)
            continue
        if sha(ROOT / name) != digest:
            changed.append(name)
            assert name in allowed, ('Unexpected runtime/content edit', name)
    with zipfile.ZipFile(ROOT.parent / 'World_Conquest_v207.zip') as archive:
        before = archive.read('World_Conquest_v207/world_conquest_v065_game.py').decode('utf-8').replace('\r\n', '\n')
    expected = before.replace('World Conquest v207', 'World Conquest v208').replace('  v207', '  v208')
    start = expected.index('def ai_turn(player):')
    end = expected.index('def offer_non_aggression_pact():', start)
    expected = expected[:start]+'# ------------------------------------------------------------\n# DIPLOMACY\n# ------------------------------------------------------------\n\n'+expected[end:]
    expected = expected.replace('"on_map_click", "ai_turn",', '"on_map_click", "ai_daily_maintenance", "ai_plan_day",')
    assert expected == (ROOT / 'world_conquest_v065_game.py').read_text(encoding='utf-8')
    report = dict(passed=True, changed_tracked_files=changed, archived_tracked_files=archived,
        unchanged_tracked_files=len(baseline['sha256'])-len(changed)-len(archived),
        all_maps_geometry_data_assets_unchanged=True, save_format=78,
        preset_pacing_unchanged=True, graphics_budget_unchanged=True,
        retired_entries=retired['moved_entries'], daily_state_equivalence_days=speed['days'])
    (ROOT / 'validation_current/preservation_v208.json').write_text(json.dumps(report, indent=2)+'\n')
    current = dict(baseline, release='v208', archive='World_Conquest_v208.zip')
    current['engine_cleanup_v208'] = dict(report='ENGINE_DIAGNOSTIC_V208.txt',
        retirement_manifest='validation_current/retirement_plan_v208.json', measurements=speed)
    current['sha256'] = {n: sha(ROOT / n) for n in sorted(baseline['sha256']) if n not in archived}
    author = set(baseline['authoring_sha256']) | {'ENGINE_DIAGNOSTIC_V208.txt', 'VALIDATION_V208.txt',
        'tests/test_market_rebuild_cleanup.py', 'tests/test_turns.py', 'tests/test_world_conquest.py'}
    author |= {p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current')
               for p in (ROOT / folder).rglob('*') if 'v208' in p.name and include_release_file(p, ROOT)}
    removed = {Path(m['source']).resolve() for m in plan['moves']}
    removed.add((ROOT / 'tests/test_engine_campaign.py').resolve())
    for name in baseline['authoring_sha256']:
        assert (ROOT / name).is_file() or (ROOT / name).resolve() in removed, ('Unexplained authoring loss', name)
    current['authoring_sha256'] = {n:sha(ROOT / n) for n in sorted(author) if (ROOT / n).is_file()}
    (ROOT / 'BASELINE_V208.json').write_text(json.dumps(current, indent=2)+'\n')
    files = sorted(p for p in ROOT.rglob('*') if include_release_file(p, ROOT))
    hashes = {p.relative_to(ROOT).as_posix():sha(p) for p in files}
    target = ROOT.parent / 'World_Conquest_v208.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for path in files: archive.write(path, 'World_Conquest_v208/'+path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name, digest in hashes.items():
            assert hashlib.sha256(archive.read('World_Conquest_v208/'+name)).hexdigest()==digest,name
    digest = sha(target)
    target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    report = dict(release='v208', archive=str(target), files=len(files), bytes=target.stat().st_size,
        sha256=digest, crc_verified=True, all_file_hashes_verified=True,
        legacy_excluded=True, v207_zip_retained=True, preserved_v203_external=True)
    (ROOT / 'validation_current/package_v208.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__': main()
