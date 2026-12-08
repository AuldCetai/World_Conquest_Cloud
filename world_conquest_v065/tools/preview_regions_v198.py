"""Offline authoring previews; no game screenshot or manual GUI claim."""
import sys,json,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v198 import WORK,STAGE,projected,MapDocument,geometry
from shapely.geometry import box
from PIL import Image,ImageDraw
parser=argparse.ArgumentParser();parser.add_argument('--working',action='store_true');args=parser.parse_args()
d=MapDocument((WORK if args.working else STAGE)/'maps/world_1400/wc_world_map.txt');colors={c['tag']:c.get('color','#999999') for c in d.countries['countries']}
for label,bounds in {'Austria':(8,44,19,50),'Eastern_Europe':(12,40,40,59),'Iceland':(-25,63,-12,67),'Alaska':(-168,58,-135,72),'Central_America':(-105,7,-76,25)}.items():
 x0,y0,x1,y1=projected('world_1400',box(*bounds)).bounds;s=1000/(x1-x0);im=Image.new('RGB',(1000,round((y1-y0)*s)), '#153244');pen=ImageDraw.Draw(im)
 for n,rings in d.geometry['polygons'].items():
  for r in rings:
   if not r or max(x for x,y in r)<x0 or min(x for x,y in r)>x1 or max(y for x,y in r)<y0 or min(y for x,y in r)>y1:continue
   pen.polygon([((x-x0)*s,(y-y0)*s) for x,y in r],fill=colors.get(d.rows[n][4],'#71847b') if d.rows[n][1] not in ('Sea Zone','Ocean') else '#153244')
 for n,rings in d.geometry['polygons'].items():
  g=geometry(rings)
  if not g.intersects(box(x0,y0,x1,y1)):continue
  boundary=g.boundary
  for line in (boundary.geoms if hasattr(boundary,'geoms') else [boundary]):
   if not line.is_empty:pen.line([((x-x0)*s,(y-y0)*s) for x,y in line.coords],fill='#29332b',width=1)
 im.save(ROOT/f'validation_current/preview_v198_{label}.png')
