import json,sys
from pathlib import Path
sys.path.insert(0,str(Path('.').resolve()))
from tools.us_states_v186 import geometry,parts
from shapely.strtree import STRtree
root=Path('.');report={}
for m in ('world_1400','japan_1400','north_america'):
 rows={r[0]:r for line in (root/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]};raw=json.loads((root/f'maps/{m}/province_polygons.json').read_text());ids=[p for p,r in rows.items() if r[1] not in ('Sea Zone','Ocean')];shapes={p:geometry(raw['polygons'][p]) for p in ids};tree=STRtree(list(shapes.values()));areas=sorted(g.area for g in shapes.values());tiny=[];fragments=[];overlaps=[]
 for p,g in shapes.items():
  if g.area<20:tiny.append(dict(id=p,owner=rows[p][4],area=g.area))
  for part in sorted(parts(g),key=lambda a:-a.area)[1:]:
   near=[]
   for i in tree.query(part.envelope.buffer(1e-6)):
    q=ids[int(i)]
    if q!=p and part.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>1e-5:near.append(q)
   if near:fragments.append(dict(id=p,owner=rows[p][4],area=part.area,bounds=part.bounds,neighbors=near))
  for i in tree.query(g):
   q=ids[int(i)]
   if q>p:
    area=g.intersection(shapes[q]).area
    if area>1e-6:overlaps.append(dict(ids=[p,q],area=area))
 from shapely import union_all
 maskparts=parts(union_all(list(shapes.values()),grid_size=1e-7).buffer(1e-7));mt=STRtree(maskparts)
 actual=[]
 for f in fragments:
  if f['area']<1e-5 or json.loads(rows[f['id']][12]).get('impassable'):continue
  pp=sorted(parts(shapes[f['id']]),key=lambda g:-g.area);piece=min(pp,key=lambda g:abs(g.area-f['area']))
  if piece.distance(pp[0])<1e-6:continue
  if int(mt.nearest(piece.representative_point()))==int(mt.nearest(pp[0].representative_point())):actual.append(f)
 for f in tiny:
  gg=shapes[f['id']];rect=gg.minimum_rotated_rectangle
  import math
  coords=list(rect.exterior.coords);sides=[math.dist(a,b) for a,b in zip(coords,coords[1:])];f.update(width=min(sides),length=max(sides))
 report[m]=dict(accidental_mainland_candidates=actual,land=len(ids),median_area=areas[len(areas)//2],small=sorted(tiny,key=lambda a:a['area']),mainland_fragments=fragments,overlaps=overlaps)
 print(m,'median',report[m]['median_area'],'small',len(tiny),'mainland fragments',len(fragments),'overlaps',len(overlaps),flush=True)
 (root/'validation_current/cleanup_v221_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
