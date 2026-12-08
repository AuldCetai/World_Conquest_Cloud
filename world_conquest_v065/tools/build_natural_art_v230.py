"""Offline natural terrain artwork for retained maps. No campaign/map mutations.
Natural Earth 1:10m water: only River/Lake/Alkaline Lake, no canals/reservoirs.
Elevation: existing half-degree grid; stylized coast distance is not bathymetry.
"""
import argparse,csv,hashlib,json,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def georeference(mid):
 return json.loads((ROOT/'data/regional_georeference.json').read_text()).get(mid,{})
def geographic(mid,x,y):
 if mid=='japan_1400':return 128.5+x*17.8/3000,45.8-y*16.1/2400
 ref=georeference(mid)
 return (x*ref.get('x_scale',1)+ref.get('x_offset',0))*.12-180,90-(y*ref.get('y_scale',1)+ref.get('y_offset',0))/9

def project(mid,lon,lat):
 if mid=='japan_1400':return (lon-128.5)*3000/17.8,(45.8-lat)*2400/16.1
 ref=georeference(mid)
 return ((lon+180)/.12-ref.get('x_offset',0))/ref.get('x_scale',1),((90-lat)*9-ref.get('y_offset',0))/ref.get('y_scale',1)

def source_features():
 import shapefile
 for name,allowed in [('ne_10m_rivers_lake_centerlines.zip',{'River'}),('ne_10m_lakes.zip',{'Lake','Alkaline Lake'})]:
  reader=shapefile.Reader(str(ROOT/'data/scenarios/references'/name))
  for sr in reader.iterShapeRecords():
   row=sr.record.as_dict();kind=row.get('featurecla');label=row.get('name') or ''
   if kind not in allowed or any(word in label.lower() for word in ('canal','reservoir')):continue
   yield kind,label,sr.shape

def water_art(mid,size):
 """Independent water mask retained for geographic regression tests."""
 w,h=size;mask=Image.new('L',size);draw=ImageDraw.Draw(mask);counts={'River':0,'Lake':0,'Alkaline Lake':0};examples=[]
 for kind,name,shape in source_features():
  points=[project(mid,*p[:2]) for p in shape.points]
  if not points:continue
  xs=[p[0] for p in points];ys=[p[1] for p in points]
  if max(xs)<0 or min(xs)>w/2 or max(ys)<0 or min(ys)>h/2:continue
  parts=list(shape.parts)+[len(points)];drawn=False
  for a,b in zip(parts,parts[1:]):
   xy=[(x*2,y*2) for x,y in points[a:b]]
   if kind=='River':
    if len(xy)<2:continue
    # Exclude dateline-spanning segments; no false line across the world.
    chain=[]
    for p in xy:
     if chain and abs(p[0]-chain[-1][0])>w/2:
      if len(chain)>1:draw.line(chain,fill=180,width=2,joint='curve')
      chain=[]
     chain.append(p)
    if len(chain)>1:draw.line(chain,fill=180,width=2,joint='curve');drawn=True
   elif len(xy)>=3:
    # Shapefile exteriors clockwise, holes counterclockwise; keep islands dry.
    area=sum(xy[i][0]*xy[(i+1)%len(xy)][1]-xy[(i+1)%len(xy)][0]*xy[i][1] for i in range(len(xy)))
    draw.polygon(xy,fill=255 if area>0 else 0);drawn=True
  if drawn:
   counts[kind]+=1
   if name:examples.append(name)
 return mask,counts,examples

def depth(mask):
 h,w=mask.shape;d=np.where(mask,0.,float(w+h));x=np.arange(w)
 for y in range(h):
  if y:d[y]=np.minimum(d[y],d[y-1]+1)
  d[y]=np.minimum.accumulate(d[y]-x)+x;d[y]=np.minimum.accumulate((d[y]+x)[::-1])[::-1]-x
 for y in range(h-2,-1,-1):
  d[y]=np.minimum(d[y],d[y+1]+1);d[y]=np.minimum.accumulate(d[y]-x)+x;d[y]=np.minimum.accumulate((d[y]+x)[::-1])[::-1]-x
 return d.astype('f4')

