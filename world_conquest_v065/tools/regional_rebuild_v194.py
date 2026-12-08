"""Resumable Europe/Greenland authoring, curved Australia and an Arctic crop.

Canonical v193 coordinates are retained in working checkpoints. The completed
World export alone is clipped and translated; live maps are never modified.
"""
import copy,hashlib,json,math,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v193 import MapDocument,geometry,projected,Point,U,parts,land,blocked,route,shape,shapefile,SOURCE,author,dump,curve_network,install_cells
from tools.regional_rebuild_v190 import write_shapes,resolve_overlaps,reconcile_profiles,reconnect,barriers,packed
from tools.southern_prototype_v185 import remesh_cache,ensure_cache_coverage,organic_cells,fill_support,support_union,recovery_rings
from shapely.geometry import box,Polygon
from shapely.affinity import affine_transform,translate
from shapely import from_wkb
STAGE=ROOT/'validation_current/regions_v194_candidate';WORK=ROOT/'validation_current/regions_v194_working_candidate'
PLAN=json.loads((ROOT/'data/scenarios/regional_rebuild_194.json').read_text(encoding='utf-8'));NORTH=PLAN['northern_boundary']['canonical_y'];MAPS=('world_1400','north_america')

def select(d):
 countries=[(s.record.as_dict(),projected(d.map_id,shape(s.shape.__geo_interface__)))for s in shapefile.Reader(str(SOURCE)).iterShapeRecords()]
 green=next(g for rec,g in countries if rec['ADMIN']=='Greenland');europe=U([g for rec,g in countries if rec['CONTINENT']=='Europe'])
 selected={};greenids=[]
 for n,row in d.rows.items():
  if not land(row):continue
  p=Point(*map(int,row[2:4]))
  if green.distance(p)<(4 if d.map_id=='world_1400'else 9):greenids.append(n);continue
  if d.map_id!='world_1400'or blocked(row)or route(row):continue
  lon,lat=p.x*360/3000-180,90-p.y*180/1620
  if -27<lon<60 and lat>34 and europe.covers(p):selected[n]='Europe'
 return selected,greenids

def australia(d):
 previous=json.loads((ROOT/'validation_current/regions_v193.json').read_text(encoding='utf-8'))['maps'][0]['australia'];labels=previous['states'];shapes={n:geometry(d.geometry['polygons'][n])for n in labels};names=list(shapes);fixed=[]
 for i,a in enumerate(names):
  for b in names[i+1:]:
   if labels[a]!=labels[b]and'Arid Interior'not in(labels[a],labels[b]):fixed.append(shapes[a].boundary.intersection(shapes[b].boundary))
 new,report=curve_network(shapes,1,fixed=U(fixed),maximum_strength=PLAN['australia_maximum_curve']);write_shapes(d,new)
 report.update(states=labels,coastal_count=20,interior_count=1,fixed_state_fronts=True)
 return report

