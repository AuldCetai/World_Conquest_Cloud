"""Candidate-only coastal Australia, curved Japan and American regional rebuilds."""
import copy,hashlib,json,math,random,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v192 import SOURCE,projected,shapefile,shape
from tools.us_states_v186 import author,MapDocument,geometry,Point,U,parts,anchor,dump
from tools.regional_rebuild_v190 import land,blocked,route,write_shapes,resolve_overlaps,reconcile_profiles,reconnect,barriers
from tools.southern_prototype_v185 import organic_cells,remesh_cache,ensure_cache_coverage
from shapely.geometry import box,Polygon,LineString
from shapely.ops import polygonize,linemerge
from shapely.strtree import STRtree
MAPS=('world_1400','north_america','japan_1400')
WORK=ROOT/'validation_current/regions_v193_working_candidate';STAGE=ROOT/'validation_current/regions_v193_candidate'
ADMIN=ROOT/'data/scenarios/references/ne_admin1_lines_v193.zip'

def north_of(line):
 if hasattr(line,'geoms'):
  remaining=[list(g.coords)for g in line.geoms];coords=max(remaining,key=len);remaining.remove(coords)
  while remaining:
   options=[(math.dist(coords[-1],q[0]),i,q)for i,p in enumerate(remaining)for q in(p,p[::-1])]+[(math.dist(coords[0],q[-1]),i,q)for i,p in enumerate(remaining)for q in(p,p[::-1])]
   distance,i,q=min(options,key=lambda a:a[0]);assert distance<.1,('Disconnected administrative guide',distance)
   if math.dist(coords[-1],q[0])==distance:coords+=q
   else:coords=q+coords
   remaining.pop(i)
 else:coords=list(line.coords)
 if coords[0][0]>coords[-1][0]:coords.reverse()
 return Polygon([(-180,90),(180,90),(180,coords[-1][1]),*reversed(coords),(-180,coords[0][1])])

def australia_zones(mask):
 lines=[shape(sr.shape.__geo_interface__)for sr in shapefile.Reader(str(ADMIN)).iterShapeRecords()if sr.record.as_dict()['ADM0_A3']=='AUS']
 qld=next(g for g in lines if g.bounds[0]>140 and g.bounds[2]>153 and -30<g.bounds[1]<-28)
 vic=next(g for g in lines if 140<g.bounds[0]<142 and g.bounds[2]>149 and -38<g.bounds[1]<-36)
 # ACT belongs to NSW at this scale; no microprovince. Murray border follows GIS.
 geo={'WA':box(110,-50,129,0),'NT':box(129,-26,138,0),'SA':box(129,-50,141,-26),
      'QLD':box(138,-26,141,0).union(box(141,-50,160,0).intersection(north_of(qld))),
      'NSW':box(141,-50,160,0).difference(north_of(qld)).intersection(north_of(vic)),
      'VIC':box(141,-39.2,160,0).difference(north_of(vic)),'TAS':box(110,-65,160,-39.2)}
 # Resolve the Victoria/Tasmania sea latitude only on actual source land.
 geo['SA']=geo['SA'].difference(geo['TAS']);geo['WA']=geo['WA'].difference(geo['TAS'])
 # Rounded arid-interior abstraction, not a claim about historical habitation.
 arid=Polygon([(120,-23),(123,-20),(130,-18.5),(136,-20),(140,-24),(143,-29),(140,-32),(133,-32),(127,-30),(122,-29)]).buffer(.8).buffer(-.8)
 interior=projected('world_1400',arid).intersection(mask)
 zones={k:projected('world_1400',g).intersection(mask).difference(interior)for k,g in geo.items()}
 # Tiny source offshore registration pieces use the nearest substantial state.
 allocated=U(list(zones.values())+[interior])
 for p in parts(mask.difference(allocated)):
  k=min(zones,key=lambda k:zones[k].distance(p));zones[k]=zones[k].union(p)
 assert mask.symmetric_difference(U(list(zones.values())+[interior])).area<1e-5
 return zones,interior

