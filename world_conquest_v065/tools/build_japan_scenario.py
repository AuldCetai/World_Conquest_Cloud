"""Build only the Japan scenario. Optional GIS dependencies are research-only."""
import argparse,sys,json,math,csv,hashlib
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--research-dir',type=Path,required=True);parser.add_argument('--vendor',type=Path,required=True);args=parser.parse_args();sys.path.insert(0,str(args.vendor))
import shapefile
from shapely.geometry import shape,Polygon,box,Point
from shapely.affinity import affine_transform
from shapely.ops import nearest_points
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];config=json.loads((ROOT/'data/scenarios/japan_1400.json').read_text());countries=json.loads((ROOT/'data/countries/wc_japan_clans_1400.json').read_text())['countries']
width,height=config['width'],config['height'];west,south,east,north=config['bounds'];sx=width/(east-west);sy=height/(north-south)
reader=shapefile.Reader(str(next((args.research_dir/'countries').rglob('*.shp'))))
country=next(sr for sr in reader.iterShapeRecords() if sr.record.as_dict()['ADM0_A3']=='JPN')
land=affine_transform(shape(country.shape.__geo_interface__).intersection(box(west,south,east,north)),[sx,0,0,-sy,-west*sx,north*sy]).buffer(0).simplify(.55,preserve_topology=True)
seeds=config['seeds'];points={}
for seed in seeds:
 p=Point((seed['longitude']-west)*sx,(north-seed['latitude'])*sy)
 if not land.buffer(-2).contains(p):p=nearest_points(p,land.buffer(-2))[1]
 points[seed['name']]=(p.x,p.y)

def halfplane(ring,a,b,c):
 out=[]
 for p,q in zip(ring,ring[1:]+ring[:1]):
  fp=a*p[0]+b*p[1]-c;fq=a*q[0]+b*q[1]-c;pin=fp<=1e-7;qin=fq<=1e-7
  if pin:out.append(p)
  if pin!=qin:
   t=fp/(fp-fq);out.append((p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1])))
 return out
cells={};anchors={}
for name,(x,y) in points.items():
 ring=[(0.,0.),(width,0.),(width,height),(0.,height)]
 for other,(xx,yy) in points.items():
  if other!=name:ring=halfplane(ring,2*(xx-x),2*(yy-y),xx*xx+yy*yy-x*x-y*y)
 cell=Polygon(ring).intersection(land).buffer(0);cells[name]=cell
 p=Point(round(x),round(y))
 if not cell.contains(p):p=cell.buffer(-1).representative_point()
 anchors[name]=(round(p.x),round(p.y))
polygons={};neighbors={name:set() for name in cells};shared=[]
for name,cell in cells.items():
 geoms=list(cell.geoms) if cell.geom_type=='MultiPolygon' else [cell]
 polygons[name]=[[[round(x,2),round(y,2)] for x,y in poly.exterior.coords[:-1]] for poly in geoms if poly.area>.2]
for i,(name,cell) in enumerate(cells.items()):
 for other,othercell in list(cells.items())[i+1:]:
  edge=cell.boundary.intersection(othercell.boundary)
  # Numerical clipping can offset shared lines by sub-micropixels. A narrow
  # overlap finds adjacency; serialized shared borders come from cell boundaries.
  if edge.length<.5:
   if cell.boundary.intersection(othercell.buffer(.001)).length<.5:continue
   edge=cell.boundary.intersection(othercell.buffer(.001))
  if edge.length>.5:
   neighbors[name].add(other);neighbors[other].add(name)
   lines=list(edge.geoms) if hasattr(edge,'geoms') else [edge]
   for line in lines:
    if line.geom_type=='LineString' and line.length>.5:shared.append([[round(x,2),round(y,2)] for x,y in line.coords])
for a,b in config['crossings']:neighbors[a].add(b);neighbors[b].add(a)
# Every detached historical island needs a documented crossing; discover isolated
# graph components for an explicit short-distance abstract crossing if necessary.
def components():
 remaining=set(neighbors);out=[]
 while remaining:
  first=min(remaining);reached={first};remaining.remove(first);queue=[first]
  while queue:
   for p in neighbors[queue.pop()]:
    if p in remaining:remaining.remove(p);reached.add(p);queue.append(p)
  out.append(reached)
 return sorted(out,key=len,reverse=True)
extra=[]
while len(components())>1:
 groups=components();main=groups[0];other=groups[1]
 a,b=min(((a,b) for a in main for b in other),key=lambda pair:math.dist(points[pair[0]],points[pair[1]]));neighbors[a].add(b);neighbors[b].add(a);extra.append([a,b])
# Independent elevation samples, not province-ID terrain cycling.
grid={}
with (args.research_dir.parent/'research_v104/elevation.csv').open() as f:
 r=csv.reader(f);next(r);next(r)
 for lat,lon,z in r:grid[(round(float(lat)*2),round(float(lon)*2)%720)]=int(z)
