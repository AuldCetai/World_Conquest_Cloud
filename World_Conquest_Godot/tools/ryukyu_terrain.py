"""Generate compact terrain and tree instance tiles from the local DEM and
surveyed coast. All shoreline distances are computed offline, in map units."""
import hashlib, math, zlib
import numpy as np
from scipy import ndimage as ndi
import shapely as geo
from shapely.ops import nearest_points, polylabel

CELL=64
RATE=4
PAD=14*RATE
W=CELL*RATE

def relief(heights,x,y):
    # Match the mainland Web Mercator z8 tiles at the same map scale.
    lon=128.5+x*17.8/3000
    lat=45.8-y*16.1/2400
    u=(lon+180)/360*65536-.5
    v=32768*(1-np.arcsinh(np.tan(np.deg2rad(lat)))/math.pi)-.5
    out=np.zeros((len(y),len(x)),np.float32)
    for tx in range(int(u.min()//256),int(u.max()//256)+1):
        for ty in range(int(v.min()//256),int(v.max()//256)+1):
            src=np.zeros((512,512),np.float32)
            for i,j in [(0,0),(0,1),(1,0),(1,1)]:
                key=f'{tx+i}-{ty+j}'
                if key in heights:src[j*256:j*256+256,i*256:i*256+256]=heights[key]
            xx=u-tx*256;yy=v-ty*256
            a=np.flatnonzero((xx>=0)&(xx<256));b=np.flatnonzero((yy>=0)&(yy<256))
            out[np.ix_(b,a)]=ndi.map_coordinates(src,np.meshgrid(yy[b],xx[a],indexing='ij'),order=1)
    return out

def mine_access(pid, center, radius, poly, roads, data):
    """Aim the modeled gate at the first road, outside the working quay."""
    harbor = next(h for h in data["harbors"] if h["province"] == pid)
    dock = geo.Point(harbor["point"]).buffer(3.6 * harbor["scale"])
    local = [geo.LineString([v[:2] for v in strip]) for strip in data["road_paths"][pid]]
    targets = [nearest_points(geo.Point(center), lane.difference(dock))[1] for lane in local
               if not dock.covers(lane)]
    targets.append(geo.Point(harbor["connector"][0]))
    for dest in sorted(targets, key=geo.Point(center).distance):
        end = np.asarray(dest.coords[0])
        delta = end - center
        length = np.linalg.norm(delta)
        # japan_mine_site.gd draws the entrance at (-15,72) in a 100-unit frame.
        angle = round(math.atan2(-delta[0], delta[1]) - math.asin(.15*radius/length), 6)
        across = np.array([math.cos(angle),math.sin(angle)])
        gate = center + radius*(-.15*across + .72*np.array([-across[1],across[0]]))
        t = np.linspace(0,1,max(9,math.ceil(length/.55)))[:,None]
        for bend in (.042,-.035,0.):
            curve = gate + t*(end-gate) + np.sin(math.pi*t)**2 * bend * (length-radius*.72)*across
            road = np.round(curve,6)
            path = geo.LineString(road)
            if not poly.buffer(-.35).covers(path) or dock.intersects(path): continue
            if geo.LineString(road[:-1]).intersects(roads) or roads.distance(dest) > .00001: continue
            return angle, road.tolist()
    raise ValueError(f"No dry access to quarry {pid}")


def mine_plans(provinces,shapes,heights,roads,data):
    plans={}
    for pid,p in provinces.items():
        if p['water']: continue
        town=geo.Point(p['x'],p['y'])
        poly=next(x for x in geo.get_parts(shapes[pid]) if x.contains(town))
        if poly.area<86 or (p['terrain']=='Plains' and p['resource'] not in ['clay','salt']):continue
        free=poly.buffer(-.44).difference(roads.buffer(.66)).difference(town.buffer(4.5))
        options=[]
        for part in geo.get_parts(free):
            if part.area<14:continue
            q=polylabel(part,tolerance=.18)
            dist=q.distance(town)
            if dist>22:
                q=geo.LineString([town,q]).interpolate(12)
                if not part.contains(q):continue
            radius=min(2.85,part.boundary.distance(q)*.91)
            if radius<1.53 or not poly.covers(geo.LineString([q,town])):continue
            options.append((radius,q))
        if not options:continue
        rad,point=max(options,key=lambda k:k[0])
        position=np.array(point.coords[0]).round(5)
        rad=round(rad,4)
        angle,road=mine_access(pid,position,rad,poly,roads,data)
        elevation=relief(heights,np.array([point.x]),np.array([point.y]))[0,0]
        plans[pid]=dict(center=position.round(5).tolist(),angle=round(angle,6),radius=round(rad,4),road=road,elevation=int(elevation))
        p['island_survey']['quarries']={'Hills':5,'Mountains':8,'Plains':3}[p['terrain']]
        if p['terrain']=='Mountains':p['buildings']['Mine']=1
    return plans

def build(region,provinces,shapes,data):
    with np.load(region/'heights.npz') as npz: heights=dict(npz)
    tracks=[geo.LineString([r[:2] for r in strip]) for pieces in data['road_paths'].values() for strip in pieces]
    roads=geo.union_all(tracks)
    mines=mine_plans(provinces,shapes,heights,roads,data)
    occupied=[roads.buffer(.79)]
    for pid,p in provinces.items():
        if p['water']: continue
        radius=6.0 if p['buildings'].get('Harbor',0)>=3 else 4.95
        occupied.append(geo.Point(p['x'],p['y']).buffer(radius))
    for dock in data['harbors']:
        occupied.append(geo.Point(dock['point']).buffer(3.5*dock['scale']))
    for m in mines.values():
        occupied.extend([geo.Point(m['center']).buffer(m['radius']*1.25),geo.LineString(m['road']).buffer(.66)])
    reserve=geo.union_all(occupied);geo.prepare(reserve)
    mainland=geo.union_all([s for pid,s in shapes.items() if not provinces[pid]['water']])
    geo.prepare(mainland)
    lowland=geo.union_all([s for pid,s in shapes.items() if provinces[pid]['terrain']=='Plains'])
    geo.prepare(lowland)
    active=set()
    for part in geo.get_parts(mainland):
        x1,y1,x2,y2=part.bounds
        # The northernmost reef overlaps the old sheet by a few units.
        # Keep its transparent halo across the join at Tokara.
        for y in range(math.floor((y1-12-2400)/CELL),math.ceil((y2+12-2400)/CELL)):
            for x in range(math.floor((x1-12)/CELL),math.ceil((x2+12)/CELL)):
                active.add((x*CELL,y*CELL+2400))
    field=bytearray();tiles=[];trees=bytearray();chunks=[]
    for ox,oy in sorted(active):
        # A halo around each tile avoids false coasts and seams at the borders.
        axis=(np.arange(-PAD,W+PAD)+.5)/RATE
        x=axis+ox;y=axis+oy
        xx=x[None,:];yy=y[:,None]
        mask=geo.contains_xy(mainland,xx,yy)
        if not np.any(mask): continue
        signed=(ndi.distance_transform_edt(mask)-ndi.distance_transform_edt(~mask))/RATE
        signed=ndi.gaussian_filter(signed,.86)
        if np.max(signed[PAD:-PAD,PAD:-PAD]) < -11: continue
        elev=ndi.gaussian_filter(relief(heights,x,y),1.24)
        elev*=np.clip(signed*.64,0,1)
        dy,dx=np.gradient(elev,1/RATE)
        shade=(dx*.54+dy*.82)/np.sqrt(3600+dx*dx+dy*dy)
        green=ndi.gaussian_filter(1.-geo.contains_xy(lowland,xx,yy).astype('f'),3.)
        pasture=.38*np.sin(xx*.65+yy*.31)+.23*np.sin(yy*.95-xx*.53)+.21*np.cos(xx*1.21+yy*1.55)
        forest=np.clip(.09+green*.43+.27*pasture+elev*.002,0,1)
        # R = signed distance, G = elevation, B = hillshade, A = canopy.
        pixels=np.stack([.5+signed/22,np.sqrt(elev/700.),.5+.45*shade,forest],axis=-1)
        part=(pixels[PAD-1:-PAD+1,PAD-1:-PAD+1].clip(0,1)*255).round().astype('u1')
        buf=zlib.compress(part.tobytes(),7)
        tiles.append([ox,oy,len(field),len(buf)]);field.extend(buf)
        if np.max(signed)<.95:continue
        rng=np.random.default_rng((oy*7001+ox)*37)
        px,py=rng.random((2,5100))*CELL
        indices=(np.floor(py*RATE).astype(int)+PAD,np.floor(px*RATE).astype(int)+PAD)
        chosen=(signed[indices]>.79)&(rng.random(len(px))<np.maximum(0,(forest[indices]-.21)*1.13))
        px=px[chosen]+ox;py=py[chosen]+oy
        good=~geo.contains_xy(reserve,px,py)
        cells=set();crowns=[]
        for i,j in zip(px[good],py[good]):
            slot=(int(i//.52),int(j//.52))
            if slot in cells:continue
            cells.add(slot)
            crowns.append([i,j,rng.uniform(.29,.64),rng.uniform(-math.pi,math.pi),rng.integers(16),
                           rng.uniform(.86,1.),rng.uniform(.98,1.08),rng.uniform(.89,1.01)])
        if crowns:
            chunks.append(dict(rect=[ox,oy,CELL,CELL],offset=len(trees)//32,count=len(crowns)))
            trees.extend(np.asarray(crowns,dtype='<f4').tobytes())
    for name,payload in [('terrain.bin',field),('canopy.bin',trees)]: (region/name).write_bytes(payload)
    folder='res://data/regions/'+region.name+'/'
    print(len(tiles),'relief tiles',len(field),'bytes',len(trees)//32,'tree crowns',len(mines),'mine sites')
    return {'land_tiles':{'path':folder+'terrain.bin','tiles':tiles,'cell':CELL,'pixels':W+2,'origin_y':2400,
                          'sha256':hashlib.sha256(field).hexdigest()},
            'canopy':{'path':folder+'canopy.bin','chunks':chunks,'count':len(trees)//32},'mines':mines}
