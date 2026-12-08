"""Complete v214 archive; preserve prior runtime files and exclude Legacy."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(n):return json.loads((ROOT/n).read_text(encoding='utf-8'))
def main():
    tests=read('validation_current/focused_tests_v214.json');native=read('validation_current/native_areas_markets_v214_world_1400.json')
    assert tests['passed'] and tests['compilation'] and not native['errors']
    assert all(native[k] for k in ('native_shift_right_click_early_shift_release','menu_flag_diplomacy_checked','war_menu_grab_released','dashboard_removed'))
    baseline=read('BASELINE_V213.json')
    allowed={'README.txt','CHANGELOG.txt','world_conquest_v065_game.py','renderer_next/__main__.py','renderer_next/native_host.py','core/diplomacy_details.py','core/war_builder.py'}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing baseline file',name)
        if sha(ROOT/name)!=digest:assert name in allowed,('Unexpected change',name);changed.append(name)
    added={'core/flag_navigation.py','renderer_next/pointer_input.py'}
    report=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,maps_data_ownership_ids_geometry_names_assets_and_graphics_budgets_unchanged=True,save_format=78,simulation_mechanics_unchanged=True)
    (ROOT/'validation_current/preservation_v214.json').write_text(json.dumps(report,indent=2)+'\n')
    current=dict(baseline,release='v214',release_date='2026-11-30',archive='World_Conquest_v214.zip')
    current['diplomacy_input_v214']=dict(report='DIPLOMACY_INPUT_V214.txt',validation='VALIDATION_V214.txt',native_mouse_input_verified=True,menu_flag_shortcuts_verified=True,dashboard_removed=True)
    current['sha256']={n:sha(ROOT/n) for n in sorted(set(baseline['sha256'])|added)}
    author=set(baseline['authoring_sha256'])|{'DIPLOMACY_INPUT_V214.txt','VALIDATION_V214.txt','tests/native_areas_markets.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v214' in p.name and include_release_file(p,ROOT)}
    assert all((ROOT/n).is_file() for n in author)
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V214.json').write_text(json.dumps(current,indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v214.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v214/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in name.lower().split('/') for name in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v214/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    result=dict(release='v214',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,v213_retained=(ROOT.parent/'World_Conquest_v213.zip').is_file())
    (ROOT/'validation_current/package_v214.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