lowlands={'Yamashiro','Settsu','Kawachi','Izumi','Owari','Musashi','Sagami','Shimosa','Kazusa','Kozuke','Echigo','Bizen','Sanuki','Chikuzen','Chikugo','Hizen','Mutsu-Sendai','Ezo-Ishikari','Ezo-Tokachi'}
trade={'Yamashiro','Settsu','Chikuzen','Nagato','Tsushima'};iron={'Izumo','Iwami','Hoki','Mimasaka'};salt={'Awaji','Sanuki','Iyo','Bizen'}
rows=[];audit={}
for seed in seeds:
 name=seed['name'];label=name[3:];iy=round(seed['latitude']*2);ix=round(seed['longitude']*2)%720;values=[grid.get((iy+dy,(ix+dx)%720),-1) for dx in (-1,0,1) for dy in (-1,0,1)];values=[v for v in values if v>=0];z=max(0,grid.get((iy,ix),0));relief=max(values)-min(values) if values else 0
 terrain='Plains' if label in lowlands else 'Mountains' if z>=500 and relief>=700 else 'Highlands' if z>=1500 else 'Hills'
 vegetation='Forest';good='trade' if label in trade else 'iron' if label in iron else 'salt' if label in salt else 'food' if terrain=='Plains' else 'wood'
 x,y=anchors[name];rows.append(f"{name} | Asia | {x} | {y} | {seed['tag']} | {';'.join(sorted(neighbors[name]))} | {good} | {terrain} | {vegetation}")
 audit[name]=dict(latitude=seed['latitude'],longitude=seed['longitude'],terrain=terrain,vegetation=vegetation,elevation_m=z,relief_m=relief,quality='Historical regional seed; modern elevation proxy; potential temperate/boreal forest, not exact1400 cover. Lowland basin overrides explicit.')
folder=ROOT/'maps/japan_1400';folder.mkdir(exist_ok=True)
(folder/'wc_world_map.txt').write_text('; Japan1400 - early Muromachi regional gameplay catchments, not exact historical provincial borders.\n; Name | Continent | X | Y | Owner | Neighbors | Produced good | Terrain | Vegetation\n[map]\nwidth = '+str(width)+'\nheight = '+str(height)+'\n[territories]\n'+'\n'.join(rows)+'\n',encoding='utf-8')
(folder/'province_polygons.json').write_text(json.dumps(dict(width=width,height=height,method='Coast-clipped Voronoi catchments around historical province/region seeds; Natural Earth public-domain Japan coast. Approximate interiors.',polygons=polygons,shared_edges=shared),separators=(',',':')))
image=Image.new('RGB',(width,height),(16,38,56));draw=ImageDraw.Draw(image)
parts=list(land.geoms) if land.geom_type=='MultiPolygon' else [land]
for poly in parts:
 draw.polygon(list(poly.exterior.coords),fill=(52,79,70),outline=(94,126,113))
 for hole in poly.interiors:draw.polygon(list(hole.coords),fill=(16,38,56))
image.save(ROOT/'assets/backgrounds/japan_1400_background.png')
# Geometric game banners. Recognizable family motifs where practical; labelled
# approximations are not asserted to be exact attested1400 military standards.
for index,country in enumerate(countries):
 im=Image.new('RGB',(240,160),country['color']);d=ImageDraw.Draw(im);white='#f4eedc';tag=country['tag']
 d.ellipse((65,15,175,125),outline=white,width=5)
 if tag=='JSHM':d.line((120,24,120,116),fill=white,width=10);d.line((74,70,166,70),fill=white,width=10)
 elif tag=='JTAK':
  for x,y in ((100,52),(140,52),(100,85),(140,85)):d.polygon(((x,y-15),(x+18,y),(x,y+15),(x-18,y)),fill=white)
 elif tag=='JHOS':
  for a in range(8):
   x=120+35*math.cos(a*math.pi/4);y=70+35*math.sin(a*math.pi/4);d.ellipse((x-10,y-10,x+10,y+10),fill=white)
  d.ellipse((108,58,132,82),fill=white)
 elif tag in ('JASH','JKAM','JHAT'):
  d.rectangle((78,48,162,63),fill=white);d.rectangle((78,78,162,93),fill=white)
 else:
  for a in range(3+index%4):
   angle=a*2*math.pi/(3+index%4);x=120+31*math.cos(angle);y=70+31*math.sin(angle);d.ellipse((x-9,y-9,x+9,y+9),fill=white)
  d.text((108,63),tag[1:],fill=white)
 d.text((92,139),tag,fill=white);im.save(ROOT/f'assets/flags/countries/{tag}.png')
# Add scenario to registry without mutating any existing map or asset.
p=ROOT/'data/content/wc_map_registry.json';registry=json.loads(p.read_text());entry=dict(id='japan_1400',name='Japan1400 - Muromachi clans',map_file='maps/japan_1400/wc_world_map.txt',background_file='assets/backgrounds/japan_1400_background.png',start_year=1400,province_count=len(seeds),description='Japan archipelago,82 historical regional catchments and34 scenario-only clans/communities. Approximate1400 political control.')
registry['maps']=[m for m in registry['maps'] if m['id']!='japan_1400']+[entry];p.write_text(json.dumps(registry,indent=2)+'\n')
p=ROOT/'data/content/wc_location_names.txt';lines=[line for line in p.read_text(encoding='utf-8-sig').splitlines() if not line.startswith('JP-')];lines.extend(seed['name']+' | '+seed['display'] for seed in seeds);p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
p=ROOT/'data/content/wc_connection_types.json';types=json.loads(p.read_text());types.update({'|'.join(sorted(pair)):'sea' for pair in config['crossings']+extra});p.write_text(json.dumps(types,indent=2)+'\n')
(ROOT/'data/scenarios/japan_1400_audit.json').write_text(json.dumps(dict(source='Natural Earth10m admin0 Japan coast, public domain; historical seeds/claims approximate. See JAPAN_SCENARIO_V105.txt.',source_sha256=hashlib.sha256((args.research_dir/'countries.zip').read_bytes()).hexdigest(),projection=config['bounds'],additional_crossings=extra,locations=audit),indent=2)+'\n')
print(json.dumps(dict(provinces=len(rows),clans=len(countries),shared_edges=len(shared),extra_crossings=extra)))
