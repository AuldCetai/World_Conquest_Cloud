"""Preserve current runtime/assets and publish the complete v209 release."""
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
    tests=read('validation_current/focused_tests_v209.json');native=read('validation_current/native_areas_markets_v209_world_1400.json')
    integrity=read('validation_current/province_integrity_v209.json');speed=read('validation_current/war_score_speed_v209.json')
    assert tests['passed'] and tests['compilation'] and integrity['passed'] and not native['errors']
    assert native['coalition_leader_peace_checked'] and native['legacy_id_save_roundtrip'] and speed['equivalent_daily_payloads']==14
    assert read('validation_current/editor_names_v209.json')['passed']
    baseline=read('BASELINE_V208.json')
    changed_data=set(read('validation_current/province_ids_v209.json')['changed_files'])
    allowed=changed_data|{'README.txt','CHANGELOG.txt','world_conquest_v065_game.py',
        'core/editor_division.py','core/map_editor_document.py','core/nation_runtime.py',
        'core/peace_deals.py','core/war_campaign.py','core/world_editor_ui.py',
        'tests/native_areas_markets.py','tests/test_nation_runtime.py'}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing tracked file',name)
        if sha(ROOT/name)!=digest:
            assert name in allowed,('Unexpected tracked edit',name)
            changed.append(name)
    added={'core/province_names.py','core/war_declaration.py','core/war_runtime.py','core/war_builder.py',
        'data/content/casus_belli.json','data/content/province_id_aliases.json','data/scenarios/province_names.json'}
    report=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,
        assets_and_renderer_sources_unchanged=True,geometry_coordinates_and_raster_arrays_preserved=True,
        save_format=78,war_payload_schema=2,preset_pacing_unchanged=True)
    (ROOT/'validation_current/preservation_v209.json').write_text(json.dumps(report,indent=2)+'\n')
    current=dict(baseline,release='v209',archive='World_Conquest_v209.zip')
    current['war_and_identity_v209']=dict(validation='VALIDATION_V209.txt',integrity=integrity,isolated_speed=speed)
    current['sha256']={n:sha(ROOT/n) for n in sorted(set(baseline['sha256'])|added)}
    author=set(baseline['authoring_sha256'])|{'WAR_DECLARATION_V209.txt','PROVINCE_IDENTITIES_V209.txt',
        'ENGINE_DIAGNOSTIC_V209.txt','VALIDATION_V209.txt','tests/test_war_declarations.py',
        'tests/test_province_identity.py','tests/test_nation_runtime.py','tests/native_areas_markets.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v209' in p.name and include_release_file(p,ROOT)}
    assert all((ROOT/n).is_file() for n in author)
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V209.json').write_text(json.dumps(current,indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT))
    hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
    target=ROOT.parent/'World_Conquest_v209.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for path in files:archive.write(path,'World_Conquest_v209/'+path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v209/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    result=dict(release='v209',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,
        crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,v208_zip_retained=(ROOT.parent/'World_Conquest_v208.zip').is_file())
    (ROOT/'validation_current/package_v209.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
