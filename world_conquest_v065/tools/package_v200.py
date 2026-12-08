"""Complete v200 release with verified runtime hashes; no Legacy/candidates."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 checks=json.loads((ROOT/'validation_current/focused_tests_v200.json').read_text());assert checks['passed'] and checks['tests_run']==16
 old=json.loads((ROOT/'BASELINE_V199.json').read_text());b=dict(old,release='v200',save_format=75,archive='World_Conquest_v200.zip')
 registry=json.loads((ROOT/'data/content/wc_map_registry.json').read_text());b['maintained_maps']=[dict(id=m['id'],land=m['land_province_count'],total=m['province_count']) for m in registry['maps']]
 geo={};labels={}
 for mid in ('world_1400','north_america','japan_1400'):
  r=json.loads((ROOT/f'validation_current/labels_v200_{mid}.json').read_text());assert r['passed'] and r['one_owner_only_rebuilt'] and r['pan_zoom_uploads']==0;labels[mid]=r
  ui=json.loads((ROOT/f'validation_current/native_areas_markets_v200_{mid}.json').read_text());assert not ui['errors'] and ui['country_label_controls_modes_checked']
  if mid!='japan_1400':
   r=json.loads((ROOT/f'validation_current/natural_pixels_v200_{mid}.json').read_text());assert r['passed'] and not r['measurement_only'];geo[mid]=r['counterbalanced']
 editor=json.loads((ROOT/'validation_current/native_editor_modes_v200.json').read_text());assert len(editor)==3 and all(not r['callback_errors'] and r['source_unchanged'] for r in editor)
 assert json.loads((ROOT/'validation_current/large_label_transfer_v200.json').read_text())['passed']
 preservation=json.loads((ROOT/'validation_current/preservation_v200.json').read_text());assert preservation['passed']
 b['country_labels_v200']=dict(implemented=True,default_enabled=False,reference='COUNTRY_LABELS_V200.txt',design='COUNTRY_LABELS_STEPS.txt',accepted_performance_ceiling_raised=False)
 b['alaska_rebuild_v200']=dict(report='validation_current/alaska_v200.json',alaska_provinces_each_map=14,other_land_geometry_unchanged=True,water_unchanged=True)
 b['geometry_workload_v200']={mid:r['workload'] for mid,r in geo.items()}
 b['performance_warning_v200']=dict(geometry={mid:{k:(r['after'][k]/r['before'][k]-1)*100 for k in ('median_ms','p95_ms')} for mid,r in geo.items()},labels={mid:dict(delta_percent={k:(r['timings']['on'][k]/r['timings']['off'][k]-1)*100 for k in ('median_ms','p95_ms')},extra_working_bytes=r['memory_after']['working_bytes']-r['memory_before']['working_bytes'],initial_layout_wall_ms=r['initial_layout_wall_ms'],atlas_bytes=r['atlas_bytes']) for mid,r in labels.items()})
 runtime=set(old['sha256'])|{p.relative_to(ROOT).as_posix() for p in (ROOT/'renderer_next').glob('*.py')}|{'renderer_next/requirements.txt','renderer_next/README.txt','core/country_data.py'}
 b['sha256']={n:sha(ROOT/n) for n in sorted(runtime)}
 author=set(old['authoring_sha256'])|{p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v200' in p.name and include_release_file(p,ROOT)}
 author|={'COUNTRY_LABELS_STEPS.txt','COUNTRY_LABELS_V200.txt','VALIDATION_V200.txt','tests/test_country_labels.py','tests/native_country_labels.py','tests/native_large_label_transfer.py','tests/native_areas_markets.py','tests/native_editor_modes.py'}
 b['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author) if (ROOT/n).is_file()}
 (ROOT/'BASELINE_V200.json').write_text(json.dumps(b,indent=2)+'\n')
 target=ROOT.parent/'World_Conquest_v200.zip';files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
  for p in files:z.write(p,'World_Conquest_v200/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert not any('legacy' in n.lower().split('/') or any(p.endswith('_candidate') for p in n.split('/')) for n in z.namelist())
  for n,digest in hashes.items():assert hashlib.sha256(z.read('World_Conquest_v200/'+n)).hexdigest()==digest,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
 r=dict(release='v200',archive=str(target),bytes=target.stat().st_size,files=len(files),sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,candidates_excluded=True)
 (ROOT/'validation_current/package_v200.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
if __name__=='__main__':main()
