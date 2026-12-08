"""Rebuild the complete v199 Alaska footprint as14 organic cells, staged."""
import copy,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.append(str(ROOT.parent/"research_v104/vendor"))
from tools.topology_repair_v199 import MapDocument,author,geometry,U,dump,export
from tools.southern_prototype_v185 import remesh_cache
from tools.compact_land_fills_v195 import compact
from core.areas import repair_document_areas
from core.editor_memberships import validate_market_catalog
STAGE=ROOT/'validation_current/alaska_v200_candidate'
def main():
 baseline=json.loads((ROOT/'BASELINE_V199.json').read_text())
 for mid in ('world_1400','north_america'):
  for name in ('province_polygons.json','wc_world_map.txt'):
   rel=f'maps/{mid}/{name}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],f'Needs unchanged v199 input: {rel}'
 previous=json.loads((ROOT/'validation_current/regions_v199.json').read_text());shared=None;reports=[]
 for mid in ('world_1400','north_america'):
  source=MapDocument(ROOT/f'maps/{mid}/wc_world_map.txt');d=source
  if shared is not None:d.catalogs=copy.deepcopy(shared)
  old=copy.deepcopy(d.geometry);oldrows=copy.deepcopy(d.rows)
  ids=set(next(r for r in previous['maps'] if r['map']==mid)['alaska_ids']);assert len(ids)==10
  domain=U([geometry(old['polygons'][p]) for p in ids])
  r=author(d,(ids,{'Alaska':domain}),prefix='Regional200',integer_seeds=True,finalize_cache=False,
   group_counts={('Alaska',('Neutral','Neutral')):14},front_shapes={('Neutral','Neutral'):domain},
   maximum_curve=.45,partition_directory=STAGE/mid/'partitions')
  assert len(r['changed_ids'])==14 and not r['removed_ids'];r['alaska_ids']=r['changed_ids']
  new={p:geometry(d.geometry['polygons'][p]) for p in r['changed_ids']}
  d.geometry['land_raster_cache']=remesh_cache(old,d.geometry,ids,new,diagnostics=STAGE/mid/'fills')
  for p in new:d.geometry['land_raster_cache']['polygons'][p]=compact(d.geometry['land_raster_cache']['polygons'][p])[0]
  d.geometry['land_raster_cache']['authoring_release']='v200'
  repair_document_areas(d,preserve_links=False);validate_market_catalog(d);d.validate();export(d,r,STAGE);shared=d.catalogs;reports.append(r)
  print(mid,'done',flush=True)
 from tools import build_render_outlines
 from core.editor_boundaries import cached_segments
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for r in reports:
   mid=r['map'];r['borders']=build_render_outlines.build(mid);d=MapDocument(STAGE/f'maps/{mid}/wc_world_map.txt');d.catalogs=shared
   edges=[tuple(v) for v in cached_segments(d).values() if len(v)==2 and all(d.rows[p][1] not in ('Sea Zone','Ocean') for p in v)]
   repair_document_areas(d,edges,preserve_links=False);validate_market_catalog(d)
 finally:build_render_outlines.ROOT=prior
 for n,data in shared.items():dump(STAGE/'data/scenarios'/n,data)
 meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text())
 for r in reports:
  for a,b in r['mapped_edges'].items():
   if a in meta:meta[b]=meta.pop(a)
  meta.update(r['restored_island_links'])
 dump(STAGE/'data/content/wc_connection_types.json',meta);dump(STAGE/'report.json',dict(release='v200',maps=reports))
 print('CANDIDATE COMPLETE',flush=True)
if __name__=='__main__':main()
