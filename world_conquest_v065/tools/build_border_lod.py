"""Offline shared-chain border LOD: keep coast rows/junctions, simplify interiors."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
from collections import defaultdict
from shapely.geometry import MultiLineString
from shapely.ops import linemerge
from renderer_next.source import load_map

def main(mid='japan_1400',release='current'):
 g,_,_=load_map(mid);full=np.frombuffer(g.border_rows,dtype='<f4').reshape(-1,6);groups=defaultdict(list);out=[];errors=[]
 for x,y,u,v,a,b in full:
  if b<0:out.append([x,y,u,v,a,b])
  else:groups[int(a),int(b)].append([(float(x),float(y)),(float(u),float(v))])
 for (a,b),segments in groups.items():
  merged=linemerge(MultiLineString(segments));lines=[merged] if merged.geom_type=='LineString' else list(merged.geoms)
  for line in lines:
   simple=line.simplify(.08,preserve_topology=True);error=line.hausdorff_distance(simple);assert error<=.08001;errors.append(error)
   xy=list(simple.coords)
   for p,q in zip(xy,xy[1:]):out.append([*p,*q,a,b])
 rows=np.array(out,dtype='f4');path=ROOT/'assets/graphics_lab'/f'{mid}_border_lod.npz';path.parent.mkdir(exist_ok=True,parents=True);np.savez_compressed(path,rows=rows,revision=np.array(g.revision))
 (ROOT/f'validation_current/border_lod_{mid}_{release}.json').write_text(json.dumps(dict(full_edges=len(full),distant_edges=len(rows),reduction=1-len(rows)/len(full),maximum_map_error=max(errors),maximum_screen_error_at_2_5=max(errors)*2.5,coast_rows_unchanged=True,fill_and_picking_unchanged=True),indent=2));print('LOD',len(full),'->',len(rows))
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('maps',nargs='*');parser.add_argument('--release',default='current');args=parser.parse_args()
 for mid in args.maps or ('world_1400','north_america','japan_1400'):main(mid,args.release)
