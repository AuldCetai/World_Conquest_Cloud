"""Complete v204 release; preserved v203 is external and Legacy never ships."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def main():
 tests=read('validation_current/focused_tests_v204.json');assert tests['passed'] and tests['tests_run']==89 and tests['compilation']
 for map_id in ('world_1400','japan_1400'):
  r=read(f'validation_current/native_areas_markets_v204_{map_id}.json');assert not r['errors'] and r['realtime_checked'] and r['in_transit_flag_retained_at_origin']
  if map_id=='japan_1400':assert r['realtime_save_roundtrip_checked']
 old=read('BASELINE_V203.json');changed=[];unchanged=0;preserved=ROOT.parent/'World_Conquest_v203_preserved'
 for name,digest in old['sha256'].items():
  assert (ROOT/name).is_file(),name
  assert sha(preserved/name)==digest,('Preserved v203 modified',name)
  if sha(ROOT/name)!=digest:changed.append(name)
  else:unchanged+=1
 assert not any(n.startswith(('data/','assets/')) for n in changed)
 preservation=dict(passed=True,tracked_runtime_changed=changed,tracked_unchanged=unchanged,all_tracked_maps_assets_unchanged=True,preserved_v203_tracked_files_unchanged=True,source_until_arrival=True,save_format=78,interpolation_removed=True)
 (ROOT/'validation_current/preservation_v204.json').write_text(json.dumps(preservation,indent=2)+'\n')
 b=dict(old,release='v204',save_format=78,archive='World_Conquest_v204.zip')
 b['realtime']=dict(report='REALTIME_SIMULATION_V204.txt',clock='pausable daily ticks',commands='bounded FIFO, safe boundaries',army_positions='source until committed arrival',combat_phases=['Morning','Noon','Dusk'],combat_schema=2,interpolation=False,controlled_speed_comparison=False,accepted_graphics_budget_raised=False)
 b['sha256']={n:sha(ROOT/n) for n in sorted(set(old['sha256'])|{'core/realtime.py'})}
 author=set(old['authoring_sha256'])|{'REALTIME_SIMULATION_V204.txt','VALIDATION_V204.txt','tests/native_areas_markets.py','tests/realtime_native_probe.py','tests/army_ui_fixture.py','tests/test_campaign_combat.py','tests/test_renderer_visibility.py'}
 author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v204' in p.name and include_release_file(p,ROOT)}
 b['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author) if (ROOT/n).is_file()}
 (ROOT/'BASELINE_V204.json').write_text(json.dumps(b,indent=2)+'\n')
 files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));target=ROOT.parent/'World_Conquest_v204.zip';hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
  for p in files:archive.write(p,'World_Conquest_v204/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as archive:
  assert archive.testzip() is None
  assert not any('legacy' in n.lower().split('/') for n in archive.namelist())
  for n,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v204/'+n)).hexdigest()==digest,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
 report=dict(release='v204',archive=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,preserved_v203_external=True)
 (ROOT/'validation_current/package_v204.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
