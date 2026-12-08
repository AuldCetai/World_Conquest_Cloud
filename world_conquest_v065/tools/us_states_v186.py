"""Offline promotion and state-guided organic remesh. Never imported by runtime.

Census state lines are modern geometry guides, not 1400 ownership claims.
Whole source provinces define the edit envelope. Owner/controller groups are
initial allocation domains, not an exemption from later border rebuilding.
Current releases must run tools.national_fronts.rebuild after allocation and
before baking caches: this jointly edits both sides of national outlines.
Coasts, protected anchors, impassable land and all water remain fixed.
"""
import copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.southern_prototype_v185 import CONFIG,geometry,P,U,Point,parts,encode_compact,organic_cells,remesh_cache,dump
from tools.geographic_borders_v166 import project
from core.map_editor_document import MapDocument
from shapely.geometry import shape
from shapely.affinity import affine_transform
from shapely.strtree import STRtree
STAGE=ROOT/'validation_current/states_v186_candidate'
SOURCE=ROOT/'data/scenarios/references/cb_2024_us_state_5m.zip'
if not SOURCE.is_file():SOURCE=ROOT.parent/'research_v186/cb_2024_us_state_5m.zip'
URL='https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_5m.zip'

def projected(m,g):
 if m=='world_1400':
  import numpy as np
  from shapely import transform
  ref=json.loads((ROOT/'data/regional_georeference.json').read_text(encoding='utf-8')).get(m,dict(x_offset=0,y_offset=0,x_scale=1,y_scale=1))
  return transform(g,lambda p:np.column_stack((((p[:,0]+180)*3000/360-ref['x_offset'])/ref['x_scale'],((90-p[:,1])*1620/180-ref['y_offset'])/ref['y_scale'])))
 o=project(m,0,0);x=project(m,1,0);y=project(m,0,1)
 return affine_transform(g,[x[0]-o[0],y[0]-o[0],x[1]-o[1],y[1]-o[1],o[0],o[1]])

def states(m):
 import shapefile
 reader=shapefile.Reader(str(SOURCE));result={}
 for sr in reader.iterShapeRecords():
  record=sr.record.as_dict()
  if int(record['STATEFP'])>=60:continue
  g=projected(m,shape(sr.shape.__geo_interface__))
  result[record['STUSPS']]=g
 # DC is a district, not a state; avoid inventing a tiny testing province.
 result['MD']=result['MD'].union(result.pop('DC'))
 # Simplify the coverage jointly: shared state lines remain identical on both
 # sides. This is display-scale authoring, not parcel/survey geometry.
 from shapely import coverage_simplify,coverage_is_valid
 simplified=coverage_simplify(list(result.values()),.04 if m=='world_1400'else .1)
 assert coverage_is_valid(simplified)
 result=dict(zip(result,simplified))
 return result

def anchor(g,preferred=None):
 p=preferred if preferred is not None and g.contains(preferred)else max(parts(g),key=lambda q:q.area).representative_point()
 for radius in(2,8,30):
  candidates=[Point(round(p.x)+dx,round(p.y)+dy)for dx in range(-radius,radius+1)for dy in range(-radius,radius+1)]
  candidates=[q for q in candidates if g.contains(q)]
  if candidates:return min(candidates,key=lambda q:q.distance(p))
 raise ValueError(('No interior integer location',g.area,g.bounds))

