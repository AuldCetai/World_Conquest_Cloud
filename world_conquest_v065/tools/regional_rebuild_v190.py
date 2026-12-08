"""Offline regional remesh, connected fragments and conservative crest barriers."""
import copy,csv,hashlib,heapq,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import author,projected,geometry,Point,U,MapDocument,dump,anchor,parts
from tools.southern_prototype_v185 import remesh_cache
from tools.compact_water_v160 import encode_compact
from tools.regional_rebuild_v187 import SOURCE
from shapely.geometry import shape,box,LineString,Polygon
from shapely.strtree import STRtree
from shapely import constrained_delaunay_triangles,transform
import numpy as np,shapefile
STAGE=ROOT/'validation_current/regions_v190_candidate'
WORK=ROOT/'validation_current/regions_v190_working_candidate'
MAPS=('world_1400','japan_1400','north_america')
def land(r):return r[1]not in('Sea Zone','Ocean')
def blocked(r):return bool(json.loads(r[12]).get('impassable'))

def route(r):
 props=json.loads(r[12]);return bool(props.get('uninhabited')or props.get('geography_kind')=='corridor')
def key(r):return(r[4],json.loads(r[10])['tag'],blocked(r))
def packed(g):
 value=encode_compact(g)
 if not geometry(value).is_valid or geometry(value).symmetric_difference(g).area>1e-6:
  value=[list(map(list,p.exterior.coords[:-1]))for p in parts(constrained_delaunay_triangles(g))]
 return value

def write_shapes(d,shapes):
 for n,g in shapes.items():
  old=geometry(d.geometry['polygons'][n])if n in d.geometry['polygons']else None
  if old is None or not old.equals(g):d.geometry['polygons'][n]=packed(g)
  preferred=Point(*map(int,d.rows[n][2:4]))
  if not g.contains(preferred):
   p=anchor(g);d.rows[n][2:4]=[str(int(p.x)),str(int(p.y))]

def resolve_overlaps(d,shapes):
 """Allocate tiny numerical shared-edge overlaps once, retaining the union."""
 names=sorted(shapes);tree=STRtree([shapes[n]for n in names]);repairs=[]
 for i,n in enumerate(names):
  for j in tree.query(shapes[n]):
   j=int(j)
   if j<=i:continue
   q=names[j];overlap=shapes[n].intersection(shapes[q])
   if overlap.area<=1e-7:continue
   assert overlap.area<.01,('Substantive province overlap',n,q,overlap.area)
   winner,loser=(q,n)if blocked(d.rows[q])and not blocked(d.rows[n])else(n,q)
   p=Point(*map(int,d.rows[loser][2:4]))
   if overlap.covers(p):winner,loser=loser,winner
   cut=shapes[loser].difference(overlap)
   assert cut.is_valid and cut.contains(Point(*map(int,d.rows[loser][2:4]))),(loser,'overlap repair moved anchor')
   assert cut.union(shapes[winner]).symmetric_difference(shapes[loser].union(shapes[winner])).area<1e-6
   shapes[loser]=cut;repairs.append(dict(winner=winner,trimmed=loser,area=overlap.area))
 return repairs

def regional(d):
 if d.map_id=='north_america':return dict(original_ids=[],changed_ids=[],states={},regional_selection={},regional_targets={},mapped_edges={},partition_modes=[])
 countries={sr.record.as_dict()['ADMIN']:projected(d.map_id,shape(sr.shape.__geo_interface__))for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()}if d.map_id=='world_1400'else{}
 africa=U([g for n,g in countries.items()if n in('Morocco','Western Sahara','Algeria','Tunisia','Libya','Egypt','Mauritania','Mali','Niger','Chad','Sudan','South Sudan','Eritrea','Ethiopia','Djibouti','Somalia','Senegal','Gambia','Guinea-Bissau','Guinea','Sierra Leone','Liberia','Ivory Coast','Ghana','Togo','Benin','Burkina Faso','Nigeria','Cameroon','Central African Republic','Equatorial Guinea','Gabon','Republic of the Congo','Democratic Republic of the Congo','Uganda','Kenya','Sao Tome and Principe')]).intersection(projected(d.map_id,box(-20,0,55,39))) if d.map_id=='world_1400'else Polygon()
 domains={'Japan':countries['Japan']if d.map_id=='world_1400'else U([geometry(d.geometry['polygons'][n])for n,r in d.rows.items()if land(r)and not blocked(r)])}
 if d.map_id=='world_1400':domains['Northern Africa']=africa
 selected={n:region for n,r in d.rows.items()if land(r)and not blocked(r)and not json.loads(r[12]).get('uninhabited')for region,g in domains.items()if g.covers(Point(*map(int,r[2:4])))}
 before={k:list(selected.values()).count(k)for k in domains};targets={k:v+math.floor(v*.06)for k,v in before.items()}
 zones={k:U([geometry(d.geometry['polygons'][n])for n,v in selected.items()if v==k])for k in domains}
 print('Budgets',d.map_id,before,targets,flush=True)
 report=author(d,(set(selected),zones),prefix='Organic190',targets=targets,memberships=selected,finalize_cache=False)
 report.update(regional_selection=selected,regional_targets=targets,regional_before=before)
 return report

