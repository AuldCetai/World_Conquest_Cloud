"""Bake streamed Ming topography in the original East Asian campaign projection.

One mipmapped low-pass chart and a location-indexed detail layer share the same
source pixels. This is purely an offline renderer input generator.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import argparse
import hashlib
import io
import json
import math

import numpy as np
from scipy import ndimage as ndi
import shapely as geo
from PIL import Image
from shapely.ops import substring

REGION = Path(__file__).resolve().parents[1] / "data/regions/ming"
CELL = 128
GROUP = 4
ATLAS_PAD = 8
DETAIL_PAD = 4
SHEET = CELL*GROUP
DECIMATE = 2
SCALE = np.array([3000/17.8, -2400/16.1])
ORIGIN = np.array([128.5, 45.8])
SOURCE = ["terrain_coast.geojson", "heights.npz"]


def checksum(paths):
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def survey(region):
    shape = geo.from_geojson((region/"terrain_coast.geojson").read_bytes())
    if not shape.is_valid:
        raise ValueError("Invalid land outline")
    projected = geo.transform(shape, lambda p:(p-ORIGIN)*SCALE)
    parts = list(geo.get_parts(projected))
    mainland = max(parts,key=lambda p:p.area)
    # Keep the land borders free of beaches. Follow the actual survey from
    # the Yalu estuary to the Gulf of Tonkin via Hangzhou Bay, not a bbox.
    ring = geo.LineString(mainland.exterior)
    a, b = [ring.project(geo.Point((np.asarray(pt)-ORIGIN)*SCALE))
            for pt in ((124.369965,40.098293),(108.022227,21.485663))]
    segment = substring(ring,a,b)
    if segment.distance(geo.Point((np.asarray([121.55,31.37])-ORIGIN)*SCALE)) > 80:
        segment = geo.difference(ring,segment)
    coast = geo.unary_union([segment]+[p.boundary for p in parts if p!=mainland])
    coastal_band = coast.buffer(16.,quad_segs=4)
    for o in [projected, coastal_band]:
        geo.prepare(o)
    return projected, coastal_band


def height_source(region):
    # The compressed tile archive also serves province surveys and river work.
    with np.load(region/"heights.npz") as tiles:
        indices = [tuple(map(int,key.split("-"))) for key in tiles]
        (x0,y0),(x1,y1) = np.min(indices,axis=0), np.max(indices,axis=0)
        data = np.empty(((y1-y0+1)*256,(x1-x0+1)*256),np.float32)
        for x,y in indices:
            i,j = (x-x0)*256,(y-y0)*256
            data[j:j+256,i:i+256] = tiles[f"{x}-{y}"]
    return (x0*256+.5,y0*256+.5,ndi.spline_filter(data,order=3,output=np.float32))


def terrain(source, noise, x, y, rate):
    tx,ty,dem = source
    lon = ORIGIN[0]+x/SCALE[0]
    lat = ORIGIN[1]+y/SCALE[1]
    u = (lon+180)*(65536./360.)-tx
    v = 32768*(1-np.arcsinh(np.tan(np.deg2rad(lat)))/math.pi)-ty
    if u.min()<0 or u.max()>=dem.shape[1] or v.min()<0 or v.max()>=dem.shape[0]:
        raise ValueError("Survey exceeds the available height tiles")
    meters = ndi.map_coordinates(dem,np.meshgrid(v,u,indexing="ij"),order=3,prefilter=False)
    h = np.clip(ndi.gaussian_filter(meters,rate*.30),0.,7200.)
    gy,gx = np.gradient(h,1/rate)
    hollow = ndi.gaussian_filter(h,rate*1.05)
    by,bx = np.gradient(hollow,1/rate)
    broad = ndi.gaussian_filter(h,rate*2.7)
    cy,cx = np.gradient(broad,1/rate)
    def light(x,y,scale):
        return (.67*x+.74*y)/np.sqrt(scale*scale+x*x+y*y)
    # Three nested relief scales preserve the Tibetan-facing escarpments,
    # narrow gorges and low coastal foothills at different camera distances.
    shade = .47*light(gx,gy,62.)+.34*light(bx,by,46.)+.19*light(cx,cy,30.)
    shade += .13*np.tanh((h-broad)/108.) + .085*np.tanh((h-hollow)/41.)

    xx,yy = np.meshgrid(x.astype("f"),y.astype("f"))
    def taps(period,a=0.,b=0.):
        return ndi.map_coordinates(noise,[(yy+b)/period,(xx+a)/period],order=1,mode="grid-wrap")
    basin = taps(49.)
    broadleaf = taps(14.,basin*8.,basin*-5.)*.60 + basin*.40
    folds = taps(5.,broadleaf*5.,broadleaf*.8)
    fine = taps(1.95,folds*1.1,folds*1.5)
    rainfall = .54*broadleaf+.28*folds+.18*fine
    slope = np.hypot(gx,gy)
    # Warm humid south, dry loess and steppe in the north-west. These are
    # stylized continuous climate gradients, not claims about land tenure.
    humid = smooth(1340.,2580.,yy-.21*(-xx-2600.)+82.*basin)
    arid = smooth(2300.,3910.,-xx+70.*basin)*(1.-smooth(620.,1780.,yy))
    plains = 1.-smooth(4.,62.,slope)
    forest = .18+.27*humid+.22*smooth(38.,320.,h)+.15*smooth(9.,68.,slope)
    forest += .67*rainfall - .21*plains - .60*arid
    forest *= (1.-.52*smooth(100.,310.,slope))*(1.-smooth(1850.+humid*700.,3080.+humid*700.,h))
    return np.sqrt(h/7200.), .5+.48*shade, np.clip(forest,0.,1.)


def bake_cell(key,source,noise,land,coast,rates):
    ox,oy = key
    rate = rates[key]
    border = 16*rate
    axis = (np.arange(-border,CELL*rate+border,dtype=np.float64)+.5)/rate
    x,y = ox+axis,oy+axis
    take = np.s_[border-DETAIL_PAD:DETAIL_PAD-border,border-DETAIL_PAD:DETAIL_PAD-border]
    area = geo.box(x[0],y[0],x[-1],y[-1])
    if not land.intersects(area):
        return
    if land.covers(area):
        beach = 1.
        outside = None
    else:
        mask = geo.contains_xy(land,x[None,:],y[:,None])
        if not mask.any(): return
        littoral = geo.contains_xy(coast,x[None,:],y[:,None]) if rate==4 else False
        outside = ~(mask|littoral)
        if rate==4:
            d = ndi.distance_transform_edt(mask)-ndi.distance_transform_edt(~mask)
            d = ndi.gaussian_filter(d.astype("f"),.86)/rate
            # Keep deep sea at red zero outside the visible survey too.
            # Otherwise filtering the transparent edge paints a second shore.
            beach = np.where(littoral | (d < -10.6),.5+d/22.,1.)[take]
            if not np.any(mask[take]) and not np.any((beach>0)&(~outside[take])): return
        else:
            beach = 1.
            if not mask[take].any(): return
    height,light,wood = terrain(source,noise,x,y,rate)
    if rate==4:
        # A quarter-unit coastal tile can abut a half-unit upland tile.
        # Sample the coarser field along the joint and feather back to the
        # finer survey across a six-unit band far from actual surf.
        near = [(ox+i,oy+j) for i in (-CELL,0,CELL) for j in (-CELL,0,CELL)
                if rates.get((ox+i,oy+j))==2]
        if near:
            axis = (np.arange(-32,CELL*2+32,dtype=np.float64)+.5)/2
            u,v = ox+axis,oy+axis
            coarse = terrain(source,noise,u,v,2)
            tx = x[border-DETAIL_PAD:DETAIL_PAD-border]
            ty = y[border-DETAIL_PAD:DETAIL_PAD-border]
            distance = np.full((len(tx),len(tx)),8.,dtype='f')
            for ax,ay in near:
                du = np.maximum(0.,np.abs(tx-(ax+CELL*.5))-CELL*.5)
                dv = np.maximum(0.,np.abs(ty-(ay+CELL*.5))-CELL*.5)
                distance = np.minimum(distance,np.maximum(du[None,:],dv[:,None]))
            mix = smooth(.75,6.,distance)
            uv = np.meshgrid((ty-v[0])*2,(tx-u[0])*2,indexing="ij")
            for fine,low in zip((height,light,wood),coarse):
                fine[take] = fine[take]*mix + ndi.map_coordinates(low,uv,order=1)*(1.-mix)
    # Reserve alpha zero for outside the survey. Water gets its own graded
    # distance band in red. Inland edges never acquire surf or sand.
    alpha = .20+.8*wood
    if outside is not None: alpha[outside] = 0.
    size = CELL*rate + 2*DETAIL_PAD
    pixels = np.empty((size,size,4),dtype="u1")
    for i,channel in enumerate([beach,height[take],light[take],alpha[take]]):
        pixels[...,i] = np.rint(np.clip(channel,0.,1.)*255.)
    interior = pixels[DETAIL_PAD:-DETAIL_PAD,DETAIL_PAD:-DETAIL_PAD]
    n,m = CELL//DECIMATE,rate*DECIMATE
    atlas = np.rint(interior.reshape(n,m,n,m,4).mean(axis=(1,3))).astype("u1")
    data = io.BytesIO()
    Image.fromarray(pixels).save(data,format="WebP",quality=40,lossless=True,exact=True,method=2)
    return rate,data.getvalue(),atlas


def small_atlas(patches):
    n = CELL//DECIMATE
    size = SHEET//DECIMATE
    pad = ATLAS_PAD
    blocks = sorted(set((x//SHEET*SHEET,y//SHEET*SHEET) for x,y in patches))
    for ox,oy in blocks:
        full = np.zeros((size+2*n,size+2*n,4),dtype="u1")
        for i,j in product(range(-1,GROUP+1),repeat=2):
            tile = patches.get((ox+i*CELL,oy+j*CELL))
            if tile is not None:
                full[n*(j+1):n*(j+2),n*(i+1):n*(i+2)] = tile
        yield ox,oy,full[n-pad:pad-n,n-pad:pad-n]


def mips(pixels):
    # Hardware-format overview tiles avoid decoder work on first pan.
    while True:
        yield pixels.tobytes()
        if pixels.shape[0] == 1: break
        n = pixels.shape[0]//2
        pixels = np.rint(pixels[:2*n,:2*n].reshape(n,2,n,2,4).mean(axis=(1,3))).astype("u1")


def bake(region,jobs):
    land,coast = survey(region)
    source = height_source(region)
    noise = np.random.default_rng(1400).uniform(-1.,1.,(256,256)).astype("f")
    west,north,east,south = land.bounds
    def grid(a,b):
        return range(math.floor((a-14)/CELL)*CELL,math.ceil((b+14)/CELL)*CELL,CELL)
    cells = [(x,y) for y in grid(north,south) for x in grid(west,east)
             if land.intersects(geo.box(x-14,y-14,x+CELL+14,y+CELL+14))]
    rates = {(x,y):4 if coast.intersects(geo.box(x-6,y-6,x+CELL+6,y+CELL+6)) else 2
             for x,y in cells}
    print("Baking",len(cells),"Ming cells",flush=True)
    patches,detail,overview = {},[],[]
    with (region/"terrain.tmp").open("wb") as inland,(region/"littoral.tmp").open("wb") as littoral:
        with ThreadPoolExecutor(jobs) as pool:
            items = pool.map(lambda key:bake_cell(key,source,noise,land,coast,rates),cells)
            for i,((x,y),result) in enumerate(zip(cells,items),1):
                if result is None: continue
                rate,data,atlas = result
                file = littoral if rate==4 else inland
                detail.append([x,y,file.tell(),len(data),rate])
                file.write(data)
                patches[(x,y)] = atlas
                if i%50 == 0: print(i,"cells",inland.tell()+littoral.tell(),"bytes",flush=True)
    with (region/"overview.tmp").open("wb") as file:
        for x,y,pixels in small_atlas(patches):
            data = b"".join(mips(pixels))
            overview.append([x,y,file.tell(),len(data)])
            file.write(data)
    files = [region/(name+".bin") for name in ("terrain","littoral","overview")]
    for path in files:
        path.with_suffix(".tmp").replace(path)
    index = dict(schema=1,cell=CELL,sheet=SHEET,detail_pad=DETAIL_PAD,atlas_pad=ATLAS_PAD,
                 decimate=DECIMATE,overview=overview,detail=detail,
                 source=checksum([region/f for f in SOURCE]),sha256=checksum(files))
    (region/"terrain_index.json").write_text(json.dumps(index,separators=(",",":"))+"\n",encoding="utf-8")
    print("Baked",len(detail),"detail and",len(overview),"overview tiles",flush=True)


def audit(region):
    index = json.loads((region/"terrain_index.json").read_bytes())
    assert index["source"]==checksum([region/f for f in SOURCE])
    files = [region/(name+".bin") for name in ("terrain","littoral","overview")]
    assert index["sha256"]==checksum(files)
    assert all(f.stat().st_size < 95*1024**2 for f in files)
    patches = {}
    detail = {}
    with files[0].open("rb") as inland, files[1].open("rb") as littoral:
        for x,y,start,size,rate in index["detail"]:
            file = littoral if rate==4 else inland
            assert start==file.tell() and rate in (2,4)
            assert x%CELL==0 and y%CELL==0 and (x,y) not in detail
            array = np.asarray(Image.open(io.BytesIO(file.read(size))).convert("RGBA"))
            assert array.shape == (CELL*rate+2*DETAIL_PAD,)*2+(4,)
            detail[(x,y)] = array
            n,m = CELL//DECIMATE,rate*DECIMATE
            interior = array[DETAIL_PAD:-DETAIL_PAD,DETAIL_PAD:-DETAIL_PAD]
            patches[x,y] = np.rint(interior.reshape(n,m,n,m,4).mean(axis=(1,3))).astype("u1")
        assert not inland.read(1) and not littoral.read(1)
    with files[2].open("rb") as file:
        count = 0
        for row,(x,y,pixels) in zip(index["overview"],small_atlas(patches),strict=True):
            tx,ty,start,size = row
            assert (tx,ty,start)==(x,y,file.tell())
            assert file.read(size)==b"".join(mips(pixels))
            count+=1
        assert not file.read(1)
    seams,transitions = 0,[]
    for (x,y),a in detail.items():
        for axis,key in [(1,(x+CELL,y)),(0,(x,y+CELL))]:
            b = detail.get(key)
            if b is None: continue
            if b.shape!=a.shape:
                # Resample the boundary to common half-unit centres.
                # Compare only surveyed pixels, discounting dry mask edges.
                def line(tile,start):
                    image=np.swapaxes(tile,axis,0)
                    center=DETAIL_PAD if start else image.shape[0]-DETAIL_PAD
                    row=image[center-1:center+1,DETAIL_PAD:-DETAIL_PAD].mean(axis=0)
                    return row.reshape(CELL*2,-1,4).mean(axis=1)
                u,v=line(a,False),line(b,True)
                valid=np.minimum(u[:,3],v[:,3])>=51
                if valid.any():
                    error=np.abs(u[valid]-v[valid]).mean(axis=0)
                    transitions.append(error)
                    assert error.max()<8, (x,y,key,error)
                continue
            p = np.swapaxes(a,axis,0)[-2*DETAIL_PAD:].astype("i2")
            q = np.swapaxes(b,axis,0)[:2*DETAIL_PAD].astype("i2")
            assert np.max(np.abs(p-q))<=1, (x,y,key,np.max(np.abs(p-q)))
            seams+=1
    print(len(detail),"verified detail tiles,",count,"overview tiles,",seams,"continuous shared edges")
    if transitions:
        print(len(transitions),"mixed-resolution seams, peak mean RGBA error",
              np.round(np.max(transitions,axis=0),3).tolist())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region",type=Path,default=REGION)
    parser.add_argument("--jobs",type=int,default=5)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if not args.check:
        bake(args.region,args.jobs)
    audit(args.region)
