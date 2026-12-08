"""Split the two largest Austrian provinces into eight map-guided cells."""
import sys,json,copy,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.append(str(ROOT.parent/'research_v104/vendor'))
from tools.regional_rebuild_v198 import MapDocument,geometry,projected,parts,U,author,dump
from tools.southern_prototype_v185 import remesh_cache
from tools.compact_land_fills_v195 import compact
from tools.topology_repair_v199 import export
from core.areas import repair_document_areas
from core.editor_memberships import validate_market_catalog
from shapely.geometry import shape
from shapely.ops import split,linemerge
import shapefile
STAGE=ROOT/'validation_current/austria_v201_candidate'

def clean(g):return U(parts(g))
def attach(zones,domain):
 # Allocate exact source-guide remainder to the touching zone, never introduce gaps.
 remaining=clean(domain.difference(U(list(zones.values()))))
 for piece in sorted(parts(remaining),key=lambda p:-p.area):
  q=max(zones,key=lambda q:(piece.boundary.intersection(zones[q].boundary).length,-piece.distance(zones[q])))
  zones[q]=clean(zones[q].union(piece))
 for _ in range(30):
  changed=False
  for q in list(zones):
   ps=sorted(parts(zones[q]),key=lambda g:-g.area)
   for piece in ps[1:]:
    choices=[r for r in zones if r!=q and piece.boundary.intersection(zones[r].boundary).length>1e-7]
    if not choices:continue
    r=max(choices,key=lambda r:piece.boundary.intersection(zones[r].boundary).length)
    zones[q]=clean(zones[q].difference(piece));zones[r]=clean(zones[r].union(piece));changed=True
  if not changed:break
 return zones

def main():
 baseline=json.loads((ROOT/'BASELINE_V200.json').read_text())
 for name in ('wc_world_map.txt','province_polygons.json'):
  rel='maps/world_1400/'+name;assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel]
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');old=copy.deepcopy(d.geometry)
 selected=sorted([p for p,r in d.rows.items() if r[4]=='AUST'],key=lambda p:-geometry(d.geometry['polygons'][p]).area)[:2]
 domains=[geometry(old['polygons'][p]) for p in selected]
 admin={v.record.as_dict()['iso_3166_2']:projected('world_1400',shape(v.shape.__geo_interface__)) for v in shapefile.Reader(str(ROOT.parent/'research_v198/ne_10m_admin_1_states_provinces.zip')).iterShapeRecords() if v.record.as_dict().get('admin')=='Austria'}
 east=domains[0];west=domains[1]
 zones=attach({'Lower Austria':clean(east.intersection(admin['AT-3'].union(admin['AT-9']))),'Upper Austria':clean(east.intersection(admin['AT-4'])),'Styria':clean(east.intersection(admin['AT-6'])),'Carinthian fringe':clean(east.intersection(admin['AT-2']))},east)
 vor=clean(west.intersection(admin['AT-8']));tirol=clean(west.intersection(admin['AT-7']))
 inn=U([projected('world_1400',shape(v.shape.__geo_interface__)) for v in shapefile.Reader(str(ROOT.parent/'research_v166/ne_10m_rivers_lake_centerlines.zip')).iterShapeRecords() if v.record.as_dict().get('name')=='Inn'])
 lines=[inn] if inn.geom_type=='LineString' else list(inn.geoms);cuts=[tirol]
 for line in lines:
  cuts=[p for g in cuts for p in parts(split(g,line))]
 cuts=sorted(cuts,key=lambda g:-g.area);assert len(cuts)>=2,('Inn did not cut Tirol',len(cuts))
 # Two principal sides of the Inn. Minor source remnants join their nearest bank.
 banks=[cuts[0],cuts[1]]
 for piece in cuts[2:]:
  i=min(range(2),key=lambda i:piece.distance(banks[i]));banks[i]=banks[i].union(piece)
 w=attach({'Vorarlberg':vor,'Inn bank north':banks[0],'Inn bank south':banks[1],'South Tyrol':clean(west.difference(vor.union(tirol)))},west)
 zones.update(w);assert len(zones)==8 and all(g.area>3 and len(parts(g))==1 for g in zones.values()),[(k,g.area,len(parts(g))) for k,g in zones.items()]
 rec=author(d,(set(selected),zones),prefix='Austria201',integer_seeds=True,finalize_cache=False,group_counts={(k,('AUST','AUST')):1 for k in zones},front_shapes={('AUST','AUST'):U(domains)},partition_directory=STAGE/'partitions')
 assert rec['after']==8 and not rec['removed_ids'];new={p:geometry(d.geometry['polygons'][p]) for p in rec['changed_ids']}
 d.geometry['land_raster_cache']=remesh_cache(old,d.geometry,set(selected),new,diagnostics=STAGE/'fills')
 for p in new:d.geometry['land_raster_cache']['polygons'][p]=compact(d.geometry['land_raster_cache']['polygons'][p])[0]
 d.geometry['land_raster_cache']['authoring_release']='v201';repair_document_areas(d,preserve_links=False);validate_market_catalog(d);export(d,rec,STAGE)
 meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text())
 for a,b in rec['mapped_edges'].items():
  if a in meta:meta[b]=meta.pop(a)
 meta.update(rec['restored_island_links']);dump(STAGE/'data/content/wc_connection_types.json',meta)
 from tools import build_render_outlines
 from core.editor_boundaries import cached_segments
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:rec['borders']=build_render_outlines.build('world_1400')
 finally:build_render_outlines.ROOT=prior
 d=MapDocument(STAGE/'maps/world_1400/wc_world_map.txt');d.catalogs={p.name:json.loads(p.read_text()) for p in (STAGE/'data/scenarios').glob('*.json')}
 edges=[tuple(v) for v in cached_segments(d).values() if len(v)==2 and all(d.rows[p][1] not in ('Sea Zone','Ocean') for p in v)];repair_document_areas(d,edges,preserve_links=False);validate_market_catalog(d)
 rec['release']='v201';rec['guides']=['Natural Earth admin1 Austria states; Vienna combined with Lower Austria','Natural Earth Inn river; source footprint and historical ownership unchanged'];export(d,rec,STAGE);dump(STAGE/'report.json',dict(release='v201',maps=[rec]));print('CANDIDATE COMPLETE',flush=True)
if __name__=='__main__':main()