def transfer_boundary(d,ss,n,desired):
 """Exchange one barrier outline with its adjoining land, never water."""
 old=ss[n];roi=old.envelope.buffer(4);near={q:g for q,g in ss.items()if q!=n and g.intersects(roi)}
 usable={q:g for q,g in near.items()if not blocked(d.rows[q])and not json.loads(d.rows[q][12]).get('uninhabited')}
 support=U([old]+list(usable.values()));desired=desired.intersection(support)
 # Bound the edit to an edge band. Existing barrier coverage is retained except
 # for the narrow, explicitly transferred outline ribbons.
 desired=desired.union(old.buffer(-1.8)).intersection(old.buffer(1.8))
 if desired.is_empty or not desired.is_valid:return None
 changes={q:g.difference(desired)for q,g in usable.items()if g.intersects(desired)}
 for q,g in changes.items():
  if g.area<max(.5,ss[q].area*.5):return None
  try:anchor(g)
  except ValueError:return None
 candidates=usable
 if not candidates:return None
 for piece in parts(old.difference(desired)):
  q=min(candidates,key=lambda q:(candidates[q].distance(piece),-candidates[q].boundary.intersection(piece.boundary).length,q))
  changes[q]=changes.get(q,ss[q]).union(piece)
 changes[n]=desired
 if U(list(changes.values())).symmetric_difference(U([ss[q]for q in changes])).area>1e-6:return None
 ss.update(changes)
 return dict(id=n,affected=sorted(changes),before_area=old.area,after_area=desired.area,changed_area=old.symmetric_difference(desired).area)

