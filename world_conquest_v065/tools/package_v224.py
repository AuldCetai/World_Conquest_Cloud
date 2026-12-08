"""Preserve all baseline files and ship the complete national-front release."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    baseline=read('BASELINE_V223.json');records={}
    for m in ('world_1400',):
        tests=read(f'validation_current/focused_tests_v224_{m}.json');pixels=read(f'validation_current/natural_pixels_v224_{m}.json');editor=read(f'validation_current/native_editor_v224_{m}.json');native=read(f'validation_current/native_areas_markets_v224_{m}.json')
        assert tests['passed'] and tests['compilation'] and pixels['passed'] and not pixels['measurement_only'] and editor['passed'] and not native['errors']
        assert sha(ROOT/f'maps/{m}/province_polygons.json')==sha(ROOT/f'validation_current/north_v224_candidate/maps/{m}/province_polygons.json')
        records[m]=dict(tests=tests,workload=pixels['counterbalanced']['workload'])
    allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt','data/content/wc_map_registry.json','maps/world_1400/province_polygons.json','maps/world_1400/wc_world_map.txt','data/content/wc_connection_types.json'}|{f'data/scenarios/{n}' for n in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')};changed=[]
    for n,h in baseline['sha256'].items():
        assert (ROOT/n).is_file(),n
        if sha(ROOT/n)!=h:assert n in allowed,n;changed.append(n)
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v223.zip') as archive:
        before=archive.read('World_Conquest_v223/world_conquest_v065_game.py').decode('utf-8-sig').replace('\r\n','\n')
        assert before.replace('v223','v224')==(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig')
        for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
            old=json.loads(archive.read('World_Conquest_v223/data/scenarios/'+name));new=read('data/scenarios/'+name)
            for value in (old,new):
                for section in ('maps','assignments'):value.get(section,{}).pop('world_1400',None)
            assert old==new,('Unrelated catalogue data changed',name)
    current=dict(baseline,release='v224',date='2026-12-02',release_date='2026-12-02',archive='World_Conquest_v224.zip')
    current['national_fronts_v224']=records;current['maintained_maps']=[dict(x,land=3195,total=3711) if x['id']=='world_1400' else x for x in current['maintained_maps']];current['performance_warning_v224']='See VALIDATION_V224.txt for measured graphics workload and latency; no ceilings raised.';current['sha256']={n:sha(ROOT/n) for n in sorted(baseline['sha256'])}
    author=set(baseline['authoring_sha256'])|{'tests/native_areas_markets.py','NORTHERN_REBUILD_V224.txt','VALIDATION_V224.txt'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v224' in p.name and include_release_file(p,ROOT)}
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V224.json').write_text(json.dumps(current,indent=2)+'\n',encoding='utf-8')
    (ROOT/'validation_current/preservation_v224.json').write_text(json.dumps(dict(passed=True,changed_tracked_files=changed,all_tracked_files_retained=True,assets_and_other_maps_unchanged=True,simulation_and_renderer_code_unchanged=True),indent=2)+'\n',encoding='utf-8')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v224.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v224/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
        for n,h in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v224/'+n)).hexdigest()==h,n
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n',encoding='utf-8')
    out=dict(passed=True,release='v224',files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_hashes_verified=True,legacy_excluded=True,v223_retained=(ROOT.parent/'World_Conquest_v223.zip').is_file())
    (ROOT/'validation_current/package_v224.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(out)
if __name__=='__main__':main()
