"""Resumable Canada/Australia regional authoring; never modifies live maps."""
import copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import author,geometry,Point,U,MapDocument,dump,projected
from tools.regional_rebuild_v187 import SOURCE
from tools.regional_rebuild_v190 import land,blocked,route,resolve_overlaps,write_shapes,reconcile_profiles
from tools.southern_prototype_v185 import remesh_cache,ensure_cache_coverage
from tools.density_history_v178 import lonlat
from shapely.geometry import shape
import shapefile
MAPS=('world_1400','north_america')
STAGE=ROOT/'validation_current/regions_v192_candidate'
WORK=ROOT/'validation_current/regions_v192_working_candidate'

def selection(d):
 countries=[(sr.record.as_dict()['ADMIN'],projected(d.map_id,shape(sr.shape.__geo_interface__)))for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()]
 names=('Canada','Australia')if d.map_id=='world_1400'else('Canada',)
 masks={name:U([g for label,g in countries if label==name])for name in names}
 foreign={name:U([g for label,g in countries if label!=name])for name in names}
 states=json.loads((ROOT/'validation_current/states_v186.json').read_text(encoding='utf-8'))
 us=set(next(r for r in states['maps']if r['map']==d.map_id)['states'])
 selected={};protected=[]
 for n,row in d.rows.items():
  if not land(row)or n in us:continue
  p=Point(*map(int,row[2:4]));lon,lat=lonlat(d.map_id,p)
  for label,mask in masks.items():
   # Country outlines define scope, not ownership or a new clipped coastline.
   if label=='Canada'and not(-142<lon<-50 and 41<lat<85):continue
   if label=='Australia'and not(112<lon<155 and -45<lat<-10):continue
   if not(mask.covers(p)or(mask.distance(p)<3 and mask.distance(p)<foreign[label].distance(p))):continue
   if blocked(row)or route(row):protected.append(n)
   else:selected[n]=label
   break
 before={label:list(selected.values()).count(label)for label in names}
 targets={label:n+max(1 if n>=10 else 0,math.floor(n*.06))for label,n in before.items()}
 zones={label:U([geometry(d.geometry['polygons'][n])for n,region in selected.items()if region==label])for label in names}
 return selected,zones,before,targets,protected,us

def checkpoint(d,report):
 out=WORK/f'maps/{d.map_id}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(WORK/'data/scenarios'/name,data)
 dump(WORK/'data/countries'/d.country_file,d.countries);dump(WORK/f'{d.map_id}_report.json',report)

def stage():
 baseline=json.loads((ROOT/'BASELINE_V191.json').read_text(encoding='utf-8'))
 assert not STAGE.exists(),'Preserve existing candidate'
 reports=[];catalogs=None
 metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
 for m in MAPS:
  for file in('wc_world_map.txt','province_polygons.json'):
   name=f'maps/{m}/{file}';assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==baseline['sha256'][name],name
  source=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');selected,zones,before,targets,protected,us=selection(source)
  print(m,'Budgets',before,targets,'protected',len(protected),flush=True)
  if '--inventory'in sys.argv:continue
  original=copy.deepcopy(source.geometry);oldrows=copy.deepcopy(source.rows)
  if '--resume'in sys.argv and(WORK/f'{m}_report.json').exists():
   d=MapDocument(WORK/f'maps/{m}/wc_world_map.txt')
   for name in d.catalogs:d.catalogs[name]=json.loads((WORK/'data/scenarios'/name).read_text(encoding='utf-8'))
   d.countries=copy.deepcopy(source.countries);report=json.loads((WORK/f'{m}_report.json').read_text(encoding='utf-8'))
  else:
   d=source
   if catalogs is not None:d.catalogs=copy.deepcopy(catalogs)
   report=author(d,(set(selected),zones),prefix='Organic192',targets=targets,memberships=selected,finalize_cache=False,integer_seeds=True)
   assert not report['removed_ids'],'Retain all original IDs'
   new={n:geometry(d.geometry['polygons'][n])for n in report['changed_ids']};fronts={}
   for n,g in new.items():
    key=(report['states'][n],d.rows[n][4],json.loads(d.rows[n][10])['tag'])
    if key not in fronts:fronts[key]=U([geometry(original['polygons'][p])for p in selected if(selected[p],oldrows[p][4],json.loads(oldrows[p][10])['tag'])==key])
    new[n]=g.intersection(fronts[key])
   report['overlap_repairs']=resolve_overlaps(d,new);write_shapes(d,new)
   report['overlap_areas']=reconcile_profiles(d,oldrows,{n:geometry(original['polygons'][n])for n,r in oldrows.items()if land(r)},set(new))
   report.update(regional_selection=selected,regional_before=before,regional_targets=targets,protected_ids=protected,protected_us_ids=sorted(us),source_baseline='v191',method='Whole regional/owner/controller front organic remesh with integer-safe relaxed seeds and curved shared edges; not recursive splitting',scope='Modern Canada on both maintained maps; Australia including Tasmania on World. Whole source cells; preserve US state members, Greenland, New Zealand, political fronts, coasts, impassable/uninhabited land and all water.',source_url='https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/',source_sha256={SOURCE.name:hashlib.sha256(SOURCE.read_bytes()).hexdigest()})
   for key in('coastal_extension','district_of_columbia'):report.pop(key,None)
   checkpoint(d,report);print(m,'geometry checkpoint',report['before'],report['after'],flush=True)
  if d.geometry['land_raster_cache'].get('authoring_release')!='v192':
   new={n:geometry(d.geometry['polygons'][n])for n in report['changed_ids']};diagnostics=WORK/m
   path=diagnostics/'fill_audit_checkpoint.json';state=json.loads(path.read_text(encoding='utf-8'))if path.exists()else None
   signature=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()
   if state and state['source_signature']==original['land_raster_cache']['source_sha256']and state['layout_signature']==signature:
    from shapely import from_wkb
    cache=state['cache'];ensure_cache_coverage(original,cache,set(selected),new,allowed=from_wkb(state['allowed_wkb']))
    cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest();d.geometry['land_raster_cache']=cache
   else:d.geometry['land_raster_cache']=remesh_cache(original,d.geometry,set(selected),new,diagnostics=diagnostics)
   d.geometry['land_raster_cache']['authoring_release']='v192'
   report['boundary_rounding_audit']=d.geometry['land_raster_cache']['boundary_rounding_audit'];checkpoint(d,report)
  d.validate();catalogs=d.catalogs;reports.append(report)
  remapped={}
  for key,value in metadata.items():
   target=report['mapped_edges'].get(key,key)
   if remapped.get(target)!='sea':remapped[target]=value
  metadata=remapped;metadata.update(report.get('restored_island_links',{}))
 if '--inventory'in sys.argv:return
 # Export only finished payloads, never working caches/checkpoints.
 for m in MAPS:
  import shutil
  shutil.copytree(WORK/f'maps/{m}',STAGE/f'maps/{m}')
 for name,data in catalogs.items():dump(STAGE/'data/scenarios'/name,data)
 dump(STAGE/'data/countries'/source.country_file,source.countries)
 dump(STAGE/'data/content/wc_connection_types.json',metadata)
 from tools import build_render_outlines
 previous=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for report in reports:report['borders']=build_render_outlines.build(report['map'])
 finally:build_render_outlines.ROOT=previous
 dump(STAGE/'report.json',dict(release='v192',maps=reports))
 print('COMPLETE',[(r['map'],r['before'],r['after'])for r in reports],flush=True)

if __name__=='__main__':stage()
