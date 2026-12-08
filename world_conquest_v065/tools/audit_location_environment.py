import sys,json,csv,math,collections,hashlib,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
parser=argparse.ArgumentParser();parser.add_argument('--research-dir',type=Path,required=True);args=parser.parse_args();sys.path.insert(0,str(args.research_dir/'vendor'))
import shapefile
from shapely.geometry import shape,Point
from shapely.strtree import STRtree
from core.map_data import read_map_records

def dataset(name):
 r=shapefile.Reader(str(next((args.research_dir/name).rglob('*.shp'))),encoding='latin1' if name=='ecoregions' else 'utf-8');records=[];polygons=[]
 for sr in r.iterShapeRecords():
  geom=shape(sr.shape.__geo_interface__)
  if not geom.is_valid:geom=geom.buffer(0)
  polygons.append(geom);records.append(sr.record.as_dict())
 return records,polygons,STRtree(polygons)
eco,ep,et=dataset('ecoregions');regions,rp,rt=dataset('regions')
grid={}
with (args.research_dir/'elevation.csv').open() as f:
 reader=csv.reader(f);next(reader);next(reader)
 for lat,lon,z in reader:grid[(round(float(lat)*2),round(float(lon)*2)%720)]=int(z)
veg={1:'Jungle',2:'Forest',3:'Forest',4:'Forest',5:'Forest',6:'Forest',7:'Grassland',8:'Grassland',9:'Wetland',10:'Grassland',11:'Tundra',12:'Shrubland',13:'Sparse',14:'Wetland',0:'None'}
world={r[0]:r for r in read_map_records(ROOT/'maps/world_1400/wc_world_map.txt')[2]}
oldoptions={'North America':['Plains','Forest','Mountains','Tundra','Coastal'],'South America':['Jungle','Highlands','Plains','Coastal','Forest'],'Europe':['Plains','Forest','Mountains','Coastal','Hills'],'Africa':['Desert','Savanna','Jungle','Highlands','Coastal'],'Asia':['Steppe','Mountains','Forest','Desert','Plains'],'Australia':['Desert','Outback','Forest','Plains','Coastal']}
import re
georeference=json.loads((ROOT/'data/regional_georeference.json').read_text())
transforms={key:[(value['x_scale'],value['x_offset']),(value['y_scale'],value['y_offset'])] for key,value in georeference.items() if key in ('europe_1400','north_america')}
report={};cache={}
for path in sorted((ROOT/'maps').glob('*/*.txt')):
 scenario=path.parent.name;entries={}
 for name,cont,x,y,owner,neighbors in read_map_records(path)[2]:
  reference=world.get(name,(name,cont,x,y)) if scenario in ('europe_1400','north_america') else (name,cont,x,y)
  _,_,sx,sy=reference[:4]
  estimated=scenario in transforms
  if estimated:
   (ax,bx),(ay,by)=transforms[scenario];sx=ax*x+bx;sy=ay*y+by
  lat=90-sy/1620*180;lon=sx/3000*360-180;key=(name,sx,sy,cont)
  if key in cache:entries[name]=cache[key];continue
  match=re.search(r'(\d+)$',name);idx=int(match[1]) if match else sum(map(ord,name));options=oldoptions.get(cont,['Plains']);before=options[idx%len(options)]
  if cont=='Sea Zone':entry=dict(terrain='Ocean',vegetation='None',latitude=round(lat,4),longitude=round(lon,4),previous_terrain=before,quality='sea zone')
  else:
   point=Point(lon,lat);indices=et.query(point,predicate='intersects');nearest=not len(indices)
   index=int(indices[0]) if len(indices) else int(et.nearest(point));ec=eco[index];distance=point.distance(ep[index]);sample=point if not nearest else ep[index].representative_point()
   # Coastal anchor fallback uses nearest boundary, never an arbitrary distant region centroid.
   if nearest:
    from shapely.ops import nearest_points
    sample=nearest_points(point,ep[index])[1]
   iy=round(sample.y*2);ix=round(sample.x*2)%720
   local=[grid.get((iy+dy,(ix+dx)%720),-1) for dy in (-1,0,1) for dx in (-1,0,1)];land=[z for z in local if z>=0]
   z=grid.get((iy,ix),-1)
   if z<0:z=min(land,key=lambda v:abs(v)) if land else 0
   relief=max(land)-min(land) if land else 0
   ids=rt.query(point,predicate='intersects');names=[regions[int(i)]['NAME'] for i in ids]
   biome=int(ec['BIOME_NUM']);terrain='Mountains' if z>=500 and relief>=700 else 'Highlands' if z>=1500 else 'Hills' if z>=250 and relief>=250 else 'Plains'
   if biome==13 and terrain=='Plains':terrain='Desert'
   entry=dict(terrain=terrain,vegetation=veg.get(biome,'Sparse'),latitude=round(lat,4),longitude=round(lon,4),elevation_m=z,relief_m=relief,biome=biome,ecoregion=ec['ECO_NAME'],physical_regions=names,previous_terrain=before,quality='nearest ecological land' if nearest else 'anchor within ecological region',ecoregion_distance_degrees=round(distance,4))
  if estimated:entry['quality']+='; regional background crop georeference';entry['regional_transform']=transforms[scenario]
  cache[key]=entry;entries[name]=entry
 report[scenario]=entries
 lines=path.read_text(encoding='utf-8-sig').splitlines();section=False;new=[]
 for line in lines:
  if line.strip().startswith('['):section=line.strip().lower()=='[territories]'
  if section and line.strip() and not line.lstrip().startswith((';','#','[')):
   fields=[x.strip() for x in line.split('|')];entry=entries[fields[0]];fields=fields[:7];fields.extend([entry['terrain'],entry['vegetation']]);line=' | '.join(fields)
  if line.startswith('; Format:'):line='; Format: Name | Continent | X | Y | Owner | Neighbors | Produced good | Terrain | Vegetation'
  new.append(line)
 path.write_text('\n'.join(new)+'\n',encoding='utf-8')
 print(scenario,len(entries),dict(collections.Counter(e['terrain'] for e in entries.values())),flush=True)
output=ROOT/'data/location_environment_audit.json';output.write_text(json.dumps(dict(method='Representative anchor, ETOPO1 half-degree elevation and 3x3 land relief, RESOLVE biome. Modern ecological proxy, not historical land use.',attribution='RESOLVE Ecoregions2017 (Dinerstein et al.,2017), CC-BY4.0; NOAA ETOPO1; Natural Earth, public domain.',source_sha256={name:hashlib.sha256((args.research_dir/name).read_bytes()).hexdigest() for name in ('ecoregions.zip','regions.zip','elevation.csv')},sources={'ecoregions':'https://ecoregions.world/','elevation':'https://cwcgom.aoml.noaa.gov/erddap/griddap/etopo360.html','regions':'https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-physical-labels/'},scenarios=report),ensure_ascii=True,indent=2)+'\n')
