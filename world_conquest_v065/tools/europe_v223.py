"""Offline modern-border-constrained Poland/Balkans/Italy organic rebuild."""
import copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from collections import Counter,defaultdict,deque
from shapely.geometry import shape,Point,box
from shapely.strtree import STRtree
from tools import us_states_v186 as mesh
from tools.cleanup_fronts_v221 import exact_pack
from tools.southward_v216 import dump
from core.map_editor_document import MapDocument
from core.province_names import next_id
MAP='world_1400';STAGE=ROOT/'validation_current/europe_v223_candidate'
BALKANS={'Slovenia','Croatia','Bosnia and Herzegovina','Republic of Serbia','Kosovo','Montenegro','Albania','North Macedonia','Bulgaria','Romania','Greece','European Turkey'}
def owner(r):return r[4],json.loads(r[10])['tag']
def label(country):return country if country in ('Poland','Italy') else 'Balkans' if country in BALKANS else 'Context'
def countries():
 import shapefile
 from tools.regional_rebuild_v187 import SOURCE
 result={r.record.as_dict()['ADMIN']:mesh.projected(MAP,shape(r.shape.__geo_interface__)) for r in shapefile.Reader(str(SOURCE)).iterShapeRecords()}
 # Tiny independent states are below this map's province resolution, not new microcells.
 for name in ('Vatican','San Marino','Malta'):result['Italy']=result['Italy'].union(result.pop(name))
 result['France']=result['France'].union(result.pop('Monaco'))
 europe=mesh.projected(MAP,box(19,40.5,29.1,43));result['European Turkey']=result['Turkey'].intersection(europe);result['Turkey']=result['Turkey'].difference(europe)
 return result

def selection(d,cs):
 masks={r:mesh.U([g for c,g in cs.items() if label(c)==r]) for r in ('Poland','Balkans','Italy')};members={}
 for p,r in d.rows.items():
  if r[1] in ('Sea Zone','Ocean') or json.loads(r[12]).get('impassable'):continue
  for region,g in masks.items():
   if g.covers(Point(*map(float,r[2:4]))):members[p]=region;break
 selected=set(members);ss={p:mesh.geometry(d.geometry['polygons'][p]) for p in selected};envelope=mesh.U(list(ss.values()))
 context={q for p in selected for q in filter(None,d.rows[p][5].split(';')) if q not in selected and d.rows[q][1] not in ('Sea Zone','Ocean') and not json.loads(d.rows[q][12]).get('impassable') and mesh.geometry(d.geometry['polygons'][q]).distance(envelope)<8}
 # A second local graph ring supplies neighbours across thin modern border cuts.
 context|={q for p in list(context) for q in filter(None,d.rows[p][5].split(';')) if q not in selected and d.rows[q][1] not in ('Sea Zone','Ocean') and not json.loads(d.rows[q][12]).get('impassable') and mesh.geometry(d.geometry['polygons'][q]).distance(envelope)<8}
 before=Counter(members.values());before['Context']=len(context);targets={r:math.ceil(n*({'Balkans':1.2,'Italy':1.15}.get(r,1))) for r,n in before.items()}
 return selected|context,members,dict(before),targets

def domains(old,cs):
 mask=mesh.U(list(old.values()));zones={c:g.intersection(mask) for c,g in cs.items() if g.intersects(mask)};zones={c:mesh.U(mesh.parts(g)) for c,g in zones.items() if g.area>1e-8}
 # Restore original coast rather than using the reference coastline as new land.
 remainder=mask.difference(mesh.U(list(zones.values())));names=list(zones);tree=STRtree([zones[c] for c in names])
 print('Coast residual pieces',len(mesh.parts(remainder)),flush=True)
 additions=defaultdict(list)
 for piece in mesh.parts(remainder):additions[names[int(tree.nearest(piece.representative_point()))]].append(piece)
 for c,pieces in additions.items():zones[c]=mesh.U([zones[c]]+pieces)
 assert mask.symmetric_difference(mesh.U(list(zones.values()))).area<1e-6
 return zones

