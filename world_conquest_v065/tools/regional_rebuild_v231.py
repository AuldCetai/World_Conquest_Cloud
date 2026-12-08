"""Offline v231 regional authoring; staged data only, never imported by runtime."""
import argparse,copy,hashlib,json,math,sys
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import shapefile
from shapely.geometry import Point,box,shape
from shapely.strtree import STRtree
from tools import us_states_v186 as mesh
from tools.cleanup_fronts_v221 import exact_pack
from tools.southward_v216 import dump
from core.map_editor_document import MapDocument
from core.province_names import next_id
RELEASE='v231'
WORKSPACE=None
REGION_SPECS=None

def stage_for(map_id):return Path(WORKSPACE)/'candidate' if WORKSPACE else ROOT/f'validation_current/rebuild_{RELEASE}_{map_id}_candidate'

def home_countries():
 return {s['name']:s['country'] for s in REGION_SPECS} if REGION_SPECS is not None else {'Canada':'Canada','Alaska':'United States of America','Siberia':'Russia','Persia':'Iran'}
def is_land(row):return row[1] not in ('Sea Zone','Ocean')
def blocked(row):return bool(json.loads(row[12]).get('impassable'))
def owner(row):return row[4],json.loads(row[10])['tag']

def reference_countries(map_id):
 from tools.regional_rebuild_v187 import SOURCE
 return {sr.record.as_dict()['ADMIN']:mesh.projected(map_id,shape(sr.shape.__geo_interface__)) for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()}

def select_regions(document,countries):
 m=document.map_id
 if REGION_SPECS is not None:
  masks={s['name']:countries[s['country']] for s in REGION_SPECS}
  for s in REGION_SPECS:
   if 'bounds' in s:masks[s['name']]=masks[s['name']].intersection(mesh.projected(m,box(*s['bounds'])))
  members={}
  for p,row in document.rows.items():
   if not is_land(row):continue
   point=Point(*map(float,row[2:4]));matches=[name for name,mask in masks.items() if mask.covers(point)]
   if len(matches)>1:raise ValueError(('Overlapping region selections',p,matches))
   if matches:members[p]=matches[0]
  counts=Counter(members.values());ratios={s['name']:s.get('count_ratio',1.) for s in REGION_SPECS}
  if set(counts)!=set(ratios):raise ValueError(('Empty region selection',set(ratios)-set(counts)))
  return members,dict(counts),{name:round(n*ratios[name]) for name,n in counts.items()}
 masks={'Alaska':countries['United States of America'].intersection(mesh.projected(m,box(-180,50,-129.8,85))), 'Canada':countries['Canada']}
 if m=='world_1400':masks.update(Siberia=countries['Russia'].intersection(mesh.projected(m,box(60,40,180,90))),Persia=countries['Iran'])
 members={}
 for p,row in document.rows.items():
  if not is_land(row):continue
  point=Point(*map(float,row[2:4]))
  for name,mask in masks.items():
   if mask.covers(point):members[p]=name;break
 counts=Counter(members.values());targets={r:round(n*({'Siberia':.65,'Canada':.8}.get(r,1))) for r,n in counts.items()}
 return members,dict(counts),targets

def country_domains(old,countries):
 mask=mesh.U(list(old.values()));remaining=mask;zones={}
 # Disjoint sequential overlay avoids coincident modern-reference slivers
 # being assigned to two countries or lost in a many-country dissolve.
 candidates=sorted((name for name,g in countries.items() if g.intersects(mask)),key=lambda name:-countries[name].intersection(mask).area)
 for name in candidates:
  cut=mesh.U(mesh.parts(remaining.intersection(countries[name])))
  if cut.area<12:continue
  zones[name]=cut;remaining=mesh.U(mesh.parts(remaining.difference(cut)))
 additions=defaultdict(list);names=list(zones);tree=STRtree([zones[q] for q in names])
 for piece in mesh.parts(remaining):
  q=names[int(tree.nearest(piece.representative_point()))];additions[q].append(piece)
 for q,pieces in additions.items():zones[q]=mesh.U([zones[q]]+pieces)
 result=mesh.U(list(zones.values()));missing=mask.difference(result);extra=result.difference(mask)
 # Keep residuals positive and explicit rather than simplifying the coast.
 additions=defaultdict(list)
 for piece in mesh.parts(missing):
  q=names[int(tree.nearest(piece.representative_point()))];additions[q].append(piece)
 for q,pieces in additions.items():zones[q]=mesh.U([zones[q]]+pieces)
 if extra.area>0:zones={q:g.intersection(mask) for q,g in zones.items()}
 error=mask.symmetric_difference(mesh.U(list(zones.values()))).area
 print('Modern domain union error',error,flush=True)
 assert error<1e-6,error
 return zones

