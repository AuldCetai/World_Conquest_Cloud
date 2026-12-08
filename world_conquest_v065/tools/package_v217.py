"""Complete v217 archive, preserving baseline assets and excluding Legacy."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    tests=read('validation_current/focused_tests_v217.json');pixels=read('validation_current/natural_pixels_v217_world_1400.json')
    native=read('validation_current/native_areas_markets_v217_world_1400.json');editor=read('validation_current/native_editor_v217.json')
    assert tests['passed'] and tests['compilation'] and tests.get('skipped',0)==0 and pixels['passed'] and not native['errors'] and editor['passed']
    baseline=read('BASELINE_V216.json');changed=[]
    allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt','maps/world_1400/province_polygons.json','data/content/wc_map_registry.json','tools/us_states_v186.py'}
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),name
        if sha(ROOT/name)!=digest:assert name in allowed,name;changed.append(name)
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v216.zip') as archive:
        old=archive.read('World_Conquest_v216/world_conquest_v065_game.py').decode('utf-8-sig').replace('\r\n','\n')
    assert old.replace('v216','v217')==(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig')
    current=dict(baseline,release='v217',date='2026-12-01',release_date='2026-12-01',archive='World_Conquest_v217.zip')
    current['national_fronts_v217']=read('validation_current/focused_tests_v217.json')
    current['geometry_workload_v217']=pixels['counterbalanced']['workload']
    current['performance_warning_v217']='See VALIDATION_V217.txt for paired GPU timings; no accepted graphics ceilings raised.'
    current['sha256']={name:sha(ROOT/name) for name in sorted(baseline['sha256'])}
    author=set(baseline['authoring_sha256'])|{'tools/national_fronts.py','tools/us_states_v186.py','tests/native_areas_markets.py','NATIONAL_FRONTS_V217.txt','VALIDATION_V217.txt'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v217' in p.name and include_release_file(p,ROOT)}
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V217.json').write_text(json.dumps(current,indent=2)+'\n',encoding='utf-8')
    preservation=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,simulation_code_unchanged=True,other_campaigns_unchanged=True,rows_catalogs_ownership_adjacencies_water_assets_unchanged=True)
    (ROOT/'validation_current/preservation_v217.json').write_text(json.dumps(preservation,indent=2)+'\n',encoding='utf-8')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v217.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v217/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v217/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n',encoding='utf-8')
    out=dict(passed=True,release='v217',files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_hashes_verified=True,legacy_excluded=True,v216_retained=(ROOT.parent/'World_Conquest_v216.zip').is_file())
    (ROOT/'validation_current/package_v217.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(out)
if __name__=='__main__':main()
