"""Package the complete v202 game after focused geography/native validation."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def main():
 tests=read('validation_current/focused_tests_v202.json');assert tests['passed'] and tests['tests_run']==4 and tests['compilation']
 pixels=read('validation_current/natural_pixels_v202_world_1400.json');assert pixels['passed'] and pixels['no_new_gaps'] and pixels['no_missing_water_strokes'] and not pixels['measurement_only']
 ui=read('validation_current/native_areas_markets_v202_world_1400.json');assert not ui['errors'] and ui['embedded_startup_checked']
 editor=read('validation_current/native_editor_modes_v202.json');assert len(editor)==1 and editor[0]['source_unchanged'] and not editor[0]['callback_errors']
 preservation=read('validation_current/preservation_v202.json');assert preservation['passed']
 rec=read('validation_current/france_germany_v202.json')['maps'][0];assert rec['regional_after']=={'France':90,'Germany':74} and rec['after']-rec['before']==28
 old=read('BASELINE_V201.json');b=dict(old,release='v202',save_format=77,archive='World_Conquest_v202.zip')
 registry=read('data/content/wc_map_registry.json');b['maintained_maps']=[dict(id=m['id'],land=m['land_province_count'],total=m['province_count']) for m in registry['maps']]
 b['regional_density_v202']=dict(before=rec['regional_before'],after=rec['regional_after'],net_new=28,old_slivers_merged=2,unchanged_ownership=True,sea_geometry_unchanged=True,report='FRANCE_GERMANY_V202.txt')
 timing=pixels['counterbalanced'];b['performance_warning_v202']=dict(accepted_ceiling_raised=False,delta_percent={k:(timing['after'][k]/timing['before'][k]-1)*100 for k in ('median_ms','p95_ms')},workload=timing['workload'],turn_benchmark=False)
 b['sha256']={n:sha(ROOT/n) for n in sorted(old['sha256'])}
 author=set(old['authoring_sha256'])|{'FRANCE_GERMANY_V202.txt','VALIDATION_V202.txt','tests/native_editor_modes.py'}
 author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v202' in p.name and include_release_file(p,ROOT)}
 b['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author) if (ROOT/n).is_file()}
 (ROOT/'BASELINE_V202.json').write_text(json.dumps(b,indent=2)+'\n')
 target=ROOT.parent/'World_Conquest_v202.zip';files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as archive:
  for p in files:archive.write(p,'World_Conquest_v202/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as archive:
  assert archive.testzip() is None
  assert not any('legacy' in n.lower().split('/') or any(p.endswith('_candidate') for p in n.split('/')) for n in archive.namelist())
  for n,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v202/'+n)).hexdigest()==digest,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
 result=dict(release='v202',archive=str(target),bytes=target.stat().st_size,files=len(files),sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,candidates_excluded=True)
 (ROOT/'validation_current/package_v202.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