def install_cells(d,oldids,cells):
 """Replace a whole envelope, assigning stable IDs by largest overlap."""
 oldrows=copy.deepcopy(d.rows);old={n:geometry(d.geometry['polygons'][n])for n in oldids}
 profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];oldprofiles=copy.deepcopy(profiles)
 regions=d.catalogs['regions.json']['maps'][d.map_id]['regions'];membership={n:k for k,r in regions.items()for n in r['provinces']}
 assignment={};used=set()
 weights={(i,n):g.intersection(old[n]).area for i,(_,g,_)in enumerate(cells)for n in oldids}
 for i,n in sorted(weights,key=lambda k:-weights[k]):
  if i not in assignment and n not in used and weights[i,n]>1e-8:assignment[i]=n;used.add(n)
 for i in range(len(cells)):
  if i not in assignment:assignment[i]=f'Coastal193 Australia {cells[i][0]} {i+1:02}'
 for n in oldids:d.rows.pop(n);d.geometry['polygons'].pop(n);profiles.pop(n,None)
 result={};labels={}
 for i,(label,g,is_blocked)in enumerate(cells):
  n=assignment[i];donor=max(old,key=lambda p:weights[i,p]);row=copy.deepcopy(oldrows[donor]);row[0]=n
  row[4]='Neutral';row[5]='';row[9]='{}';row[10]='{"tag":"Neutral","since_day":1}';row[11]='{}'
  props=json.loads(row[12]);props.update(impassable=is_blocked,uninhabited=is_blocked,modern_state=label,geography_kind='arid_interior'if is_blocked else'coastal_state_region')
  row[12]=json.dumps(props,separators=(',',':'))
  if is_blocked:row[6]='none';row[7]='Desert';row[8]='Sparse'
  p=anchor(g);row[2:4]=[str(int(p.x)),str(int(p.y))];d.rows[n]=row;result[n]=g;labels[n]=label;profiles[n]=copy.deepcopy(oldprofiles[donor])
 for region in regions.values():region['provinces']=[n for n in region['provinces']if n not in oldids]
 for i,n in assignment.items():regions[membership[max(old,key=lambda p:weights[i,p])]]['provinces'].append(n)
 write_shapes(d,result)
 # Replace source links geometrically in the final common reconciliation pass.
 for row in d.rows.values():row[5]=';'.join(q for q in row[5].split(';')if q in d.rows)
 return labels

def rebuild_australia(d):
 previous=json.loads((ROOT/'validation_current/regions_v192.json').read_text(encoding='utf-8'))['maps'][0]
 ids={n for n,k in previous['states'].items()if k=='Australia'}
 # The v191 envelope is the pre-v192 setup; v192 changed only its internal cuts.
 import zipfile
 with zipfile.ZipFile(ROOT.parent/'World_Conquest_v191.zip')as z:earlier=json.loads(z.read('World_Conquest_v191/maps/world_1400/province_polygons.json'))
 mask=U([geometry(earlier['polygons'][n])for n in ids]);assert mask.symmetric_difference(U([geometry(d.geometry['polygons'][n])for n in ids])).area<1e-5
 zones,interior=australia_zones(mask);counts={'WA':4,'NT':2,'QLD':4,'NSW':4,'VIC':2,'SA':2,'TAS':2};cells=[];modes=[]
 for label,g in zones.items():
  _,local,amplitude=organic_cells(g,counts[label],minimum_area=.5,allow_straight_fallback=False,integer_seeds=True)
  cells.extend((label,g,False)for g in local);modes.append(dict(state=label,cells=len(local),amplitude=amplitude))
 cells.append(('Arid Interior',interior,True));labels=install_cells(d,ids,cells)
 return dict(original_ids=sorted(ids),states=labels,before=8,coastal_after=20,interior_after=1,state_counts=counts,partition_modes=modes,restored_from='v191 original Australia footprint; replaced internal layout, restored central impassability'),zones

