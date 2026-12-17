"""Bake Korea's relief, woodland and river ribbons in the Japan map projection."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import zlib

import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
import shapely as geo
from shapely.ops import substring

from ryukyu_terrain import relief

REGION = Path(__file__).resolve().parents[1] / "data/regions/korea"


def read(path):
    return json.loads(path.read_bytes())


def project(points):
    return (np.asarray(points)-[128.5, 45.8])*[3000/17.8, -2400/16.1]


def round_line(points, rounds=2):
    line = np.asarray(points)
    for _ in range(rounds):
        a, b = line[:-1], line[1:]
        line = np.vstack([line[:1], np.stack([.75*a+.25*b, .25*a+.75*b], 1).reshape(-1, 2), line[-1:]])
    return line


def trace_valley(heights, guide, land):
    """Least-cost valley through a corridor. Penalize upstream steps heavily."""
    lo, hi = np.floor(guide.min(0))-32, np.ceil(guide.max(0))+32
    x, y = [np.arange(a, b+1) for a, b in zip(lo, hi)]
    h = ndi.gaussian_filter(relief(heights, x, y), .65)
    cost = np.zeros_like(h)
    for pos in guide:
        cost[round(pos[1]-lo[1]), round(pos[0]-lo[0])] = 1
    line = geo.LineString(guide).segmentize(.45)
    path_x, path_y = np.rint(geo.get_coordinates(line)-lo).astype(int).T
    cost[path_y, path_x] = 1
    penalty = (ndi.distance_transform_edt(cost == 0)/16)**2
    wet = ~geo.contains_xy(land, x[None, :], y[:, None])
    penalty += 120*wet
    labels = np.arange(h.size).reshape(h.shape)
    rows, cols, costs = [], [], []
    for dx, dy in [(1,0), (0,1), (1,1), (-1,1)]:
        src = labels[1:-1,1:-1].ravel()
        dst = src+dx+dy*len(x)
        delta = h.ravel()[dst]-h.ravel()[src]
        base = math.hypot(dx,dy)*(1+penalty.ravel()[src]+.002*h.ravel()[src])
        for a,b,up in [(src,dst,delta),(dst,src,-delta)]:
            rows.append(a)
            cols.append(b)
            costs.append(base + np.abs(delta)*.07 + np.maximum(0.,up)*.48)
    matrix = csr_matrix((np.concatenate(costs),(np.concatenate(rows),np.concatenate(cols))),shape=(h.size,h.size))
    ids = labels[path_y, path_x]
    _, previous = dijkstra(matrix,indices=ids[0],return_predecessors=True)
    chain = [ids[-1]]
    while chain[-1] != ids[0]:
        p = previous[chain[-1]]
        if p < 0:
            raise ValueError("No drainage path found")
        chain.append(p)
    j,i = np.unravel_index(chain[::-1],h.shape)
    points = np.column_stack((x[i],y[j]))
    return geo.get_coordinates(geo.LineString(points).simplify(.88))


def water(region):
    c = read(region/"coast_input.json")
    land = geo.Polygon(c["rings"][0])
    geo.prepare(land)
    front = geo.LineString(c["frontier"])
    features = read(region/"rivers_input.json")
    with np.load(region/"heights.npz") as f:
        heights = dict(f)
    channels = []
    # The frontier itself follows the two border rivers. Use it as the survey
    # to avoid tiny land slivers where different shoreline surveys disagree.
    for name, end in [("Yalu",0.),("Tumen",front.length)]:
        start = front.project(geo.Point(project(features[name][0][0])))
        channels.append((name, 1.65 if not end else 1.35,
                         geo.get_coordinates(substring(front,start,end)), True))
    han = features["Namhan"][0] + features["Han"][0][1:] + [[126.684,37.678],[126.668,37.745],[126.50,37.752]]
    nakdong = features["Nakdong"][0] + [[128.969,35.083],[128.94,35.015]]
    channels.extend([("Han",1.58,project(han),False),("Nakdong",1.53,project(nakdong),False)])
    # The 1:10m survey does not contain these catchments. Locate a plausible
    # channel in the real DEM between upper valley and estuary landmarks.
    basins = {
        "Geum": (1.29,[(127.60,35.70),(127.74,35.99),(127.73,36.25),(127.50,36.44),
                       (127.29,36.52),(127.11,36.45),(126.91,36.27),(126.87,36.08),(126.57,35.98)]),
        "Seomjin": (1.04,[(127.36,35.65),(127.14,35.53),(127.13,35.35),(127.34,35.24),
                           (127.50,35.20),(127.74,35.06),(127.77,34.94)]),
        "Yeongsan": (1.02,[(127.02,35.38),(126.84,35.12),(126.71,35),(126.57,34.92),(126.42,34.79)]),
        "Taedong": (1.47,[(126.92,39.97),(126.62,39.51),(126.21,39.27),(125.83,39.16),
                          (125.75,39.02),(125.63,38.85),(125.38,38.72),(125.13,38.68)]),
        "Chongchon": (1.12,[(126.99,40.48),(126.58,40.15),(126.26,40.00),(125.94,39.72),
                             (125.65,39.60),(125.43,39.58)]),
        "Ryesong": (.95,[(126.66,38.72),(126.51,38.47),(126.51,38.12),(126.47,37.94),(126.45,37.77)]),
    }
    for name,(width,guide) in basins.items():
        channels.append((name,width,trace_valley(heights,project(guide),land),False))
    rivers=[]
    for name,width,raw,border in channels:
        path = geo.LineString(round_line(raw))
        if not border:
            parts = [line for line in geo.get_parts(path.intersection(land))
                     if line.geom_type=="LineString"]
            path = max(parts,key=lambda p:p.length)
            if path.project(geo.Point(raw[0])) > path.length*.5:
                path = geo.reverse(path)
            if path.boundary.geoms[-1].distance(land.boundary) > .001:
                tail = geo.shortest_line(path.boundary.geoms[-1], land.boundary)
                path = geo.LineString([*path.coords, tail.coords[-1]])
        # Continue a fraction of a river width into the surf.
        line = geo.get_coordinates(path)
        v = line[-1]-line[-2]
        # A narrow estuary must not overshoot the opposite bank.
        extension = width*.61
        while land.contains(geo.Point(line[-1] + v/np.linalg.norm(v)*extension)) and extension > .1:
            extension *= .5
        exit_point = line[-1] + v/np.linalg.norm(v)*extension
        line = np.vstack((line,exit_point)).round(5)
        path=geo.LineString(line)
        if not path.is_simple:
            raise ValueError(f"{name}: self-crossing channel")
        print(name,len(line),round(path.length),line[0],line[-1])
        rivers.append(dict(id="kr_"+name.lower(), name=name, width=width,width_map_units=width,
                           points=line.tolist(),flow_station_at_source=round(-path.length,5)))
    result = dict(schema=1,rivers=rivers)
    (region/"rivers.json").write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8")
    return result


CELL = 64
RATE = 3
SIZE = CELL*RATE
PAD = 14*RATE
PEAKS = [(-72.7, 565.3), (-331.7, 1854.4)]


def import_dem(region, source, japan):
    """The input archive is Terrarium PNG named {z}-{x}-{y}.png."""
    from PIL import Image
    def tile(z, x, y):
        name = f"{z}-{x}-{y}.png"
        f = source/name if (source/name).is_file() else japan/name
        rgb = np.asarray(Image.open(f).convert("RGB"), np.int32)
        h = 256*rgb[:,:,0] + rgb[:,:,1] + (rgb[:,:,2]+128)//256 - 32768
        # The source contains two single-pixel vertical spikes off the
        # southern coast. No summits above 3000 m occur in the area.
        bad = h > 3000
        if bad.any():
            h[bad] = ndi.median_filter(h,3)[bad]
        return h.clip(0,3000).astype("<u2")
    coarse = {f"{x}-{y}":tile(8,x,y) for x in range(215,222) for y in range(93,104)}
    np.savez_compressed(region/"heights.npz",**coarse)
    high = {f"{x}-{y}":tile(10,x,y) for px,py in [(875,379),(871,410)]
            for x in (px,px+1) for y in (py,py+1)}
    np.savez_compressed(region/"heights_peaks.npz",**high)


def hills(heights, peaks, x, y):
    raw = relief(heights,x,y)
    for (cx,cy),(tx,ty) in zip(PEAKS,[(875,379),(871,410)]):
        distance = np.hypot(x[None,:]-cx,y[:,None]-cy)
        if distance.min() > 25: continue
        lon = 128.5+x*17.8/3000
        lat = 45.8-y*16.1/2400
        u = (lon+180)/360*262144-.5-tx*256
        v = 131072*(1-np.arcsinh(np.tan(np.deg2rad(lat)))/math.pi)-.5-ty*256
        image = np.block([[peaks[f"{tx+i}-{ty+j}"] for i in range(2)] for j in range(2)])
        detail = ndi.map_coordinates(image.astype("f"),np.meshgrid(v,u,indexing="ij"),order=1,mode="nearest")
        mask = np.minimum(np.minimum(u[None,:],511-u[None,:]),np.minimum(v[:,None],511-v[:,None]))
        raw += (detail-raw)*np.minimum(smooth(0,18,mask),1-smooth(17,25,distance))
    return raw


def smooth(a,b,values):
    t = np.clip((values-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)


def chart(region):
    c = read(region/"coast_input.json")
    land = geo.union_all([geo.Polygon(r).buffer(0.) for r in c["rings"] if geo.Polygon(r).area > 3.])
    # Continue the highlands in a narrow unplayable margin. This polygon is
    # only a painting mask, never an extension to country or movement data.
    trace = c["frontier"]
    west, east = trace[0], trace[-1]
    horizon = geo.Polygon(trace+[[east[0]+8,east[1]-7],[east[0]+15,east[1]-26],
        [east[0]+30,east[1]-31],[east[0]+39,east[1]-43],[east[0]+58,east[1]-48],
        [east[0]+60,east[1]-70],[432,210],[-920,210],[west[0]-152,west[1]-20],
        [west[0]-108,west[1]-9],[west[0]-67,west[1]-22],[west[0]-59,west[1]-14],
        [west[0]-39,west[1]-13],[west[0]-22,west[1]-5],[west[0]-13,west[1]-8]])
    if not horizon.is_valid:
        raise ValueError("Invalid northern relief margin")
    full = land.union(horizon)
    for item in (land,horizon,full): geo.prepare(item)
    # A two-unit signed distance grid for the unplayable snow and fog.
    cols=np.arange(-960,513,2)
    rows=np.arange(0,1025,2)
    north=geo.contains_xy(horizon,cols[None,:],rows[:,None])
    mainland=geo.contains_xy(land,cols[None,:],rows[:,None])
    # Include the offshore feather as well. If the distance resets right
    # outside the polygon the outer frame reappears as two crest lines.
    taper=ndi.distance_transform_edt(~mainland)*2*ndi.binary_dilation(north,iterations=14)
    taper=ndi.gaussian_filter(taper,1.55)
    return land,full,taper.astype("f")


def margin(taper,x,y):
    if y.min()>990: return np.zeros((len(y),len(x)),dtype="f")
    uv=np.meshgrid(y*.5,(x+960.)*.5,indexing="ij")
    return ndi.map_coordinates(taper,uv,order=1,mode="nearest")


def wave_mask(region,full,taper):
    # East of x=0 the active Japanese ocean is drawn ABOVE the regional
    # relief. Its full-strength colour would bury the shelf and breakers.
    # Follow the same feather as korea_relief, including the negative-x
    # coastline when its shelf reaches across the join.
    pad=44
    x=(np.arange(-pad,1792+pad)+.5)/4
    raw=np.zeros((7680,1792),np.uint8)
    for j in range(0,len(raw),256):
        y=(np.arange(j-pad,j+256+pad)+.5)/4
        cover=geo.contains_xy(full,x[None,:],y[:,None])
        if not cover.any(): continue
        depth=ndi.distance_transform_edt(~cover).astype("f")*.25
        area=1-smooth(1.6,9.5,depth)
        area*=1-smooth(57,105,margin(taper,x,y))
        raw[j:j+256]=np.rint(area[pad:-pad,pad:-pad]*255).astype("u1")
    (region/"terrain_mask.bin").write_bytes(zlib.compress(raw.tobytes(),9))
    print("Wave mask",raw.shape,int((raw>127).sum()))


def terrain_cell(base,peaks,full,fade,noise,ox,oy):
    # The halo is much wider than the largest filter and the shoreline SDF.
    # All noise is in map space, so joins survive atlas and close-up zoom.
    axis = (np.arange(-PAD,SIZE+PAD,dtype=np.float64) + .5)/RATE
    x, y = axis+ox, axis+oy
    membership = geo.contains_xy(full,x[None,:],y[:,None])
    if not membership.any(): return
    window = np.s_[PAD-1:-PAD+1,PAD-1:-PAD+1]
    snowline = margin(fade,x,y)
    if snowline[window].min() > 112.: return
    if membership.all():
        d=np.full(membership.shape,14.,"f")
    else:
        d=ndi.distance_transform_edt(membership)-ndi.distance_transform_edt(~membership)
        d=ndi.gaussian_filter(d.astype("f"),.86)/RATE
        if d[window].max() < -10.8: return
    xx,yy=np.meshgrid(x.astype("f"),y.astype("f"))
    # Fractal humidity follows the terrain at two scales and avoids straight
    # province borders ever turning into rectangular crop or tree boundaries.
    def sample(period,u=0.,v=0.):
        return ndi.map_coordinates(noise,[(yy+v)/period,(xx+u)/period],order=1,mode="grid-wrap")
    basin = sample(35.)
    woods = sample(11.,basin*8.,basin*-5.)*.60 + basin*.40
    folds = sample(4.3,woods*5.,woods*.8)
    fine = sample(1.75,folds*1.1,folds*1.5)
    h = ndi.gaussian_filter(hills(base,peaks,x,y),.76)
    # Condition only the very last strip at a beach. A real sea cliff must
    # retain its relief. The north is inland, so it never gets a shore ramp.
    h *= smooth(-.25,2.4,d)
    hy,hx = np.gradient(h,1/RATE)
    slope = np.hypot(hx,hy)
    smooth_h=ndi.gaussian_filter(h,3.8)
    by,bx=np.gradient(smooth_h,1/RATE)
    local=(hx*.63+hy*.77)/np.sqrt(3600+hx*hx+hy*hy)
    broad=(bx*.63+by*.77)/np.sqrt(1800+bx*bx+by*by)
    ridge=np.clip((h-smooth_h)/97.,-.30,.30)
    shade=.55*local+.45*broad+.29*ridge
    moist=.57*woods+.20*folds+.18*fine
    forest=(.12+.40*smooth(22.,295.,h)+.15*smooth(3.,76.,slope)+.67*moist)
    forest *= (1.-.55*smooth(95.,238.,slope))*(1-smooth(1310.,1910.,h))
    forest = np.clip(forest,0.,.99)
    # Reserve the upper half of the fourth channel for the *unplayable*
    # mainland margin. The transition starts beyond the boundary rivers.
    alpha=.49*forest
    cold=snowline>0.
    alpha[cold]=np.clip(.495+snowline[cold]/230.,.495,1.)
    # RGBA = coast signed distance, sqrt(height), slope lighting and forest.
    texels=np.stack([.5+d/22.,np.sqrt(h/2900.),.5+.43*shade,alpha],-1)
    return np.rint(texels[window].clip(0,1)*255).astype("u1")


def checksum(region):
    digest=hashlib.sha256()
    for file in ("coast_input.json","heights.npz","heights_peaks.npz"):
        digest.update((region/file).read_bytes())
    # Increment the local version when changing field encoding or shading.
    digest.update(f"korea:4/{RATE}/{CELL}".encode())
    return digest.hexdigest()


def terrain(region):
    _,full,fade=chart(region)
    wave_mask(region,full,fade)
    noise=np.random.default_rng(1400).uniform(-1.,1.,(256,256)).astype("f")
    with np.load(region/"heights.npz") as file:
        base=dict(file)
    with np.load(region/"heights_peaks.npz") as file:
        peaks=dict(file)
    tiles=[]
    field=bytearray()
    for oy in range(256,1920,CELL):
        for ox in range(-960,448,CELL):
            if not full.intersects(geo.box(ox-14,oy-14,ox+CELL+14,oy+CELL+14)): continue
            if oy+CELL < 270: continue
            pixels=terrain_cell(base,peaks,full,fade,noise,ox,oy)
            if pixels is None: continue
            chunk=zlib.compress(pixels.tobytes(),5)
            tiles.append([ox,oy,len(field),len(chunk)])
            field.extend(chunk)
    (region/"terrain.bin").write_bytes(field)
    meta=dict(path="res://data/regions/korea/terrain.bin",cell=CELL,pixels=SIZE+2,
              tiles=tiles,origin_y=0,sha256=hashlib.sha256(field).hexdigest())
    (region/"terrain_index.json").write_text(json.dumps(dict(source=checksum(region),land_tiles=meta),
                                                       separators=(",",":"))+"\n",encoding="utf-8")
    print(len(tiles),"Korean terrain tiles",len(field),"bytes")
    return meta


def reservations(region,provinces,data):
    occupied=[]
    def disk(pos,radius):
        occupied.append(geo.Point(pos[:2]).buffer(radius,quad_segs=12))
    def road(points,radius):
        for i in range(0,len(points)-1,32):
            occupied.append(geo.LineString([p[:2] for p in points[i:i+33]]).buffer(radius,quad_segs=3))
    for p in provinces.values():
        if not p.get('water'):
            disk([p['x'],p['y']],8.)
    for strips in data.get("road_paths",{}).values():
        for strip in strips:
            road(strip,.34)
    for dock in data.get("harbors",[]):
        disk(dock["point"],3.7*dock["scale"])
        road(dock.get("shoreline",[]),dock["scale"]*.67)
        road(dock.get("connector",[]),.34)
    for category in ("mines","fort_sites","irrigation"):
        for feature in data.get(category,{}).values():
            disk(feature.get("center",feature.get("point")),feature["radius"]+.1)
            for key in ("road","path"):
                road(feature.get(key,[]),.26)
    for town in data.get("towns",{}).values():
        for key in ("site","district"):
            if town.get(key):
                disk(town[key],town[key][2]+.12)
        road(town.get("path",[]),.26)
    for river in read(region/"rivers.json")["rivers"]:
        road(river["points"],.56*river["width"]+.39)
    return occupied


def fields(region,provinces,occupied,tiles):
    # Small irregular terraces branch from the cleared land around a town.
    # Batch by tile. All rows are ready for Godot's 2D MultiMesh layout.
    rng=np.random.default_rng(1400037)
    land,_,_=chart(region)
    geo.prepare(land)
    groups={}
    clear=geo.STRtree(occupied)
    patches={}
    for pid,p in sorted(provinces.items()):
        if p.get("water"): continue
        planted=0
        for _ in range(36):
            theta=rng.uniform(-math.pi,math.pi)
            r=rng.uniform(11,28)
            u,v=p["x"]+r*math.cos(theta),p["y"]+r*math.sin(theta)
            cell=(math.floor(u/CELL)*CELL,math.floor(v/CELL)*CELL)
            if cell not in tiles: continue
            d,h,light,alpha=tiles[cell][int((v-cell[1])*RATE)+1,int((u-cell[0])*RATE)+1]
            if d<177 or h>128 or alpha>80 or abs(int(light)-128)>42: continue
            key=(math.floor(u/10),math.floor(v/10))
            if any((u-x)**2+(v-y)**2 < 9.5**2 for i in (-1,0,1) for j in (-1,0,1)
                   for x,y in patches.get((key[0]+i,key[1]+j),[])): continue
            a=rng.uniform(-1.5,1.5)
            c,s=math.cos(a),math.sin(a)
            col=rng.uniform(.25,.78)
            w=rng.uniform(1.85,2.52)
            height=rng.uniform(1.27,1.96)
            rows=[]
            for j in (-1,0,1):
                stagger=rng.uniform(-.35,.35)
                for i in (-1,0,1):
                    if i*j and rng.random()<.54: continue
                    dx=i*(w+.15)+stagger
                    dy=j*(height+.15)
                    x,y=u+c*dx-s*dy,v+s*dx+c*dy
                    shape=geo.Polygon([(x+c*m*w-s*n*height,y+s*m*w+c*n*height)
                                       for m,n in [(-.5,-.5),(-.5,.5),(.5,.5),(.5,-.5)]])
                    if len(clear.query(shape,predicate="dwithin",distance=.52)): continue
                    rows.append(([w*c,-height*s,0,x,w*s,height*c,0,y,1,1,1,1,
                                  col+rng.uniform(-.21,.21),rng.random(),w,height],shape))
            # A dry centre texel can still put a corner beyond a tidal inlet.
            rows=[row for row in rows if land.covers(row[1].buffer(.12,quad_segs=2))]
            if len(rows)<3: continue
            patches.setdefault(key,[]).append((u,v))
            for row,shape in rows:
                groups.setdefault(cell,[]).append(row)
                occupied.append(shape)
            planted+=1
            if planted>=7: break
    batches=[]
    payload=bytearray()
    for (x,y),rows in sorted(groups.items()):
        batches.append([x,y,len(payload),len(rows)])
        payload.extend(np.asarray(rows,dtype="<f4").tobytes())
    (region/"relief_fields.bin").write_bytes(payload)
    return dict(path="res://data/regions/korea/relief_fields.bin",batches=batches,count=len(payload)//64)


def build(region,provinces,shapes,data):
    region=Path(region)
    source=region/"terrain_index.json"
    cache=read(source) if source.exists() else {}
    ground=region/"terrain.bin"
    if (cache.get("source")!=checksum(region) or not ground.exists() or
        not (region/"terrain_mask.bin").exists() or
        cache["land_tiles"]["sha256"]!=hashlib.sha256(ground.read_bytes()).hexdigest()):
        meta=terrain(region)
    else:
        meta=cache["land_tiles"]
    field=ground.read_bytes()
    tiles={(x,y):np.frombuffer(zlib.decompress(field[off:off+n]),"u1").reshape(SIZE+2,SIZE+2,4)
           for x,y,off,n in meta["tiles"]}
    occupied=reservations(region,provinces,data)
    cropland=fields(region,provinces,occupied,tiles)
    index=geo.STRtree(occupied)
    trees=bytearray()
    chunks=[]
    for (ox,oy),tile in tiles.items():
        rng=np.random.default_rng((oy*7001+ox)*37)
        xy=rng.uniform(0.,CELL,(3950,2))
        d,h,shade,a=tile[(xy[:,1]*RATE).astype(int)+1,(xy[:,0]*RATE).astype(int)+1].T
        keep=(a<126)&(h<188)&(d>140)&(rng.random(len(xy))<(a/125.-.24)*1.12)
        xy=xy[keep]
        if not len(xy): continue
        ij=np.floor(xy/.64).astype(int)
        xy=xy[np.unique(ij[:,0]*100+ij[:,1],return_index=True)[1]]+[ox,oy]
        xy=np.delete(xy,np.unique(index.query(geo.points(xy),predicate="dwithin",distance=.65)[0]),axis=0)
        n=len(xy)
        if not n: continue
        chunks.append(dict(rect=[ox,oy,CELL,CELL],offset=len(trees)//32,count=n))
        values=np.column_stack([xy,rng.uniform(.29,.64,n),rng.uniform(-math.pi,math.pi,n),
                                rng.integers(16,size=n),rng.uniform(.86,1.,n),
                                rng.uniform(.98,1.08,n),rng.uniform(.89,1.01,n)])
        trees.extend(np.asarray(values,dtype="<f4").tobytes())
    (region/"canopy.bin").write_bytes(trees)
    print("Korean terrain:",len(tiles),"tiles,",len(trees)//32,"trees,",cropland["count"],"rice plots")
    return dict(land_tiles=meta,relief_fields=cropland,
                canopy=dict(path="res://data/regions/korea/canopy.bin",chunks=chunks,count=len(trees)//32))


def extract_water(path):
    names={"Tumen","Yalu","Namhan","Han","Nakdong"}
    source=read(path)["features"]
    found={}
    for feature in source:
        name=feature["properties"]["name"]
        if name not in names: continue
        shape=geo.geometry.shape(feature["geometry"])
        if not (123 < shape.centroid.x < 133 and 34 < shape.centroid.y < 44): continue
        found[name]=[np.round(line.coords,5).tolist() for line in geo.get_parts(shape)]
    if set(found)!=names:
        raise ValueError(f"Missing features from Natural Earth: {names-set(found)}")
    return found


def audit(region):
    """Read-only check of the built map including retained tile and mesh ranges."""
    index=read(region/"terrain_index.json")
    data=read(region/"geometry.json")
    if index["source"]!=checksum(region) or index["land_tiles"]!=data["land_tiles"]:
        raise ValueError("Regenerate the Korean terrain and campaign metadata together")
    field=(region/"terrain.bin").read_bytes()
    if hashlib.sha256(field).hexdigest()!=data["land_tiles"]["sha256"]:
        raise ValueError("Terrain SHA-256 mismatch")
    surface=zlib.decompress((region/"terrain_mask.bin").read_bytes())
    if len(surface)!=1792*7680:
        raise ValueError("The Korean wave suppression mask has incorrect dimensions")
    surface=np.frombuffer(surface,"u1").reshape(7680,1792)
    sample_idx=((np.arange(SIZE)+.5)*4./RATE).astype(int)
    tiles={}
    end=0
    for x,y,offset,n in data["land_tiles"]["tiles"]:
        if offset!=end: raise ValueError("Discontinuous relief offsets")
        end=offset+n
        tiles[x,y]=np.frombuffer(zlib.decompress(field[offset:end]),"u1").reshape(SIZE+2,SIZE+2,4)
    for (x,y),tile in tiles.items():
        if x>=0:
            mask=surface[y*4+sample_idx[:,None],x*4+sample_idx[None,:]]
            core=tile[1:-1,1:-1]
            depth=(.5-core[...,0]/255.)*22
            clear=core[...,3]<126
            if np.any(clear&(depth<2.)&(mask<235)) or np.any(clear&(depth>10.)&(mask>8)):
                raise ValueError(f"Stale shelf mask at {x},{y}. Rebuild with --relief")
        right=tiles.get((x+CELL,y))
        below=tiles.get((x,y+CELL))
        if right is not None and not np.array_equal(tile[:,-2:],right[:,:2]):
            raise ValueError(f"Terrain edge mismatch east of {x},{y}")
        if below is not None and not np.array_equal(tile[-2:,:],below[:2,:]):
            raise ValueError(f"Terrain edge mismatch south of {x},{y}")
    land,_,_=chart(region)
    lines=[]
    for river in read(region/"rivers.json")["rivers"]:
        points=river["points"]
        channel=geo.LineString(points)
        if not channel.is_simple or any(channel.intersects(other) for other in lines):
            raise ValueError(f"Crossed channel {river['name']}")
        if geo.Point(points[-1]).distance(land.boundary)>river["width"]:
            raise ValueError(f"Detached estuary {river['name']}")
        lines.append(channel)
    data['irrigation']=read(region/"irrigation.json")["sites"]
    settlements={k:dict(x=x,y=y) for k,(x,y) in read(region/"geography_seats.json").items()}
    keep_out=reservations(region,settlements,data)
    square=np.array([[-.5,-.5],[-.5,.5],[.5,.5],[.5,-.5]])
    plots=np.fromfile(region/"relief_fields.bin",dtype="<f4").reshape(-1,16)
    if (len(plots)!=data["relief_fields"]["count"] or
        len(plots)!=sum(row[3] for row in data["relief_fields"]["batches"])):
        raise ValueError("Wrong number of terrace instances")
    xy=square@plots[:,[0,4,1,5]].reshape(-1,2,2)+plots[:,None,[3,7]]
    patches=geo.polygons(xy)
    if not geo.covers(land,patches).all(): raise ValueError("Terraces cross the shore")
    if geo.STRtree(keep_out).query(patches,predicate="dwithin",distance=.5).size:
        raise ValueError("Terraces overlap reserved sites")
    trees=np.fromfile(region/"canopy.bin",dtype="<f4").reshape(-1,8)
    if (len(trees)!=data["canopy"]["count"] or
        len(trees)!=sum(chunk["count"] for chunk in data["canopy"]["chunks"])):
        raise ValueError("Wrong number of tree instances")
    if not geo.contains_xy(land,*trees[:,:2].T).all(): raise ValueError("Trees beyond the shoreline")
    obstacles=geo.STRtree(keep_out+list(patches))
    blocked=obstacles.query(geo.points(trees[:,:2]),predicate="dwithin",distance=.64)
    if blocked.size: raise ValueError(f"{blocked.shape[1]} canopy overlaps")
    print("Validated",len(tiles),"tiles,",len(lines),"channels,",len(plots),"plots,",len(trees),"trees")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dem-source",type=Path,help="Directory of z-x-y.png Terrarium tiles")
    cli.add_argument("--japan-cache",type=Path,help="Optional fallback for shared Terrarium tiles")
    cli.add_argument("--rivers-source",type=Path,help="Natural Earth 1:10m river GeoJSON")
    cli.add_argument("--water",action="store_true",help="Recompute river centerlines")
    cli.add_argument("--relief",action="store_true",help="Rebake land tiles and wave mask")
    cli.add_argument("--check",action="store_true",help="Validate compiled terrain without writing files")
    args=cli.parse_args()
    if args.check:
        if args.water or args.relief or args.dem_source or args.rivers_source:
            cli.error("--check must run separately from rebuild options")
        audit(REGION)
    elif not any((args.dem_source,args.rivers_source,args.water,args.relief)):
        cli.print_help()
    else:
        if args.dem_source:
            import_dem(REGION,args.dem_source,args.japan_cache or args.dem_source)
        if args.rivers_source:
            raw=extract_water(args.rivers_source)
            (REGION/"rivers_input.json").write_text(json.dumps(raw,separators=(",",":"))+"\n",encoding="utf-8")
        if args.water: water(REGION)
        if args.relief: terrain(REGION)
