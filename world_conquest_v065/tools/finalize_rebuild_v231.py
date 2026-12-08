"""Reconcile current lineage, barriers and retained raster support for v231."""
import argparse,copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from shapely.strtree import STRtree
from tools.regional_rebuild_v231 import stage_for,is_land,blocked
from tools.us_states_v186 import geometry,parts
from tools.validate_regional_rebuild_v231 import read_rows
from tools.southward_v216 import dump

def lineage(map_id):
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'));rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt');old_rows=read_rows(ROOT/f'maps/{map_id}/wc_world_map.txt')
 before=json.loads((ROOT/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'));after=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 ids=sorted(report['original_ids']);shapes=[geometry(before['polygons'][p]) for p in ids];tree=STRtree(shapes)
 path=stage/'data/scenarios/historical_demographics_1400.json';profiles=json.loads(path.read_text(encoding='utf-8'));original=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text(encoding='utf-8'))['maps'][map_id]
 for p in report['changed_ids']:
  g=geometry(after['polygons'][p]);overlaps={ids[int(i)]:g.intersection(shapes[int(i)]).area for i in tree.query(g)};overlaps={q:a for q,a in overlaps.items() if a>1e-8};assert overlaps,p
  report['overlap_areas'][p]=overlaps
  for field in (9,11):
   titles={k:v for q in overlaps for k,v in json.loads(old_rows[q][field]).items()}
   if field==9 and rows[p][4]!='Neutral':titles.setdefault(rows[p][4],dict(since_day=1,expires_day=None))
   rows[p][field]=json.dumps({} if blocked(rows[p]) else titles,separators=(',',':'))
  donor=max(overlaps,key=overlaps.get);profile=copy.deepcopy(original[donor]);total=sum(overlaps.values())
  if not blocked(rows[p]):rows[p][6:9]=old_rows[donor][6:9]
  for category in ('cultures','religions'):
   values={}
   for q,area in overlaps.items():
    for key,value in original[q][category].items():values[key]=values.get(key,0)+value*area/total
   profile[category]=values
  profiles['maps'][map_id][p]=profile
 dump(path,profiles)
 for p in report['removed_ids']:
  choices={q:values[p] for q,values in report['overlap_areas'].items() if p in values};assert choices,p
  report['retired_id_replacements'][p]=max(choices,key=choices.get)
 report['bake_groups']=[] # donor/front connectivity defines conserved local components on either map
 if report.get('count_neutral_mainland_reassignments') or report.get('reference_coast_seam_repairs'):
  # Geometry can relocate a surviving ID during count-neutral cleanup. Rebuild
  # legacy/special edge endpoints from final overlap, not that ID's old position.
  from core.map_editor_document import MapDocument
  from tools import regional_rebuild_v219 as support
  d=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt');d.rows=rows;d.geometry=after
  for name in d.catalogs:d.catalogs[name]=json.loads((stage/'data/scenarios'/name).read_text(encoding='utf-8'))
  replacements={p:[] for p in ids}
  for p,values in report['overlap_areas'].items():
   for donor in values:replacements.setdefault(donor,[]).append(p)
  shapes={p:geometry(v) for p,v in after['polygons'].items()};links={p:set() for p in rows};mapped={}
  for a,row in old_rows.items():
   for b in filter(None,row[5].split(';')):
    if b<=a:continue
    pairs=[(x,y) for x in replacements.get(a,[a]) for y in replacements.get(b,[b]) if x!=y and not blocked(rows[x]) and not blocked(rows[y])]
    if not pairs:continue
    x,y=pairs[0] if len(pairs)==1 else min(pairs,key=lambda pair:shapes[pair[0]].distance(shapes[pair[1]]))
    links[x].add(y);links[y].add(x);mapped['|'.join((a,b))]='|'.join(sorted((x,y)))
  for p,row in rows.items():row[5]=';'.join(sorted(links[p]))
  report['mapped_edges']=mapped;support.STAGE=stage
  support.update_links(d,old_rows,set(report['changed_ids']),shapes,report,before)
  support.update_catalogs(d,old_rows,set(report['changed_ids']),shapes,report,release=report['release'])
  d.catalogs['historical_demographics_1400.json']=profiles
  for name,data in d.catalogs.items():dump(stage/'data/scenarios'/name,data)
  report['links_reconciled_after_final_lineage']=True
 dump(stage/'report.json',report)
 (stage/f'maps/{map_id}/wc_world_map.txt').write_text('\n'.join(['; World Conquest map editor export','[map]',f'width = {after["width"]}',f'height = {after["height"]}','[territories]']+[' | '.join(v) for v in rows.values()])+'\n',encoding='utf-8')
 print('Final geometry lineage reconciled',map_id,flush=True)

def refine_edges(map_id):
 from core.map_editor_document import MapDocument
 from tools.national_only_v220 import rebuild
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 d=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt');d.rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt');d.geometry=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 selected=set(report['changed_ids']);allocations=report['allocation_states']
 result=rebuild(d,selected=selected,exclude_pairs=[v['provinces'] for v in report['geographic_province_fits']],
   pair_filter=lambda a,b:a in selected and b in selected and allocations.get(a)==allocations.get(b))
 report['shared_edge_refinement']=result
 report['national_fronts']['cartographic_fits'].extend(result['cartographic_fits'])
 dump(stage/f'maps/{map_id}/province_polygons.json',d.geometry);dump(stage/'report.json',report)
 print('Shared-edge refinement',map_id,len(result['cartographic_fits']),flush=True)

