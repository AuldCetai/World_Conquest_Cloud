"""Package the verified v228 peace release; forbid unrelated runtime changes."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 b=json.loads((ROOT/'BASELINE_V227.json').read_text(encoding='utf-8'));tests=json.loads((ROOT/'validation_current/focused_tests_v228_world_1400.json').read_text());native=json.loads((ROOT/'validation_current/native_areas_markets_v228_world_1400.json').read_text());assert json.loads((ROOT/'validation_current/native_editor_v228_world_1400.json').read_text())['passed']
 assert json.loads((ROOT/'validation_current/natural_pixels_v228_world_1400.json').read_text())['passed']
 assert native['goryeo_core_peace_eligible'] and native['impassable_entry_rejected']
 assert tests['passed'] and tests['compilation'] and not native['errors'] and native['national_front_inspections'] is not None
 allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt','maps/world_1400/wc_world_map.txt','maps/world_1400/province_polygons.json','data/countries/wc_country_tags_1400.json','data/content/wc_flag_assets.json','data/content/wc_map_registry.json','data/content/wc_connection_types.json'}|{'data/scenarios/'+n for n in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')};changed=[]
 for n,h in b['sha256'].items():
  assert (ROOT/n).is_file(),n
  if sha(ROOT/n)!=h:assert n in allowed,n;changed.append(n)
 runtime=set(b['sha256'])|{'assets/flags/countries/GORY.png'};author=set(b['authoring_sha256'])|{'EASTERN_REBUILD_V228.txt','VALIDATION_V228.txt','tests/native_areas_markets.py','tests/test_war_declarations.py'}
 author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v228' in p.name and include_release_file(p,ROOT)}
 for m in ('north_america','japan_1400'):
  for n in ('wc_world_map.txt','province_polygons.json'):assert sha(ROOT/f'maps/{m}/{n}')==b['sha256'][f'maps/{m}/{n}']
 with zipfile.ZipFile(ROOT.parent/'World_Conquest_v227.zip') as previous:
  old=previous.read('World_Conquest_v227/world_conquest_v065_game.py').decode('utf-8-sig').replace('v227','v228').replace('\r\n','\n');new=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8')
  assert old==new,'Geography release must not change simulation code'
 current=dict(b,release='v228',archive='World_Conquest_v228.zip',sha256={n:sha(ROOT/n) for n in sorted(runtime)},authoring_sha256={n:sha(ROOT/n) for n in sorted(author)},east_v228=dict(tests=tests,native_gui=True,geometry_unchanged=False,manual_gameplay=False));(ROOT/'BASELINE_V228.json').write_text(json.dumps(current,indent=2)+'\n')
 (ROOT/'validation_current/preservation_v228.json').write_text(json.dumps(dict(passed=True,changed_tracked_files=changed,all_tracked_retained=True,all_map_geometry_unchanged=False),indent=2))
 files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v228.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
  for p in files:z.write(p,'World_Conquest_v228/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert not any('legacy' in n.lower().split('/') or any(p.endswith('_candidate') for p in n.split('/')) for n in z.namelist())
  for n,h in hashes.items():assert hashlib.sha256(z.read('World_Conquest_v228/'+n)).hexdigest()==h,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n');out=dict(passed=True,files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_hashes_verified=True,legacy_excluded=True);(ROOT/'validation_current/package_v228.json').write_text(json.dumps(out,indent=2));print(out)
if __name__=='__main__':main()