def reconcile_region_edges(document,members,countries):
 """Joint modern-country allocation, including adjacent selected regions."""
 from shapely.ops import snap
 from shapely.prepared import prep
 home=home_countries()
 selected=set(members);shapes={p:mesh.U(mesh.parts(mesh.geometry(v))) for p,v in document.geometry['polygons'].items() if is_land(document.rows[p])}
 names=[p for p,g in shapes.items() if not g.is_empty];country_names=list(countries);country_tree=STRtree([countries[c] for c in country_names]);prepared={c:prep(g) for c,g in countries.items()}
 foreign={}
 for p,region in sorted(members.items()):
  if blocked(document.rows[p]) or prepared[home[region]].covers(shapes[p]):continue
  refs=[countries[country_names[int(i)]] for i in country_tree.query(shapes[p]) if country_names[int(i)]!=home[region]]
  piece=mesh.U(mesh.parts(shapes[p].intersection(mesh.U(refs))))
  if piece.area>1e-8:foreign[p]=piece
 extra=set();edits=[]
 for iteration in range(50):
  spatial=STRtree([shapes[p] for p in names]);moved=0
  for p,remaining_foreign in list(foreign.items()):
   region=members[p]
   for piece in mesh.parts(remaining_foreign):
    if piece.area<1e-8:continue
    choices=[names[int(i)] for i in spatial.query(piece.envelope.buffer(1e-7))]
    choices=[q for q in choices if q!=p and not blocked(document.rows[q]) and (q not in members or home[members[q]]!=home[region]) and piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>1e-5]
    # Selected Canada and Alaska must exchange their foreign-side pieces.
    # A frozen cohort boundary would strand the Alaska mainland panhandle.
    choices=[q for q in choices if q not in members or piece.difference(countries[home[members[q]]]).area<1e-8]
    if not choices:continue
    q=max(choices,key=lambda q:(owner(document.rows[q])==owner(document.rows[p]),piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length))
    remainder=mesh.U(mesh.parts(shapes[p].difference(piece)))
    if remainder.area<1e-8:continue
    joined=mesh.U(mesh.parts(shapes[q].union(snap(piece,shapes[q],1e-7))))
    if len(mesh.parts(joined))>len(mesh.parts(shapes[q])):continue
    assert shapes[q].union(piece).symmetric_difference(joined).area<1e-7
    shapes[p]=remainder;shapes[q]=joined;foreign[p]=mesh.U(mesh.parts(foreign[p].difference(piece)));moved+=1
    if q not in selected:extra.add(q)
    edits.append(dict(from_province=p,province=q,area=piece.area))
  print('Joint regional border pass',iteration,'transfers',moved,flush=True)
  if not moved:break
 else:raise ValueError('Regional country allocation did not converge')
 for p in selected|extra:document.geometry['polygons'][p]=exact_pack(shapes[p])
 return extra,edits

def apportion(weights,total):
 """Deterministic area allocation with one province per retained geographic group."""
 if total<len(weights):raise ValueError(('Count below connected ownership groups',total,len(weights)))
 result=dict.fromkeys(weights,1)
 for _ in range(total-len(weights)):
  key=max(weights,key=lambda k:(weights[k]/(result[k]+.5),str(k)))
  result[key]+=1
 return result

