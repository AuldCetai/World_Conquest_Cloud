"""Complete verified v216 release; do not ship Legacy or staging candidates."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def main():
    tests=read('validation_current/focused_tests_v216.json');pixels=read('validation_current/natural_pixels_v216_world_1400.json');native=read('validation_current/native_areas_markets_v216_world_1400.json');editor=read('validation_current/native_editor_v216.json')
    assert tests['passed'] and tests['compilation'] and pixels['passed'] and not native['errors'] and editor['passed']
    baseline=read('BASELINE_V215.json')
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v215.zip') as archive:
        old=archive.read('World_Conquest_v215/world_conquest_v065_game.py').decode('utf-8-sig').replace('\r\n','\n')
    assert old.replace('v215','v216')==(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig'),'Main simulation source changed beyond release strings'
    allowed={'README.txt','CHANGELOG.txt','world_conquest_v065_game.py','tools/southern_prototype_v185.py','maps/world_1400/wc_world_map.txt','maps/world_1400/province_polygons.json','data/content/wc_map_registry.json','data/content/wc_connection_types.json'}|{'data/scenarios/'+f for f in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing baseline file',name)
        if sha(ROOT/name)!=digest:assert name in allowed,('Unexpected change',name);changed.append(name)
    current=dict(baseline,release='v216',date='2026-12-01',release_date='2026-12-01',archive='World_Conquest_v216.zip')
    current['maintained_maps']=[dict(m,land=tests['metrics']['land_after'],total=tests['metrics']['land_after']+516) if m['id']=='world_1400' else m for m in baseline['maintained_maps']]
    current['geometry_workload_v216']=pixels['counterbalanced']['workload']
    current['performance_warning_v216']='More detailed geometry exceeds the v215 workload; see paired GPU latency and memory results in VALIDATION_V216.txt. No accepted ceiling raised.'
    current['southward_v216']=dict(report='SOUTHWARD_REBUILD_V216.txt',validation='VALIDATION_V216.txt',land=tests['metrics']['land_after'],total=tests['metrics']['land_after']+516,regions=read('validation_current/southward_v216.json')['budgets'],existing_ids_retained=True)
    current['sha256']={name:sha(ROOT/name) for name in sorted(baseline['sha256'])}
    author=set(baseline['authoring_sha256'])|{'SOUTHWARD_REBUILD_V216.txt','VALIDATION_V216.txt','tests/native_areas_markets.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v216' in p.name and include_release_file(p,ROOT)}
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V216.json').write_text(json.dumps(current,indent=2)+'\n')
    (ROOT/'validation_current/preservation_v216.json').write_text(json.dumps(dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,save_format=78,simulation_code_unchanged=True,other_campaigns_unchanged=True,water_and_coast_preserved=True),indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v216.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v216/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v216/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    report=dict(passed=True,release='v216',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,v215_retained=(ROOT.parent/'World_Conquest_v215.zip').is_file())
    (ROOT/'validation_current/package_v216.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
