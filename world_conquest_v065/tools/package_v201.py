"""Complete tested v201 release; preserve runtime assets, exclude Legacy."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.release_packaging import include_release_file
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def main():
 checks=read('validation_current/focused_tests_v201.json');assert checks['passed'] and checks['tests_run']==26 and checks['compilation']
 geo=read('validation_current/natural_pixels_v201_world_1400.json');assert geo['passed'] and geo['exact_land_pixels'] and geo['no_new_gaps'] and not geo['measurement_only']
 labels=read('validation_current/labels_v201_world_1400.json');assert labels['passed'] and labels['pan_zoom_uploads']==0 and labels['one_owner_only_rebuilt']
 for mid in ('world_1400','north_america','japan_1400'):
  ui=read(f'validation_current/native_areas_markets_v201_{mid}.json');assert not ui['errors'] and ui['country_label_controls_modes_checked'] and ui['capital_text_removed']
  if mid=='world_1400':assert ui['new_tag_capitals_armies_and_inactive_cores_checked']
 editor=read('validation_current/native_editor_modes_v201.json');assert len(editor)==3 and all(not x['callback_errors'] and x['bulk_culture_and_undo_checked'] and x['source_unchanged'] for x in editor)
 preservation=read('validation_current/preservation_v201.json');assert preservation['passed']
 old=read('BASELINE_V200.json');baseline=dict(old,release='v201',save_format=76,archive='World_Conquest_v201.zip')
 registry=read('data/content/wc_map_registry.json');baseline['maintained_maps']=[dict(id=m['id'],land=m['land_province_count'],total=m['province_count']) for m in registry['maps']]
 baseline['country_labels_v201']=dict(default_enabled=True,stable_observed_ownership_anchors=True,capital_text=False,reference='CHANGES_V201.txt',paths_saved_across_sessions=False)
 baseline['historical_tags_v201']=dict(active=20,core_only=20,scope='world_1400',sources='data/scenarios/historical_tags_v201.json',flags='Explicit gameplay placeholders')
 baseline['austria_v201']=dict(original_provinces=2,resulting_provinces=8,net_new=6,exterior_and_water_retained=True)
 counter=geo['counterbalanced'];baseline['performance_warning_v201']=dict(accepted_ceiling_raised=False,geometry_delta_percent={k:(counter['after'][k]/counter['before'][k]-1)*100 for k in ('median_ms','p95_ms')},geometry_workload=counter['workload'],additional_starting_ai_tags=20,turn_benchmark=False)
 runtime=set(old['sha256'])|{'data/scenarios/historical_tags_v201.json'}
 runtime|={f"assets/flags/countries/{e['tag']}.png" for e in read('data/scenarios/historical_tags_v201.json')['entries']}
 baseline['sha256']={n:sha(ROOT/n) for n in sorted(runtime)}
 author=set(old['authoring_sha256'])|{'CHANGES_V201.txt','HISTORICAL_TAGS_V201.txt','VALIDATION_V201.txt','COUNTRY_LABELS_STEPS.txt','tests/test_country_labels.py','tests/test_renderer_visibility.py','tests/native_country_labels.py','tests/native_areas_markets.py','tests/native_editor_modes.py'}
 author|={p.relative_to(ROOT).as_posix() for folder in ('tools','tests','validation_current') for p in (ROOT/folder).rglob('*') if 'v201' in p.name and include_release_file(p,ROOT)}
 baseline['authoring_sha256']={n:sha(ROOT/n) for n in sorted(author) if (ROOT/n).is_file()}
 (ROOT/'BASELINE_V201.json').write_text(json.dumps(baseline,indent=2)+'\n')
 target=ROOT.parent/'World_Conquest_v201.zip';files=sorted(p for p in ROOT.rglob('*') if include_release_file(p,ROOT));hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as archive:
  for p in files:archive.write(p,'World_Conquest_v201/'+p.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(target) as archive:
  assert archive.testzip() is None
  assert not any('legacy' in n.lower().split('/') or any(p.endswith('_candidate') for p in n.split('/')) for n in archive.namelist())
  for n,digest in hashes.items():assert hashlib.sha256(archive.read('World_Conquest_v201/'+n)).hexdigest()==digest,n
 digest=sha(target);target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n')
 result=dict(release='v201',archive=str(target),bytes=target.stat().st_size,files=len(files),sha256=digest,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True,candidates_excluded=True)
 (ROOT/'validation_current/package_v201.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
