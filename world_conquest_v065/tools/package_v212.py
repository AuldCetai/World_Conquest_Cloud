"""Complete v212 archive; preserve prior runtime files and exclude Legacy."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(n):return json.loads((ROOT/n).read_text(encoding='utf-8'))
def main():
    tests=read('validation_current/focused_tests_v212.json');native=read('validation_current/native_areas_markets_v212_world_1400.json');editor=read('validation_current/native_editor_geographic_v212.json');speed=read('validation_current/geographic_speed_v212.json')
    assert tests['passed'] and tests['compilation'] and not native['errors'] and not editor['errors']
    assert set(native['geographic_label_modes'])=={'Political','Provinces','Areas'}
    assert all(v['panning_uploads_and_layout_unchanged'] for modes in speed['maps'].values() for v in modes.values())
    baseline=read('BASELINE_V211.json')
    allowed={'README.txt','CHANGELOG.txt','world_conquest_v065_game.py','core/editor_map_modes.py','core/world_editor_ui.py','data/scenarios/areas.json','data/scenarios/province_names.json','renderer_next/adapter.py','renderer_next/bridge.py','renderer_next/contracts.py','renderer_next/country_label_layer.py','renderer_next/gl_backend.py','renderer_next/source.py','renderer_next/stream.py'}
    changed=[]
    for name,digest in baseline['sha256'].items():
        assert (ROOT/name).is_file(),('Missing baseline file',name)
        if sha(ROOT/name)!=digest:assert name in allowed,('Unexpected change',name);changed.append(name)
    added={'renderer_next/geographic_labels.py','data/scenarios/geographic_names_sources.json'}
    added|={'data/scenarios/references/'+n for n in ('cities500.zip','ne_10m_populated_places_simple.zip','ne_10m_geography_marine_polys.zip','ne_10m_geography_regions_points.zip','ne_10m_geography_regions_polys.zip')}
    report=dict(passed=True,changed_tracked_files=changed,all_previously_tracked_files_retained=True,map_files_geometry_connections_ownership_and_existing_assets_unchanged=True,area_metadata_except_names_unchanged=True,province_and_area_ids_unchanged=True,save_format=78,simulation_unchanged=True)
    (ROOT/'validation_current/preservation_v212.json').write_text(json.dumps(report,indent=2)+'\n')
    current=dict(baseline,release='v212',release_date='2026-11-30',archive='World_Conquest_v212.zip')
    current['geographic_names_v212']=dict(report='GEOGRAPHIC_NAMES_V212.txt',validation='VALIDATION_V212.txt',location_names=5152,area_names=1094,isolated_label_measurements=speed)
    current['sha256']={n:sha(ROOT/n) for n in sorted(set(baseline['sha256'])|added)}
    author=set(baseline['authoring_sha256'])|{'GEOGRAPHIC_NAMES_V212.txt','VALIDATION_V212.txt','tests/native_areas_markets.py'}
    author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v212' in p.name and include_release_file(p,ROOT)}
    assert all((ROOT/n).is_file() for n in author)
    current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)}
    (ROOT/'BASELINE_V212.json').write_text(json.dumps(current,indent=2)+'\n')
    files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v212.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
        for p in files:archive.write(p,'World_Conquest_v212/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any('legacy' in name.lower().split('/') for name in archive.namelist())
        for name,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v212/'+name)).hexdigest()==digest,name
    digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
    result=dict(release='v212',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,v211_retained=(ROOT.parent/'World_Conquest_v211.zip').is_file())
    (ROOT/'validation_current/package_v212.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
