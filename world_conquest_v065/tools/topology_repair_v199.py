"""v199 staged topology repair, ten-cell Alaska and Inner Austrian extension."""
import copy,json,hashlib,sys,math,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v198 import COUNTRIES,projected,geometry,U,Point,parts,MapDocument,author,dump,coordinates
from tools.regional_rebuild_v190 import connected_fragments,write_shapes,reconnect,reconcile_profiles,land,blocked,route
from tools.southern_prototype_v185 import remesh_cache
from tools.environment_areas_v197 import fit_centres
from core.areas import repair_document_areas
from shapely.geometry import box,Polygon
from shapely.strtree import STRtree
STAGE=ROOT/'validation_current/regions_v199_candidate';WORK=ROOT/'validation_current/regions_v199_working_candidate'
MAPS=('world_1400','north_america','japan_1400')

def alaska(d):
 if d.map_id=='japan_1400':return None,set()
 mask=projected(d.map_id,COUNTRIES['United States of America'].intersection(box(-180,50,-129,85)))
 envelope=mask.buffer(1 if d.map_id=='world_1400' else 3)
 inventory=json.loads((ROOT/f'validation_current/inventory_v198_{d.map_id}.json').read_text(encoding='utf-8'))['groups']
 original_alaska={p for p,region in inventory.items() if region=='Alaska'}
 old={p:geometry(d.geometry['polygons'][p]) for p,r in d.rows.items() if land(r) and not blocked(r) and (p in original_alaska or envelope.covers(Point(*map(int,r[2:4]))))}
 selected=set(old);whole=U(list(old.values()));canada=projected(d.map_id,COUNTRIES['Canada'])
 # Preserve the modern Canada frontier while extending the sea-facing guide to
 # the existing physical shore. No new land, sea zones or coastline fragments.
 domain=mask.union(whole.difference(canada)).intersection(whole)
 zones={'Alaska':domain};counts={('Alaska',('Neutral','Neutral')):10}
 # International-border remnants stay in their original Canadian location.
 for p,g in old.items():
  outside=g.difference(domain)
  if outside.area>1e-7:zones['Canada '+p]=outside;counts[('Canada '+p,(d.rows[p][4],json.loads(d.rows[p][10])['tag']))]=1
 # Do not create separate unplaceable Canadian border slivers. Attach each
 # to a larger same-front remainder; the connected-fragment pass then allocates
 # its mainland pieces to the adjoining Canadian roots.
 from tools.us_states_v186 import anchor
 for label in list(zones):
  if label=='Alaska':continue
  try:anchor(zones[label])
  except ValueError:
   key=next(k[1] for k in counts if k[0]==label)
   choices=[q for q in zones if q not in ('Alaska',label) and (q,key) in counts and zones[q].area>zones[label].area]
   if not choices:raise
   q=min(choices,key=lambda q:zones[q].distance(zones[label]));zones[q]=zones[q].union(zones.pop(label));counts.pop((label,key))
 fronts={k:U([g for p,g in old.items() if (d.rows[p][4],json.loads(d.rows[p][10])['tag'])==k]) for k in {(d.rows[p][4],json.loads(d.rows[p][10])['tag']) for p in old}}
 assert list(fronts)==[('Neutral','Neutral')],list(fronts)
 rec=author(d,(selected,zones),prefix='Regional199',finalize_cache=False,integer_seeds=True,group_counts=counts,front_shapes=fronts,maximum_curve=.45,partition_directory=WORK/d.map_id/'partitions')
 ids={p for p,label in rec['states'].items() if label=='Alaska'};assert len(ids)==10
 return rec,ids

def austria(d):
 if d.map_id!='world_1400':return None
 # Approximate southern Styria/Carniola, preserving Hungarian Prekmurje and
 # Venetian southwestern Istria. Trieste has been Habsburg since1382.
 slovenia=COUNTRIES['Slovenia'].difference(box(16.0,46.48,17,48)).difference(box(12,44,13.98,45.59))
 trieste=Polygon([(13.63,45.62),(13.73,45.57),(13.91,45.60),(14.08,45.71),(14.02,45.91),(13.83,45.84),(13.69,45.76)])
 desired=projected(d.map_id,slovenia.union(trieste))
 selected={p for p,r in d.rows.items() if land(r) and not blocked(r) and not route(r) and geometry(d.geometry['polygons'][p]).intersection(desired).area>.01}
 old={p:geometry(d.geometry['polygons'][p]) for p in selected};whole=U(list(old.values()));core=desired.intersection(whole)
 fronts={k:U([g for p,g in old.items() if (d.rows[p][4],json.loads(d.rows[p][10])['tag'])==k]).difference(core) for k in {(d.rows[p][4],json.loads(d.rows[p][10])['tag']) for p in selected}}
 fronts[('AUST','AUST')]=fronts.get(('AUST','AUST'),Polygon()).union(core);fronts={k:g for k,g in fronts.items() if g.area>1e-7}
 counts={('Inner Austria',k):max(1,round(len(old)*g.area/whole.area)) for k,g in fronts.items()}
 rec=author(d,(selected,{'Inner Austria':whole}),prefix='Inner199',finalize_cache=False,integer_seeds=True,group_counts=counts,front_shapes=fronts,maximum_curve=.35,partition_directory=WORK/d.map_id/'partitions',allow_reduce_groups=True)
 rec['sources']=['https://www.habsburger.net/en/chapter/fraternal-strife-and-territorial-partitioning','https://www.aeiou.at/aeiou.encyclop.i/i524193.htm;internal&action=_setlanguage.action?LANGUAGE=en']
 return rec