def partition_cells(mask,count,**options):
 """Partition substantial landmasses separately; retain genuine offshore islets."""
 organic=partition_cells.original
 if count==1:return [mesh.anchor(mask)],[mask],None
 pieces=sorted(mesh.parts(mask),key=lambda p:-p.area)
 # Allocate at least one cell to each substantial component, never invent a
 # tiny island province to satisfy a numerical cell budget.
 threshold=max(12,mask.area/count*.18)
 major=pieces[:min(count,sum(p.area>=threshold for p in pieces))] or pieces[:1]
 small=[p for p in pieces if all(p is not q for q in major)]
 budgets=apportion({i:p.area for i,p in enumerate(major)},count)
 cells=[];amplitudes=[]
 for i,piece in enumerate(major):
  n=budgets[i]
  if n==1:cells.append(piece);continue
  options.update(minimum_area=min(12,piece.area/n*.15),roughness=1.,bounded_edges=True,allow_straight_fallback=False)
  points,local,amplitude=organic(piece,n,**options)
  cells.extend(local);amplitudes.append(amplitude)
 for piece in small:
  i=min(range(len(cells)),key=lambda i:cells[i].distance(piece));cells[i]=cells[i].union(piece)
 assert len(cells)==count
 assert abs(sum(p.area for p in cells)-mesh.U(cells).area)<1e-6
 return [mesh.anchor(p) for p in cells],cells,max(amplitudes,default=0)

def repair_mainland_fragments(document,ids,domains,allowed=None):
 """Move detached mainland pieces across a real shared edge; never bridge water."""
 from shapely.ops import snap
 shapes={p:mesh.geometry(document.geometry['polygons'][p]) for p in ids}
 edits=[]
 for iteration in range(1000):
  if iteration%25==0:print('Mainland fragment pass',iteration,flush=True)
  names=list(shapes);tree=STRtree([shapes[p] for p in names])
  edit=None
  for p,g in sorted(shapes.items()):
   pieces=sorted(mesh.parts(g),key=lambda q:-q.area)
   anchor=Point(*map(float,document.rows[p][2:4]));pieces.sort(key=lambda q:(not q.covers(anchor),-q.area))
   for piece in pieces[1:]:
    if piece.area<1e-8:continue # below the independent topology audit precision
    near=[names[int(i)] for i in tree.query(piece.envelope.buffer(1e-7))]
    choices=[q for q in near if q!=p and (domains[q]==domains[p] or domains[q]=='Context' or piece.area<1e-6 or (allowed is not None and piece.difference(allowed[q]).area<1e-8)) and piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>1e-5]
    if not choices:continue # true offshore component, not a disconnected mainland fragment
    # The recipient must actually attach to this piece, not merely be the nearest centroid.
    q=max(choices,key=lambda q:(owner(document.rows[q])==owner(document.rows[p]),piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length))
    joined=mesh.U(mesh.parts(shapes[q].union(snap(piece,shapes[q],1e-7))))
    if len(mesh.parts(joined))>=len(mesh.parts(shapes[q]))+1:continue
    remaining=g.difference(piece)
    if remaining.is_empty:continue
    edit=p,q,piece,remaining,joined;break
   if edit:break
  if edit is None:break
  p,q,piece,remaining,joined=edit
  if iteration%25==0:print('Mainland fragment transfer',p,q,piece.area,flush=True)
  assert shapes[q].union(piece).symmetric_difference(joined).area<1e-7
  shapes[p]=remaining;shapes[q]=joined;edits.append(dict(from_province=p,province=q,area=piece.area))
 else:raise ValueError('Mainland cleanup did not converge')
 for p,g in shapes.items():
  document.geometry['polygons'][p]=exact_pack(g)
 return edits