def barriers(d,ss,only_names=None,reshape=True,spec=None):
 if spec is None:spec=json.loads((ROOT/'data/scenarios/impassable_rebuild_1400.json').read_text(encoding='utf-8-sig'))
 edits=[];added=[];skipped=[]
 capitals={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']};capitals.discard(None)
 protect=U([Point(*map(int,r[2:4])).buffer(.7 if d.map_id=='world_1400'else 10)for n,r in d.rows.items()if n in capitals or(json.loads(r[12]).get('uninhabited')and not blocked(r))])
 if d.map_id=='world_1400'and reshape:
  for n,g in list(ss.items()):
   if not blocked(d.rows[n])or not(d.rows[n][1]=='Asia'or n=='Impassable Sahara'):continue
   # Shared allocation preserves coverage; the low-amplitude outline is an
   # artistic transition, not a claim to a surveyed desert/crest frontier.
   dense=g.segmentize(2)
   def wave(a):
    x,y=a[:,0],a[:,1]
    return np.column_stack((x+.65*(np.sin(y/7)+.3*np.sin(x/5)),y+.65*(np.sin(x/9)+.3*np.sin(y/4))))
   desired=transform(dense,wave).buffer(0).difference(protect)
   edit=transfer_boundary(d,ss,n,desired)
   if edit:edits.append(edit)
 print(d.map_id,'barrier outlines',len(edits),flush=True)
 samples=[]
 with(ROOT/'data/scenarios/references/elevation_0_5_degree.csv').open()as f:
  reader=csv.reader(f);next(reader);next(reader)
  for lat,lon,elev in reader:
   lat,lon,elev=float(lat),float(lon),float(elev);lon=lon if lon<=180 else lon-360
   if elev>=1000:samples.append((lon,lat,elev))
 for item in spec['ranges']:
  if only_names is not None and item['name']not in only_names:continue
  if(d.map_id=='north_america'and d.map_id not in item.get('maps',[]))or(d.map_id=='japan_1400'and item['name']!='Japanese Alps'):continue
  line=LineString(item['coordinates']);width=item.get('width_degrees_by_map',{}).get(d.map_id,item.get('width_degrees',.16))
  high=[Point(x,y).buffer(.45)for x,y,e in samples if e>=item['elevation']and line.distance(Point(x,y))<.65]
  if not high:skipped.append(dict(name=item['name'],reason='No supporting high elevation sample'));continue
  corridor=line.buffer(width,quad_segs=8).intersection(U(high))
  for x,y in item['passes']:corridor=corridor.difference(Point(x,y).buffer(.18))
  corridor=projected(d.map_id,corridor).difference(protect)
  nearby={q:g for q,g in ss.items()if g.intersects(corridor)and not blocked(d.rows[q])and not json.loads(d.rows[q][12]).get('uninhabited')}
  if not nearby:continue
  corridor=corridor.intersection(U(list(nearby.values())))
  minimum=8 if d.map_id=='world_1400'else 400
  for piece in sorted(parts(corridor),key=lambda g:-g.area)[:2]if item['name']=='Japanese Alps'else sorted(parts(corridor),key=lambda g:-g.area):
   if piece.area<minimum:continue
   changes={q:g.difference(piece)for q,g in nearby.items()if g.intersects(piece)}
   if any(g.area<max(minimum,ss[q].area*.25)for q,g in changes.items()):continue
   try:
    for g in [piece]+list(changes.values()):anchor(g)
   except ValueError:continue
   if any(not g.is_valid for g in changes.values()):continue
   n=f'Impassable190 {d.map_id} {item["name"]} {len(added)+1:02}'
   donor=max(changes,key=lambda q:ss[q].intersection(piece).area)
   row=copy.deepcopy(d.rows[donor]);row[0]=n;row[4]='Neutral';row[5]='';row[6]='none';row[7]='Mountains';row[9]='{}';row[10]='{"tag":"Neutral","since_day":1}';row[11]='{}';row[12]=json.dumps(dict(impassable=True,uninhabited=True,mountain_range=item['name'],source='v190 high-crest abstraction with named pass gaps'))
   d.rows[n]=row;ss.update(changes);ss[n]=piece
   d.geometry['polygons'][n]=packed(piece)
   profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];profiles[n]=copy.deepcopy(profiles[donor])
   for region in d.catalogs['regions.json']['maps'][d.map_id]['regions'].values():
    if donor in region['provinces']:region['provinces'].append(n)
   added.append(dict(id=n,name=item['name'],donor=donor,affected=sorted(changes),area=piece.area,passes=item['passes']))
   nearby={q:ss[q]for q in nearby}
 print(d.map_id,'new crests',len(added),flush=True)
 return dict(outlines=edits,added=added,skipped=skipped)