def front_partition(d,old,zones):
 keys={p:owner(d.rows[p]) for p in old};fronts={key:mesh.U([g for p,g in old.items() if keys[p]==key]) for key in set(keys.values())}
 inherited=[piece for g in old.values() for piece in mesh.parts(g)];caps={c.get('capital_provinces',{}).get(MAP) for c in d.countries['countries']};anchors={k:[Point(*map(float,d.rows[p][2:4])) for p in caps&old.keys() if keys[p]==k] for k in fronts};groups={};transfers=[]
 for country,zone in zones.items():
  print('Constrain country',country,round(zone.area,2),flush=True)
  local={k:f.intersection(zone) for k,f in fronts.items() if f.intersects(zone)};local={k:mesh.U(mesh.parts(g)) for k,g in local.items() if g.area>1e-9}
  moved=set()
  for attempt in range(1000):
   edit=None
   for k,g in sorted(local.items()):
    for piece in sorted(mesh.parts(g),key=lambda p:p.area):
     fingerprint=(round(piece.area,8),tuple(round(v,7) for v in piece.bounds))
     if piece.area>=12 or fingerprint in moved or any(piece.covers(p) for p in anchors[k]) or any(abs(piece.area-q.area)<1e-8 and piece.symmetric_difference(q).area<1e-8 for q in inherited):continue
     # A true offshore component has no land neighbour; retain it with its tag.
     adjacent=[q for q in local if q!=k and piece.boundary.intersection(local[q].boundary.buffer(1e-7)).length>1e-5]
     if not adjacent:adjacent=[q for q in local if q!=k and local[q].area>=12]
     if not adjacent:continue
     q=min(adjacent,key=lambda q:(piece.distance(local[q]),-piece.boundary.intersection(local[q].boundary.buffer(1e-7)).length))
     moved.add(fingerprint)
     edit=k,q,piece;break
    if edit:break
   if not edit:break
   k,q,piece=edit;local[k]=local[k].difference(piece);local[q]=local[q].union(piece)
   if local[k].area<1e-9:local.pop(k)
   transfers.append(dict(country=country,source=k,target=q,area=piece.area))
  else:raise ValueError('Border-fragment cleanup did not converge')
  for key in list(local):
   try:mesh.anchor(local[key]);continue
   except ValueError:pass
   choices=[q for q in local if q!=key and local[q].area>=12];assert choices,('No valid neighbour for subpixel island',country,key)
   q=min(choices,key=lambda q:local[key].distance(local[q]));transfers.append(dict(country=country,source=key,target=q,area=local[key].area,reason='No interior integer location; merge subpixel island rather than invent a microprovince'));local[q]=local[q].union(local.pop(key))
  for key,g in local.items():groups[country,key]=g
  assert zone.symmetric_difference(mesh.U(list(local.values()))).area<1e-6
 return groups,transfers