def reconcile_catalogs(document,old_rows,report):
 removed=set(report['removed_ids']);aliases={}
 for p in removed:
  choices={q:values[p] for q,values in report['overlap_areas'].items() if p in values}
  aliases[p]=max(choices,key=choices.get)
 # Retire removed IDs in every coordinated catalogue, not just map rows.
 for name in ('historical_demographics_1400.json','province_names.json'):
  values=document.catalogs[name]['maps'][document.map_id]
  for p in removed:values.pop(p,None)
 regions=document.catalogs['regions.json']['maps'][document.map_id]['regions']
 for value in regions.values():value['provinces']=[p for p in value['provinces'] if p in document.rows]
 areas=document.catalogs['areas.json']['maps'][document.map_id]['areas']
 for key,value in list(areas.items()):
  value['provinces']=[p for p in value['provinces'] if p in document.rows]
  value['links']=[[a,b] for a,b in value.get('links',[]) if a in document.rows and b in document.rows]
  if not value['provinces']:areas.pop(key)
 markets=document.catalogs['historical_markets.json'];assignment=markets.get('assignments',{}).get(document.map_id,{})
 for p in removed:assignment.pop(p,None)
 for hub in markets['maps'][document.map_id]:hub['province']=aliases.get(hub['province'],hub['province'])
 report['retired_id_replacements']=aliases