def connected_fragments(d,ss,domains=None,prefer_capitals=True):
 """Attach minor components to land neighbours, preferring their original tag."""
 names=[];pieces=[];roots=[];owner=[];root_by_id={}
 caps={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']}
 for n,g in ss.items():
  ps=sorted(parts(g),key=lambda p:-p.area)
  if prefer_capitals and n in caps:
   p=Point(*map(int,d.rows[n][2:4]));ps.sort(key=lambda g:(not g.covers(p),-g.area))
  root_by_id[n]=len(pieces)
  for i,p in enumerate(ps):names.append(n);pieces.append(p);roots.append(i==0);owner.append(key(d.rows[n]))
 tree=STRtree(pieces);adj=[[]for _ in pieces]
 for i,p in enumerate(pieces):
  for j in tree.query(p.envelope.buffer(1e-7)):
   j=int(j)
   if j<=i or owner[i][2]!=owner[j][2]or names[i]==names[j]:continue
   if domains is not None and domains.get(names[i])!=domains.get(names[j]):continue
   if p.boundary.intersection(pieces[j].boundary).length>1e-6:
    cost=p.centroid.distance(pieces[j].centroid);adj[i].append((j,cost));adj[j].append((i,cost))
 queue=[];best={};assigned={}
 for i,isroot in enumerate(roots):
  if isroot:best[i]=0;assigned[i]=names[i];heapq.heappush(queue,(0,names[i],i))
 while queue:
  distance,n,i=heapq.heappop(queue)
  if distance!=best.get(i)or n!=assigned[i]:continue
  for j,cost in adj[i]:
   if roots[j]or owner[i]!=owner[j]:continue
   value=distance+cost
   if value<best.get(j,math.inf):best[j]=value;assigned[j]=n;heapq.heappush(queue,(value,n,j))
 # A disconnected minority fragment without a same-owner root may join an
 # adjoining foreign province. Whole primary cells and capitals are never moved.
 # Every assignment grows from an already connected root; water is never crossed.
 frontier=[]
 for i in assigned:
  for j,cost in adj[i]:
   if j not in assigned:heapq.heappush(frontier,(cost,assigned[i],j))
 while frontier:
  cost,n,i=heapq.heappop(frontier)
  if i in assigned:continue
  assigned[i]=n
  for j,step in adj[i]:
   if j not in assigned:heapq.heappush(frontier,(cost+step,n,j))
 groups={n:[]for n in ss};moved=[];isolated=[]
 for i,p in enumerate(pieces):
  target=assigned.get(i,names[i]);groups[target].append(p)
  if target!=names[i]:moved.append(dict(source=names[i],target=target,area=p.area,bounds=p.bounds,owner_before=d.rows[names[i]][4],owner_after=d.rows[target][4]))
  elif not roots[i]and i not in assigned and p.area>1e-5:isolated.append(dict(province=names[i],area=p.area,reason='No adjoining same-status main component; physically isolated island or mountain component'))
 new={n:U(v)for n,v in groups.items()};assert all(not g.is_empty for g in new.values())
 # Main components stay rooted. Additional isolated islands remain assigned;
 # these are reported rather than deleted or bridged over water.
 profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];oldprofiles=copy.deepcopy(profiles)
 touched={p[k]for p in moved for k in('source','target')}
 for n in touched:
  incoming=[(names[i],p.area)for i,p in enumerate(pieces)if assigned.get(i,names[i])==n]
  total=sum(a for _,a in incoming)
  for category in('cultures','religions'):
   values={}
   for source,area in incoming:
    for k,v in oldprofiles[source][category].items():values[k]=values.get(k,0)+v*area/total
   profiles[n][category]=values
 return new,dict(transfers=moved,unavoidable_parts=isolated,before_multipart=sum(len(parts(g))>1 for g in ss.values()),after_multipart=sum(len(parts(g))>1 for g in new.values()))

def reconnect(d,ss,source_rows,source_shapes,changed):
 links={n:set(filter(None,r[5].split(';')))for n,r in d.rows.items()}
 names=list(ss);tree=STRtree(list(ss.values()));metadata={}
 barrier_union=U([g for n,g in ss.items()if blocked(d.rows[n])]);barrier_core=barrier_union.buffer(-.001)
 for n in links:
  if blocked(d.rows[n]):links[n].clear()
  else:links[n]={q for q in links[n]if q in links and not blocked(d.rows[q])}
 for n in changed:
  if n not in ss or blocked(d.rows[n]):continue
  g=ss[n]
  for j in tree.query(g):
   q=names[int(j)]
   if q==n or blocked(d.rows[q]):continue
   if g.boundary.intersection(ss[q].boundary).length>.001:links[n].add(q);links[q].add(n)
 # Remove old direct land links crossing newly unpassable interiors. Existing
 # metadata sea links remain exploration-only; runtime movement stays intact.
 for n in ss:
  for q in list(links[n]):
   if q not in ss or n>=q:continue
   if any(route(d.rows[v])for v in(n,q)):continue
   segment=LineString([tuple(map(int,d.rows[n][2:4])),tuple(map(int,d.rows[q][2:4]))])
   if ss[n].boundary.intersection(ss[q].boundary).length>.001:continue
   if segment.intersection(barrier_core).length>.01:links[n].discard(q);links[q].discard(n)
 oldnames=list(source_shapes);oldtree=STRtree(list(source_shapes.values()))
 for n in ss:
  if blocked(d.rows[n])or links[n]:continue
  parents=[oldnames[int(i)]for i in oldtree.query(ss[n])if ss[n].intersection(source_shapes[oldnames[int(i)]]).area>1e-7]
  water={q for p in parents for q in source_rows[p][5].split(';')if q in d.rows and not land(d.rows[q])}
  if water:
   q=min(sorted(water),key=lambda q:ss[n].distance(geometry(d.geometry['polygons'][q])));links[n].add(q);links[q].add(n);metadata['|'.join(sorted((n,q)))]='sea'
 for n,row in d.rows.items():row[5]=';'.join(sorted(links[n]))
 return metadata

