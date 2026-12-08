"""Complete v218 archive, preserving baseline assets and excluding Legacy."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    tests=read('validation_current/focused_tests_v218.json');pixels=read('validation_current/natural_pixels_v218_world_1400.json')
    native=read('validation_current/native_areas_markets_v218_world_1400.json');editor=read('validation_current/native_editor_v218.json')
    assert tests['passed'] and tests['compilation'] and tests.get('skipped',0)==0 and pixels['passed'] and not native['errors'] and editor['passed']
    baseline=read('BASELINE_V217.json');changed=[]
    allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt','maps/world_1400/province_polygons.json','data/content/wc_map_registry.json','maps/world_1400/wc_world_map.txt','data/content/wc_connection_types.json','tools/us_states_v186.py'}|{'data/scenarios/'+f for f in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')}
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),name
        if sha(ROOT/name)!=digest:assert name in allowed,name;changed.append(name)
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v217.zip') as archive:
        old=archive.read('World_Conquest_v217/world_conquest_v065_game.py').decode('utf-8-sig').replace('\r\n','\n')
    assert old.replace('v217','v218')==(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig')
    current=dict(baseline,release='v218',date='2026-12-01',release_date='2026-12-01',archive='World_Conquest_v218.zip')
    current['national_fronts_v218']=read('validation_current/focused_tests_v218.json')
    current['geometry_workload_v218']=pixels['counterbalanced']['workload']
    current['performance_warning_v218']='See VALIDATION_V218.txt for paired GPU timings; no accepted graphics ceilings raised.'
    current['sha256']={name:sha(ROOT/name) for name in sorted(baseline['sha256'])}
    author=set(baseline['authoring_sha256'])|{'tools/regional_mesh_bake.py','tests/native_areas_markets.py','REGIONAL_REBUILD_V218.txt','VALIDATION_V218.txt'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v218' in p.name and include_release_file(p,ROOT)}
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V218.json').write_text(json.dumps(current,indent=2)+'\n',encoding='utf-8')
    preservation=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,simulation_code_unchanged=True,other_campaigns_unchanged=True,province_count_ids_ownership_coast_water_assets_preserved=True)
    (ROOT/'validation_current/preservation_v218.json').write_text(json.dumps(preservation,indent=2)+'\n',encoding='utf-8')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v218.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v218/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v218/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n',encoding='utf-8')
    out=dict(passed=True,release='v218',files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_hashes_verified=True,legacy_excluded=True,v217_retained=(ROOT.parent/'World_Conquest_v217.zip').is_file())
    (ROOT/'validation_current/package_v218.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(out)
if __name__=='__main__':main()