def selection(d):
 if d.map_id=='japan_1400':
  selected={n:'Japan'for n,r in d.rows.items()if land(r)and not blocked(r)}
  return selected,{'Japan':math.ceil(len(selected)*.8)}
 old=json.loads((ROOT/'validation_current/regions_v192.json').read_text(encoding='utf-8'));rec=next(r for r in old['maps']if r['map']==d.map_id)
 selected={n:'Canada'for n,k in rec['states'].items()if k=='Canada'}
 us=set(next(m for m in json.loads((ROOT/'validation_current/states_v186.json').read_text(encoding='utf-8'))['maps']if m['map']==d.map_id)['states'])
 countries={sr.record.as_dict()['ADMIN']:projected(d.map_id,shape(sr.shape.__geo_interface__))for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()}
 groups={'Mexico':['Mexico'],'Central America and Caribbean':['Guatemala','Belize','Honduras','El Salvador','Nicaragua','Costa Rica','Panama','Cuba','Jamaica','Haiti','Dominican Republic','Trinidad and Tobago','The Bahamas','Puerto Rico'],
 'Andes and Pacific':['Colombia','Ecuador','Peru','Bolivia','Chile'],
 'Brazil and Southern Cone':['Brazil','Argentina','Paraguay','Uruguay'],
 'Northern South America':['Venezuela','Guyana','Suriname','French Guiana']}
 masks={k:U([countries[n]for n in names if n in countries])for k,names in groups.items()}
 if d.map_id=='world_1400':masks['Japan']=countries['Japan']
 for n,row in d.rows.items():
  if n in selected or n in us or not land(row)or blocked(row)or route(row):continue
  p=Point(*map(int,row[2:4]))
  if d.map_id=='world_1400'and row[4].startswith('J')and countries['Japan'].distance(p)<8:selected[n]='Japan';continue
  for label,g in masks.items():
   if label=='Japan':continue
   if g.covers(p):selected[n]=label;break
 before={k:list(selected.values()).count(k)for k in sorted(set(selected.values()))}
 targets={k:math.ceil(n*.7)if k=='Canada'else max(len({d.rows[p][4]for p,v in selected.items()if v==k}),math.ceil(n*.8))if k=='Japan'else n for k,n in before.items()}
 return selected,targets

def curve_network(shapes,scale,fixed=None,maximum_strength=2.5):
 """Curve the shared graph once, including old political fronts; coast fixed."""
 names=sorted(shapes);source=[shapes[n]for n in names];mask=U(source);coast=mask.boundary
 merged=linemerge(U([g.boundary for g in source]));lines=list(merged.geoms)if hasattr(merged,'geoms')else[merged]
 tree=STRtree(lines);oldtree=STRtree(source);limit=.02*scale
 coast_band=coast.buffer(1e-7);fixed_band=fixed.buffer(1e-7)if fixed is not None else None
 for gain in(1.,.5,.25,.125):
  network=[];curved=0
  for i,line in enumerate(lines):
   if line.length<limit or line.difference(coast_band).length<limit or(fixed_band is not None and line.difference(fixed_band).length<limit):network.append(line);continue
   length=line.length;strength=min(maximum_strength*scale,length*.10)*gain
   rng=random.Random(hashlib.sha256(line.wkb).hexdigest());phase=rng.uniform(-math.pi,math.pi);coords=[]
   steps=max(16,min(400,math.ceil(length/(.75*scale))))
   for j in range(steps+1):
    t=j/steps;p=line.interpolate(t,normalized=True)
    if j in(0,steps):coords.append((p.x,p.y));continue
    candidates=[int(q)for q in tree.query(p.buffer(strength*5))if int(q)!=i]
    clearance=min([coast.distance(p)]+[lines[q].distance(p)for q in candidates])
    amp=min(strength,clearance*.22)
    a=line.interpolate(max(0,t-.001),normalized=True);b=line.interpolate(min(1,t+.001),normalized=True);dx,dy=b.x-a.x,b.y-a.y;norm=math.hypot(dx,dy)
    offset=amp*math.sin(math.pi*t)**2*(.7*math.sin(2*math.pi*t+phase)+.3*math.sin(math.pi*t))
    coords.append((p.x-dy/max(norm,1e-12)*offset,p.y+dx/max(norm,1e-12)*offset))
   network.append(LineString(coords));curved+=1
  faces=list(polygonize(U(network)));allocated={n:[]for n in names}
  for face in faces:
   p=face.representative_point()
   if not mask.covers(p):continue
   candidates=[int(i)for i in oldtree.query(face)]
   if not candidates:continue
   k=max(candidates,key=lambda i:source[i].intersection(face).area);allocated[names[k]].append(face)
  if any(not v for v in allocated.values()):continue
  result={n:U(v)for n,v in allocated.items()}
  try:
   for g in result.values():anchor(g)
  except ValueError:continue
  if U(list(result.values())).symmetric_difference(mask).area>1e-5:continue
  return result,dict(curved_chains=curved,gain=gain,coast_area_error=U(list(result.values())).symmetric_difference(mask).area,minimum_audited_chain=limit)
 raise ValueError('Curved shared Japan graph failed coverage/anchor checks')