def small_cells(d,ss,ak):
 protected={c.get('capital_provinces',{}).get(d.map_id) for c in d.countries['countries']}|{h['province'] for h in d.catalogs['historical_markets.json']['maps'][d.map_id]}|ak
 scale=1 if d.map_id=='world_1400' else 2.5 if d.map_id=='north_america' else 2
 merged=[];redirect={}
 for p in sorted(list(ss),key=lambda p:ss[p].area):
  if p not in ss or p in protected or blocked(d.rows[p]) or route(d.rows[p]):continue
  g=ss[p];minimum=8*scale*scale;thin=g.area/max(g.length,1)<.3*scale
  if g.area>=minimum and not thin:continue
  candidates=[q for q,h in ss.items() if q!=p and (q in ak)==(p in ak) and not blocked(d.rows[q]) and not route(d.rows[q]) and d.rows[q][4]==d.rows[p][4] and json.loads(d.rows[q][10])['tag']==json.loads(d.rows[p][10])['tag'] and g.boundary.intersection(h.boundary).length>1e-6]
  if not candidates:continue
  q=max(candidates,key=lambda q:(g.boundary.intersection(ss[q].boundary).length,ss[q].area));ss[q]=ss[q].union(ss.pop(p));redirect[p]=q;merged.append(dict(source=p,target=q,area=g.area,thin=thin))
  d.rows.pop(p);d.geometry['polygons'].pop(p)
 for p in redirect:
  while redirect[p] in redirect:redirect[p]=redirect[redirect[p]]
 return merged,redirect

