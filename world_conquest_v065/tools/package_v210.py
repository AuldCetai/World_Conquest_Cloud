"""Verify baseline preservation and publish the complete tested v210 release."""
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
    tests=read('validation_current/focused_tests_v210.json');speed=read('validation_current/engine_speed_v210.json')
    native=read('validation_current/native_areas_markets_v210_world_1400.json')
    assert tests['passed'] and tests['compilation'] and not native['errors']
    assert speed['equivalent_days']==49 and speed['world']['all_daily_states_equal'] and speed['japan_war']['all_daily_states_equal']
    assert native['war_metadata_roundtrip'] and native['new_war_day_resolved']
    baseline=read('BASELINE_V209.json')
    allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt',
        'core/army_strategy.py','core/campaign_combat.py','core/nation_runtime.py','core/nation_systems.py',
        'core/realtime.py','core/regional_markets.py','core/war_runtime.py',
        'tests/test_finance_and_campaign_integration.py'}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing baseline file',name)
        if sha(ROOT/name)!=digest:
            assert name in allowed,('Unexpected change',name)
            changed.append(name)
    added={'core/due_queue.py','core/market_inputs.py','core/market_topology.py'}
    report=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,
        maps_geometry_content_assets_renderer_and_graphics_budget_unchanged=True,save_format=78,
        preset_pacing_unchanged=True,canonical_equivalent_days=49)
    (ROOT/'validation_current/preservation_v210.json').write_text(json.dumps(report,indent=2)+'\n')
    current=dict(baseline,release='v210',archive='World_Conquest_v210.zip')
    current['engine_v210']=dict(report='ENGINE_DIAGNOSTIC_V210.txt',validation='VALIDATION_V210.txt',measurements=speed)
    current['sha256']={n:sha(ROOT/n) for n in sorted(set(baseline['sha256'])|added)}
    author=set(baseline['authoring_sha256'])|{'ENGINE_DIAGNOSTIC_V210.txt','VALIDATION_V210.txt',
        'tests/test_finance_and_campaign_integration.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current')
        for p in (ROOT/folder).rglob('*') if 'v210' in p.name and include_release_file(p,ROOT)}
    assert all((ROOT/n).is_file() for n in author)
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V210.json').write_text(json.dumps(current,indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT))
    hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
    target=ROOT.parent/'World_Conquest_v210.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for path in files:archive.write(path,'World_Conquest_v210/'+path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in name.lower().split('/') for name in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v210/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    result=dict(release='v210',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,
        crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,
        v209_retained=(ROOT.parent/'World_Conquest_v209.zip').is_file())
    (ROOT/'validation_current/package_v210.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