def author(d,regional=None,prefix="US186",density=1.,targets=None,memberships=None,checkpoint=None,finalize_cache=True,integer_seeds=False,group_counts=None,front_shapes=None,maximum_curve=None,partition_directory=None,allow_reduce_groups=False,national_borders=True):
 # Authoring replaces whole rings; retain immutable cached geometry when a
 # separate final mesh pass was requested instead of cloning every cached vertex.
 m=d.map_id;source=(copy.deepcopy(d.geometry) if finalize_cache else dict(d.geometry,polygons=dict(d.geometry['polygons'])));oldrows=copy.deepcopy(d.rows)
 if regional is not None:
  allowed,zones=regional
  old={n:geometry(source['polygons'][n])for n in allowed};mask=U(list(old.values()))
  assert mask.symmetric_difference(U(list(zones.values()))).area<1e-6
 else:
  ss=states(m);us=U(list(ss.values()));envelope=us.buffer(.8 if m=='world_1400'else 2.)
  allowed={n for n,r in d.rows.items()if r[1]not in('Sea Zone','Ocean')and not json.loads(r[12]).get('impassable')and envelope.covers(Point(*map(int,r[2:4])))}
  old={n:geometry(source['polygons'][n])for n in allowed};mask=U(list(old.values()))
  print(m,'selected',len(allowed),flush=True)
  import shapefile
  reader=shapefile.Reader(str(ROOT.parent/'research_v105/countries.zip'))
  national=next(shape(sr.shape.__geo_interface__)for sr in reader.iterShapeRecords()if sr.record.as_dict()['ADMIN']=='United States of America')
  national=projected(m,national)
  # Use modern national geometry only to bound the state guides: source
  # provinces crossing Canada/Mexico retain their outside portion separately.
  domain=national.buffer(.5 if m=='world_1400'else 1.3).union(us)
  zones={k:g.intersection(mask)for k,g in sorted(ss.items())}
  # Extend only outside the Census coverage, using local source pieces rather
  # than expensive repeated full-coast buffers. Interior state lines stay fixed.
  labels=sorted(ss);tree=STRtree([ss[k]for k in labels]);additions={k:[]for k in labels}
  for g in old.values():
   for piece in parts(g.intersection(domain).difference(us)):
    k=labels[int(tree.nearest(piece.representative_point()))];additions[k].append(piece)
  for n,g in old.items():
   outside=g.difference(domain)
   if outside.area<=1e-7:continue
   # Do not create a sliver province out of a coastline registration residual.
   if outside.buffer(-(.5 if m=='world_1400'else 1.3)).is_empty:
    for piece in parts(outside):additions[labels[int(tree.nearest(piece.representative_point()))]].append(piece)
   else:zones['Outside:'+n]=outside
  zones={k:U([g]+additions.get(k,[]))for k,g in zones.items()}
  outside_names=sorted(k for k in zones if k.startswith('Outside:'))
  for k in outside_names:
   if k not in zones or zones[k].area>=(20 if m=='world_1400'else 80):continue
   source_id=k.removeprefix('Outside:');key=(oldrows[source_id][4],json.loads(oldrows[source_id][10])['tag'])
   choices=[q for q in outside_names if q in zones and q!=k and (oldrows[q.removeprefix('Outside:')][4],json.loads(oldrows[q.removeprefix('Outside:')][10])['tag'])==key and zones[q].area>=(20 if m=='world_1400'else 80)]
   if choices:
    q=min(choices,key=lambda q:zones[q].distance(zones[k]));zones[q]=zones[q].union(zones.pop(k))
  assert mask.symmetric_difference(U(list(zones.values()))).area<1e-6
  print(m,'state zones ready',flush=True)
 keys={n:(oldrows[n][4],json.loads(oldrows[n][10])['tag'])for n in allowed}
 fronts={k:U([old[n]for n in allowed if keys[n]==k])for k in set(keys.values())} if front_shapes is None else front_shapes
 groups=[];front_names=sorted(fronts);front_tree=STRtree([fronts[k] for k in front_names])
 for state,z in zones.items():
  for j in sorted(map(int,front_tree.query(z))):
   key=front_names[j];front=fronts[key]
   if memberships is not None:
    assert set(memberships)==allowed
    g=U([old[n]for n in allowed if memberships[n]==state and keys[n]==key])
   else:g=U(parts(z.intersection(front)))
   if g.area>1e-7:groups.append(dict(state=state,key=key,shape=g,count=1))
 if group_counts is not None:
  for g in groups:g['count']=group_counts[(g['state'],g['key'])]
  budgets=[]
 else:
  # Retain existing density, adding only the cells needed by state/owner cuts.
  minimum=20 if m=='world_1400'else 80
  budgets=[(key,None,sum(keys[n]==key for n in allowed))for key in sorted(fronts)]
  if regional is not None:
   budgets=[(key,state,sum(keys[n]==key and(memberships[n]==state if memberships is not None else zone.covers(Point(*map(int,oldrows[n][2:4]))))for n in allowed))for state,zone in zones.items()for key in sorted(fronts)]
   if density!=1 or targets is not None:
    assert .8<=density<=1 or targets is not None
    reduced=[]
    for state in zones:
     local=[(key,count)for key,label,count in budgets if label==state and count]
     total=sum(count for key,count in local)
     target=targets[state]if targets is not None else math.ceil(total*density)
     assert target>=len(local),'Too few cells for historical fronts'
     ratio=target/total
     counts={key:max(1,math.floor(count*ratio))for key,count in local}
     while sum(counts.values())<target:
      key=max(counts,key=lambda k:dict(local)[k]*ratio-counts[k]);counts[key]+=1
     while sum(counts.values())>target:
      key=max((k for k in counts if counts[k]>1),key=lambda k:counts[k]-dict(local)[k]*ratio);counts[key]-=1
     reduced.extend((key,state,count)for key,count in counts.items())
    budgets=reduced
  for key,state,target in budgets:
   local=[q for q in groups if q['key']==key and(state is None or q['state']==state)]
   while sum(q['count']for q in local)<target:
    candidates=[q for q in local if q['shape'].area/(q['count']+1)>=minimum]
    assert candidates,'Insufficient room for retained province IDs'
    max(candidates,key=lambda q:q['shape'].area/q['count'])['count']+=1
  if targets is not None:
   assert set(targets)==set(zones)
   for state,target in targets.items():assert sum(g['count']for g in groups if g['state']==state)==target
 cells=[];partition_modes=[]
 for group in groups:
  count=group['count'];g=group['shape']
  print('partition',m,group['state'],group['key'],count,round(g.area,2),flush=True)
  requested=count;cached=None
  if partition_directory is not None:
   signature=hashlib.sha256(g.wkb+str((count,maximum_curve,group['state'],group['key'])).encode()).hexdigest();cached=Path(partition_directory)/(signature+'.json')
  if cached is not None and cached.exists():
   from shapely import from_wkb
   saved=json.loads(cached.read_text(encoding='utf-8'));local=[from_wkb(w) for w in saved['cells']];amplitude=saved['amplitude']
  else:
   if count==1:local=[g];amplitude=None
   else:
    error=None;local=None
    while count>=1 and local is None:
     if count==1:local=[g];amplitude=None;break
     for attempt in range(8 if regional is not None else 1):
      try:
       minimum=max(.5,min(5,g.area/(count*64),min(p.area for p in parts(g)if p.area>=.5)))if regional is not None else max(.5,min(20,g.area/(count*8)))
       _,local,amplitude=organic_cells(g,count,minimum_area=minimum,allow_straight_fallback=regional is not None,integer_seeds=integer_seeds,maximum_amplitude=maximum_curve,seed=None if attempt==0 else 198+attempt*7919)
       break
      except ValueError as exc:error=exc
     if local is None:
      if allow_reduce_groups:count-=1
      elif regional is not None:raise error
      else:local=[g];amplitude=None
   if cached is not None:
    cached.parent.mkdir(parents=True,exist_ok=True);cached.write_text(json.dumps(dict(cells=[c.wkb_hex for c in local],amplitude=amplitude)),encoding='utf-8')
  partition_modes.append(dict(region=group['state'],front=group['key'],cells=len(local),requested_cells=requested,amplitude=amplitude))
  for cell in local:cells.append(dict(shape=U(parts(cell)),state=group['state'],key=group['key']))
 # If a difficult concavity reduced the total, split the largest safe cell.
 for key,state,target in budgets:
  def matching(c):return c['key']==key and(state is None or c['state']==state)
  while sum(matching(c)for c in cells)<target:
   cell=max((c for c in cells if matching(c)),key=lambda c:c['shape'].area)
   _,local,_=organic_cells(cell['shape'],2,minimum_area=max(.5,min(20,cell['shape'].area/16)))
   cells.remove(cell);cells.extend(dict(cell,shape=U(parts(g)))for g in local)
 old_names=sorted(old);old_tree=STRtree([old[n] for n in old_names]);weights={}
 for i,c in enumerate(cells):
  for j in old_tree.query(c['shape']):
   n=old_names[int(j)]
   if (front_shapes is not None or keys[n]==c['key']) and (memberships is None or memberships[n]==c['state']):
    w=c['shape'].intersection(old[n]).area
    if w>1e-8:weights[i,n]=w
 assignment={};used=set();capitals={c.get('capital_provinces',{}).get(m)for c in d.countries['countries']}
 for n in sorted(capitals&allowed):
  p=Point(*map(int,oldrows[n][2:4]));candidates=[i for i,c in enumerate(cells)if i not in assignment and c['key']==keys[n]and c['shape'].covers(p)and(memberships is None or memberships[n]==c['state'])]
  if candidates:assignment[candidates[0]]=n;used.add(n)
 for i,n in sorted(weights,key=lambda v:-weights[v]):
  if i not in assignment and n not in used and weights[i,n]>1e-8 and (front_shapes is None or keys[n]==cells[i]['key']):assignment[i]=n;used.add(n)
 # Same-front IDs can survive a changed state subdivision with no overlap.
 for n in sorted(allowed-used):
  choices=[i for i,c in enumerate(cells)if i not in assignment and c['key']==keys[n]and(memberships is None or memberships[n]==c['state'])]
  if not choices:continue
  i=max(choices,key=lambda i:weights.get((i,n),0));assignment[i]=n;used.add(n)
 removed=allowed-used
 for i,c in enumerate(cells):
  if i not in assignment:assignment[i]=f'{prefix} {m} {str(c["state"]).replace(chr(124),chr(45))} {i+1:03}'
 new={assignment[i]:c['shape']for i,c in enumerate(cells)}
 print(m,'assigned',len(new),'retained',len(used),flush=True)
 overlaps={assignment[i]:{n:w for (j,n),w in weights.items()if j==i and w>1e-8}for i in range(len(cells))}
 profiles=d.catalogs['historical_demographics_1400.json']['maps'][m];oldprofiles=copy.deepcopy(profiles)
 regions=d.catalogs['regions.json']['maps'][m]['regions'];members={n:k for k,v in regions.items()for n in v['provinces']}
 for n in allowed:d.rows.pop(n);d.geometry['polygons'].pop(n);profiles.pop(n,None)
 for i,c in enumerate(cells):
  n=assignment[i];donor=max(overlaps[n],key=overlaps[n].get);row=copy.deepcopy(oldrows[donor]);row[0]=n
  preferred=Point(*map(int,oldrows[n][2:4]))if n in oldrows else None;p=anchor(c['shape'],preferred)
  row[2:4]=[str(int(p.x)),str(int(p.y))];row[5]=''
  for field in(9,11):
   titles={}
   for oldid in overlaps[n]:titles.update(json.loads(oldrows[oldid][field]))
   row[field]=json.dumps(titles,separators=(',',':'))
  if front_shapes is not None:
   row[4]=c['key'][0];row[10]=json.dumps(dict(tag=c['key'][1],since_day=1),separators=(',',':'))
   if row[4]!='Neutral':
    titles=json.loads(row[9]);titles.setdefault(row[4],dict(since_day=1,expires_day=None));row[9]=json.dumps(titles,separators=(',',':'))
  d.rows[n]=row;packed=encode_compact(c['shape'])
  if not geometry(packed).is_valid:
   from shapely import constrained_delaunay_triangles
   packed=[list(map(list,t.exterior.coords[:-1]))for t in parts(constrained_delaunay_triangles(c['shape']))]
   assert geometry(packed).is_valid,'Unsafe serialized province'
  d.geometry['polygons'][n]=packed
  profile=copy.deepcopy(oldprofiles[donor]);total=sum(overlaps[n].values())
  for category in('cultures','religions'):
   values={}
   for oldid,w in overlaps[n].items():
    for k,v in oldprofiles[oldid][category].items():values[k]=values.get(k,0)+v*w/total
   profile[category]=values
  profiles[n]=profile
 for k,v in regions.items():v['provinces']=[n for n in v['provinces']if n not in allowed]+[n for n in new if members[max(overlaps[n],key=overlaps[n].get)]==k]
 allshapes={n:geometry(rs)for n,rs in d.geometry['polygons'].items()};links={n:set()for n in d.rows};replacements={n:[q for q in new if n in overlaps[q]]for n in allowed};mapped={}
 for a,row in oldrows.items():
  for b in filter(None,row[5].split(';')):
   if a>=b:continue
   pairs=[(x,y)for x in replacements.get(a,[a])for y in replacements.get(b,[b])if x!=y]
   if not pairs:continue
   # Unchanged edges have exactly one candidate. Their potentially complex
   # ocean/land geometry cannot affect that choice; do not measure it again.
   x,y=pairs[0] if len(pairs)==1 else min(pairs,key=lambda p:allshapes[p[0]].distance(allshapes[p[1]]))
   links[x].add(y);links[y].add(x);mapped['|'.join((a,b))]='|'.join(sorted((x,y)))
 names=sorted(allshapes);tree=STRtree([allshapes[n]for n in names])
 for a,g in new.items():
  for index in tree.query(g):
   b=names[int(index)]
   if a==b or d.rows[b][1]in('Sea Zone','Ocean')or json.loads(d.rows[b][12]).get('impassable'):continue
   if g.boundary.intersection(allshapes[b].boundary).length>.001:links[a].add(b);links[b].add(a)
 for n,row in d.rows.items():row[5]=';'.join(sorted(links[n]))
 for c in d.countries['countries']:
  n=c.get('capital_provinces',{}).get(m)
  if n in removed:
   choices=[q for q in replacements[n]if d.rows[q][4]==c['tag']]
   if choices:c['capital_provinces'][m]=max(choices,key=lambda q:overlaps[q].get(n,0))
   else:c['capital_provinces'].pop(m,None)
 report=dict(partition_modes=partition_modes,map=m,before=len(allowed),after=len(new),original_ids=sorted(allowed),changed_ids=sorted(new),removed_ids=sorted(removed),new_ids=sorted(set(new)-allowed),states={assignment[i]:c['state']for i,c in enumerate(cells)},overlap_areas=overlaps,mapped_edges=mapped,area_error=mask.symmetric_difference(U(list(new.values()))).area,owner_front_error={str(k):front.symmetric_difference(U([c['shape']for c in cells if c['key']==k])).area for k,front in fronts.items()},district_of_columbia='Included with Maryland; not a state; no microprovince',source_url=URL,source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),coastal_extension='Census lines extended to original shoreline inside whole existing province edit envelope; not cadastral US outer boundary')
 report['restored_island_links']=restore_island_links(d,overlaps,oldrows)
 if national_borders:
  from tools.national_fronts import rebuild
  report['national_fronts']=rebuild(d,set(new))
  extra=set(report['national_fronts']['changed_ids'])-set(new)
  # Include the opposite side in the bake and report even when it lies outside
  # the selected region. No extra province is created by shared-line edits.
  allowed=set(allowed)|extra
  for p in set(new)|set(report['national_fronts']['changed_ids']):new[p]=geometry(d.geometry['polygons'][p])
  report['original_ids']=sorted(allowed);report['changed_ids']=sorted(new)
  report['before']=len(allowed);report['after']=len(new)
  for p in extra:report['states'][p]=oldrows[p][1]
  report['owner_front_error_before_shared_rebuild']=report.pop('owner_front_error')
 diagnostics=checkpoint(d,report,new)if checkpoint is not None else None
 if finalize_cache:d.geometry['land_raster_cache']=remesh_cache(source,d.geometry,allowed,new,diagnostics=diagnostics)
 d.validate()
 return report

