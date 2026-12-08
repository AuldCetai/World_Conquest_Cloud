"""Reproducible isolated southern remesh; production map files are read-only."""
import copy,hashlib,json,math,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.naturalize_v184 import geometry,P,U,Point,LineString,parts,encode_compact,southern
from core.map_editor_document import MapDocument
from shapely.geometry import MultiPoint
from shapely.ops import voronoi_diagram,polygonize
from shapely.strtree import STRtree
CONFIG=ROOT/'configurations/southern_organic_experiment'
SEED=185

def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')),encoding='utf-8')

def organic_cells(mask,count,minimum_area=20,allow_straight_fallback=False,integer_seeds=False,maximum_amplitude=None,seed=None,roughness=0.,bounded_edges=False):
 """Farthest-of-random sampling, relaxed seeds, and one curved shared network."""
 rng=random.Random(SEED if seed is None else seed);bounds=mask.bounds
 if integer_seeds:
  from tools.us_states_v186 import anchor
  # Fail early for source fragments that cannot host a location at all.
  anchor(mask)
 def sample():
  for attempt in range(100000):
   p=Point(rng.uniform(bounds[0],bounds[2]),rng.uniform(bounds[1],bounds[3]))
   if integer_seeds:p=Point(round(p.x),round(p.y))
   if mask.contains(p):return p
  raise ValueError('Could not sample an interior organic seed')
 seeds=[p.representative_point()for p in sorted(parts(mask),key=lambda p:-p.area)if p.area>40][:count]
 if integer_seeds:
  seeds=[]
  for p in sorted(parts(mask),key=lambda p:-p.area):
   if p.area<=40 or len(seeds)==count:continue
   try:seeds.append(anchor(p))
   except ValueError:continue
 if not seeds:seeds=[max(parts(mask),key=lambda p:p.area).representative_point()]
 if integer_seeds:seeds=[anchor(mask,p)for p in seeds]
 # Seed substantial disconnected islands, then fill with irregular spacing.
 while len(seeds)<count:
  candidates=[sample()for _ in range(100)]
  seeds.append(max(candidates,key=lambda p:min(p.distance(q)for q in seeds)))
 def voronoi(points):
  cells=list(voronoi_diagram(MultiPoint(points),envelope=mask.envelope.buffer(500)).geoms)
  return [next(c for c in cells if c.covers(p))for p in points]
 for _ in range(2):
  cells=voronoi(seeds);updated=[]
  for seed,cell in zip(seeds,cells):
   local=partition_intersection(cell,mask,seed);largest=max(parts(local),key=lambda p:p.area)
   if integer_seeds:
    for component in sorted(parts(local),key=lambda p:-p.area):
     try:p=anchor(component);break
     except ValueError:continue
    else:raise ValueError('Organic cell lost its integer seed')
   else:p=largest.centroid if largest.contains(largest.centroid)else largest.representative_point()
   updated.append(p)
  seeds=updated
 cells=voronoi(seeds);edges={}
 frame=mask.envelope.buffer(3,join_style=2) if bounded_edges else None
 for cell in cells:
  coords=list(cell.exterior.coords)
  for a,b in zip(coords,coords[1:]):
   if frame is not None:
    clipped=LineString([a,b]).intersection(frame)
    if clipped.geom_type!='LineString' or clipped.is_empty:continue
    a,b=tuple(clipped.coords[0]),tuple(clipped.coords[-1])
   edges[tuple(sorted((a,b)))]=(a,b)
 # Every Voronoi edge is generated once, including its common endpoints.
 for amplitude in (sorted({min(a,maximum_amplitude) for a in (1.4,.7,.25,0.)},reverse=True) if maximum_amplitude is not None else (1.4,.7,.25,0.)):
  network=[frame.boundary] if frame is not None else []
  for key,(a,b)in sorted(edges.items()):
   dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
   local=random.Random(repr(key));phase=local.uniform(-math.pi,math.pi)
   strength=min(amplitude,length*.055)
   coords=[]
   steps=24 if roughness else 12
   for i in range(steps+1):
    t=i/steps;offset=strength*math.sin(math.pi*t)**2*(math.sin(2*math.pi*t+phase)+.25*math.sin(4*math.pi*t-phase)+roughness*(.35*math.sin(8*math.pi*t+phase)+.18*math.sin(14*math.pi*t-phase)))
    coords.append((a[0]+dx*t-dy/max(length,1e-9)*offset,a[1]+dy*t+dx/max(length,1e-9)*offset))
   coords[0],coords[-1]=a,b;network.append(LineString(coords))
  if bounded_edges:
   from shapely import union_all
   network_shape=union_all(network,grid_size=1e-8)
  else:network_shape=U(network)
  faces=list(polygonize(network_shape));result=[]
  for seed in seeds:
   matching=[p for p in faces if p.covers(seed)]
   if len(matching)!=1:break
   result.append(partition_intersection(matching[0],mask,seed))
  if len(result)!=count or len({g.wkb for g in result})!=count:continue
  if any(not g.is_valid or g.area<minimum_area for g in result):continue
  if integer_seeds and any(not g.contains(p)for g,p in zip(result,seeds)):continue
  assert U(result).symmetric_difference(mask).area<1e-6
  return seeds,result,amplitude
 if allow_straight_fallback:
  # Difficult clipped coast/front networks can defeat face polygonization.
  # Keep the same relaxed, irregular sites and one shared Voronoi coverage;
  # never replace this with recursive rectangular/binary province splits.
  result=[U(parts(partition_intersection(cell,mask,seed)))for cell,seed in zip(cells,seeds)]
  if len(result)==count and all(g.is_valid and g.area>=minimum_area for g in result)and U(result).symmetric_difference(mask).area<1e-6:
   return seeds,result,0.
  raise ValueError(('Unsafe clipped organic coverage',count,len(result),min(g.area for g in result),sum(not g.is_valid for g in result),U(result).symmetric_difference(mask).area))
 raise ValueError('Could not form a safe organic partition')

