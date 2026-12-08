import json,sys,types,hashlib
from pathlib import Path
sys.path.insert(0,str(Path('.').resolve()))
from tools.us_states_v186 import geometry,parts,U
from tools.national_only_v220 import rebuild
from tools.cleanup_fronts_v221 import safe,dump,ROOT
from shapely import constrained_delaunay_triangles
s=ROOT/'validation_current/cleanup_v221_world_1400_candidate';report=json.loads((s/'report.json').read_text());path=s/'maps/world_1400/province_polygons.json';d=json.loads(path.read_text());old=json.loads((ROOT/'maps/world_1400/province_polygons.json').read_text());changed=set(report['changed_ids']);source=set(report['premerge_changed_ids'])|set(report['removed_ids'])|set(report['merges']['groups']);mask=U([geometry(old['polygons'][p]) for p in source]);target=U([geometry(d['polygons'][p]) for p in changed]);gain=target.difference(mask);missing=mask.difference(target);print('Encoding repair gain/missing',gain.area,missing.area,flush=True);assert missing.area<1e-6
repairs=[]
for p in changed:
 g=geometry(d['polygons'][p]);cut=g.difference(gain)
 if g.symmetric_difference(cut).area<1e-10:continue
 encoded=safe(cut)
 if encoded is None:
  encoded=[[list(xy) for xy in t.exterior.coords[:-1]] for t in parts(constrained_delaunay_triangles(cut))];assert geometry(encoded).symmetric_difference(cut).area<1e-8
 d['polygons'][p]=encoded;repairs.append(p)
land={p:d['polygons'][p] for p in d['land_raster_cache']['polygons']};d['land_raster_cache']['source_sha256']=hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest();report['encoding_repairs']=dict(ids=repairs,unsupported_area_removed=gain.area);dump(path,d);dump(s/'report.json',report)
rs={r[0]:r for line in (s/'maps/world_1400/wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]};doc=types.SimpleNamespace(rows=rs,geometry=d,map_id='world_1400');fronts=rebuild(doc,selected={p for p,r in rs.items() if r[4]=='BRET'},precision=1e-9);print('Brittany precision-reconciled fits',len(fronts['cartographic_fits']),fronts['skipped'],flush=True)
assert fronts['cartographic_fits'],'No safe Breton edits'
patch=ROOT/'validation_current/breton_v221_candidate';dump(patch/'maps/world_1400/province_polygons.json',d);(patch/'maps/world_1400/wc_world_map.txt').write_bytes((s/'maps/world_1400/wc_world_map.txt').read_bytes());ids=fronts['changed_ids'];dump(patch/'report.json',dict(source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),changed_ids=ids,front_neighbours=[],allocation_states={p:p for p in ids},national_fronts=fronts,geographic_province_fits=[],islets_preserved_whole=[]));print('Brittany staged',ids,flush=True)