def biome_finish(image,polygons,environments):
    styles=[('Desert','#c3aa73',85),('Savanna','#aaa76d',55),('Tundra','#c2c8bc',65),('Wetland','#5f8780',45),('Jungle','#567b55',40)]
    for kind,color,opacity in styles:
        mask=Image.new('L',image.size);draw=ImageDraw.Draw(mask)
        for p,rings in polygons.items():
            terrain,vegetation=environments[p]
            if kind not in (terrain,vegetation):continue
            for ring in rings:draw.polygon([(x*2,y*2) for x,y in ring],fill=opacity)
        image=Image.composite(Image.new('RGB',image.size,color),image,mask.filter(ImageFilter.GaussianBlur(6)))
    return image


def build(mid):
 from core.map_data import read_map_records,read_location_environments
 path=ROOT/f'maps/{mid}/wc_world_map.txt';lw,lh,records=read_map_records(path);lw,lh=int(lw),int(lh);rows={r[0]:r for r in records};environments=read_location_environments(path)
 payload=json.loads(path.with_name('province_polygons.json').read_text());size=(lw*2,lh*2);w,h=size
 registry=json.loads((ROOT/'data/content/wc_map_registry.json').read_text());entry=next(d for d in registry['maps'] if d['id']==mid)
 old=Image.open(ROOT/entry['background_file']).convert('RGB');old.thumbnail((1200,900));old.save(ROOT/f'validation_current/{mid}_before_v230.png')
 mask=Image.new('L',size);forest=Image.new('L',size);md=ImageDraw.Draw(mask);fd=ImageDraw.Draw(forest)
 for p,rings in payload['polygons'].items():
  if rows[p][1] in ('Sea Zone','Ocean'):continue
  for ring in rings:
   xy=[(x*2,y*2) for x,y in ring];md.polygon(xy,fill=255)
   if environments[p][1] in ('Forest','Jungle'):fd.polygon(xy,fill=255)
 small=mask.resize((max(1,w//4),max(1,h//4)),Image.Resampling.NEAREST);shore=np.array(Image.fromarray(depth(np.array(small)>0)).resize(size,Image.Resampling.BILINEAR))
 grid=np.zeros((361,721),dtype='f4')
 with (ROOT/'data/scenarios/references/elevation_0_5_degree.csv').open() as f:
  reader=csv.reader(f);next(reader);next(reader)
  for lat,lon,z in reader:
   lat,lon,z=map(float,(lat,lon,z));grid[round((lat+90)*2),round((lon%360)*2)]=max(0,z)
 xx,yy=np.meshgrid(np.linspace(0,lw,480),np.linspace(0,lh,round(480*lh/lw)));lon,lat=geographic(mid,xx,yy)
 gx=(lon%360)*2;gy=np.clip((lat+90)*2,0,359.999);ix=np.minimum(gx.astype(int),719);iy=gy.astype(int);tx=gx-ix;ty=gy-iy
 z=(grid[iy,ix]*(1-tx)*(1-ty)+grid[iy,ix+1]*tx*(1-ty)+grid[iy+1,ix]*(1-tx)*ty+grid[iy+1,ix+1]*tx*ty).astype('f4')
 for _ in range(6):
  pad=np.pad(z,1,mode='edge');z=(pad[1:-1,1:-1]*4+pad[:-2,1:-1]+pad[2:,1:-1]+pad[1:-1,:-2]+pad[1:-1,2:])/8
 z=np.maximum(0,np.array(Image.fromarray(z).resize(size,Image.Resampling.BICUBIC)));dy,dx=np.gradient(z)
 shade=.62+.46*np.clip((.55*dx*.24+.65*dy*.24+.7)/np.sqrt(1+(dx*.24)**2+(dy*.24)**2),.34,1.08)
 land=np.array(mask)>0;rgb=np.empty((h,w,3),dtype='u1');grain=np.random.default_rng(230).integers(-2,3,(h,w),dtype='i2')
 stops=[0,180,600,1200,2200,3200];colors=[(139,156,111),(135,151,108),(111,137,102),(129,126,104),(169,158,133),(211,204,182)]
 for c in range(3):
  terrain=np.interp(z,stops,[v[c] for v in colors])*shade+grain
  ocean=np.interp(shore,[0,3,12,35,100],[v[c] for v in [(73,125,133),(48,101,119),(30,72,97),(23,52,77),(18,39,61)]])
  rgb[:,:,c]=np.clip(np.where(land,terrain,ocean),0,255).astype('u1')
 del z,dx,dy,shade,shore,grain
 image=Image.fromarray(rgb);trees=Image.new('L',size);draw=ImageDraw.Draw(trees);fm=np.array(forest);rng=np.random.default_rng(230)
 for y in range(8,h-8,32):
  for x in range(8,w-8,32):
   if fm[y,x]:
    x+=int(rng.integers(-4,5));y1=y+int(rng.integers(-4,5));draw.polygon([(x,y1-4),(x-3,y1+1),(x+3,y1+1)],fill=16)
 image=Image.composite(Image.new('RGB',size,'#263b30'),image,trees)
 water,counts,names=water_art(mid,size)
 # Keep rivers on existing land; open lake shapes can overlap existing coastal water.
 wa=np.array(water);wa=np.where((wa==255)|land,wa,0).astype('u1');water=Image.fromarray(wa)
 image=Image.composite(Image.new('RGB',size,'#497f96'),image,water)
 image=biome_finish(image,payload['polygons'],environments)
 image=Image.composite(Image.new('RGB',size,'#497f96'),image,water)
 background=ROOT/f'assets/backgrounds/{mid}_natural_v230.png';image.save(background,optimize=True)
 tile_root=background.parent/'tiles'/background.stem;tile_root.mkdir(parents=True,exist_ok=True)
 manifest=dict(source_sha256=hashlib.sha256(background.read_bytes()).hexdigest(),native_size=list(size),logical_size=[lw,lh],tile_size=512,levels={})
 for scale in (.5,1.,1.5,2.):
  level=image.resize((round(lw*scale),round(lh*scale)),Image.Resampling.LANCZOS);out=tile_root/str(scale);out.mkdir(exist_ok=True)
  for y in range(0,level.height,512):
   for x in range(0,level.width,512):level.crop((x,y,min(x+512,level.width),min(y+512,level.height))).save(out/f'{x//512}_{y//512}.png')
  manifest['levels'][str(scale)]={'size':list(level.size)}
 (tile_root/'manifest.json').write_text(json.dumps(manifest,indent=2))
 preview=image.copy();preview.thumbnail((1200,900));preview.save(ROOT/f'validation_current/{mid}_after_v230.png')
 water.save(ROOT/f'validation_current/{mid}_natural_water_mask_v230.png')
 report=dict(map=mid,features=counts,names=names,geometry_changed=False,no_human_features=True,levels=list(manifest['levels']),size=list(size),water_pixels=int(np.count_nonzero(wa)),background_bytes=background.stat().st_size)
 (ROOT/f'validation_current/natural_art_{mid}_v230.json').write_text(json.dumps(report,indent=2,ensure_ascii=True))
 print(mid,counts,flush=True)
 return background.relative_to(ROOT).as_posix()

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('maps',nargs='*',default=['world_1400','north_america','japan_1400']);args=parser.parse_args();paths={}
 for mid in args.maps:paths[mid]=build(mid)
 path=ROOT/'data/content/wc_map_registry.json';data=json.loads(path.read_text())
 for entry in data['maps']:
  if entry['id'] in paths:entry['background_file']=paths[entry['id']]
 path.write_text(json.dumps(data,indent=2),encoding='utf-8')