def greenland(d,ids,world_ice):
 mask=support_union([geometry(d.geometry['polygons'][n])for n in ids]);old_blocked=[n for n in ids if blocked(d.rows[n])]
 if d.map_id=='world_1400':ice=geometry(d.geometry['polygons'][old_blocked[0]])
 else:
  ref=json.loads((ROOT/'data/regional_georeference.json').read_text(encoding='utf-8'))['north_america'];ice=affine_transform(world_ice,[1/ref['x_scale'],0,0,1/ref['y_scale'],-ref['x_offset']/ref['x_scale'],-ref['y_offset']/ref['y_scale']]).intersection(mask)
 coast=mask.difference(ice);count=PLAN['greenland_total_provinces']-1
 _,cells,amplitude=organic_cells(coast,count,minimum_area=5,integer_seeds=True,allow_straight_fallback=False)
 labels=install_cells(d,set(ids),[('Greenland Coast',g,False)for g in cells]+[('Greenland Ice Sheet',ice,True)])
 # General neutral partition installer preserves stable IDs by overlap. Give
 # newly allocated IDs and properties names appropriate to this region.
 renames={n:f'Ice194 {d.map_id} Greenland {i:02}'for i,n in enumerate(labels)if n.startswith('Coastal193 Australia')}
 for a,b in renames.items():
  d.rows[b]=d.rows.pop(a);d.rows[b][0]=b;d.geometry['polygons'][b]=d.geometry['polygons'].pop(a);labels[b]=labels.pop(a)
  profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];profiles[b]=profiles.pop(a)
  for region in d.catalogs['regions.json']['maps'][d.map_id]['regions'].values():region['provinces']=[b if n==a else n for n in region['provinces']]
 for n,label in labels.items():
  props=json.loads(d.rows[n][12]);props.pop('modern_state',None);props.update(geography_kind='ice_sheet'if label=='Greenland Ice Sheet'else'greenland_coast');d.rows[n][12]=json.dumps(props,separators=(',',':'))
  if blocked(d.rows[n]):d.rows[n][7:9]=['Mountains','Sparse']
 shapes={n:geometry(d.geometry['polygons'][n])for n in labels};new,curves=curve_network(shapes,1 if d.map_id=='world_1400'else 2.5,maximum_strength=4);write_shapes(d,new)
 ice=next(new[n]for n in new if blocked(d.rows[n]))
 return dict(original_ids=ids,states=labels,coastal_count=count,interior_count=1,curves=curves),ice

def clip_rings(rings,north=NORTH):
 """Clip positive fill parts once; translate unchanged parts without overlays."""
 result=[]
 for ring in rings:
  ys=[p[1]for p in ring]
  if max(ys)<=north:continue
  if min(ys)>=north:result.append([[x,y-north]for x,y in ring]);continue
  cut=Polygon(ring).buffer(0).intersection(box(-1e6,north,1e6,1e6))
  result.extend(recovery_rings(translate(cut,yoff=-north)))
 return result

def crop_world(d):
 removed=[];crossing=[];limit=box(0,NORTH,d.width,d.height)
 for n in list(d.rows):
  rings=d.geometry['polygons'][n]
  if max(y for ring in rings for x,y in ring)<=NORTH:
   removed.append(n);d.rows.pop(n);d.geometry['polygons'].pop(n);continue
  if min(y for ring in rings for x,y in ring)<NORTH:
   crossing.append(n);g=translate(geometry(rings).intersection(limit),yoff=-NORTH);d.geometry['polygons'][n]=packed(g)
  else:d.geometry['polygons'][n]=[[[x,y-NORTH]for x,y in ring]for ring in rings]
  row=d.rows[n];row[3]=str(float(row[3])-NORTH)if not land(row)else str(int(row[3])-NORTH)
  if n in crossing:
   g=geometry(d.geometry['polygons'][n]);p=Point(*map(float,row[2:4]))
   if not g.contains(p):
    from tools.us_states_v186 import anchor
    p=anchor(g)if land(row)else g.representative_point();row[2:4]=[str(int(p.x)),str(int(p.y))]if land(row)else[str(p.x),str(p.y)]
 for row in d.rows.values():row[5]=';'.join(n for n in row[5].split(';')if n in d.rows)
 for key in('land_raster_cache','water_raster_cache'):
  cache=d.geometry[key];cache['polygons']={n:clip_rings(rs)for n,rs in cache['polygons'].items()if n in d.rows}
  cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
 for regions in d.catalogs['regions.json']['maps']['world_1400']['regions'].values():regions['provinces']=[n for n in regions['provinces']if n in d.rows]
 for key,ids in d.catalogs['regions.json']['maps']['world_1400'].get('initial_known_water',{}).items():
  d.catalogs['regions.json']['maps']['world_1400']['initial_known_water'][key]=[n for n in ids if n in d.rows and d.rows[n][1]=='Sea Zone']
 profiles=d.catalogs['historical_demographics_1400.json']['maps']['world_1400']
 for n in removed:profiles.pop(n,None)
 for country in d.countries['countries']:
  if country.get('capital_provinces',{}).get('world_1400')in removed:country['capital_provinces'].pop('world_1400',None)
 d.height-=NORTH;d.geometry['height']=d.height
 for key in('render_outlines','render_borders'):d.geometry.pop(key,None)
 return dict(north=NORTH,removed_ids=removed,crossing_ids=crossing,height=d.height,source_latitude=PLAN['northern_boundary']['latitude'])