def restore_island_links(d, overlaps, oldrows):
 """Retain source coastal exploration access for otherwise isolated cells."""
 restored={}
 for n,parents in overlaps.items():
  if d.rows[n][5]:continue
  water={q for old in parents for q in oldrows[old][5].split(';')if q in d.rows and d.rows[q][1]in('Sea Zone','Ocean')}
  if not water:raise ValueError(('Isolated cell has no source coastal access',n))
  cell=geometry(d.geometry['polygons'][n])
  target=min(sorted(water),key=lambda q:cell.distance(geometry(d.geometry['polygons'][q])))
  d.rows[n][5]=target
  d.rows[target][5]=';'.join(sorted(set(filter(None,d.rows[target][5].split(';')))|{n}))
  restored['|'.join(sorted((n,target)))]='sea'
 return restored


def stage():
 assert not STAGE.exists()or '--resume'in sys.argv,'Candidate already exists; preserve reviewable work'
 reports=[];countries=None;catalogs=None
 if '--resume'in sys.argv:
  reports=json.loads((STAGE/'partial_report.json').read_text(encoding='utf-8'))['maps']
  countries=json.loads((STAGE/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'))
  catalogs={n:json.loads((STAGE/'data/scenarios'/n).read_text(encoding='utf-8'))for n in('regions.json','historical_demographics_1400.json')}
 for m in('world_1400','north_america'):
  if any(r['map']==m for r in reports):continue
  d=MapDocument(CONFIG/'world_configuration.json')if m=='world_1400'else MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')
  if catalogs is not None:d.catalogs=catalogs;d.countries=countries
  report=author(d);reports.append(report);catalogs=d.catalogs;countries=d.countries
  out=STAGE/f'maps/{m}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
  print(m,report['before'],report['after'],'removed',len(report['removed_ids']),'area',report['area_error'],flush=True)
  for name,data in catalogs.items():dump(STAGE/'data/scenarios'/name,data)
  dump(STAGE/'data/countries/wc_country_tags_1400.json',countries)
  dump(STAGE/'partial_report.json',dict(maps=reports))
  del d
  import gc
  gc.collect()
 for name,data in catalogs.items():dump(STAGE/'data/scenarios'/name,data)
 dump(STAGE/'data/countries/wc_country_tags_1400.json',countries)
 metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));remapped={}
 for key,value in metadata.items():
  target=key
  for report in reports:target=report['mapped_edges'].get(target,target)
  if remapped.get(target)!='sea':remapped[target]=value
 dump(STAGE/'data/content/wc_connection_types.json',remapped)
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for report in reports:report['borders']=build_render_outlines.build(report['map']);print('Baked',report['map'],flush=True)
 finally:build_render_outlines.ROOT=prior
 dump(STAGE/'report.json',dict(release='v186',maps=reports,approved_south=json.loads((CONFIG/'authoring_report.json').read_text(encoding='utf-8'))))

if __name__=='__main__':
 stage()