def allocate(groups,oldrows,selected,targets):
 # Feasible integer owner-to-region flow retains every historical province ID
 # while meeting exact region totals; surplus density uses marginal area cost.
 counts={k:1 for k in groups};capacity={k:max(1,int(g.area//12)) for k,g in groups.items()}
 required=Counter(owner(oldrows[p]) for p in sorted(selected));base=Counter(k for c,k in groups)
 room={r:targets[r]-sum(label(c)==r for c,k in groups) for r in targets};assert min(room.values())>=0,('Too many constrained groups',room)
 graph=defaultdict(dict)
 def edge(a,b,n):graph[a][b]=n;graph[b].setdefault(a,0)
 for key,n in required.items():edge('S',('owner',key),max(0,n-base[key]))
 for (country,key),g in sorted(groups.items(),key=lambda item:-item[1].area):edge(('owner',key),('group',country,key),capacity[country,key]-1);edge(('group',country,key),('region',label(country)),capacity[country,key]-1)
 for r,n in room.items():edge(('region',r),'T',n)
 need=sum(max(0,n-base[k]) for k,n in required.items());flow=0
 while True:
  parent={'S':None};queue=deque(['S'])
  while queue and 'T' not in parent:
   a=queue.popleft()
   for b,n in graph[a].items():
    if n>0 and b not in parent:parent[b]=a;queue.append(b)
  if 'T' not in parent:break
  path=[];b='T'
  while parent[b] is not None:a=parent[b];path.append((a,b));b=a
  n=min(graph[a][b] for a,b in path);flow+=n
  for a,b in path:graph[a][b]-=n;graph[b][a]+=n
 assert flow==need,('Counts cannot preserve owner IDs',flow,need)
 for c,k in groups:counts[c,k]+=graph[('group',c,k)].get(('owner',k),0)
 for r,target in targets.items():
  while sum(n for (c,k),n in counts.items() if label(c)==r)<target:
   choices=[key for key in groups if label(key[0])==r and counts[key]<capacity[key]];assert choices,('Insufficient non-micro cell area',r)
   key=min(choices,key=lambda k:(counts[k]+.5)/groups[k].area);counts[key]+=1
 return counts

def source_islands(original,ids):
 mask=mesh.U([mesh.geometry(original['polygons'][p]) for p in ids]);outside=set(original['land_raster_cache']['polygons'])-set(ids);names=sorted(outside);boxes=[]
 for p in names:
  xy=[q for ring in original['polygons'][p] for q in ring];boxes.append(box(min(x for x,y in xy),min(y for x,y in xy),max(x for x,y in xy),max(y for x,y in xy)))
 tree=STRtree(boxes);result=[]
 for g in mesh.parts(mask):
  if g.area>=500:continue
  if any(g.distance(mesh.geometry(original['polygons'][names[int(j)]]))<1e-7 for j in tree.query(g.envelope.buffer(1e-7))):continue
  result.append(g)
 return result

def repair_fragments(d,report,original):
 ids=set(report['modern_country_of']);shapes={p:mesh.geometry(d.geometry['polygons'][p]) for p in ids}
 inherited=[piece for p in report['original_ids'] for piece in mesh.parts(mesh.geometry(original['polygons'][p]))]
 inherited += [piece for rings in report['modern_domains'].values() for piece in mesh.parts(mesh.geometry(rings))]
 inherited += mesh.parts(mesh.U([mesh.geometry(original['polygons'][p]) for p in report['original_ids']]))
 islands=source_islands(original,report['original_ids'])
 caps={c.get('capital_provinces',{}).get(MAP) for c in d.countries['countries']};edits=[]
 # Heal only microscopic self-seams created by coordinate quantisation. Keep
 # existing exteriors; additions are clipped to the mapped country and checked
 # independently against the unchanged source land union below.
 for p,g in list(shapes.items()):
  pieces=sorted(mesh.parts(g),key=lambda q:-q.area)
  if len(pieces)<2:continue
  main=pieces[0];zone=mesh.geometry(report['modern_domains'][report['modern_country_of'][p]])
  for piece in pieces[1:]:
   if piece.distance(main)>=1e-7:continue
   seam=piece.boundary.intersection(main.boundary.buffer(1e-7));candidate=g.union(seam.buffer(1e-8).intersection(zone));delta=candidate.symmetric_difference(g).area
   if len(mesh.parts(candidate))>=len(mesh.parts(g)):continue
   assert delta<1e-7,('Precision self-seam repair too large',p,delta)
   g=candidate;main=max(mesh.parts(g),key=lambda q:q.area);edits.append(dict(province=p,area=delta,kind='precision self-seam closure',maximum_coordinate_band=1e-8))
  shapes[p]=g
 for attempt in range(1000):
  edit=None
  for p,g in sorted(shapes.items()):
   for piece in sorted(mesh.parts(g),key=lambda q:-q.area)[1:]:
    if any(abs(piece.area-q.area)<1e-8 and piece.symmetric_difference(q).area<1e-8 for q in inherited) or any(piece.difference(q).area<1e-8 for q in islands):continue
    if p in caps and piece.covers(Point(*map(float,d.rows[p][2:4]))):raise ValueError(('Detached capital',p))
    choices=[q for q in shapes if q!=p and report['modern_country_of'][q]==report['modern_country_of'][p] and piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>1e-5]
    if not choices:
     print('Fragment diagnostic',p,piece.area,piece.bounds,sorted((piece.distance(v),q,report['modern_country_of'][q]) for q,v in shapes.items() if q!=p)[:4],sorted((piece.symmetric_difference(q).area,q.area) for q in inherited if piece.envelope.intersects(q.envelope))[:4],flush=True)
     raise ValueError(('Detached mainland piece has no same-country recipient',p,piece.area))
    q=max(choices,key=lambda q:piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length);edit=p,q,piece;break
   if edit:break
  if not edit:break
  p,q,piece=edit
  from shapely.ops import snap
  before=shapes[q].union(piece);joined=shapes[q].union(snap(piece,shapes[q],1e-7)).intersection(mesh.geometry(report['modern_domains'][report['modern_country_of'][p]]))
  if not any(g.area>piece.area*1.01 and g.intersection(piece).area>piece.area*.99 for g in mesh.parts(joined)):
   seam=piece.boundary.intersection(shapes[q].boundary.buffer(1e-7))
   joined=before.union(seam.buffer(1e-8))
   bridge=joined.difference(before)
   assert bridge.area<1e-8,('Country-edge precision bridge too large',p,q,bridge.area)
   for other in shapes:
    if other not in (p,q) and shapes[other].intersects(bridge):shapes[other]=shapes[other].difference(bridge)
  rounding=before.symmetric_difference(joined).area;assert rounding<1e-7,('Fragment seam correction exceeds precision guard',p,q,rounding)
  assert any(g.area>piece.area*1.01 and g.intersection(piece).area>piece.area*.99 for g in mesh.parts(joined)),('Fragment seam not joined',p,q)
  shapes[p]=shapes[p].difference(piece);shapes[q]=joined;edits.append(dict(province=q,from_province=p,area=piece.area,seam_rounding_area=rounding,reason='Detached mainland fragment transferred across shared edge inside modern country; subpixel coordinate seams snapped'))
 else:raise ValueError('Mainland cleanup did not converge')
 for p,g in shapes.items():
  d.geometry['polygons'][p]=exact_pack(g);point=mesh.anchor(g,Point(*map(float,d.rows[p][2:4])));d.rows[p][2:4]=[str(int(point.x)),str(int(point.y))]
 report['islets_preserved_whole'].extend(edits)
 return edits

def repair():
 d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');oldrows=copy.deepcopy(d.rows);original=d.geometry
 from tools.validate_europe_v223 import rows
 d.rows=rows(STAGE/f'maps/{MAP}/wc_world_map.txt');d.geometry=json.loads((STAGE/f'maps/{MAP}/province_polygons.json').read_text(encoding='utf-8'));report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
 for k in d.catalogs:d.catalogs[k]=json.loads((STAGE/'data/scenarios'/k).read_text(encoding='utf-8'))
 edits=repair_fragments(d,report,original)
 from tools import regional_rebuild_v219 as support
 support.STAGE=STAGE;shapes={p:mesh.geometry(v) for p,v in d.geometry['polygons'].items()};support.update_links(d,oldrows,set(report['changed_ids']),shapes,report,original);support.update_catalogs(d,oldrows,set(report['changed_ids']),shapes,report,release='v223');d.validate()
 dump(STAGE/f'maps/{MAP}/province_polygons.json',d.geometry);(STAGE/f'maps/{MAP}/wc_world_map.txt').write_text(d.text().replace('v202 editor export','v223 editor export'),encoding='utf-8');dump(STAGE/'report.json',report)
 for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
 print('Repaired mainland fragments',edits,flush=True)

def main():
 if '--repair-fragments' in sys.argv:repair();return
 if '--bake' in sys.argv:
  from tools.regional_mesh_bake import bake
  bake(ROOT,STAGE,'v223',map_id=MAP);return
 path=ROOT/f'maps/{MAP}/province_polygons.json';digest=hashlib.sha256(path.read_bytes()).hexdigest();assert digest==json.loads((ROOT/'BASELINE_V222.json').read_text(encoding='utf-8-sig'))['sha256'][f'maps/{MAP}/province_polygons.json']
 d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');cs=countries();selected,members,before,targets=selection(d,cs);oldrows=copy.deepcopy(d.rows);original=copy.deepcopy(d.geometry);old={p:mesh.geometry(original['polygons'][p]) for p in selected};zones=domains(old,cs);groups,transfers=front_partition(d,old,zones);counts=allocate(groups,oldrows,selected,targets)
 print('Regional inventory',before,'targets',targets,'modern countries',len(zones),'owner groups',len(groups),'fragment transfers',len(transfers),flush=True)
 if '--inventory' in sys.argv:return
 # The allocation fronts include modern-border reconciliation; unlike owner
 # exemptions they are jointly rebuilt below wherever no mapped boundary exists.
 fronts={k:mesh.U([g for (c,q),g in groups.items() if q==k]) for k in sorted({k for c,k in groups})}
 saved=mesh.restore_island_links,mesh.SOURCE,mesh.organic_cells,mesh.encode_compact
 mesh.restore_island_links=lambda *args:{};mesh.SOURCE=path;mesh.encode_compact=exact_pack;organic=saved[2]
 def safe_cells(*args,**kw):
  kw.update(minimum_area=min(12,args[0].area/(args[1]*2)),roughness=1.,bounded_edges=True)
  tiny=[p for p in mesh.parts(args[0]) if p.area<12];main=mesh.U([p for p in mesh.parts(args[0]) if p.area>=12])
  assert not main.is_empty,('No room for multiple cells',args[1])
  out=organic(main,*args[1:],**kw);cells=out[1]
  for piece in tiny:
   i=min(range(len(cells)),key=lambda i:cells[i].distance(piece));cells[i]=cells[i].union(piece)
  assert abs(sum(g.area for g in cells)-mesh.U(cells).area)<1e-6
  return out[0],cells,out[2]
 mesh.organic_cells=safe_cells
 try:
  report=mesh.author(d,regional=(selected,zones),group_counts=counts,front_shapes=fronts,finalize_cache=False,integer_seeds=True,maximum_curve=.85,partition_directory=STAGE/'regional_partitions',national_borders=False)
 finally:mesh.restore_island_links,mesh.SOURCE,mesh.organic_cells,mesh.encode_compact=saved
 assert not report['removed_ids'];assert len(report['new_ids'])==sum(targets.values())-len(selected)
 renames={};reserved=set(oldrows)
 for p in report['new_ids']:q=next_id(reserved,MAP);reserved.add(q);renames[p]=q
 def convert(v):
  if isinstance(v,str):return renames.get(v,v)
  if isinstance(v,list):return [convert(x) for x in v]
  if isinstance(v,dict):return {renames.get(k,k):convert(x) for k,x in v.items()}
  return v
 d.rows={renames.get(p,p):convert(r) for p,r in d.rows.items()}
 for r in d.rows.values():r[5]=';'.join(sorted(renames.get(q,q) for q in filter(None,r[5].split(';'))))
 d.geometry['polygons']={renames.get(p,p):v for p,v in d.geometry['polygons'].items()};d.catalogs=convert(d.catalogs);report=convert(report);report['mapped_edges']={k:'|'.join(sorted(renames.get(p,p) for p in v.split('|'))) for k,v in report['mapped_edges'].items()}
 regional=set(report['changed_ids']);country_of=dict(report['states']);report['allocation_states']=dict(country_of)
 # Reconcile only newly detached tips, within their modern country. Real source
 # islands remain whole and cannot be transferred across a modern boundary.
 shapes={p:mesh.geometry(d.geometry['polygons'][p]) for p in regional};inherited=[piece for g in old.values() for piece in mesh.parts(g)];reconciled=[]
 for attempt in range(1000):
  edit=None
  for p,g in shapes.items():
   for piece in sorted(mesh.parts(g),key=lambda g:-g.area)[1:]:
    if any(abs(piece.area-q.area)<1e-8 and piece.symmetric_difference(q).area<1e-8 for q in inherited) or any(piece.difference(q).area<1e-8 for q in islands):continue
    choices=[q for q in shapes if q!=p and country_of[q]==country_of[p] and owner(d.rows[q])==owner(d.rows[p]) and piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>1e-5]
    if not choices:continue
    q=max(choices,key=lambda q:piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length);edit=p,q,piece;break
   if edit:break
  if not edit:break
  p,q,piece=edit;shapes[p]=shapes[p].difference(piece);shapes[q]=shapes[q].union(piece);reconciled.append(dict(province=q,from_province=p,area=piece.area))
 for p,g in shapes.items():
  d.geometry['polygons'][p]=exact_pack(g);point=mesh.anchor(g,Point(*map(float,d.rows[p][2:4])));d.rows[p][2:4]=[str(int(point.x)),str(int(point.y))]
 print('Country partition and location anchors reconciled',flush=True)
 # All modern country edges are data constraints, regardless of tag. National
 # curves may change any other shared front; reject moves across these guides.
 from tools import national_only_v220 as national,geographic_borders_v166 as guides
 original_front,original_pair=national.replace_front,guides.replace_pair
 def constrain(fn):
  def call(a,b,line,guide,anchors,*args,**kw):
   result=fn(a,b,line,guide,anchors,*args,**kw)
   if result is None:return None
   for source,target in zip((a,b),result[0]):
    if len(mesh.parts(target))>len(mesh.parts(source)):return None
    candidates=[c for c,z in zones.items() if source.difference(z).area<1e-7]
    if candidates and not any(target.difference(zones[c]).area<1e-7 for c in candidates):return None
   return result
  return call
 national.replace_front=constrain(original_front);guides.replace_pair=constrain(original_pair)
 try:
  features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8-sig'))['features'];features=[f for f in features if any(5<=x<=33 and 34<=y<=56 for x,y in f['coordinates'])]
  fits=guides.naturalize(d,features,limit=len(regional),excluded=set(d.rows)-regional,pair_filter=lambda a,b:bool({a,b}&regional),pack=exact_pack)
  fronts_report=national.rebuild(d,selected=regional,precision=1e-9,exclude_pairs=[e['provinces'] for e in fits]);fronts_report['geographic_fits']=fits
 finally:national.replace_front=original_front;guides.replace_pair=original_pair
 changed=regional|set(fronts_report['changed_ids'])|{p for e in fits for p in e['provinces']};extra=changed-regional;report['front_neighbours']=sorted(extra);report['states']={p:label(c) for p,c in country_of.items()}
 for p in extra:report['states'][p]='Front neighbour'
 report.update(release='v223',map=MAP,source_sha256=digest,changed_ids=sorted(changed),selected_ids=sorted(regional),selected_regions={r:sorted(p for p,c in country_of.items() if label(c)==r) for r in targets},region_source_ids={r:sorted(p for p,v in members.items() if v==r) for r in before if r!='Context'},original_ids=sorted(selected|extra),national_fronts=fronts_report,geographic_province_fits=[],budgets={r:dict(before=before[r],after=len([c for c in country_of.values() if label(c)==r])) for r in targets},modern_country_of=country_of,modern_domains={c:exact_pack(g) for c,g in zones.items()},modern_fragment_transfers=transfers,islets_preserved_whole=reconciled,bake_groups=[sorted(changed)],policy='Modern country constrained joint organic remesh; no tag-border exemption; unchanged source coast/water.')
 repair_fragments(d,report,original)
 for r,n in targets.items():assert report['budgets'][r]['after']==n
 from tools import regional_rebuild_v219 as support
 support.STAGE=STAGE;shapes={p:mesh.geometry(v) for p,v in d.geometry['polygons'].items()};support.update_links(d,oldrows,changed,shapes,report,original)
 for p in report['new_ids']:
  donor=max(report['overlap_areas'][p],key=report['overlap_areas'][p].get);next(a for a in d.catalogs['areas.json']['maps'][MAP]['areas'].values() if donor in a['provinces'])['provinces'].append(p)
  markets=d.catalogs['historical_markets.json'].get('assignments',{}).get(MAP,{})
  if donor in markets:markets[p]=markets[donor]
 support.update_catalogs(d,oldrows,changed,shapes,report,release='v223');d.validate()
 dump(STAGE/f'maps/{MAP}/province_polygons.json',d.geometry);(STAGE/f'maps/{MAP}/wc_world_map.txt').write_text(d.text().replace('v202 editor export','v223 editor export'),encoding='utf-8');dump(STAGE/'report.json',report)
 for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
 print('Staged',report['budgets'],'new',len(report['new_ids']),'fronts',len(fronts_report['cartographic_fits']),flush=True)
if __name__=='__main__':main()
