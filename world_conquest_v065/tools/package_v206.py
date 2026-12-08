"""Complete v206 content release, with scoped v205 preservation checks."""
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
    tests = read('validation_current/focused_tests_v206.json')
    assert tests['passed'] and tests['tests_run'] == 9 and tests['compilation']
    baseline = read('BASELINE_V205.json')
    allowed = {'world_conquest_v065_game.py', 'README.txt', 'CHANGELOG.txt',
               'maps/world_1400/wc_world_map.txt', 'data/countries/wc_country_tags_1400.json',
               'data/countries/capital_reference_1400.json', 'data/content/wc_flag_assets.json'}
    changed = []; unchanged = 0
    for name, digest in baseline['sha256'].items():
        assert (ROOT / name).is_file(), name
        if sha(ROOT / name) != digest:
            changed.append(name)
            assert name in allowed, ('Unexpected tracked change', name)
        else:
            unchanged += 1
    ownership = read('data/scenarios/neutral_ownership_1400_v206.json')
    tags = {i['record']['tag'] for i in ownership['new_tags']}
    # Check changed catalog containers too: only appended records may differ.
    with zipfile.ZipFile(ROOT.parent / 'World_Conquest_v205.zip') as archive:
        def old(name):
            return archive.read('World_Conquest_v205/' + name)
        for name, container in [('data/content/wc_flag_assets.json', 'countries'),
                                ('data/countries/capital_reference_1400.json', 'countries')]:
            before = json.loads(old(name)); after = read(name)
            after[container] = {k: v for k, v in after[container].items() if k not in tags}
            assert before == after, name
        name = 'data/countries/wc_country_tags_1400.json'
        before = json.loads(old(name)); after = read(name)
        after['countries'] = [c for c in after['countries'] if c['tag'] not in tags]
        assert before == after
        before = old('world_conquest_v065_game.py').decode('utf-8').replace('\r\n', '\n')
        after = (ROOT / 'world_conquest_v065_game.py').read_text(encoding='utf-8')
        assert before.replace('World Conquest v205', 'World Conquest v206').replace('  v205', '  v206') == after
        assert hashlib.sha256(old('maps/world_1400/wc_world_map.txt')).hexdigest() == ownership['original_map_sha256']
    preservation = dict(passed=True, tracked_changed=changed, tracked_unchanged=unchanged,
                        geometry_connections_old_assets_other_maps_unchanged=True,
                        old_catalog_entries_unchanged=True, simulation_unchanged_except_version=True,
                        siberia_and_unlisted_rows_unchanged=tests['passed'], save_format=78,
                        additional_active_tags=3, graphics_budget_raised=False, performance_benchmarked=False)
    (ROOT / 'validation_current/preservation_v206.json').write_text(json.dumps(preservation, indent=2) + '\n')
    current = dict(baseline, release='v206', archive='World_Conquest_v206.zip')
    current['historical_ownership_v206'] = dict(report='HISTORICAL_OWNERSHIP_V206.txt',
        manifest='data/scenarios/neutral_ownership_1400_v206.json', assignments=9,
        new_tags=sorted(tags), active_world_tags_before=215, active_world_tags_after=218,
        siberia_unchanged=True, geometry_unchanged=True, new_campaign=True,
        historical_certification=False, gui_verified=False, performance_benchmarked=False)
    new_runtime = {'data/scenarios/neutral_ownership_1400_v206.json'}
    new_runtime |= {f'assets/flags/countries/{tag}.png' for tag in tags}
    current['sha256'] = {n: sha(ROOT / n) for n in sorted(set(baseline['sha256']) | new_runtime)}
    author = set(baseline['authoring_sha256']) | {'HISTORICAL_OWNERSHIP_V206.txt', 'VALIDATION_V206.txt'}
    author |= {p.relative_to(ROOT).as_posix() for folder in ('tools', 'tests', 'validation_current')
               for p in (ROOT / folder).rglob('*') if 'v206' in p.name and include_release_file(p, ROOT)}
    current['authoring_sha256'] = {n: sha(ROOT / n) for n in sorted(author) if (ROOT / n).is_file()}
    (ROOT / 'BASELINE_V206.json').write_text(json.dumps(current, indent=2) + '\n')
    files = sorted(p for p in ROOT.rglob('*') if include_release_file(p, ROOT))
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    target = ROOT.parent / 'World_Conquest_v206.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for path in files:
            archive.write(path, 'World_Conquest_v206/' + path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name, digest in hashes.items():
            assert hashlib.sha256(archive.read('World_Conquest_v206/' + name)).hexdigest() == digest, name
    digest = sha(target)
    target.with_suffix('.zip.sha256').write_text(digest + '  ' + target.name + '\n')
    report = dict(release='v206', archive=str(target), files=len(files), bytes=target.stat().st_size,
                  sha256=digest, crc_verified=True, all_file_hashes_verified=True,
                  legacy_excluded=True, preserved_v203_external=True, v205_zip_retained=True)
    (ROOT / 'validation_current/package_v206.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