def reconcile_profiles(d,source_rows,source_shapes,changed):
 original=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text(encoding='utf-8-sig'))['maps'][d.map_id]
 profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]
 names=list(source_shapes);tree=STRtree(list(source_shapes.values()));weights={}
 for n in d.rows:
  if not land(d.rows[n]):continue
  if n not in changed:
   if n in original:profiles[n]=copy.deepcopy(original[n])
   if n in source_rows:
    links=d.rows[n][5];coords=d.rows[n][2:4];d.rows[n]=copy.deepcopy(source_rows[n]);d.rows[n][5]=links;d.rows[n][2:4]=coords
   continue
  g=geometry(d.geometry['polygons'][n]);local={names[int(j)]:g.intersection(source_shapes[names[int(j)]]).area for j in tree.query(g)};local={p:a for p,a in local.items()if a>1e-8};weights[n]=local
  total=sum(local.values());assert total>0,n
  donor=max(local,key=local.get);profile=copy.deepcopy(original[donor])
  for category in('cultures','religions'):
   values={}
   for parent,area in local.items():
    for k,v in original[parent][category].items():values[k]=values.get(k,0)+v*area/total
   profile[category]=values
  profiles[n]=profile
  if blocked(d.rows[n]):d.rows[n][7]='Mountains'if 'mountain' in d.rows[n][12].lower()else d.rows[n][7]
  else:
   for field in(9,11):
    titles={}
    for parent in local:titles.update(json.loads(source_rows[parent][field]))
    d.rows[n][field]=json.dumps(titles,separators=(',',':'))
 return weights

def export(d,report):
 out=WORK/f'maps/{d.map_id}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(WORK/'data/scenarios'/name,data)
 dump(WORK/'data/countries'/d.country_file,d.countries);dump(WORK/f'{d.map_id}_report.json',report)

