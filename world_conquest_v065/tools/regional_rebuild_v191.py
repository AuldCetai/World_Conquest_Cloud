"""Offline organic rebuild of Africa not covered by the v190 northern pass."""
import copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import author,geometry,Point,U,MapDocument,dump,parts,projected
from tools.regional_rebuild_v187 import export_candidate,SOURCE
from shapely.geometry import shape
import shapefile
from tools.regional_rebuild_v190 import land,blocked,route,resolve_overlaps,write_shapes,reconcile_profiles
from tools.southern_prototype_v185 import remesh_cache,ensure_cache_coverage
STAGE=ROOT/'validation_current/regions_v191_candidate'
WORK=ROOT/'validation_current/regions_v191_working_candidate'

def selection(d):
 prior=json.loads((ROOT/'validation_current/regions_v190.json').read_text(encoding='utf-8'))['maps'][0]
 completed={n for n,label in prior['states'].items()if label=='Northern Africa'}
 asia=set(json.loads((ROOT/'validation_current/regions_v189.json').read_text(encoding='utf-8'))['maps'][0]['states'])
 countries=[(sr.record.as_dict()['CONTINENT'],projected(d.map_id,shape(sr.shape.__geo_interface__)))for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()]
 africa=U([g for continent,g in countries if continent=='Africa']);foreign=U([g for continent,g in countries if continent!='Africa'])
 selected={};protected=[]
 for n,row in d.rows.items():
  if not land(row)or n in completed or n in asia:continue
  lon=int(row[2])*360/3000-180;lat=90-int(row[3])*180/1620
  if not(-25<lon<70 and -50<lat<38.5):continue
  p=Point(*map(int,row[2:4]))
  # Old continent labels include Arabia/Sardinia. Use independent land masks,
  # allowing African offshore islands regardless of modern European ownership.
  island=(-20<lon<-12 and 26<lat<30)or(40<lon<65 and -30<lat<0)or(-20<lon<0 and -20<lat<0)
  if not(africa.covers(p)or island or(africa.distance(p)<3 and africa.distance(p)<foreign.distance(p))):continue
  if blocked(row)or route(row):protected.append(n);continue
  region='Madagascar and Indian Ocean'if lon>43.5 and lat<0 else'Southern Africa'if lat<-15 else'Central and East Africa'
  selected[n]=region
 labels=sorted(set(selected.values()))
 before={label:list(selected.values()).count(label)for label in labels}
 targets={label:n+max(1 if n>=10 else 0,math.floor(n*.06))for label,n in before.items()}
 zones={label:U([geometry(d.geometry['polygons'][n])for n,region in selected.items()if region==label])for label in labels}
 return selected,zones,before,targets,protected,completed

def checkpoint(d,report):
 out=WORK/'maps/world_1400';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(WORK/'data/scenarios'/name,data)
 dump(WORK/'data/countries'/d.country_file,d.countries);dump(WORK/'pending.json',report)

def stage():
 baseline=json.loads((ROOT/'BASELINE_V190.json').read_text(encoding='utf-8'))
 for name in('maps/world_1400/wc_world_map.txt','maps/world_1400/province_polygons.json'):
  assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==baseline['sha256'][name],name
 assert not STAGE.exists(),'Preserve existing candidate'
 source=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');selected,zones,before,targets,protected,completed=selection(source)
 print('Budgets',before,targets,'protected',len(protected),flush=True)
 if '--inventory'in sys.argv:return
 original=copy.deepcopy(source.geometry);oldrows=copy.deepcopy(source.rows)
 if '--resume'in sys.argv:
  d=MapDocument(WORK/'maps/world_1400/wc_world_map.txt')
  for name in d.catalogs:d.catalogs[name]=json.loads((WORK/'data/scenarios'/name).read_text(encoding='utf-8'))
  d.countries=copy.deepcopy(source.countries);report=json.loads((WORK/'pending.json').read_text(encoding='utf-8'))
 else:
  assert not WORK.exists(),'Use --resume for the saved checkpoint'
  d=source;report=author(d,(set(selected),zones),prefix='Organic191',targets=targets,memberships=selected,finalize_cache=False,integer_seeds=True)
  assert not report['removed_ids'],'Retain every original province ID'
  new={n:geometry(d.geometry['polygons'][n])for n in report['changed_ids']}
  # Keep regional/political masks fixed; allocate only microscopic shared-edge
  # residue within the remeshed cells. Unchanged neighbours remain byte-exact.
  fronts={}
  for n,g in new.items():
   key=(report['states'][n],d.rows[n][4],json.loads(d.rows[n][10])['tag'])
   if key not in fronts:fronts[key]=U([geometry(original['polygons'][p])for p in selected if(selected[p],oldrows[p][4],json.loads(oldrows[p][10])['tag'])==key])
   new[n]=g.intersection(fronts[key])
  report['overlap_repairs']=resolve_overlaps(d,new);write_shapes(d,new)
  oldshapes={n:geometry(original['polygons'][n])for n,r in oldrows.items()if land(r)}
  report['overlap_areas']=reconcile_profiles(d,oldrows,oldshapes,set(new))
  report.update(regional_selection=selected,regional_before=before,regional_targets=targets,protected_ids=protected,previously_completed_ids=sorted(completed),previously_rebuilt_asia_ids=sorted(set(json.loads((ROOT/'validation_current/regions_v189.json').read_text(encoding='utf-8'))['maps'][0]['states'])),source_reference_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),scope='Remaining geographically African land and offshore island groups; independent modern land masks override legacy continent labels. Exclude every v190 northern remesh and v189 Asian member, impassable land and schematic/uninhabited corridors. Whole source cells; source political fronts and coasts fixed.',method='Whole regional/front organic remesh, not recursive province splitting')
  report.pop('coastal_extension',None);report.pop('district_of_columbia',None)
  report.update(source_url='https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/',source_sha256={SOURCE.name:hashlib.sha256(SOURCE.read_bytes()).hexdigest()},source_baseline='v190')
  checkpoint(d,report);print('Geometry checkpoint',report['before'],report['after'],flush=True)
 new={n:geometry(d.geometry['polygons'][n])for n in report['changed_ids']}
 state_path=WORK/'fill_audit_checkpoint.json'
 state=json.loads(state_path.read_text(encoding='utf-8'))if state_path.exists()else None
 signature=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()
 if state and state['source_signature']==original['land_raster_cache']['source_sha256']and state['layout_signature']==signature:
  from shapely import from_wkb
  cache=state['cache'];ensure_cache_coverage(original,cache,set(selected),new,allowed=from_wkb(state['allowed_wkb']))
  cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest();d.geometry['land_raster_cache']=cache
 else:d.geometry['land_raster_cache']=remesh_cache(original,d.geometry,set(selected),new,diagnostics=WORK)
 report['boundary_rounding_audit']=d.geometry['land_raster_cache']['boundary_rounding_audit']
 d.validate();export_candidate(d,report,STAGE,'v191')

if __name__=='__main__':stage()