def checkpoint(d,report):
 out=WORK/f'maps/{d.map_id}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for n,data in d.catalogs.items():dump(WORK/'data/scenarios'/n,data)
 dump(WORK/'data/countries'/d.country_file,d.countries);dump(WORK/f'{d.map_id}_report.json',report)

def restore_links(d,oldrows,oldshapes,weights):
 """Remap source endpoints by overlap; always install reciprocal links.

 Neutral whole-region replacements can retire an endpoint even when its old
 neighbour stays. Carry that edge to its physical replacement, never leave a
 one-way reference or route armies through a new ice/crest interior.
 """
 shapes={n:geometry(d.geometry['polygons'][n])for n in d.rows};replacements={n:[]for n in oldrows}
 for n,row in oldrows.items():
  if n in d.rows and n not in weights and not blocked(d.rows[n]):replacements[n]=[n]
 for n,parents in weights.items():
  if blocked(d.rows[n]):continue
  for parent,area in parents.items():
   if area>max(1e-6,oldshapes[parent].area*1e-5):replacements[parent].append(n)
 links={n:set()for n in d.rows};mapped={}
 for a,row in oldrows.items():
  for b in filter(None,row[5].split(';')):
   if a>=b:continue
   pairs=[(x,y)for x in replacements[a]for y in replacements[b]if x!=y]
   if not pairs:continue
   x,y=pairs[0]if len(pairs)==1 else min(pairs,key=lambda p:shapes[p[0]].distance(shapes[p[1]]))
   links[x].add(y);links[y].add(x);mapped['|'.join((a,b))]='|'.join(sorted((x,y)))
 for n,row in d.rows.items():row[5]=';'.join(sorted(links[n]))
 return mapped

def revise_greenland(d,report,world_ice,oldrows,oldshapes,original):
 """Reuse completed regional work when the Greenland budget changes."""
 ids=list(report['greenland']['states']);source=copy.deepcopy(d.geometry)
 gr,ice=greenland(d,ids,world_ice);ss={n:geometry(d.geometry['polygons'][n])for n,row in d.rows.items()if land(row)}
 changed={n for n in ss if n not in oldshapes or d.geometry['polygons'][n]!=original['polygons'][n]};removed=set(oldshapes)-set(ss)
 for n in ids:report['states'].pop(n,None)
 report['states'].update(gr['states']);report['greenland']=gr
 report.update(all_changed_ids=sorted(changed),source_changed_ids=sorted(changed&set(oldshapes)),removed_ids=sorted(removed),new_ids=sorted(set(ss)-set(oldshapes)),final_land_count=len(ss))
 report['overlap_areas']=reconcile_profiles(d,oldrows,oldshapes,changed)
 report['mapped_edges']=restore_links(d,oldrows,oldshapes,report['overlap_areas'])
 report['restored_island_links']=reconnect(d,ss,oldrows,oldshapes,changed)
 new={n:ss[n]for n in gr['states']};d.geometry['land_raster_cache']=remesh_cache(source,d.geometry,set(ids),new,diagnostics=WORK/d.map_id/'greenland_six')
 d.geometry['land_raster_cache']['authoring_release']='v194';checkpoint(d,report)
 return ice