def partition_intersection(cell, mask, seed=None):
 """Bound a complex coastal overlay before intersecting a partition cell.

 GEOS can collapse an unbounded multi-coast intersection to a line even when
 both inputs contain the seed. Cropping changes no intended land support.
 """
 from shapely.geometry import box
 # Do not use clip_by_rect here: it can return a VALID crop missing an entire
 # seeded coastal component. The general rectangle overlay preserves it.
 result=mask.intersection(box(*cell.envelope.buffer(.01).bounds)).intersection(cell)
 if result.area>0 and(seed is None or result.contains(seed)):return result
 # Only a demonstrably lost seeded component invokes fixed-precision overlay.
 # Final full-envelope/source-support audits still enforce the old tolerances.
 from shapely import intersection
 for precision in(1e-10,1e-9,1e-8):
  result=intersection(mask,cell,grid_size=precision)
  if result.area>0 and(seed is None or result.contains(seed)):return result
 raise ValueError('Partition overlay lost its interior seed')

def bounded_land_clip(mask, bounds):
 """Fast rectangular clipping may fail on valid, intricate coastal rings."""
 from shapely.ops import clip_by_rect
 from shapely.geometry import box
 from shapely.errors import GEOSException
 try:
  result=clip_by_rect(mask,*bounds)
  if result.is_valid:return result
 except GEOSException:
  pass
 return mask.intersection(box(*bounds))

