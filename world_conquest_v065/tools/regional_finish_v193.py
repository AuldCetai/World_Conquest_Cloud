"""Offline final inlet/short-chain corrections for the v193 staged candidate."""
from pathlib import Path
import sys,json,hashlib,copy,zipfile,math
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r))
from tools.regional_rebuild_v193 import MapDocument,geometry,U,LineString,Point,parts,land,write_shapes,reconcile_profiles,dump
from tools.southern_prototype_v185 import support_union,fill_support,recovery_rings
from shapely.ops import polygonize
s=r/'validation_current/regions_v193_candidate';reports=json.loads((s/'report.json').read_text(encoding='utf-8'));catalogs={n:json.loads((s/'data/scenarios'/n).read_text(encoding='utf-8'))for n in('regions.json','historical_demographics_1400.json')}
for m in('world_1400','north_america'):
 existing=next(q for q in reports['maps']if q['map']==m)
 if existing.get('restored_ocean_inlet_area')or existing.get('japan_curves',{}).get('refined_short_alpine_chain'):continue
 d=MapDocument(s/f'maps/{m}/wc_world_map.txt');d.catalogs=catalogs;rec=next(q for q in reports['maps']if q['map']==m)
 old=MapDocument(r/f'maps/{m}/wc_world_map.txt');original={n:geometry(old.geometry['polygons'][n])for n,row in old.rows.items()if land(row)};shapes={n:geometry(d.geometry['polygons'][n])for n,row in d.rows.items()if land(row)}
 if m=='north_america':
  n='Province 0902 [07]';before=support_union([original[k]for k in set(rec['source_changed_ids'])|set(rec['removed_ids'])]);extra=shapes[n].difference(before)
  # The sole substantive gain is an original ocean inlet, not new land.
  extra=U([g for g in parts(extra)if g.area>1e-6]);assert .09<extra.area<.091
  water=geometry(old.geometry['polygons']['Ocean164 north_america-0016']);assert extra.difference(water.buffer(1e-7)).area<1e-7
  shapes[n]=shapes[n].difference(extra);print(m,'restored water inlet',extra.area,flush=True)
  rec['restored_ocean_inlet_area']=extra.area
 else:
  a,b='Impassable190 world_1400 Japanese Alps 01','Organic189 world_1400 East Asia islands and Korea 554';pair=shapes[a].union(shapes[b]);shared=shapes[a].boundary.intersection(shapes[b].boundary)
  from shapely.ops import linemerge
  def lines(g):
   if g.geom_type=='LineString':return[]if g.is_empty else[g]
   return[p for c in getattr(g,'geoms',[])for p in lines(c)]
  candidates=lines(linemerge(lines(shared)));line=next(v for v in candidates if v.length>.5 and max(LineString([v.coords[0],v.coords[-1]]).distance(Point(x,y))for x,y in v.coords)<.005)
  coords=[];dx=line.coords[-1][0]-line.coords[0][0];dy=line.coords[-1][1]-line.coords[0][1];norm=math.hypot(dx,dy)
  for i in range(17):
   t=i/16;p=line.interpolate(t,normalized=True);offset=.04*math.sin(math.pi*t)**2
   coords.append((p.x-dy/norm*offset,p.y+dx/norm*offset))
  network=U([pair.boundary,shared.difference(line),LineString(coords)]);allocated={a:[],b:[]}
  for face in polygonize(network):
   if pair.covers(face.representative_point()):allocated[max((a,b),key=lambda n:shapes[n].intersection(face).area)].append(face)
  new={n:U(v)for n,v in allocated.items()};assert U(list(new.values())).symmetric_difference(pair).area<1e-7
  for n,g in new.items():assert g.contains(Point(*map(int,d.rows[n][2:4])))
  cache=d.geometry['land_raster_cache'];support=support_union([fill_support(cache['polygons'][n])for n in(a,b)]);covered=[]
  for n,g in new.items():
   cut=support.intersection(g.buffer(max(cache['radius'],.01),join_style=3));cache['polygons'][n]=recovery_rings(cut);covered.append(cut)
  for piece in parts(support.difference(U(covered))):cache['polygons'][min(new,key=lambda n:new[n].distance(piece.representative_point()))].extend(recovery_rings(piece))
  assert support.difference(support_union([fill_support(cache['polygons'][n])for n in(a,b)])).area<1e-7
  shapes.update(new);rec['japan_curves']['refined_short_alpine_chain']=dict(length=line.length,amplitude=.04)
 write_shapes(d,shapes)
 rec['overlap_areas']=reconcile_profiles(d,old.rows,original,set(rec['all_changed_ids']))
 cache=d.geometry['land_raster_cache'];cache['source_sha256']=hashlib.sha256(json.dumps({n:d.geometry['polygons'][n]for n in cache['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
 dump(s/f'maps/{m}/province_polygons.json',d.geometry);(s/f'maps/{m}/wc_world_map.txt').write_text(d.text(),encoding='utf-8');catalogs=d.catalogs
for n,data in catalogs.items():dump(s/'data/scenarios'/n,data)
from tools import build_render_outlines
build_render_outlines.ROOT=s
for m in('world_1400','north_america'):next(q for q in reports['maps']if q['map']==m)['borders']=build_render_outlines.build(m)
dump(s/'report.json',reports)
print('Repaired candidate',flush=True)