def stage():
 assert not STAGE.exists()or'--resume'in sys.argv,'Preserve existing candidate';baseline=json.loads((ROOT/'BASELINE_V193.json').read_text(encoding='utf-8'));reports=[];catalogs=None;countries=None;world_ice=None
 metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
 for m in MAPS:
  for f in('wc_world_map.txt','province_polygons.json'):
   n=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==baseline['sha256'][n],n
  original_doc=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');oldrows=copy.deepcopy(original_doc.rows);original=copy.deepcopy(original_doc.geometry);oldshapes={n:geometry(original['polygons'][n])for n,row in oldrows.items()if land(row)}
  if '--resume'in sys.argv and(WORK/f'{m}_report.json').exists():
   # A rejected graph checkpoint may be asymmetric. Load its raw data, repair
   # reciprocal endpoints below, and validate only the completed candidate.
   d=copy.deepcopy(original_doc);path=WORK/f'maps/{m}/wc_world_map.txt';d.path=path
   d.rows={v[0]:v for line in path.read_text(encoding='utf-8').splitlines()if '|'in line and not line.startswith((';','#'))for v in[[p.strip()for p in line.split('|')]]};d.geometry=json.loads(path.with_name('province_polygons.json').read_text(encoding='utf-8'));report=json.loads((WORK/f'{m}_report.json').read_text(encoding='utf-8'))
   for n in d.catalogs:d.catalogs[n]=json.loads((WORK/'data/scenarios'/n).read_text(encoding='utf-8'))
   d.countries=json.loads((WORK/'data/countries'/d.country_file).read_text(encoding='utf-8'))
  else:
   d=original_doc
   if catalogs is not None:d.catalogs=copy.deepcopy(catalogs)
   if countries is not None:d.countries=copy.deepcopy(countries)
   selected,greenids=select(d);print(m,'Europe',len(selected),'Greenland',len(greenids),flush=True)
   if '--inventory'in sys.argv:continue
   aus=australia(d)if m=='world_1400'else None
   gr,ice=greenland(d,greenids,world_ice)
   if selected:
    target=len(selected)+math.floor(len(selected)*PLAN['europe_density_change']);zones={'Europe':U([geometry(d.geometry['polygons'][n])for n in selected])}
    report=author(d,(set(selected),zones),prefix='Organic194',targets={'Europe':target},memberships=selected,finalize_cache=False,integer_seeds=True)
   else:report=dict(map=m,states={},mapped_edges={},restored_island_links={},regional_before={},regional_targets={})
   if selected:
    from tools.geographic_borders_v166 import naturalize
    features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    features=[f for f in features if f['kind']in('river','lake shore','mountain axis','coarse mountain axis','modern country boundary','modern province boundary')and any(-27<x<60 and y>34 for x,y in f['coordinates'])]
    allowed={n for n,label in report['states'].items()if label=='Europe'}
    same=lambda a,b:(d.rows[a][4],json.loads(d.rows[a][10])['tag'])==(d.rows[b][4],json.loads(d.rows[b][10])['tag'])
    report['geographic_fits']=naturalize(d,features,limit=100,excluded=set(d.rows)-allowed,pair_filter=same,pack=packed)
   ss={n:geometry(d.geometry['polygons'][n])for n,row in d.rows.items()if land(row)}
   report['barriers']=barriers(d,ss,reshape=False,spec=PLAN)if m=='world_1400'else dict(added=[],outlines=[],skipped=[])
   report['overlap_repairs']=resolve_overlaps(d,ss);write_shapes(d,ss)
   changed={n for n in ss if n not in oldshapes or d.geometry['polygons'][n]!=original['polygons'][n]};removed=set(oldshapes)-set(ss)
   report['overlap_areas']=reconcile_profiles(d,oldrows,oldshapes,changed);report['mapped_edges']=restore_links(d,oldrows,oldshapes,report['overlap_areas']);report['restored_island_links']=reconnect(d,ss,oldrows,oldshapes,changed)
   states=dict(report['states']);states.update(gr['states'])
   if aus:states.update({n:'Australia '+label for n,label in aus['states'].items()})
   for n in changed:states.setdefault(n,'Natural obstacle')
   report.update(regional_selection=selected,regional_before={'Europe':len(selected)}if selected else{},regional_targets={'Europe':target}if selected else{},greenland=gr,australia=aus,states=states,all_changed_ids=sorted(changed),source_changed_ids=sorted(changed&set(oldshapes)),removed_ids=sorted(removed),new_ids=sorted(set(ss)-set(oldshapes)),original_land_count=len(oldshapes),final_land_count=len(ss),source_baseline='v193')
   checkpoint(d,report);print(m,'geometry checkpoint',len(changed),flush=True)
  if report['greenland']['coastal_count']!=PLAN['greenland_total_provinces']-1:revise_greenland(d,report,world_ice,oldrows,oldshapes,original)
  ss={n:geometry(d.geometry['polygons'][n])for n,row in d.rows.items()if land(row)}
  report['mapped_edges']=restore_links(d,oldrows,oldshapes,report['overlap_areas']);report['restored_island_links']=reconnect(d,ss,oldrows,oldshapes,set(report['all_changed_ids']))
  if m=='world_1400':world_ice=next(geometry(d.geometry['polygons'][n])for n in report['greenland']['states']if blocked(d.rows[n]))
  if d.geometry['land_raster_cache'].get('authoring_release')!='v194':
   new={n:geometry(d.geometry['polygons'][n])for n in report['all_changed_ids']};selected=set(report['source_changed_ids'])|set(report['removed_ids']);diag=WORK/m;p=diag/'fill_audit_checkpoint.json';state=json.loads(p.read_text(encoding='utf-8'))if p.exists()else None;sig=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()
   if state and state['source_signature']==original['land_raster_cache']['source_sha256']and state['layout_signature']==sig:
    cache=state['cache'];ensure_cache_coverage(original,cache,selected,new,allowed=from_wkb(state['allowed_wkb']),allowed_is_stable=state.get('stable_support')=='positive-rings-v1',diagnostics=diag);cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest();d.geometry['land_raster_cache']=cache
   else:d.geometry['land_raster_cache']=remesh_cache(original,d.geometry,selected,new,diagnostics=diag)
   d.geometry['land_raster_cache']['authoring_release']='v194';checkpoint(d,report)
  catalogs=d.catalogs;countries=d.countries
  output=copy.deepcopy(d)
  if m=='world_1400':report['crop']=crop_world(output)
  else:report['crop']=None
  d.validate();output.validate();out=STAGE/f'maps/{m}';dump(out/'province_polygons.json',output.geometry);(out/'wc_world_map.txt').write_text(output.text(),encoding='utf-8');reports.append(report)
  # Carry only the clipped catalogs forward while retaining canonical work data.
  catalogs=output.catalogs;countries=output.countries
  metadata={report['mapped_edges'].get(k,k):v for k,v in metadata.items()};metadata.update(report['restored_island_links']);removed=set(report['removed_ids'])|set((report['crop']or{}).get('removed_ids',[]));metadata={k:v for k,v in metadata.items()if not removed&set(k.split('|'))}
 if '--inventory'in sys.argv:return
 for n,data in catalogs.items():dump(STAGE/'data/scenarios'/n,data)
 valid_edges=set()
 for m in('world_1400','north_america','japan_1400'):
  path=(STAGE if m in MAPS else ROOT)/f'maps/{m}/wc_world_map.txt'
  for line in path.read_text(encoding='utf-8').splitlines():
   if '|'in line and not line.startswith((';','#')):
    row=[v.strip()for v in line.split('|')];valid_edges.update('|'.join(sorted((row[0],q)))for q in filter(None,row[5].split(';')))
 metadata={k:v for k,v in metadata.items()if k in valid_edges}
 dump(STAGE/'data/countries'/d.country_file,countries);dump(STAGE/'data/content/wc_connection_types.json',metadata)
 ref=json.loads((ROOT/'data/regional_georeference.json').read_text(encoding='utf-8'));ref['world_1400']=dict(x_scale=1,x_offset=0,y_scale=1,y_offset=NORTH,canonical_size=[3000,1620],north_latitude=90-NORTH/9);dump(STAGE/'data/regional_georeference.json',ref)
 from tools import build_render_outlines
 build_render_outlines.ROOT=STAGE
 for rec in reports:rec['borders']=build_render_outlines.build(rec['map'])
 dump(STAGE/'report.json',dict(release='v194',maps=reports));print('COMPLETE',flush=True)

if __name__=='__main__':stage()