def remesh_cache(source,payload,selected,new,diagnostics=None):
 from shapely import constrained_delaunay_triangles
 cache=source['land_raster_cache'];fills={n:rs for n,rs in cache['polygons'].items()if n not in selected}
 # Dissolve old decomposition cuts before repartitioning: clipping each old
 # ring independently creates float32 T junction cracks along retired cuts.
 original=U([geometry(cache['polygons'][n])for n in selected])
 # Old caches contain hairline interior voids that the old triangulation
 # happened to cover on the GPU. Preserve all old fill and restore ONLY land
 # independently present in the unchanged BEFORE authoritative province union.
 core=U([geometry(source['polygons'][n])for n in selected]);local=original.union(core)
 # Stitch to unchanged neighbours too. Clipping at the OLD edit envelope
 # recreates a T junction when a new edge meets an unchanged neighbour edge.
 # The guard may overlap neighbouring LAND, never the original water footprint.
 mask=support_union([fill_support(rs)for rs in cache['polygons'].values()]+[geometry(source['polygons'][n])for n in cache['polygons']]);covered=[]
 edge_guard=max(cache['radius'],.01);edit_guard=local.buffer(edge_guard,join_style=3)
 print('Offline fill cells',len(new),flush=True)
 for index,(n,g)in enumerate(sorted(new.items())):
  if index and index%100==0:print('Offline fill cell',index,'/',len(new),flush=True)
  # Guard each province once, rather than every triangle: joins overlap by
  # more than GPU subpixel rounding at1.5x, without multiplying the mesh.
  # Clip to the independently established BEFORE land footprint.
  guard=g.buffer(edge_guard,join_style=3)
  roi=bounded_land_clip(mask,guard.envelope.buffer(.01).bounds)
  cut=roi.intersection(guard).intersection(edit_guard);covered.append(cut)
  fills[n]=[[list(p)for p in t.exterior.coords[:-1]]for t in parts(constrained_delaunay_triangles(cut))]
 for rest in parts(local.difference(U(covered))):
  n=min(new,key=lambda n:new[n].distance(rest.representative_point()))
  fills[n].extend([[list(p)for p in triangle.exterior.coords[:-1]]for triangle in parts(constrained_delaunay_triangles(rest))])
 result=dict(cache,polygons=fills)
 result['restored_source_core_area']=local.difference(original).area
 ensure_cache_coverage(source,result,selected,new,allowed=mask,diagnostics=diagnostics,allowed_is_stable=True)
 land={n:payload['polygons'][n]for n in fills};digest=hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 result['source_sha256']=digest
 return result

def ensure_cache_coverage(source,cache,selected,new,allowed=None,diagnostics=None,allowed_is_stable=False):
 """Audit decoded positive rings; recover fragile Boolean/earcut remainders.

 Only source fill or unchanged source land cores may be recovered. Triangles
 preserve holes and avoid sending a fragile cut polygon through earcut again.
 """
 from shapely import constrained_delaunay_triangles
 expected=support_union([fill_support(source['land_raster_cache']['polygons'][n])for n in selected]+[geometry(source['polygons'][n])for n in selected])
 if allowed is None or not allowed_is_stable:allowed=support_union([fill_support(rs)for rs in source['land_raster_cache']['polygons'].values()]+[geometry(source['polygons'][n])for n in source['land_raster_cache']['polygons']])
 actual=support_union([fill_support(cache['polygons'][n])for n in new]);missing=expected.difference(actual)
 if diagnostics is not None:dump(diagnostics/'fill_audit_checkpoint.json',dict(cache=cache,allowed_wkb=allowed.wkb_hex,stable_support="positive-rings-v1",source_signature=source['land_raster_cache']['source_sha256'],layout_signature=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()))
 print('Offline fill support audit',len(new),flush=True)
 try:audit=cache_boundary_audit(actual,allowed)
 except AssertionError:
  if diagnostics is not None:dump(diagnostics/'cache_audit_checkpoint.json',dict(cache=cache,allowed_wkb=allowed.wkb_hex,source_signature=source['land_raster_cache']['source_sha256']))
  # Boolean/CDT conversion can leave a microscopic unsupported triangle along
  # a nearly collinear coast. Clip affected rings to source support; never
  # enlarge the accepted distance/area bounds to accommodate the candidate.
  clipped=clip_cache_rounding(cache,new,actual,allowed)
  print('Offline clipped unsupported fill rings',clipped,flush=True)
  actual=support_union([fill_support(cache['polygons'][n])for n in new]);missing=expected.difference(actual)
  audit=cache_boundary_audit(actual,allowed)
 cache['boundary_rounding_audit']=audit
 excess=actual.difference(expected.buffer(.02))
 if excess.area>=1e-5:
  # CDT/overlay residue can spill into an unchanged neighbouring land fill.
  # Trim only the cached overlap skirt; never cut an authoritative province.
  assert excess.area<.05 and excess.intersection(support_union(list(new.values()))).area<1e-6,'Substantive edit-envelope spill'
  trimmed=clip_edit_guard(cache,new,expected,excess)
  cache['trimmed_edit_guard_rings']=trimmed
  actual=support_union([fill_support(cache['polygons'][n])for n in new]);missing=expected.difference(actual)
 assert actual.difference(expected.buffer(.02)).area<1e-5,'Unbounded edit-envelope guard'
 repaired=missing.area
 if repaired>1e-7:
  names=sorted(new);buffers=[new[n].buffer(cache['radius'],join_style=3)for n in names];tree=STRtree(buffers)
  def append(n,shape):
   cache['polygons'][n].extend(recovery_rings(shape))
  for piece in parts(missing):
   covered=[]
   for i in tree.query(piece):
    i=int(i);cut=piece.intersection(buffers[i]);append(names[i],cut);covered.append(cut)
   for rest in parts(piece.difference(U(covered))):
    n=min(new,key=lambda n:new[n].distance(rest.representative_point()));append(n,rest)
  actual=support_union([fill_support(cache['polygons'][n])for n in new])
 cache['boundary_rounding_audit']=cache_boundary_audit(actual,allowed)
 remaining=expected.difference(actual)
 if remaining.area>=1e-5:
  print('Offline remaining source area',remaining.area,[(p.area,p.bounds)for p in sorted(parts(remaining),key=lambda p:-p.area)[:3]],flush=True)
  if diagnostics is not None:dump(diagnostics/'fill_audit_checkpoint.json',dict(cache=cache,allowed_wkb=allowed.wkb_hex,stable_support="positive-rings-v1",source_signature=source['land_raster_cache']['source_sha256'],layout_signature=hashlib.sha256(''.join(n+new[n].wkb_hex for n in sorted(new)).encode()).hexdigest()))
 assert remaining.area<1e-5,'Decoded cache lost source land'
 return repaired