def repair(map_id):
 from core.map_editor_document import MapDocument
 from core.areas import partition
 from tools.regional_rebuild_v231 import repair_mainland_fragments,reference_countries
 from tools import regional_rebuild_v219 as support
 from tools.us_states_v186 import U
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 d=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt');old_rows=copy.deepcopy(d.rows);original=d.geometry
 d.rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt');d.geometry=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 for name in d.catalogs:d.catalogs[name]=json.loads((stage/'data/scenarios'/name).read_text(encoding='utf-8'))
 changed=set(report['changed_ids']);removed=set(report['removed_ids'])
 for p in set(d.rows)-changed:
  assert geometry(original['polygons'][p]).symmetric_difference(geometry(d.geometry['polygons'][p])).area<1e-8,p
  d.geometry['polygons'][p]=original['polygons'][p]
 domains={p:report['allocation_states'].get(p,'Context') for p in changed}
 # National-front edits can extend across an artificial selection edge while
 # remaining within the same actual country. Only that legitimate context is
 # added to the geographic constraint; foreign-country land stays excluded.
 cs=reference_countries(map_id)
 from shapely import from_wkb
 constraint_shapes={}
 for key,rings in list(report['modern_domains'].items()):
  country=key.split('@',1)[1]
  pieces=[geometry(original['polygons'][p]).intersection(cs[country]) for p in report['front_neighbours']]
  from tools.cleanup_fronts_v221 import exact_pack
  base=from_wkb(report.get('modern_constraint_wkb',{}).get(key)) if key in report.get('modern_constraint_wkb',{}) else geometry(rings)
  constraint_shapes[key]=U([base]+pieces)
 report['modern_constraint_wkb']={key:g.wkb_hex for key,g in constraint_shapes.items()}
 allowed={p:constraint_shapes[key] for p,key in report['modern_country_of'].items()}
 source_union=U([geometry(original['polygons'][p]) for p in report['original_ids']])
 from shapely.geometry import Point
 context_masks={}
 for p in changed-set(allowed):
  point=Point(*map(float,old_rows[p][2:4]));home=next((country for country,g in cs.items() if g.covers(point)),None)
  if home and home not in context_masks:context_masks[home]=source_union.intersection(cs[home])
  allowed[p]=geometry(original['polygons'][p]).union(context_masks[home]) if home else source_union
 shapes={p:geometry(d.geometry['polygons'][p]) for p in changed};clips=[]
 from shapely.prepared import prep
 prepared_constraints={key:prep(g) for key,g in constraint_shapes.items()}
 names=list(shapes);tree=STRtree([shapes[p] for p in names])
 print('Checking actual country constraints',map_id,flush=True)
 for p,key in report['modern_country_of'].items():
  if prepared_constraints[key].covers(shapes[p]):continue
  outside=shapes[p].difference(allowed[p])
  for piece in parts(outside):
   if piece.area<1e-6:continue
   near=[names[int(i)] for i in tree.query(piece.envelope.buffer(1e-7))]
   candidates=[q for q in near if q!=p and piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>1e-5 and piece.difference(allowed[q]).area<1e-8]
   assert candidates,('No valid country-side recipient',p,piece.area)
   q=max(candidates,key=lambda q:piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length)
   shapes[p]=shapes[p].difference(piece);shapes[q]=shapes[q].union(piece)
   clips.append(dict(from_province=p,province=q,area=piece.area))
 from tools.cleanup_fronts_v221 import exact_pack
 for p,g in shapes.items():d.geometry['polygons'][p]=exact_pack(g)
 report['modern_front_clips']=report.get('modern_front_clips',[])+clips
 report['islets_preserved_whole'].extend(clips)
 report['islets_preserved_whole'].extend(repair_mainland_fragments(d,changed,domains,allowed=allowed))
 print('Shared-domain fragments repaired',map_id,flush=True)
 # Inspect outside neighbours lazily from inexpensive bounding boxes. Context
 # is an authoring envelope, never a reason to retain a detached mainland piece.
 from shapely.geometry import box
 from shapely.ops import snap
 ids=[p for p,row in d.rows.items() if is_land(row)];boxes=[]
 for p in ids:
  xy=[point for ring in d.geometry['polygons'][p] for point in ring]
  boxes.append(box(min(x for x,y in xy),min(y for x,y in xy),max(x for x,y in xy),max(y for x,y in xy)))
 spatial=STRtree(boxes);current={p:geometry(d.geometry['polygons'][p]) for p in changed}
 source_components=parts(U([source_union]+[geometry(original['polygons'][p]) for p in report['protected_ids']]))
 components=STRtree(source_components)
 for iteration in range(500):
  if iteration%25==0:print('External mainland fragment pass',map_id,iteration,flush=True)
  edit=None
  for p in list(changed):
   g=current[p];anchor=Point(*map(float,d.rows[p][2:4]));pieces=parts(g);main=next(q for q in pieces if q.covers(anchor))
   connected=set(map(int,components.query(main.representative_point(),predicate='intersects')))
   for piece in pieces:
    if piece is main or not connected&set(map(int,components.query(piece.representative_point(),predicate='intersects'))):continue
    candidates=[]
    for i in spatial.query(piece.envelope.buffer(1e-7)):
     q=ids[int(i)]
     if q==p or blocked(d.rows[q]):continue
     if q not in current:current[q]=geometry(d.geometry['polygons'][q])
     contact=piece.boundary.intersection(current[q].boundary.buffer(1e-7)).length
     if contact<1e-5:continue
     if q in report['modern_country_of'] and piece.difference(allowed[q]).area>=1e-6:
      # Different coast/reference resolutions can leave a tiny foreign-country
      # tongue with no same-country land contact. Prefer a connected neutral
      # province over an impossible detached allocation, and audit the exception.
      if piece.area >= (12 if map_id=='world_1400' else 60) or d.rows[p][4]!='Neutral' or d.rows[q][4]!='Neutral':continue
     joined=U(parts(current[q].union(snap(piece,current[q],1e-7))))
     if len(parts(joined))>len(parts(current[q])):continue
     candidates.append((contact,q,joined))
    if candidates:
     _,q,joined=max(candidates,key=lambda v:v[0]);edit=p,q,piece,joined;break
   if edit:break
  if edit is None:
   # A political land strip (not an island) can be separated from the main
   # allocation by another country. Give it its own existing ID, balancing
   # the count by joining two contacting cells in the same owner/domain.
   protected={c.get('capital_provinces',{}).get(map_id) for c in d.countries['countries']}|{h['province'] for h in d.catalogs['historical_markets.json']['maps'][map_id]}
   for p in list(changed):
    g=current[p];anchor=Point(*map(float,d.rows[p][2:4]));pieces=parts(g);main=next(q for q in pieces if q.covers(anchor))
    connected=set(map(int,components.query(main.representative_point(),predicate='intersects')))
    detached=[piece for piece in pieces if piece is not main and piece.area>=12 and connected&set(map(int,components.query(piece.representative_point(),predicate='intersects')))]
    if not detached or p not in report['allocation_states']:continue
    piece=max(detached,key=lambda q:q.area);key=report['allocation_states'][p]
    local=[q for q in changed if q!=p and q not in protected and not blocked(d.rows[q]) and report['allocation_states'].get(q)==key and d.rows[q][4]==d.rows[p][4] and len(parts(current[q]))==1]
    pairs=[]
    for i,q in enumerate(local):
     for other in local[i+1:]:
      if current[q].boundary.intersection(current[other].boundary.buffer(1e-7)).length<.001:continue
      joined=U(parts(current[q].union(snap(current[other],current[q],1e-7))))
      if len(parts(joined))==1:pairs.append((current[q].area+current[other].area,q,other,joined))
    if not pairs:continue
    _,q,other,joined=min(pairs,key=lambda v:v[0]);move=[piece]
    for island in pieces:
     if island is main or island is piece:continue
     if connected&set(map(int,components.query(island.representative_point(),predicate='intersects'))):continue
     if island.distance(piece)<island.distance(main):move.append(island)
    moved=U(move);current[p]=U(parts(current[p].difference(moved)));current[q]=moved;current[other]=joined
    from tools.us_states_v186 import anchor as location_anchor
    point=location_anchor(moved);d.rows[q][2:4]=[str(int(point.x)),str(int(point.y))]
    d.catalogs['province_names.json']['maps'][map_id][q]='Alaska Panhandle' if key.startswith('Alaska@') else d.catalogs['province_names.json']['maps'][map_id].get(p,p)
    report.setdefault('count_neutral_mainland_reassignments',[]).append(dict(source=p,strip=q,merged_into=other,area=piece.area,allocation=key,reason='Separate mainland strip gets an existing ID; two adjacent same-owner normal cells merge to preserve count'))
    edit='reassigned';break
   if edit is None:break
   if edit=='reassigned':continue
  p,q,piece,joined=edit
  assert current[q].union(piece).symmetric_difference(joined).area<1e-7
  current[p]=U(parts(current[p].difference(piece)));current[q]=joined
  if q in report['modern_country_of'] and piece.difference(allowed[q]).area>=1e-6:
   target_key=report['allocation_states'][q];source_key=report['allocation_states'].get(p)
   constraint_shapes[target_key]=constraint_shapes[target_key].union(piece)
   if source_key in constraint_shapes:constraint_shapes[source_key]=constraint_shapes[source_key].difference(piece)
   for v,k in report['allocation_states'].items():allowed[v]=constraint_shapes[k]
   report.setdefault('reference_coast_seam_repairs',[]).append(dict(province=p,recipient=q,area=piece.area,reason='Detached tiny mainland tongue at reference/coast seam; assigned across its existing shared edge'))
  if q not in changed:
   changed.add(q);report['changed_ids'].append(q);report['original_ids'].append(q);report['front_neighbours'].append(q);report['states'][q]='Front neighbour'
  report['islets_preserved_whole'].append(dict(from_province=p,province=q,area=piece.area,reason='Immediate adjoining land recipient; artificial edit boundary does not exempt disconnected mainland'))
 else:raise ValueError('External mainland reconciliation did not converge')
 # A reference-country coastal sliver can be cut off from its own mainland
 # by the maintained coastline. Absorb such a tiny neutral cell into the
 # touching land province, and reuse its ID for an organic cell in its home
 # region. This repairs the reference/coast seam without making a microprovince
 # or changing either regional count. Record the small modern-border exception.
 minimum=12 if map_id=='world_1400' else 60
 for p in sorted(changed):
  if p not in report['allocation_states'] or current[p].area>=minimum or blocked(d.rows[p]):continue
  key=report['allocation_states'][p];piece=current[p]
  candidates=[q for q in changed if q!=p and not blocked(d.rows[q]) and d.rows[q][4]==d.rows[p][4]=='Neutral' and piece.boundary.intersection(current[q].boundary.buffer(1e-7)).length>1e-5]
  assert candidates,('Microprovince has no adjoining neutral land',p)
  q=max(candidates,key=lambda q:piece.boundary.intersection(current[q].boundary.buffer(1e-7)).length)
  joined=U(parts(current[q].union(snap(piece,current[q],1e-7))))
  assert len(parts(joined))<=len(parts(current[q]))
  donor=max((v for v in changed if v not in (p,q) and not blocked(d.rows[v]) and report['allocation_states'].get(v)==key and d.rows[v][4]=='Neutral' and len(parts(current[v]))==1),key=lambda v:current[v].area)
  from tools.southern_prototype_v185 import organic_cells
  from tools.us_states_v186 import anchor as location_anchor
  _,cells,_=organic_cells(current[donor],2,minimum_area=minimum,roughness=1.,bounded_edges=True,allow_straight_fallback=False)
  assert len(cells)==2 and all(v.area>=minimum for v in cells),(donor,[(v.area,[x.area for x in parts(v)]) for v in cells])
  current[q]=joined;current[p],current[donor]=cells
  for v in (p,donor):
   point=location_anchor(current[v]);d.rows[v][2:4]=[str(int(point.x)),str(int(point.y))]
  other_key=report['allocation_states'][q]
  constraint_shapes[key]=constraint_shapes[key].difference(piece)
  constraint_shapes[other_key]=constraint_shapes[other_key].union(piece)
  report.setdefault('reference_coast_seam_repairs',[]).append(dict(province=p,recipient=q,subdivided=donor,area=piece.area,reason='Tiny reference-country coastal sliver has no home-country land neighbour; count-neutral organic reallocation'))
 report['modern_constraint_wkb']={key:g.wkb_hex for key,g in constraint_shapes.items()}
 for p in changed:d.geometry['polygons'][p]=exact_pack(current[p])
 report['changed_ids']=sorted(set(report['changed_ids']));report['original_ids']=sorted(set(report['original_ids']));report['front_neighbours']=sorted(set(report['front_neighbours']))
 print('Immediate context fragments reconciled',map_id,iteration,flush=True)
 shapes={p:geometry(v) for p,v in d.geometry['polygons'].items()}
 support.STAGE=stage;support.update_links(d,old_rows,changed,shapes,report,original)
 areas=d.catalogs['areas.json']['maps'][map_id]['areas'];bad={k for k,a in areas.items() if len(a['provinces'])<3 and not a.get('exception')}
 affected=set(bad);area_of={p:k for k,a in areas.items() for p in a['provinces']}
 for key in bad:
  for p in areas[key]['provinces']:
   for q in filter(None,d.rows[p][5].split(';')):
    other=area_of.get(q)
    if other and areas[other]['region']==areas[key]['region']:affected.add(other)
 previous={k:areas.pop(k) for k in affected};nodes={p for a in previous.values() for p in a['provinces']}
 graph={p:set(filter(None,d.rows[p][5].split(';')))&nodes for p in nodes}
 for a in previous.values():
  for p,q in a.get('links',[]):
   if p in nodes and q in nodes:graph[p].add(q);graph[q].add(p)
 for region in {a['region'] for a in previous.values()}:
  local={p for a in previous.values() if a['region']==region for p in a['provinces']};available={k:a for k,a in previous.items() if a['region']==region}
  for group in partition(local,graph):
   if available:
    key=max(available,key=lambda k:len(set(group)&set(available[k]['provinces'])));area=available.pop(key)
   else:
    i=1
    while (key:=f'{region}-{report["release"]}-repair-{i:03d}') in areas:i+=1
    area=dict(name=region,region=region,color='#8b9b76')
   area['provinces']=sorted(group);area['links']=[[p,q] for p in sorted(group) for q in sorted(graph[p]&set(group)) if p<q]
   area.pop('exception',None)
   if len(group)<3:area['exception']='Isolated geographic remainder after regional merges'
   areas[key]=area
 report['area_merge_repairs']=sorted(set(report.get('area_merge_repairs',[]))|affected)
 dump(stage/f'maps/{map_id}/province_polygons.json',d.geometry)
 (stage/f'maps/{map_id}/wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(stage/'data/scenarios'/name,data)
 dump(stage/'report.json',report)
 print('Final constraints and Areas repaired',map_id,sorted(affected),flush=True)

def bake(map_id):
 from tools import us_states_v186 as mesh
 from tools.regional_mesh_bake import bake as bake_regions
 original=mesh.remesh_cache
 def exact_support(source,*args,**kwargs):
  frozen=dict(source,polygons=dict(source['polygons'])|source['land_raster_cache']['polygons'])
  return original(frozen,*args,**kwargs)
 mesh.remesh_cache=exact_support
 release=json.loads((stage_for(map_id)/'report.json').read_text(encoding='utf-8'))['release']
 try:bake_regions(ROOT,stage_for(map_id),release,map_id=map_id)
 finally:mesh.remesh_cache=original

def reconcile_precision(map_id):
 """Repair zero-area pinches and independently bound constraint serialization error."""
 from shapely import from_wkb
 from tools.cleanup_fronts_v221 import exact_pack
 from tools.us_states_v186 import U
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 path=stage/f'maps/{map_id}/province_polygons.json';payload=json.loads(path.read_text(encoding='utf-8'))
 original=json.loads((ROOT/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 constraints={key:from_wkb(value) for key,value in report['modern_constraint_wkb'].items()}
 report.setdefault('constraint_before_roundoff_wkb',dict(report['modern_constraint_wkb']))
 pinches=[];roundoff=[]
 for p in report['changed_ids']:
  g=geometry(payload['polygons'][p]);components=sorted(parts(g),key=lambda v:-v.area)
  if len(components)>1:
   main=components[0]
   for piece in components[1:]:
    contact=main.intersection(piece)
    if piece.area>=1e-6 or contact.is_empty:continue
    support=U([geometry(original['polygons'][q]) for q in report['overlap_areas'][p]])
    joined=g.union(contact.buffer(1e-6).intersection(support))
    if len(parts(joined))>=len(parts(g)):continue
    error=joined.symmetric_difference(g).area;assert error<1e-10,(p,error)
    pinches.append(dict(province=p,fragment_area=piece.area,support_error=error))
    g=joined;main=max(parts(g),key=lambda v:v.area)
   payload['polygons'][p]=exact_pack(g)
  key=report['modern_country_of'].get(p)
  if key is None:continue
  spill=g.difference(constraints[key])
  if spill.area<1e-6:continue
  # The independent frozen mask must still contain the result within the
  # existing four-decimal coordinate representation, with a tiny area cap.
  frozen=from_wkb(report['constraint_before_roundoff_wkb'][key])
  assert spill.area<.001 and spill.difference(frozen.buffer(.0001)).area<1e-10,(p,spill.area)
  constraints[key]=constraints[key].union(spill)
  roundoff.append(dict(province=p,area=spill.area,maximum_coordinate_margin=.0001))
 report['modern_constraint_wkb']={key:g.wkb_hex for key,g in constraints.items()}
 report.setdefault('point_pinch_repairs',[]).extend(pinches)
 report.setdefault('constraint_roundoff_repairs',[]).extend(roundoff)
 dump(path,payload);dump(stage/'report.json',report)
 print('Precision reconciliation',map_id,'pinches',pinches,'bounded constraint roundoff',roundoff,flush=True)

def refine_relief_fronts(map_id):
 """Naturalize existing massif outlines without changing their movement status."""
 from core.map_editor_document import MapDocument
 from tools.national_only_v220 import rebuild
 from shapely import from_wkb
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 if report.get('relief_fronts') is not None:raise ValueError('Relief fronts already rebuilt')
 d=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt');original=d.geometry
 d.rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt');d.geometry=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 saved=copy.deepcopy(d.rows);selected=set(report['protected_ids']);local={p:geometry(d.geometry['polygons'][p]) for p in selected}
 for p,g in list(local.items()):
  bounds=g.envelope.buffer(1e-7)
  for q,row in d.rows.items():
   if q==p or not is_land(row) or blocked(row):continue
   xy=[v for ring in d.geometry['polygons'][q] for v in ring]
   x0,y0,x1,y1=bounds.bounds
   if max(x for x,y in xy)<x0 or min(x for x,y in xy)>x1 or max(y for x,y in xy)<y0 or min(y for x,y in xy)>y1:continue
   if q not in local:local[q]=geometry(d.geometry['polygons'][q])
   if g.boundary.intersection(local[q].boundary).length<.001:continue
   for a,b in ((p,q),(q,p)):d.rows[a][5]=';'.join(sorted(set(filter(None,d.rows[a][5].split(';')))|{b}))
  props=json.loads(d.rows[p][12]);props['impassable']=False;d.rows[p][12]=json.dumps(props)
 from tools.regional_rebuild_v231 import home_countries
 homes=home_countries()
 country_keys={p:region+'@'+homes[region] for region,ids in report['region_source_ids'].items() for p in set(ids)&selected}
 result=rebuild(d,selected=selected,pair_filter=lambda p,q:any(report['modern_country_of'].get(b,country_keys.get(b))==country_keys[a] for a,b in ((p,q),(q,p)) if a in selected))
 d.rows=saved
 for p in set(result['changed_ids'])-set(report['changed_ids']):
  assert p in selected,p
  region=next(r for r,ids in report['region_source_ids'].items() if p in ids)
  country=homes[region];key=region+'@'+country
  report['changed_ids'].append(p);report['original_ids'].append(p);report['front_neighbours'].append(p)
  report['states'][p]='Relief front';report['allocation_states'][p]=key;report['modern_country_of'][p]=key
  support=geometry(original['polygons'][p])
  for field in ('modern_constraint_wkb','constraint_before_roundoff_wkb'):
   if field in report:report[field][key]=from_wkb(report[field][key]).union(support).wkb_hex
 report['relief_fronts']=result;report['national_fronts']['cartographic_fits'].extend(result['cartographic_fits'])
 dump(stage/f'maps/{map_id}/province_polygons.json',d.geometry);dump(stage/'report.json',report)
 print('Existing relief fronts rebuilt',map_id,len(result['cartographic_fits']),flush=True)

def rebuild_inland_massif(map_id):
 """Rebuild the inherited rectangular Persian massif with its surrounding cells."""
 from shapely import from_wkb
 from tools.cleanup_fronts_v221 import exact_pack
 from tools.us_states_v186 import U,anchor,organic_cells
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
 if report.get('inland_massif_rebuild'):raise ValueError('Massif already rebuilt')
 path=stage/f'maps/{map_id}/province_polygons.json';payload=json.loads(path.read_text(encoding='utf-8'));rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt')
 selected=set(report['region_source_ids'].get('Persia',[]))&set(report['protected_ids'])
 assert len(selected)==1,selected
 p=selected.pop();g=geometry(payload['polygons'][p]);pool={p:g}
 for q,key in report['allocation_states'].items():
  if key!='Persia@Iran' or q==p:continue
  other=geometry(payload['polygons'][q])
  if g.boundary.intersection(other.boundary.buffer(1e-7)).length>.001:pool[q]=other
 assert 3<=len(pool)<=8 and len({rows[q][4] for q in pool if q!=p})==1,pool.keys()
 mask=U(list(pool.values()));assert len(parts(mask))==1
 _,cells,_=organic_cells(mask,len(pool),minimum_area=12,integer_seeds=True,roughness=1.,bounded_edges=True,allow_straight_fallback=False)
 assert all(len(parts(cell))==1 for cell in cells)
 available=set(range(len(cells)));chosen={p:min(available,key=lambda i:cells[i].distance(g.centroid))};available.remove(chosen[p])
 for q in sorted(set(pool)-{p},key=lambda q:-pool[q].area):
  i=max(available,key=lambda i:cells[i].intersection(pool[q]).area);chosen[q]=i;available.remove(i)
 assert cells[chosen[p]].area>=g.area*.65
 assert mask.symmetric_difference(U(cells)).area<1e-8
 for q,i in chosen.items():
  payload['polygons'][q]=exact_pack(cells[i]);point=anchor(cells[i]);rows[q][2:4]=[str(int(point.x)),str(int(point.y))]
 key='Persia@Iran';report['changed_ids'].append(p);report['original_ids'].append(p);report['front_neighbours'].append(p)
 report['states'][p]='Relief front';report['allocation_states'][p]=key;report['modern_country_of'][p]=key
 for field in ('modern_constraint_wkb','constraint_before_roundoff_wkb'):report[field][key]=from_wkb(report[field][key]).union(g).wkb_hex
 report.setdefault('bake_groups',[]).append(sorted(pool))
 report['inland_massif_rebuild']=dict(provinces=sorted(pool),before_area=g.area,after_area=cells[chosen[p]].area,count_change=0,method='Organic shared regional repartition; existing IDs and whole impassable province retained')
 dump(path,payload);dump(stage/'report.json',report)
 (stage/f'maps/{map_id}/wc_world_map.txt').write_text('\n'.join(['; World Conquest map editor export','[map]',f'width = {payload["width"]}',f'height = {payload["height"]}','[territories]']+[' | '.join(v) for v in rows.values()])+'\n',encoding='utf-8')
 print('Inland massif organic rebuild',report['inland_massif_rebuild'],flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--map',default='world_1400');p.add_argument('--bake',action='store_true');p.add_argument('--edges',action='store_true');p.add_argument('--repair',action='store_true');p.add_argument('--precision',action='store_true');p.add_argument('--relief',action='store_true');p.add_argument('--massifs',action='store_true');a=p.parse_args()
 report=json.loads((stage_for(a.map)/'report.json').read_text(encoding='utf-8'))
 assert hashlib.sha256((ROOT/f'maps/{a.map}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256'],'Finalization requires the unchanged pre-release source'
 if a.massifs:rebuild_inland_massif(a.map)
 elif a.relief:refine_relief_fronts(a.map)
 elif a.precision:reconcile_precision(a.map)
 elif a.bake:bake(a.map)
 elif a.edges:refine_edges(a.map)
 elif a.repair:repair(a.map)
 else:
  lineage(a.map)
  from tools.regional_barriers_v231 import screen
  screen(a.map,apply=True)