def export(d,r,folder):
 target=folder/'maps'/d.map_id;target.mkdir(parents=True,exist_ok=True);dump(target/'province_polygons.json',d.geometry);(target/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for n,data in d.catalogs.items():dump(folder/'data/scenarios'/n,data)
 dump(folder/'data/countries'/d.country_file,d.countries);dump(folder/f'{d.map_id}_report.json',r)

def stage():
 shared=None;countries=None;reports=[];meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
 for mid in MAPS:
  source=MapDocument(ROOT/f'maps/{mid}/wc_world_map.txt');oldgeom=dict(source.geometry,polygons=dict(source.geometry['polygons']));oldrows=copy.deepcopy(source.rows);oldshapes={p:geometry(g) for p,g in oldgeom['polygons'].items() if land(oldrows[p])}
  checkpoint=WORK/f'{mid}_report.json'
  if checkpoint.exists():
   d=MapDocument(WORK/f'maps/{mid}/wc_world_map.txt');r=json.loads(checkpoint.read_text(encoding='utf-8'));d.catalogs={n:json.loads((WORK/'data/scenarios'/n).read_text(encoding='utf-8')) for n in source.catalogs};d.countries=json.loads((WORK/'data/countries'/d.country_file).read_text(encoding='utf-8'))
  else:
   d=source
   if shared is not None:d.catalogs=copy.deepcopy(shared)
   if countries is not None and mid!='japan_1400':d.countries=copy.deepcopy(countries)
   ar,ak=alaska(d);au=austria(d);print(mid,'regions authored',flush=True)
   ss={p:geometry(g) for p,g in d.geometry['polygons'].items() if land(d.rows[p]) and not blocked(d.rows[p])}
   ss,fr=connected_fragments(d,ss,domains={p:'Alaska' if p in ak else 'Other' for p in ss},prefer_capitals=False)
   merges,redirect=small_cells(d,ss,ak);write_shapes(d,ss)
   for row in d.rows.values():row[5]=';'.join(sorted({redirect.get(p,p) for p in row[5].split(';') if p and redirect.get(p,p) in d.rows and redirect.get(p,p)!=row[0]}))
   # Regions follow the retained cell; remove obsolete entries before Area rebuild.
   for region in d.catalogs['regions.json']['maps'][mid]['regions'].values():region['provinces']=[p for p in region['provinces'] if p in d.rows]
   changed={p for p,g in ss.items() if p not in oldshapes or not g.equals(oldshapes[p])};removed=set(oldrows)-set(d.rows);selected=removed|{p for p in changed if p in oldrows}
   # Rewrite profiles/titles once from the immutable source, not successive edits.
   reconcile_profiles(d,oldrows,oldshapes,changed)
   for p in changed:
    if d.rows[p][4]!='Neutral':v=json.loads(d.rows[p][9]);v.setdefault(d.rows[p][4],dict(since_day=1,expires_day=None));d.rows[p][9]=json.dumps(v,separators=(',',':'))
   profiles=d.catalogs['historical_demographics_1400.json']['maps'][mid]
   for p in list(profiles):
    if p not in d.rows:profiles.pop(p)
   allss={p:geometry(g) for p,g in d.geometry['polygons'].items() if land(d.rows[p])};restored=reconnect(d,allss,oldrows,oldshapes,changed)
   # Purge obsolete ordinary contacts but keep pre-existing special links.
   for p in allss:
    for q in list(filter(None,d.rows[p][5].split(';'))):
     if q not in allss or p>=q or route(d.rows[p]) or route(d.rows[q]) or '|'.join(sorted((p,q))) in meta:continue
     if allss[p].distance(allss[q])>1e-6:d.rows[p][5]=';'.join(x for x in d.rows[p][5].split(';') if x!=q);d.rows[q][5]=';'.join(x for x in d.rows[q][5].split(';') if x!=p)
   for p,row in d.rows.items():
    for q in filter(None,row[5].split(';')):
     if not blocked(row) and not blocked(d.rows[q]):
      ns=set(filter(None,d.rows[q][5].split(';')));ns.add(p);d.rows[q][5]=';'.join(sorted(ns))
   # Map removed IDs to their strongest surviving footprint for hubs/overrides.
   tree=STRtree(list(allss.values()));names=list(allss);replacements={p:max((names[int(i)] for i in tree.query(oldshapes[p])),key=lambda q:oldshapes[p].intersection(allss[q]).area) for p in removed}
   markets=d.catalogs['historical_markets.json'];overrides=markets.setdefault('assignments',{}).setdefault(mid,{})
   for p in list(overrides):
    if p not in d.rows:overrides.setdefault(replacements[p],overrides.pop(p))
   for hub in markets['maps'][mid]:
    if hub['province'] not in d.rows:hub['province']=replacements[hub['province']]
   fit_centres(d,markets['maps'][mid]);repair_document_areas(d,preserve_links=False)
   r=dict(map=mid,release='v199',before=len(oldrows),after=len(d.rows),original_ids=sorted(selected),changed_ids=sorted(changed),removed_ids=sorted(removed),new_ids=sorted(set(d.rows)-set(oldrows)),states={p:'Alaska' if p in ak else 'Inner Austria' if au and p in au['changed_ids'] else 'Fragments '+d.rows[p][1] for p in changed},alaska=ar,alaska_ids=sorted(ak),austria=au,fragments=fr,micro_merges=merges,replacements=replacements,restored_island_links=restored,land_area_error=U(list(oldshapes.values())).symmetric_difference(U(list(allss.values()))).area)
   export(d,r,WORK);print(mid,'geometry checkpoint',len(changed),'changed',flush=True)
  if d.geometry['land_raster_cache'].get('authoring_release')!='v199':
   new={p:geometry(d.geometry['polygons'][p]) for p in r['changed_ids']};d.geometry['land_raster_cache']=remesh_cache(oldgeom,d.geometry,set(r['original_ids']),new,diagnostics=WORK/mid/'fill')
   from tools.compact_land_fills_v195 import compact
   for p in new:d.geometry['land_raster_cache']['polygons'][p]=compact(d.geometry['land_raster_cache']['polygons'][p])[0]
   d.geometry['land_raster_cache']['authoring_release']='v199';export(d,r,WORK)
  d.validate();export(d,r,STAGE);shared=d.catalogs
  if mid!='japan_1400':countries=d.countries
  reports.append(r)
 # Retain both non-Japanese and Japanese country catalogs.
 dump(STAGE/'data/countries/wc_country_tags_1400.json',countries)
 valid=set();mapped={}
 for r in reports:
  d=MapDocument(STAGE/f"maps/{r['map']}/wc_world_map.txt");valid.update('|'.join(sorted((p,q))) for p,v in d.rows.items() for q in filter(None,v[5].split(';')))
  for k,v in meta.items():
   a,b=k.split('|');target='|'.join(sorted((r['replacements'].get(a,a),r['replacements'].get(b,b))))
   if target in valid:mapped[target]=v
  mapped.update(r['restored_island_links'])
 dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in mapped.items() if k in valid})
 from tools import build_render_outlines
 from core.editor_boundaries import cached_segments
 from core.editor_memberships import validate_market_catalog
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for r in reports:
   r['borders']=build_render_outlines.build(r['map']);d=MapDocument(STAGE/f"maps/{r['map']}/wc_world_map.txt");d.catalogs=shared
   edges=[tuple(v) for v in cached_segments(d).values() if len(v)==2 and all(land(d.rows[p]) for p in v)];repair_document_areas(d,edges,preserve_links=False);validate_market_catalog(d)
 finally:build_render_outlines.ROOT=prior
 for n,data in shared.items():dump(STAGE/'data/scenarios'/n,data)
 dump(STAGE/'report.json',dict(release='v199',maps=reports));print('CANDIDATE COMPLETE',flush=True)
if __name__=='__main__':stage()