def recovery_rings(shape):
 """Do not silently discard source fragments when CDT returns partial faces."""
 from shapely import constrained_delaunay_triangles
 rings=[]
 for p in parts(shape):
  triangles=parts(constrained_delaunay_triangles(p))
  if abs(sum(t.area for t in triangles)-p.area)>1e-8:rings.extend(encode_compact(p))
  else:rings.extend([[list(q)for q in t.exterior.coords[:-1]]for t in triangles])
 return rings

def support_union(shapes):
 """Stable audit overlay: near-coincident cache/core edges need a fixed grid.

 A one-billionth map-unit grid prevents GEOS dropping whole interior faces;
 it is used for support calculations, never to rewrite authoritative geometry.
 Existing area/distance tolerances remain unchanged.
 """
 from shapely import union_all
 return union_all(shapes,grid_size=1e-9)

def fill_support(rings):
 """Decode positive cache rings without a prior unstable floating union."""
 return support_union([P(r)for r in rings if len(r)>=3])

def clip_edit_guard(cache,new,expected,excess):
 """Clamp small interior fill skirts to the unchanged 0.02 edit limit."""
 from shapely import constrained_delaunay_triangles
 from shapely.geometry import box
 region=excess.envelope.buffer(.001);band=expected.buffer(.02);count=0
 for n in new:
  result=[]
  for ring in cache['polygons'][n]:
   g=P(ring)
   if not g.intersects(region):result.append(ring);continue
   local=band.intersection(box(*g.envelope.buffer(.01).bounds));cut=g.intersection(local)
   result.extend([[list(p)for p in t.exterior.coords[:-1]]for t in parts(constrained_delaunay_triangles(cut))]);count+=1
  cache['polygons'][n]=result
 return count

def clip_cache_rounding(cache,new,actual,allowed):
 """Trim only small unsupported coastal conversion residue to source land."""
 from shapely import constrained_delaunay_triangles
 gain=actual.difference(allowed)
 assert gain.area<1e-4,('Substantive unsupported cache gain',gain.area)
 bad=[]
 for piece in parts(gain):
  local=bounded_land_clip(allowed,piece.envelope.buffer(1).bounds)
  if piece.difference(local.buffer(1e-6)).area>1e-12:bad.append(piece.envelope.buffer(1e-5))
 if not bad:raise AssertionError('Unsupported cache could not be localized')
 repair=U(bad);count=0
 for n in new:
  rings=[]
  for ring in cache['polygons'][n]:
   g=P(ring)
   if not g.intersects(repair):rings.append(ring);continue
   local=bounded_land_clip(allowed,g.envelope.buffer(.01).bounds)
   cut=g.intersection(local)
   rings.extend([[list(p)for p in t.exterior.coords[:-1]]for t in parts(constrained_delaunay_triangles(cut))]);count+=1
  cache['polygons'][n]=rings
 return count

