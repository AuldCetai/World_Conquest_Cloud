"""Read-only GIS validation of v109 map exports; optional build-time dependencies.
Run: python tools/audit_expanded_maps.py --vendor ../research_v104/vendor
"""
import argparse,sys,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--vendor',type=Path,required=True);args=parser.parse_args();sys.path[:0]=[str(args.vendor),str(ROOT)]
 from shapely.geometry import Polygon,Point
 from shapely.ops import unary_union
 from core.map_data import read_map_records
 out={}
 for scenario in ('japan_1400','world_1401_1350'):
  path=ROOT/'maps'/scenario/'wc_world_map.txt';width,height,rows=read_map_records(path);data=json.loads((path.parent/'province_polygons.json').read_text());shapes={};invalid=[];outside=[];neighbors={r[0]:set(r[5]) for r in rows}
  for name,continent,x,y,owner,ns in rows:
   if continent=='Sea Zone':continue
   rings=[Polygon(r) for r in data['polygons'][name]]
   if any(not r.is_valid or r.area<=0 for r in rings):invalid.append(name)
   shape=unary_union([r.buffer(0) for r in rings]);shapes[name]=shape
   if not shape.buffer(.001).covers(Point(x,y)):outside.append(name)
  total=sum(p.area for p in shapes.values());union=unary_union(list(shapes.values()));asymmetric=[(p,n) for p,ns in neighbors.items() for n in ns if p not in neighbors.get(n,())]
  out[scenario]=dict(provinces=len(rows),land=len(shapes),invalid=invalid,anchors_outside=outside,asymmetric=asymmetric,overlap_area=max(0,total-union.area),shared_edges=len(data['shared_edges']),land_area=union.area)
  if invalid or outside or asymmetric or total-union.area>1:raise ValueError(out[scenario])
 (ROOT/'validation_current/map_geometry_v109.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
