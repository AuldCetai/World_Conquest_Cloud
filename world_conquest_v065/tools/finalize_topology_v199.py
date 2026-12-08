"""Preserve existing abstract/strait routes during geometric-contact cleanup."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.topology_repair_v199 import STAGE,MapDocument,geometry,land,blocked,dump
from core.editor_boundaries import cached_segments
from core.areas import repair_document_areas
from core.editor_memberships import validate_market_catalog
report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'));catalogs={p.name:json.loads(p.read_text(encoding='utf-8')) for p in (STAGE/'data/scenarios').glob('*.json')};original_meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));meta={};valid=set()
for r in report['maps']:
 mid=r['map'];source=MapDocument(ROOT/f'maps/{mid}/wc_world_map.txt');d=MapDocument(STAGE/f'maps/{mid}/wc_world_map.txt');d.catalogs=catalogs
 ss={p:geometry(g) for p,g in source.geometry['polygons'].items() if land(source.rows[p])};restored=[]
 for p,g in ss.items():
  if blocked(source.rows[p]):continue
  for q in filter(None,source.rows[p][5].split(';')):
   if q not in ss or p>=q or blocked(source.rows[q]) or g.distance(ss[q])<=1e-6:continue
   a=r['replacements'].get(p,p);b=r['replacements'].get(q,q)
   if a not in d.rows or b not in d.rows or a==b:continue
   if b not in d.rows[a][5].split(';'):
    for x,y in ((a,b),(b,a)):ns=set(filter(None,d.rows[x][5].split(';')));ns.add(y);d.rows[x][5]=';'.join(sorted(ns))
    restored.append(dict(before=[p,q],after=[a,b],reason='Existing non-contact/strait route; not a new land bridge'))
 for p in r['changed_ids']:
  if d.rows[p][5]:continue
  g=geometry(d.geometry['polygons'][p]);coasts=[q for q,row in d.rows.items() if row[1]=='Sea Zone' and g.distance(geometry(d.geometry['polygons'][q]))<.01]
  if coasts:
   q=min(coasts,key=lambda q:g.distance(geometry(d.geometry['polygons'][q])));d.rows[p][5]=q;d.rows[q][5]=';'.join(sorted(set(filter(None,d.rows[q][5].split(';')))|{p}));meta['|'.join(sorted((p,q)))]='sea';restored.append(dict(after=[p,q],reason='Existing physical coast; exploration only'))
 d.validate();r['legacy_routes_restored']=restored
 edges=[tuple(v) for v in cached_segments(d).values() if len(v)==2 and all(land(d.rows[p]) for p in v)];repair_document_areas(d,edges,preserve_links=False);validate_market_catalog(d)
 (STAGE/f'maps/{mid}/wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 valid.update('|'.join(sorted((p,q))) for p,row in d.rows.items() for q in filter(None,row[5].split(';')))
 for edge,kind in original_meta.items():
  a,b=edge.split('|');key='|'.join(sorted((r['replacements'].get(a,a),r['replacements'].get(b,b))))
  if key in valid:meta[key]=kind
 meta.update(r['restored_island_links']);dump(STAGE/f'{mid}_report.json',r);print(mid,'routes restored',len(restored),flush=True)
for name,data in catalogs.items():dump(STAGE/'data/scenarios'/name,data)
dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in meta.items() if k in valid});dump(STAGE/'report.json',report)