def rebuild(map_id):
 stage=stage_for(map_id)
 if (stage/'report.json').exists():
  recorded=json.loads((stage/'report.json').read_text(encoding='utf-8'))['source_sha256']
  actual=hashlib.sha256((ROOT/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest()
  if recorded!=actual:raise ValueError('Candidate belongs to a different source baseline; do not apply the reduction twice')
 document=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt')
 original=copy.deepcopy(document.geometry);old_rows=copy.deepcopy(document.rows)
 countries=reference_countries(map_id);members,before,targets=select_regions(document,countries)
 context,edge_transfers=reconcile_region_edges(document,members,countries)
 selected={p for p in members if not blocked(old_rows[p])}
 protected=set(members)-selected
 old={p:mesh.geometry(document.geometry['polygons'][p]) for p in selected}
 zones={};groups={}
 for region in before:
  home=home_countries()[region]
  local=country_domains({p:old[p] for p in selected if members[p]==region},{home:countries[home]})
  for country,zone in local.items():
   name=region+'@'+country;zones[name]=zone
   for key in sorted({owner(old_rows[p]) for p in selected if members[p]==region}):
    front=mesh.U([old[p] for p in selected if members[p]==region and owner(old_rows[p])==key])
    cut=mesh.U(mesh.parts(front.intersection(zone)))
    if cut.area>1e-7:groups[name,key]=cut
 counts={}
 for region,total in targets.items():
  weights={k:g.area for k,g in groups.items() if k[0].split('@')[0]==region}
  counts.update(apportion(weights,total-sum(members[p]==region for p in protected)))
 print(map_id,'inventory',before,'targets',targets,'owner groups',len(groups),flush=True)
 if '--inventory' in sys.argv:return
 fronts={key:mesh.U([g for (name,k),g in groups.items() if key==k]) for key in {key for name,key in groups}}
 saved=mesh.organic_cells,mesh.encode_compact,mesh.restore_island_links,mesh.SOURCE
 partition_cells.original=mesh.organic_cells;mesh.organic_cells=partition_cells;mesh.encode_compact=exact_pack;mesh.restore_island_links=lambda *args:{};mesh.SOURCE=ROOT/f'maps/{map_id}/province_polygons.json'
 try:
  report=mesh.author(document,regional=(selected,zones),group_counts=counts,front_shapes=fronts,finalize_cache=False,integer_seeds=True,maximum_curve=.9,partition_directory=stage/'partitions',national_borders=False)
 finally:mesh.organic_cells,mesh.encode_compact,mesh.restore_island_links,mesh.SOURCE=saved
 # IDs keep their standardized form; new allocations never reuse retired IDs.
 renames={};reserved=set(old_rows)
 for p in report['new_ids']:
  q=next_id(reserved,map_id);reserved.add(q);renames[p]=q
 if renames:
  def rename(value):
   if isinstance(value,str):return renames.get(value,value)
   if isinstance(value,list):return [rename(v) for v in value]
   if isinstance(value,dict):return {renames.get(k,k):rename(v) for k,v in value.items()}
   return value
  document.rows=rename(document.rows)
  for row in document.rows.values():row[5]=';'.join(sorted(renames.get(q,q) for q in filter(None,row[5].split(';'))))
  document.geometry['polygons']={renames.get(k,k):v for k,v in document.geometry['polygons'].items()}
  document.catalogs=rename(document.catalogs);document.countries=rename(document.countries)
  report=rename(report);report['mapped_edges']={k:'|'.join(sorted(renames.get(q,q) for q in v.split('|'))) for k,v in report['mapped_edges'].items()}
 for p in report['new_ids']:
  donor=max(report['overlap_areas'][p],key=report['overlap_areas'][p].get)
  areas=document.catalogs['areas.json']['maps'][map_id]['areas']
  next(a for a in areas.values() if donor in a['provinces'])['provinces'].append(p)
  memberships=document.catalogs['historical_markets.json'].get('assignments',{}).get(map_id,{})
  if donor in memberships:memberships[p]=memberships[donor]
 report['front_neighbours']=[];regional=set(report['changed_ids']);allocations=dict(report['states'])
 transfers=repair_mainland_fragments(document,regional,allocations)
 print('Regional mainland reconciliation complete',map_id,len(transfers),flush=True)
 from tools.geographic_borders_v166 import naturalize
 features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
 guides=naturalize(document,features,limit=len(regional),excluded=set(document.rows)-regional,pack=exact_pack,
   pair_filter=lambda a,b:allocations[a]==allocations[b])
 print('Geographic border fits complete',map_id,len(guides),flush=True)
 from tools import national_only_v220
 fronts_report=national_only_v220.rebuild(document,selected=regional,
  exclude_pairs=[edit['provinces'] for edit in guides],
  pair_filter=lambda a,b:(a in regional or b in regional) and (a not in regional or b not in regional or allocations[a]==allocations[b]) and old_rows.get(a,document.rows[a])[4]!=old_rows.get(b,document.rows[b])[4])
 changed=regional|set(fronts_report['changed_ids'])|context;extra=changed-regional
 report.update(release=RELEASE,map=map_id,source_sha256=hashlib.sha256((ROOT/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest(),
  changed_ids=sorted(changed),original_ids=sorted(selected|extra),front_neighbours=sorted(extra),allocation_states=allocations,
  national_fronts=fronts_report,geographic_province_fits=guides,islets_preserved_whole=transfers+edge_transfers,
  bake_groups=[sorted(changed)],region_source_ids={r:sorted(p for p,v in members.items() if v==r) for r in before},
  protected_ids=sorted(protected),budgets={r:dict(before=n,target=targets[r],after=targets[r]) for r,n in before.items()},
  modern_domains={k:exact_pack(g) for k,g in zones.items()},modern_country_of=allocations,
  policy='Modern country constraints; shared historical tag fronts rebuilt; coast and sea-zone geometry retained.')
 for p in extra:report['states'][p]='Front neighbour'
 reconcile_catalogs(document,old_rows,report)
 from tools import regional_rebuild_v219 as support
 support.STAGE=stage
 shapes={p:mesh.geometry(value) for p,value in document.geometry['polygons'].items()}
 # Source links incident to removed IDs already have explicit overlap remapping.
 support.update_links(document,old_rows,changed,shapes,report,original)
 metadata=json.loads((stage/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
 metadata={k:v for k,v in metadata.items() if not set(k.split('|'))&set(report['removed_ids'])}
 dump(stage/'data/content/wc_connection_types.json',metadata)
 support.update_catalogs(document,old_rows,changed,shapes,report,release=RELEASE)
 document.validate()
 dump(stage/f'maps/{map_id}/province_polygons.json',document.geometry)
 (stage/f'maps/{map_id}/wc_world_map.txt').write_text(document.text(),encoding='utf-8')
 for k,v in document.catalogs.items():dump(stage/'data/scenarios'/k,v)
 dump(stage/'data/countries'/document.country_file,document.countries);dump(stage/'report.json',report)
 print('Geometry staged',map_id,report['budgets'],'retired',len(report['removed_ids']),flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--map',default='world_1400',choices=('world_1400','north_america'));parser.add_argument('--inventory',action='store_true');args=parser.parse_args();rebuild(args.map)