def stage():
 assert not STAGE.exists(),'Existing candidate must be preserved'
 b=json.loads((ROOT/'BASELINE_V189.json').read_text(encoding='utf-8-sig'));assert SOURCE.is_file()
 catalogs=None;reports=[];metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8-sig'))
 for m in MAPS:
  for f in('wc_world_map.txt','province_polygons.json'):
   name=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==b['sha256'][name]
  source=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');source_rows=copy.deepcopy(source.rows);source_geometry=copy.deepcopy(source.geometry)
  source_shapes={n:geometry(source.geometry['polygons'][n])for n,r in source.rows.items()if land(r)}
  if '--resume'in sys.argv and(WORK/f'{m}_report.json').exists():
   d=MapDocument(WORK/f'maps/{m}/wc_world_map.txt')
   for name in d.catalogs:d.catalogs[name]=json.loads((WORK/'data/scenarios'/name).read_text(encoding='utf-8-sig'))
   d.countries=copy.deepcopy(source.countries);report=json.loads((WORK/f'{m}_report.json').read_text(encoding='utf-8-sig'))
   if '--refine'in sys.argv and not report.get('refined_v190'):
    ss={n:geometry(d.geometry['polygons'][n])for n,r in d.rows.items()if land(r)}
    missing=[name for name in ('Japanese Alps',)if not any(a['name']==name for a in report['barriers']['added'])]
    if missing and m!='north_america':
     extra_barriers=barriers(d,ss,only_names=set(missing),reshape=False);report['barriers']['added']+=extra_barriers['added']
    ss,extra=connected_fragments(d,ss);write_shapes(d,ss)
    report['fragments']['transfers']+=extra['transfers'];report['fragments']['unavoidable_parts']=extra['unavoidable_parts'];report['fragments']['after_multipart']=extra['after_multipart']
    changed={n for n in ss if n not in source_geometry['polygons']or d.geometry['polygons'][n]!=source_geometry['polygons'][n]}
    report['restored_island_links']=reconnect(d,ss,source_rows,source_shapes,changed)
    report.update(all_changed_ids=sorted(changed),source_changed_ids=sorted(changed&set(source_shapes)),new_ids=sorted(set(ss)-set(source_shapes)),final_land_count=len(ss),refined_v190=True)
    report['final_overlap_areas']=reconcile_profiles(d,source_rows,source_shapes,changed)
    d.geometry['land_raster_cache'].pop('authoring_release',None);export(d,report)

  else:
   d=source
   if catalogs is not None:d.catalogs=catalogs
   report=regional(d);ss={n:geometry(d.geometry['polygons'][n])for n,r in d.rows.items()if land(r)}
   report['barriers']=barriers(d,ss)if m!='north_america'else dict(outlines=[],added=[],skipped=[])
   ss,report['fragments']=connected_fragments(d,ss);write_shapes(d,ss)
   changed={n for n in ss if n not in source_geometry['polygons']or d.geometry['polygons'][n]!=source_geometry['polygons'][n]}
   report['restored_island_links']=reconnect(d,ss,source_rows,source_shapes,changed)
   report.update(map=m,all_changed_ids=sorted(changed),source_changed_ids=sorted(changed&set(source_shapes)),new_ids=sorted(set(ss)-set(source_shapes)),original_land_count=len(source_shapes),final_land_count=len(ss))
   report['final_overlap_areas']=reconcile_profiles(d,source_rows,source_shapes,changed)
   report['refined_v190']=True
   export(d,report);print(m,'geometry checkpoint',len(changed),'fragment transfers',len(report['fragments']['transfers']),flush=True)
  if not report.get('overlap_repaired_v190'):
   ss={n:geometry(d.geometry['polygons'][n])for n,r in d.rows.items()if land(r)}
   report['overlap_repairs']=resolve_overlaps(d,ss);write_shapes(d,ss)
   changed={n for n in ss if n not in source_geometry['polygons']or d.geometry['polygons'][n]!=source_geometry['polygons'][n]}
   report.update(all_changed_ids=sorted(changed),source_changed_ids=sorted(changed&set(source_shapes)),overlap_repaired_v190=True)
   report['final_overlap_areas']=reconcile_profiles(d,source_rows,source_shapes,changed)
   report['fragments']['after_multipart']=sum(len(parts(g))>1 for g in ss.values())
   if d.geometry['land_raster_cache'].get('authoring_release')=='v190':
    cache=d.geometry['land_raster_cache'];cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
   export(d,report)
  selected=set(report['source_changed_ids']);new={n:geometry(d.geometry['polygons'][n])for n in report['all_changed_ids']}
  if d.geometry['land_raster_cache'].get('authoring_release')!='v190':
   diagnostic=WORK/'fill_audit_checkpoint.json'
   state=json.loads(diagnostic.read_text(encoding='utf-8-sig'))if diagnostic.exists()else None
   signature=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()
   if state and state['source_signature']==source_geometry['land_raster_cache']['source_sha256']and state['layout_signature']==signature:
    from tools.southern_prototype_v185 import ensure_cache_coverage
    from shapely import from_wkb
    cache=state['cache'];ensure_cache_coverage(source_geometry,cache,selected,new,allowed=from_wkb(state['allowed_wkb']))
    cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest();d.geometry['land_raster_cache']=cache
   else:d.geometry['land_raster_cache']=remesh_cache(source_geometry,d.geometry,selected,new,diagnostics=WORK)
   d.geometry['land_raster_cache']['authoring_release']='v190';export(d,report)
  d.validate();catalogs=d.catalogs;reports.append(report)
  for key,value in list(metadata.items()):
   metadata.pop(key);metadata[report.get('mapped_edges',{}).get(key,key)]=value
  metadata.update(report['restored_island_links'])
  print(m,'cache validated',flush=True)
 # Build one coherent bundle; partial work and complete caches remain resumable.
 import shutil
 shutil.copytree(WORK,STAGE)
 dump(STAGE/'data/content/wc_connection_types.json',metadata)
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for record in reports:record['borders']=build_render_outlines.build(record['map'])
 finally:build_render_outlines.ROOT=prior
 dump(STAGE/'report.json',dict(release='v190',maps=reports))
 print('COMPLETE',[(p['map'],p['final_land_count'])for p in reports],flush=True)
if __name__=='__main__':stage()
