"""Map-guided local regional remesh: France+15, Germany+13; no new slivers."""
import sys,json,copy,hashlib,math,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.append(str(ROOT.parent/'research_v104/vendor'))
from tools.regional_rebuild_v198 import MapDocument,geometry,U,parts,eligible,COUNTRIES,projected
from tools.us_states_v186 import author,anchor
from tools.southern_prototype_v185 import organic_cells,remesh_cache,dump
from tools.austria_v201 import attach
from tools.topology_repair_v199 import export
from tools.compact_land_fills_v195 import compact
from tools.environment_areas_v197 import fit_centres
from core.areas import repair_document_areas
from core.editor_memberships import validate_market_catalog
from shapely.geometry import LineString
from shapely.ops import split
from shapely.strtree import STRtree
STAGE=ROOT/'validation_current/france_germany_v202_candidate'
def key(row):return row[4],json.loads(row[10])['tag']
def safe(g,minimum):
 if g.geom_type!='Polygon' or not g.is_valid or g.area<minimum or g.buffer(-.4).is_empty:return False
 if g.area/max(g.length,1)<.6:return False
 try:anchor(g)
 except ValueError:return False
 return True
def select(d):
 masks={c:projected(d.map_id,COUNTRIES[c]) for c in ('France','Germany')};selected={};shapes={}
 for p,r in d.rows.items():
  if not eligible(r):continue
  x,y=map(float,r[2:4])
  if not 1400<x<1700 or not 210<y<460:continue
  g=geometry(d.geometry['polygons'][p]);country=max(masks,key=lambda c:g.intersection(masks[c]).area)
  if g.intersection(masks[country]).area>g.area*.5:selected[p]=country;shapes[p]=g
 return selected,shapes
def guided(domain,count,lines,features,tree):
 minimum=max(8.,domain.area/(count*6));cells=[domain];used=[]
 while len(cells)<count:
  choices=[]
  for i,g in enumerate(cells):
   for j in tree.query(g):
    j=int(j)
    try:cuts=parts(split(g,lines[j]))
    except Exception:continue
    if not 2<=len(cuts)<=count-len(cells)+1 or not all(safe(p,minimum) for p in cuts):continue
    score=min(p.area for p in cuts)/max(p.area for p in cuts)
    if features[j]['kind']=='river':score*=1.15
    choices.append((score,i,j,cuts))
  if choices:
   _,i,j,cuts=max(choices,key=lambda v:v[0]);cells[i:i+1]=cuts
   used.append(dict(name=features[j]['name'],kind=features[j]['kind']));continue
  # Only unsupported internal lines receive organic shared-edge irregularity.
  i=max(range(len(cells)),key=lambda i:cells[i].area);g=cells[i];required=count-len(cells)+1
  for attempt in range(16):
   try:
    _,cuts,amplitude=organic_cells(g,required,minimum_area=minimum,allow_straight_fallback=False,integer_seeds=True,maximum_amplitude=.7,seed=202+attempt*7919)
    cuts=list(attach({str(i):v for i,v in enumerate(cuts)},g).values())
    if all(safe(p,minimum) for p in cuts):break
   except ValueError:continue
  else:raise ValueError(('No safe non-micro organic partition',g.area,count))
  cells[i:i+1]=cuts;used.append(dict(name='Organic shared-edge remesh',kind='organic',amplitude=amplitude))
 assert len(cells)==count and U(cells).symmetric_difference(domain).area<1e-6
 return cells,used,minimum
