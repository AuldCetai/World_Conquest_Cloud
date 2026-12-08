"""Finish v202: remove two pre-existing regional ribbons, replace lost counts."""
import sys,json,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.append(str(ROOT.parent/'research_v104/vendor'))
from tools.france_germany_v202 import STAGE,geometry,U,parts,safe,guided,key,export,dump,remesh_cache,compact,fit_centres,repair_document_areas,validate_market_catalog
from core.map_editor_document import MapDocument
from tools.regional_rebuild_v190 import packed,write_shapes
from shapely.strtree import STRtree
def install_cells(d,p,n,cells):
 from shapely.geometry import Point
 original=geometry(d.geometry['polygons'][p]);assert original.symmetric_difference(U(cells)).area<1e-6
 row=d.full_row(p);point=Point(*map(int,row[2:4]));cells=sorted(cells,key=lambda g:(not g.covers(point),-g.area));shapes=dict(zip((p,n),cells));links={p:{n},n:{p}}
 for q in row[5].split(';'):
  h=geometry(d.geometry['polygons'][q]);touch=[a for a,g in shapes.items() if g.boundary.intersection(h.boundary).length>1e-7]
  if not touch:touch=[min(shapes,key=lambda a:shapes[a].distance(h))]
  adjacent=d.full_row(q);edges=set(filter(None,adjacent[5].split(';')));edges.discard(p);edges.update(touch);adjacent[5]=';'.join(sorted(edges));d.rows[q]=adjacent
  for a in touch:links[a].add(q)
 for a in (p,n):
  target=copy.deepcopy(row);target[0]=a;target[5]=';'.join(sorted(links[a]));d.rows[a]=target
 write_shapes(d,shapes)
 for region in d.catalogs['regions.json']['maps'][d.map_id]['regions'].values():
  if p in region['provinces']:region['provinces'].append(n)
 profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];profiles[n]=copy.deepcopy(profiles[p])
 assignments=d.catalogs['historical_markets.json'].get('assignments',{}).get(d.map_id,{})
 if p in assignments:assignments[n]=assignments[p]