def checkpoint(d,report):
 out=WORK/f'maps/{d.map_id}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(WORK/'data/scenarios'/name,data)
 dump(WORK/'data/countries'/d.country_file,d.countries);dump(WORK/f'{d.map_id}_report.json',report)

def stage():
 baseline=json.loads((ROOT/'BASELINE_V192.json').read_text(encoding='utf-8'));assert not STAGE.exists()
 reports=[];catalogs=None;countries=None;metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
 for m in MAPS:
  for f in('wc_world_map.txt','province_polygons.json'):
   name=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==baseline['sha256'][name],name
  source=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');oldrows=copy.deepcopy(source.rows);original=copy.deepcopy(source.geometry);oldshapes={n:geometry(original['polygons'][n])for n,r in oldrows.items()if land(r)}
  if '--resume'in sys.argv and(WORK/f'{m}_report.json').exists():
   d=MapDocument(WORK/f'maps/{m}/wc_world_map.txt');report=json.loads((WORK/f'{m}_report.json').read_text(encoding='utf-8'))
   for name in d.catalogs:d.catalogs[name]=json.loads((WORK/'data/scenarios'/name).read_text(encoding='utf-8'))
   d.countries=json.loads((WORK/'data/countries'/d.country_file).read_text(encoding='utf-8'))
  else:
   d=source
   if catalogs is not None:d.catalogs=copy.deepcopy(catalogs)
   if countries is not None and m!='japan_1400':d.countries=copy.deepcopy(countries)
   selected,targets=selection(d);before={k:list(selected.values()).count(k)for k in targets};print(m,before,'->',targets,flush=True)
   if '--inventory'in sys.argv:continue
   aus,zones=rebuild_australia(d)if m=='world_1400'else(None,None)
   regional_zones={k:U([geometry(d.geometry['polygons'][n])for n,v in selected.items()if v==k])for k in targets}
   report=author(d,(set(selected),regional_zones),prefix='Organic193',targets=targets,memberships=selected,finalize_cache=False,integer_seeds=True)
   ss={n:geometry(d.geometry['polygons'][n])for n,r in d.rows.items()if land(r)}
   japanese={n:g for n,g in ss.items()if(d.map_id=='japan_1400'or((d.rows[n][4].startswith('J')or json.loads(d.rows[n][12]).get('mountain_range')=='Japanese Alps')and g.distance(projected(m,Point(137,36)))<250))}
   if japanese:
    curved,report['japan_curves']=curve_network(japanese,12 if m=='japan_1400'else 1);ss.update(curved)
   report['barriers']=barriers(d,ss,only_names={'Canadian Rockies','Sierra Madre Occidental','Sierra Madre Oriental','Central Andes'},reshape=False)if m!='japan_1400'else dict(added=[],outlines=[],skipped=[])
   report['overlap_repairs']=resolve_overlaps(d,ss);write_shapes(d,ss)
   changed={n for n,g in ss.items()if n not in oldshapes or d.geometry['polygons'][n]!=original['polygons'][n]};removed=set(oldshapes)-set(ss)
   report['restored_island_links'].update(reconnect(d,ss,oldrows,oldshapes,changed))
   report['overlap_areas']=reconcile_profiles(d,oldrows,oldshapes,changed)
   states=dict(report['states'])
   for n in japanese:states[n]='Japan'
   if aus:states.update(aus['states'])
   for item in report['barriers']['added']:states[item['id']]='Natural obstacle'
   for n in changed:states.setdefault(n,'Japan'if m=='japan_1400'else'Protected border reconciliation')
   report.update(regional_selection=selected,regional_before=before,regional_targets=targets,australia=aus,states=states,all_changed_ids=sorted(changed),source_changed_ids=sorted(changed&set(oldshapes)),removed_ids=sorted(removed),new_ids=sorted(set(ss)-set(oldshapes)),original_land_count=len(oldshapes),final_land_count=len(ss),source_baseline='v192',source_sha256={SOURCE.name:hashlib.sha256(SOURCE.read_bytes()).hexdigest(),ADMIN.name:hashlib.sha256(ADMIN.read_bytes()).hexdigest()})
   checkpoint(d,report);print(m,'geometry checkpoint',len(changed),'removed',len(removed),flush=True)
  if '--inventory'in sys.argv:continue
  if d.geometry['land_raster_cache'].get('authoring_release')!='v193':
   new={n:geometry(d.geometry['polygons'][n])for n in report['all_changed_ids']};selected=set(report['source_changed_ids'])|set(report['removed_ids']);diagnostics=WORK/m
   state_path=diagnostics/'fill_audit_checkpoint.json';state=json.loads(state_path.read_text(encoding='utf-8'))if state_path.exists()else None
   signature=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()
   if state and state['source_signature']==original['land_raster_cache']['source_sha256']and state['layout_signature']==signature:
    from shapely import from_wkb
    cache=state['cache'];ensure_cache_coverage(original,cache,selected,new,allowed=from_wkb(state['allowed_wkb']),diagnostics=diagnostics,allowed_is_stable=state.get('stable_support')=='positive-rings-v1')
    cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest();d.geometry['land_raster_cache']=cache
   else:d.geometry['land_raster_cache']=remesh_cache(original,d.geometry,selected,new,diagnostics=diagnostics)
   d.geometry['land_raster_cache']['authoring_release']='v193';checkpoint(d,report)
  d.validate();catalogs=d.catalogs
  if m!='japan_1400':countries=d.countries
  reports.append(report);remapped={}
  for key,value in metadata.items():
   target=report['mapped_edges'].get(key,key)
   if not(set(target.split('|'))&set(report['removed_ids'])):remapped[target]=value
  metadata=remapped;metadata.update(report['restored_island_links'])
 if '--inventory'in sys.argv:return
 for m in MAPS:shutil.copytree(WORK/f'maps/{m}',STAGE/f'maps/{m}')
 for name,data in catalogs.items():dump(STAGE/'data/scenarios'/name,data)
 for p in(WORK/'data/countries').glob('*.json'):dump(STAGE/'data/countries'/p.name,json.loads(p.read_text(encoding='utf-8')))
 dump(STAGE/'data/content/wc_connection_types.json',metadata)
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for report in reports:report['borders']=build_render_outlines.build(report['map'])
 finally:build_render_outlines.ROOT=prior
 dump(STAGE/'report.json',dict(release='v193',maps=reports))
 import runpy
 runpy.run_path(str(ROOT/'tools/regional_finish_v193.py'),run_name='__main__')
 print('COMPLETE',flush=True)

if __name__=='__main__':stage()