def main():
 baseline=json.loads((ROOT/'BASELINE_V201.json').read_text())
 for name in ('wc_world_map.txt','province_polygons.json'):
  rel='maps/world_1400/'+name;assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel]
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');old=copy.deepcopy(d.geometry);oldrows=copy.deepcopy(d.rows)
 inventory,shapes=select(d);before=collections.Counter(inventory.values());target={c:math.ceil(n*1.2) for c,n in before.items()};print('Regional counts',dict(before),'targets',target,flush=True)
 features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
 # Reuse stored geographic/administrative source guides, not random jaggedness
 # on borders that are already mapped to a real feature.
 features=[f for f in features if f['kind'] in ('river','modern province boundary','modern country boundary','lake shore') and any(-7<x<16 and 41<y<56 for x,y in f['coordinates'])]
 from tools.geographic_borders_v166 import project
 lines=[LineString([project(d.map_id,*p) for p in f['coordinates']]) for f in features];tree=STRtree(lines)
 used=set();clusters=[];zones={};counts={};members={};selected=set()
 for country in sorted(before):
  for number in range(target[country]-before[country]):
   choices=[p for p in shapes if inventory[p]==country and p not in used and safe(shapes[p],32)]
   p=max(choices,key=lambda p:shapes[p].area)
   neighbours=[q for q in shapes if q not in used and q!=p and inventory[q]==country and key(d.rows[q])==key(d.rows[p]) and shapes[p].boundary.intersection(shapes[q].boundary).length>1 and safe(shapes[q],20) and shapes[p].union(shapes[q]).geom_type=='Polygon']
   q=max(neighbours,key=lambda q:shapes[q].area/max(shapes[p].union(shapes[q]).length,1)) if neighbours else None
   ids={p,q} if q else {p};domain=U([shapes[v] for v in ids]);n=len(ids)+1
   cells,guides,minimum=guided(domain,n,lines,features,tree)
   label=f'{country} local{number+1:02d}'
   for i,g in enumerate(cells):
    name=f'{label} cell{i+1}';zones[name]=g;counts[(name,key(d.rows[p]))]=1
   for v in ids:members[v]=country
   used.update(ids);selected.update(ids);clusters.append(dict(region=country,original_ids=sorted(ids),cells=n,guides=guides,minimum_area=minimum))
   print('Planned',label,len(ids),'->',n,'guides',[v['name'] for v in guides],flush=True)
 rec=author(d,(selected,zones),prefix='FranceGermany202',integer_seeds=True,finalize_cache=False,group_counts=counts,partition_directory=STAGE/'partitions')
 assert not rec['removed_ids'] and rec['after']-rec['before']==28
 rec.update(release='v202',regional_before=dict(before),regional_after=target,regional_selection=inventory,clusters=clusters,minimum_new_area=8.,sources=['https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/','https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/'])
 rec['source_url']=rec['sources'][0];rec['source_sha256']=hashlib.sha256((ROOT/'data/scenarios/geographic_border_guides.json').read_bytes()).hexdigest();rec['source_baseline']='v201'
 rec.pop('district_of_columbia',None);rec.pop('coastal_extension',None)
 rec['regional_result']={p:c for p,c in inventory.items() if p not in selected}
 for p,label in rec['states'].items():rec['regional_result'][p]=label.split(' local')[0]
 assert collections.Counter(rec['regional_result'].values())==collections.Counter(target)
 new={p:geometry(d.geometry['polygons'][p]) for p in rec['changed_ids']}
 assert all(safe(g,8.) for g in new.values())
 # Ordinary land movement follows physical adjacency; explicit water/corridor
 # exploration links remain independently registered.
 meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text())
 meta={rec['mapped_edges'].get(k,k):v for k,v in meta.items()};meta.update(rec['restored_island_links'])
 allshapes={p:geometry(rs) for p,rs in d.geometry['polygons'].items() if d.rows[p][1] not in ('Sea Zone','Ocean')}
 for p in new:
  for q in list(filter(None,d.rows[p][5].split(';'))):
   if q not in allshapes or '|'.join(sorted((p,q))) in meta:continue
   if allshapes[p].boundary.intersection(allshapes[q].boundary).length<=.001:
    d.rows[p][5]=';'.join(v for v in d.rows[p][5].split(';') if v!=q);d.rows[q][5]=';'.join(v for v in d.rows[q][5].split(';') if v!=p)
 assert all(d.rows[p][5] for p in new)
 fit_centres(d,d.catalogs['historical_markets.json']['maps'][d.map_id]);repair_document_areas(d,preserve_links=False);validate_market_catalog(d)
 d.geometry['land_raster_cache']=remesh_cache(old,d.geometry,selected,new,diagnostics=STAGE/'fills')
 for p in new:d.geometry['land_raster_cache']['polygons'][p]=compact(d.geometry['land_raster_cache']['polygons'][p])[0]
 d.geometry['land_raster_cache']['authoring_release']='v202';export(d,rec,STAGE);dump(STAGE/'data/content/wc_connection_types.json',meta)
 from tools import build_render_outlines
 from core.editor_boundaries import cached_segments
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:rec['borders']=build_render_outlines.build('world_1400')
 finally:build_render_outlines.ROOT=prior
 d=MapDocument(STAGE/'maps/world_1400/wc_world_map.txt');d.catalogs={p.name:json.loads(p.read_text(encoding='utf-8')) for p in (STAGE/'data/scenarios').glob('*.json')}
 edges=[tuple(v) for v in cached_segments(d).values() if len(v)==2 and all(d.rows[p][1] not in ('Sea Zone','Ocean') for p in v)]
 repair_document_areas(d,edges,preserve_links=False);validate_market_catalog(d);export(d,rec,STAGE);dump(STAGE/'report.json',dict(release='v202',maps=[rec]));print('CANDIDATE COMPLETE',flush=True)
if __name__=='__main__':main()