def cache_boundary_audit(actual,allowed):
 """Accept only microscopic, area-bounded Boolean residue at the old coast.

 Area alone cannot distinguish a long rounding ribbon from a real small patch.
 Bound distance independently; crop the source mask before buffering it.
 """
 gain=actual.difference(allowed);outside=0.
 if gain.area>1e-10:
  for piece in parts(gain):
   x0,y0,x1,y1=piece.bounds
   local=bounded_land_clip(allowed,(x0-1,y0-1,x1+1,y1+1))
   outside+=piece.difference(local.buffer(1e-6)).area
 assert gain.area<1e-4 and outside<1e-10,('Cache gained unsupported land',gain.area,outside)
 return dict(area=gain.area,area_limit=1e-4,distance_limit=1e-6,outside_distance_band_area=outside,outside_area_limit=1e-10)


def build():
 assert not CONFIG.exists(),'Configuration already exists; do not overwrite editor work'
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');source=copy.deepcopy(d.geometry);oldrows=copy.deepcopy(d.rows)
 selected={n for n,r in d.rows.items()if southern(r)and not json.loads(r[12]).get('impassable')}
 assert {(d.rows[n][4],json.loads(d.rows[n][10])['tag'])for n in selected}=={('Neutral','Neutral')},'Split by historical owner/controller before extending scope'
 old={n:geometry(source['polygons'][n])for n in selected};mask=U(list(old.values()));count=math.ceil(len(selected)*1.5)
 seeds,cells,amplitude=organic_cells(mask,count)
 # Assign retained IDs by strongest unused overlap, then give extra cells new IDs.
 weights={(i,n):cell.intersection(old[n]).area for i,cell in enumerate(cells)for n in selected}
 assignment={};used=set()
 for i,n in sorted(weights,key=lambda v:-weights[v]):
  if i not in assignment and n not in used:assignment[i]=n;used.add(n)
  if len(used)==len(selected):break
 for i in range(count):
  if i not in assignment:assignment[i]=f'Southern185 Organic {i+1:03}'
 assert len(set(assignment.values()))==count
 new={assignment[i]:g for i,g in enumerate(cells)};overlaps={assignment[i]:{n:w for (j,n),w in weights.items()if j==i and w>1e-7}for i in range(count)}
 profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];oldprofiles=copy.deepcopy(profiles)
 region=d.catalogs['regions.json']['maps'][d.map_id];members={n:k for k,v in region['regions'].items()for n in v['provinces']}
 for n in selected:del d.rows[n];del d.geometry['polygons'][n];profiles.pop(n,None)
 for i,cell in enumerate(cells):
  n=assignment[i];donor=max(overlaps[n],key=overlaps[n].get);row=copy.deepcopy(oldrows[donor]);row[0]=n
  anchors=[Point(round(seeds[i].x)+dx,round(seeds[i].y)+dy)for dx in range(-8,9)for dy in range(-8,9)]
  anchor=min((p for p in anchors if cell.contains(p)),key=lambda p:p.distance(seeds[i]))
  row[2:4]=[str(int(anchor.x)),str(int(anchor.y))];row[5]=''
  # Ownership is neutral throughout; keep raw good/environment by largest overlap.
  for idx in(9,11):
   titles={}
   for oldid in overlaps[n]:titles.update(json.loads(oldrows[oldid][idx]))
   row[idx]=json.dumps(titles,separators=(',',':'))
  d.rows[n]=row;d.geometry['polygons'][n]=encode_compact(cell)
  profile=copy.deepcopy(oldprofiles[donor]);total=sum(overlaps[n].values())
  for category in('cultures','religions'):
   values={}
   for oldid,weight in overlaps[n].items():
    for key,value in oldprofiles[oldid][category].items():values[key]=values.get(key,0)+value*weight/total
   profile[category]=values
  profiles[n]=profile
 for key,value in region['regions'].items():
  value['provinces']=[n for n in value['provinces']if n not in selected]+[n for n in new if members[max(overlaps[n],key=overlaps[n].get)]==key]
 # Preserve external/special links by closest overlapping successor pair, then
 # add actual new land contacts. Production source links are never rewritten.
 replacements={n:[q for q in new if n in overlaps[q]]for n in selected};allshapes={**{n:geometry(rs)for n,rs in source['polygons'].items()if n not in selected},**new}
 links={n:set()for n in d.rows};mapped_edges={}
 for a,row in oldrows.items():
  for b in filter(None,row[5].split(';')):
   if a>=b:continue
   aa=replacements.get(a,[a]);bb=replacements.get(b,[b]);choices=[(x,y)for x in aa for y in bb if x!=y]
   if not choices:continue
   pair=min(choices,key=lambda pair:allshapes[pair[0]].distance(allshapes[pair[1]]));x,y=pair
   links[x].add(y);links[y].add(x);mapped_edges[a,b]=tuple(sorted(pair))
 names=sorted(allshapes);tree=STRtree([allshapes[n]for n in names])
 for a,g in new.items():
  for i in tree.query(g):
   b=names[int(i)]
   if a==b or d.rows[b][1]in('Sea Zone','Ocean')or json.loads(d.rows[b][12]).get('impassable'):continue
   if g.boundary.intersection(allshapes[b].boundary).length>.001:links[a].add(b);links[b].add(a)
 for n,row in d.rows.items():row[5]=';'.join(sorted(links[n]))
 d.geometry['land_raster_cache']=remesh_cache(source,d.geometry,selected,new)
 d.validate();manifest=d.export_configuration(CONFIG)
 manifest_data=json.loads(manifest.read_text(encoding='utf-8'));manifest_data.update(name='Southern Organic Experiment',experimental=True,release='v185',description='Full world; southern neutral land rebuilt30to45 provinces. Built-in maps unchanged. Start a fresh campaign.');dump(manifest,manifest_data)
 # Remap only the configuration's existing connection-type metadata.
 p=CONFIG/'data/content/wc_connection_types.json';metadata=json.loads(p.read_text(encoding='utf-8'));remapped={}
 for key,value in metadata.items():
  pair=tuple(sorted(key.split('|')));target=mapped_edges.get(pair,pair)if set(pair)&selected else pair
  newkey='|'.join(target)
  if remapped.get(newkey)!='sea':remapped[newkey]=value
 dump(p,remapped)
 # Keep the bundled registry portable; the configuration loader resolves its
 # active map file while normal backgrounds remain relative to the installation.
 registry=json.loads((ROOT/'data/content/wc_map_registry.json').read_text(encoding='utf-8'))
 for entry in registry['maps']:
  if entry['id']=='world_1400':entry.update(name='Experimental Southern Organic World',province_count=len(d.rows),land_province_count=sum(r[1]not in('Sea Zone','Ocean')for r in d.rows.values()),testing=True)
 dump(CONFIG/'data/content/wc_map_registry.json',registry)
 dump(CONFIG/'authoring_report.json',dict(seed=SEED,before=len(selected),after=count,changed_ids=sorted(new),new_ids=sorted(set(new)-selected),original_ids=sorted(selected),amplitude=amplitude,overlap_areas=overlaps,scope='Southern South America south of32S',source_map_sha256=hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest(),area_error=mask.symmetric_difference(U(list(new.values()))).area))
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=CONFIG
 try:result=build_render_outlines.build('world_1400')
 finally:build_render_outlines.ROOT=prior
 dump(CONFIG/'outline_report.json',result);print(str(manifest),flush=True)

if __name__=='__main__':
 if '--repair-cache'in sys.argv:
  d=MapDocument(CONFIG/'world_configuration.json');base=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');report=json.loads((CONFIG/'authoring_report.json').read_text(encoding='utf-8'))
  new={n:geometry(d.geometry['polygons'][n])for n in report['changed_ids']}
  d.geometry['land_raster_cache']=remesh_cache(base.geometry,d.geometry,set(report['original_ids']),new)
  dump(d.path.with_name('province_polygons.json'),d.geometry)
 else:build()
