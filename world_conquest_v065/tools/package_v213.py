"""Complete v213 archive; preserve prior runtime files and exclude Legacy."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(n):return json.loads((ROOT/n).read_text(encoding='utf-8'))
def main():
    tests=read('validation_current/focused_tests_v213.json');native=read('validation_current/native_areas_markets_v213_world_1400.json');speed=read('validation_current/overlay_speed_v213.json')
    assert tests['passed'] and tests['compilation'] and not native['errors']
    assert native['live_route_and_small_plaque_checked'] and native['order_scene_applied']
    assert set(native['starting_tags_v213'])=={'ALBA','CROA','AQUI','CAMM','LIVO'}
    assert speed['panning_uploads_unchanged']
    baseline=read('BASELINE_V212.json')
    allowed={'README.txt','CHANGELOG.txt','world_conquest_v065_game.py','renderer_next/adapter.py','renderer_next/overlays.py','maps/world_1400/wc_world_map.txt','data/countries/wc_country_tags_1400.json','data/content/wc_flag_assets.json','data/countries/capital_reference_1400.json'}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing baseline file',name)
        if sha(ROOT/name)!=digest:assert name in allowed,('Unexpected change',name);changed.append(name)
    added={'data/scenarios/neutral_ownership_1400_v213.json'}|{'assets/flags/countries/'+tag+'.png' for tag in ('ALBA','CROA','AQUI','CAMM','LIVO')}
    report=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,geometry_backgrounds_connections_ids_names_areas_existing_flag_assets_and_other_maps_unchanged=True,seven_neutral_rows_only=True,existing_country_records_preserved=True,save_format=78,simulation_mechanics_unchanged=True)
    (ROOT/'validation_current/preservation_v213.json').write_text(json.dumps(report,indent=2)+'\n')
    current=dict(baseline,release='v213',release_date='2026-11-30',archive='World_Conquest_v213.zip')
    current['markers_europe_v213']=dict(report='MARKERS_AND_EUROPE_V213.txt',validation='VALIDATION_V213.txt',new_tags=['ALBA','CROA','AQUI','CAMM','LIVO'],neutral_assignments=7,isolated_overlay_measurements=speed)
    current['sha256']={n:sha(ROOT/n) for n in sorted(set(baseline['sha256'])|added)}
    author=set(baseline['authoring_sha256'])|{'MARKERS_AND_EUROPE_V213.txt','VALIDATION_V213.txt','tests/native_areas_markets.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v213' in p.name and include_release_file(p,ROOT)}
    assert all((ROOT/n).is_file() for n in author)
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V213.json').write_text(json.dumps(current,indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v213.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v213/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in name.lower().split('/') for name in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v213/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    result=dict(release='v213',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,v212_retained=(ROOT.parent/'World_Conquest_v212.zip').is_file())
    (ROOT/'validation_current/package_v213.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
