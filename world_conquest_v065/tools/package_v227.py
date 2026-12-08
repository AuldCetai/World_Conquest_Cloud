"""Package the verified v227 peace release; forbid unrelated runtime changes."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 b=json.loads((ROOT/'BASELINE_V226.json').read_text(encoding='utf-8'));tests=json.loads((ROOT/'validation_current/focused_tests_v227.json').read_text());native=json.loads((ROOT/'validation_current/native_areas_markets_v227_world_1400.json').read_text());assert json.loads((ROOT/'validation_current/peace_core_controls_v227.json').read_text())['passed']
 assert tests['passed'] and tests['compilation'] and not native['errors'] and native['core_peace_native'] and native['return_cores_native']
 allowed={'world_conquest_v065_game.py','README.txt','CHANGELOG.txt','core/war_campaign.py','core/peace_deals.py','core/peace_builder.py','data/content/casus_belli.json'};changed=[]
 for n,h in b['sha256'].items():
  assert (ROOT/n).is_file(),n
  if sha(ROOT/n)!=h:assert n in allowed,n;changed.append(n)
 runtime=set(b['sha256'])|{'core/peace_nations.py'};author=set(b['authoring_sha256'])|{'CORE_PEACE_V227.txt','VALIDATION_V227.txt','tests/native_areas_markets.py','tests/test_war_declarations.py','tests/test_goods_wars_and_attrition.py'}
 author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v227' in p.name and include_release_file(p,ROOT)}
 current=dict(b,date='2026-12-03',release='v227',archive='World_Conquest_v227.zip',sha256={n:sha(ROOT/n) for n in sorted(runtime)},authoring_sha256={n:sha(ROOT/n) for n in sorted(author)},peace_v227=dict(tests=tests,native_gui=True,geometry_unchanged=True,manual_gameplay=False));(ROOT/'BASELINE_V227.json').write_text(json.dumps(current,indent=2)+'\n')
 (ROOT/'validation_current/preservation_v227.json').write_text(json.dumps(dict(passed=True,changed_tracked_files=changed,all_tracked_retained=True,all_map_geometry_unchanged=True),indent=2))
 files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};target=ROOT.parent/'World_Conquest_v227.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
  for p in files:z.write(p,'World_Conquest_v227/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  for n,h in hashes.items():assert hashlib.sha256(z.read('World_Conquest_v227/'+n)).hexdigest()==h,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n');out=dict(passed=True,files=len(files),bytes=target.stat().st_size,sha256=digest,crc_verified=True,all_hashes_verified=True,legacy_excluded=True);(ROOT/'validation_current/package_v227.json').write_text(json.dumps(out,indent=2));print(out)
if __name__=='__main__':main()