def main():
 rec=json.loads((STAGE/'report.json').read_text())['maps'][0]
 if rec.get('existing_slivers_repaired'):return
 d=MapDocument(STAGE/'maps/world_1400/wc_world_map.txt');d.catalogs={p.name:json.loads(p.read_text(encoding='utf-8')) for p in (STAGE/'data/scenarios').glob('*.json')};d.countries=json.loads((STAGE/'data/countries'/d.country_file).read_text(encoding='utf-8'))
 source=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');old=source.geometry
 selected=set(rec['original_ids']);changed=set(rec['changed_ids']);aliases={};merges=[];islands={}
 capitals={c.get('capital_provinces',{}).get(d.map_id) for c in d.countries['countries']}
 for p in ('Regional198 world_1400 Germany-France 502','Frontier175 world_1400-023'):
  g=geometry(d.geometry['polygons'][p]);choices=[]
  for q in d.rows[p][5].split(';'):
   if key(d.rows[q])!=key(d.rows[p]):continue
   h=geometry(d.geometry['polygons'][q]);union=g.union(h);length=g.boundary.intersection(h.boundary).length
   accepted=safe(union,8.)
   if not accepted and union.geom_type=='MultiPolygon' and union.area/union.length>.6 and not union.buffer(-.4).is_empty:
    minor=sorted(parts(union),key=lambda g:-g.area)[1:]
    # Only pre-existing offshore pieces entirely bounded by water qualify.
    water=U([geometry(d.geometry['polygons'][n]) for n,r in d.rows.items() if r[1] in ('Sea Zone','Ocean') and geometry(d.geometry['polygons'][n]).bounds[0]<union.bounds[2] and geometry(d.geometry['polygons'][n]).bounds[2]>union.bounds[0]])
    accepted=all(any(piece.symmetric_difference(original).area<1e-8 for original in parts(g)) and piece.boundary.intersection(water.boundary).length>=piece.length-.001 for piece in minor)
   if length>1e-6 and accepted:choices.append((length,q))
  assert choices,('No safe same-owner ribbon merge',p)
  q=max(choices)[1];keep=p if p in capitals else q;removed=q if keep==p else p
  for n in (p,q):
   if n in source.rows:selected.add(n)
   else:selected.update(rec['overlap_areas'][n])
  print('Merge old ribbon',removed,'->',keep,flush=True)
  if geometry(d.geometry['polygons'][p]).union(geometry(d.geometry['polygons'][q])).geom_type=='MultiPolygon':islands[keep]=dict(source=p,reason='Existing physical offshore land retained; no separate microprovince or sea bridge')
  d.merge({p,q},keep);d.geometry['polygons'][keep]=packed(geometry(d.geometry['polygons'][keep]));aliases[removed]=keep
  changed.discard(removed);changed.add(keep);rec['states'][keep]=rec['regional_result'][keep]+' ribbon repaired';rec['states'].pop(removed,None);rec['regional_result'].pop(removed)
  merges.append(dict(source=removed,target=keep,owner=d.rows[keep][4]))
 # The removed cells free two province slots. Add them in broad rebuilt cells,
 # not in the narrow historic enclaves that required merging.
 replacements=[]
 for region,target in rec['regional_after'].items():
  while sum(v==region for v in rec['regional_result'].values())<target:
   p=max((p for p in changed if p in d.rows and rec['regional_result'][p]==region),key=lambda p:geometry(d.geometry['polygons'][p]).area)
   g=geometry(d.geometry['polygons'][p]);cells,guides,_=guided(g,2,[],[],STRtree([]))
   n=f'FranceGermany202 {region} replacement {len(replacements)+1:02d}';install_cells(d,p,n,cells)
   changed.add(n);rec['states'][n]=region+' replacement';rec['regional_result'][n]=region
   replacements.append(dict(source=p,new=n,guides=guides));print('Replacement',region,n,flush=True)
 # Recompute final baseline overlaps; merged titles also follow these parents.
 oldshapes={p:geometry(old['polygons'][p]) for p in selected};names=sorted(oldshapes);tree=STRtree([oldshapes[p] for p in names]);new={p:geometry(d.geometry['polygons'][p]) for p in changed}
 overlaps={}
 for p,g in new.items():overlaps[p]={names[int(i)]:area for i in tree.query(g) if (area:=g.intersection(oldshapes[names[int(i)]]).area)>1e-8}
 rec['area_error']=U(list(oldshapes.values())).symmetric_difference(U(list(new.values()))).area
 rec['owner_front_error']={str(k):U([g for p,g in oldshapes.items() if key(source.rows[p])==k]).symmetric_difference(U([g for p,g in new.items() if key(d.rows[p])==k])).area for k in {key(source.rows[p]) for p in selected}}
 rec.update(before=len(selected),after=len(new),original_ids=sorted(selected),changed_ids=sorted(new),new_ids=sorted(set(d.rows)-set(source.rows)),removed_ids=sorted(set(source.rows)-set(d.rows)),overlap_areas=overlaps,existing_slivers_repaired=merges,replacement_subdivisions=replacements,retained_physical_islands=islands)
 for region,target in rec['regional_after'].items():assert sum(v==region for v in rec['regional_result'].values())==target
 assert len(new)-len(selected)==28 and all(safe(g,8.) or p in islands for p,g in new.items())
 # All regional provinces, including the untouched historical city states,
 # pass the same non-micro screen after cleanup.
 for p in rec['regional_result']:
  g=geometry(d.geometry['polygons'][p]);assert g.area>=8. and not g.buffer(-.4).is_empty and g.area/g.length>.6,p
 meta=json.loads((STAGE/'data/content/wc_connection_types.json').read_text());meta={'|'.join(sorted(aliases.get(p,p) for p in edge.split('|'))):v for edge,v in meta.items()}
 for edge in list(meta):
  a,b=edge.split('|')
  if a==b or a not in d.rows or b not in d.rows or b not in d.rows[a][5].split(';'):meta.pop(edge)
 fit_centres(d,d.catalogs['historical_markets.json']['maps'][d.map_id]);repair_document_areas(d,preserve_links=False);validate_market_catalog(d)
 d.geometry['land_raster_cache']=remesh_cache(old,d.geometry,selected,new,diagnostics=STAGE/'final_fills')
 for p in new:d.geometry['land_raster_cache']['polygons'][p]=compact(d.geometry['land_raster_cache']['polygons'][p])[0]
 d.geometry['land_raster_cache']['authoring_release']='v202';export(d,rec,STAGE);dump(STAGE/'data/content/wc_connection_types.json',meta)
 from tools import build_render_outlines
 from core.editor_boundaries import cached_segments
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:rec['borders']=build_render_outlines.build(d.map_id)
 finally:build_render_outlines.ROOT=prior
 d=MapDocument(STAGE/'maps/world_1400/wc_world_map.txt');d.catalogs={p.name:json.loads(p.read_text(encoding='utf-8')) for p in (STAGE/'data/scenarios').glob('*.json')}
 edges=[tuple(v) for v in cached_segments(d).values() if len(v)==2 and all(d.rows[p][1] not in ('Sea Zone','Ocean') for p in v)];repair_document_areas(d,edges,preserve_links=False);validate_market_catalog(d)
 export(d,rec,STAGE);dump(STAGE/'report.json',dict(release='v202',maps=[rec]));print('FINAL NON-MICRO CANDIDATE COMPLETE',flush=True)
if __name__=='__main__':main()
