"""Build the complete v198 release; exclude Legacy and candidate working data."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 old=json.loads((ROOT/'BASELINE_V197.json').read_text(encoding='utf-8'));b=dict(old,release='v198',save_format=73,archive='World_Conquest_v198.zip')
 registry=json.loads((ROOT/'data/content/wc_map_registry.json').read_text(encoding='utf-8'))
 b['maintained_maps']=[dict(id=m['id'],land=m['land_province_count'],total=m['province_count']) for m in registry['maps']]
 report=json.loads((ROOT/'validation_current/regions_v198.json').read_text(encoding='utf-8'))
 b['regional_rebuild_v198']=dict(report='validation_current/regions_v198.json',editor_membership_overrides=True,single_market_centre=True,accepted_performance_ceiling_raised=False)
 metrics={}
 for mid in ('world_1400','north_america'):
  p=ROOT/f"validation_current/natural_pixels_v198_{mid}{'_timing' if mid=='world_1400' else ''}.json";data=json.loads(p.read_text(encoding='utf-8'));metrics[mid]=data['counterbalanced']
 b['geometry_workload_v198']={mid:m['workload'] for mid,m in metrics.items()}
 b['performance_warning_v198']={mid:{k:(m['after'][k]/m['before'][k]-1)*100 for k in ('median_ms','p95_ms')} for mid,m in metrics.items()}
 b['sha256']={n:sha(ROOT/n) for n in old['sha256']}
 author=set(old['authoring_sha256'])|{p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v198' in p.name and include_release_file(p,ROOT)}
 author|={'core/editor_memberships.py','data/scenarios/regional_rebuild_198.json','data/scenarios/references/austria_admin1_v198.geojson','REGIONAL_REBUILD_V198.txt','VALIDATION_V198.txt'}
 b['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author) if (ROOT/n).is_file()}
 for name in ('core/editor_memberships.py','core/editor_division.py'):b['sha256'][name]=sha(ROOT/name)
 (ROOT/'BASELINE_V198.json').write_text(json.dumps(b,indent=2)+'\n',encoding='utf-8')
 target=ROOT.parent/'World_Conquest_v198.zip';files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
  for p in files:z.write(p,'World_Conquest_v198/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert not any('legacy' in n.lower().split('/') for n in z.namelist())
  for n,digest in hashes.items():assert hashlib.sha256(z.read('World_Conquest_v198/'+n)).hexdigest()==digest,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n',encoding='utf-8')
 result=dict(release='v198',archive=str(target),bytes=target.stat().st_size,files=len(files),sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True)
 (ROOT/'validation_current/package_v198.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result))
if __name__=='__main__':main()
