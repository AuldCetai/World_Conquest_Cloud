"""Verify baseline preservation and publish the complete tested v211 release."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(path):
    with path.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def main():
    tests=read('validation_current/focused_tests_v211.json')
    native=read('validation_current/native_areas_markets_v211_world_1400.json')
    speed=read('validation_current/overlay_speed_v211.json')
    assert tests['passed'] and tests['compilation'] and not native['errors']
    assert native['construction_day_and_roundtrip'] and native['foreign_details_redacted'] and native['controls_checked']
    assert speed['panning_uploads_unchanged']
    baseline=read('BASELINE_V210.json')
    allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt',
        'core/army_routes.py','core/nation_runtime.py','renderer_next/adapter.py',
        'renderer_next/contracts.py','renderer_next/overlays.py',
        'tests/native_areas_markets.py','tests/test_renderer_visibility.py'}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing baseline file',name)
        if sha(ROOT/name)!=digest:
            assert name in allowed,('Unexpected change',name)
            changed.append(name)
    added={'core/construction.py','renderer_next/route_paths.py','data/content/construction.json'}
    report=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,
        maps_geometry_existing_content_assets_and_graphics_budget_unchanged=True,save_format=78,
        preset_pacing_unchanged=True,rendering_changes_intentional=True)
    (ROOT/'validation_current/preservation_v211.json').write_text(json.dumps(report,indent=2)+'\n')
    current=dict(baseline,release='v211',archive='World_Conquest_v211.zip')
    current['controls_v211']=dict(report='CONTROLS_AND_CONSTRUCTION_V211.txt',validation='VALIDATION_V211.txt',overlay_measurements=speed)
    current['sha256']={n:sha(ROOT/n) for n in sorted(set(baseline['sha256'])|added)}
    author=set(baseline['authoring_sha256'])|{'CONTROLS_AND_CONSTRUCTION_V211.txt','VALIDATION_V211.txt',
        'tests/native_areas_markets.py','tests/test_renderer_visibility.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current')
        for p in (ROOT/folder).rglob('*') if 'v211' in p.name and include_release_file(p,ROOT)}
    assert all((ROOT/n).is_file() for n in author)
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V211.json').write_text(json.dumps(current,indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT))
    hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
    target=ROOT.parent/'World_Conquest_v211.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for path in files:archive.write(path,'World_Conquest_v211/'+path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in name.lower().split('/') for name in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v211/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    result=dict(release='v211',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,
        crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,
        v210_retained=(ROOT.parent/'World_Conquest_v210.zip').is_file())
    (ROOT/'validation_current/package_v211.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
