"""Complete v226 release, with bounded runtime-change and geometry preservation checks."""
import ast,hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file

def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 b=read('BASELINE_V225.json');tests=read('validation_current/focused_tests_v226.json');native=read('validation_current/native_areas_markets_v226_world_1400.json')
 assert tests['passed'] and tests['compilation'] and not native['errors'] and native['native_polygon_chart_verified'] and native['army_markers_25_percent_smaller']
 allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt','maps/world_1400/wc_world_map.txt','data/countries/wc_country_tags_1400.json','data/content/wc_flag_assets.json','core/pie_chart.py','core/society_ui.py','renderer_next/adapter.py','renderer_next/overlays.py','tests/test_culture_v225.py','tests/test_neutral_and_interface.py','tests/native_areas_markets.py'};changed=[]
 for n,h in b['sha256'].items():
  assert (ROOT/n).is_file(),n
  if sha(ROOT/n)!=h:assert n in allowed,n;changed.append(n)
 with zipfile.ZipFile(ROOT.parent/'World_Conquest_v225.zip') as z:
  old=z.read('World_Conquest_v225/world_conquest_v065_game.py').decode('utf-8-sig').replace('v225','v226');new=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8');funcs=lambda s:{n.name:ast.dump(n) for n in ast.parse(s).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))};a,c=funcs(old),funcs(new)
  assert a.keys()==c.keys();assert not {k for k in a if a[k]!=c[k]}
  for m in ('world_1400','north_america','japan_1400'):
   assert z.read(f'World_Conquest_v225/maps/{m}/province_polygons.json')==(ROOT/f'maps/{m}/province_polygons.json').read_bytes()
  for m in ('north_america','japan_1400'):assert z.read(f'World_Conquest_v225/maps/{m}/wc_world_map.txt')==(ROOT/f'maps/{m}/wc_world_map.txt').read_bytes()
 current=dict(b,release='v226',archive='World_Conquest_v226.zip');runtime=set(b['sha256'])|{f'assets/flags/countries/{tag}.png' for tag in ('YARO','ROST','SUZD','BELO','UGLI','GALI')};current['sha256']={n:sha(ROOT/n) for n in sorted(runtime)}
 author=set(b['authoring_sha256'])|{'CHART_AND_RUSSIAN_CORES_V226.txt','VALIDATION_V226.txt','tests/native_areas_markets.py','tests/test_neutral_and_interface.py'}
 author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v226' in p.name and include_release_file(p,ROOT)};current['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author)};current['culture_v226']=dict(tests=tests,russian_core_tags=6,native_gui=True,geometry_unchanged=True,manual_gameplay=False)
 (ROOT/'BASELINE_V226.json').write_text(json.dumps(current,indent=2)+'\n',encoding='utf-8')
 (ROOT/'validation_current/preservation_v226.json').write_text(json.dumps(dict(passed=True,changed_tracked_files=changed,all_tracked_retained=True,all_map_geometry_unchanged=True,other_maps_unchanged=True),indent=2)+'\n',encoding='utf-8')
 files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v226.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
  for p in files:z.write(p,'World_Conquest_v226/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert not any('legacy' in n.lower().split('/') or any(p.endswith('_candidate') for p in n.split('/')) for n in z.namelist())
  for n,h in hashes.items():assert hashlib.sha256(z.read('World_Conquest_v226/'+n)).hexdigest()==h,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n',encoding='utf-8');out=dict(passed=True,files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_hashes_verified=True,legacy_excluded=True,v225_retained=(ROOT.parent/'World_Conquest_v225.zip').is_file());(ROOT/'validation_current/package_v226.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(out)
if __name__=='__main__':main()
