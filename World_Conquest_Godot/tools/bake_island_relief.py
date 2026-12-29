"""Bake visual offshore relief. Requires NumPy and Shapely 2.1, offline only.

Preserve both land surveys and their exact triangles. Generate a sparse,
seam-padded relief atlas and analytical coast distances in world coordinates.
No countries, settlements or simulation state are created here.
"""
from pathlib import Path
import math
import hashlib
import json
import struct
import zlib
import numpy as np
import shapely as g
from wave_shelf import western_coast, inland_mask

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / 'data/regions'
OUTPUT = REG / 'bluewater/island_relief.bin'
HEADER = struct.Struct('<4s5I2i')
ORIGIN = np.array([-7600, -5580])
SIZE = np.array([21600, 25600])
PAGE = 24
PITCH = 3
W,H = (np.ceil(SIZE/(PAGE*PITCH)).astype(int)*PAGE)
W,H = int(W),int(H)
FADE_BEGIN, FADE_END = 80., 183.


def smooth(x):
    t = np.clip(x,0.,1.)
    return t*t*(3.-2.*t)


def load_sampler(path=OUTPUT):
    """Return vectorized sample(x, y). Coordinates are in world units.

    Returns signed shore distance (clipped), altitude, woods and visibility.
    Use the original land polygons as the precise test for object placement.
    """
    raw = Path(path).read_bytes()
    magic,w,h,side,pitch,page,sx,sy = HEADER.unpack_from(raw)
    assert magic == b'ISL1' and page == PAGE and pitch == PITCH
    data = zlib.decompress(raw[HEADER.size + 64:])
    index = np.frombuffer(data, np.uint8, w*h*2).reshape(h,w,2)
    atlas = np.frombuffer(data, np.uint8, offset=w*h*2).reshape(side,side,4)

    def sample(x,y):
        tx,ty = (np.asarray(x)-sx)/pitch,(np.asarray(y)-sy)/pitch
        col,row = np.floor(tx/page).astype(int),np.floor(ty/page).astype(int)
        address = index[row.clip(0,h-1),col.clip(0,w-1)].astype(int)
        valid = (col>=0)&(col<w)&(row>=0)&(row<h)&address.any(axis=-1)
        u,v = address[...,0]*(page+2) + tx%page + .5,address[...,1]*(page+2) + ty%page + .5
        a,b = u.astype(int),v.astype(int)
        fu,fv = (u-a)[...,None],(v-b)[...,None]
        top = atlas[b,a]*(1-fu) + atlas[b,a+1]*fu
        bottom = atlas[b+1,a]*(1-fu) + atlas[b+1,a+1]*fu
        value = top*(1-fv) + bottom*fv
        red = value[...,0]
        shore = np.minimum(red,128.)*.25-6.
        visibility = (1.-smooth((red-137.)/118.))*valid
        return np.where(valid,shore,-6.),value[...,1]/255.,value[...,3]/255.,visibility
    return sample


def polygons(raw):
    rings = []
    for doc in raw:
        for ring in json.loads(doc)['rings']:
            island = g.Polygon(ring)
            # The western mainland includes Burma, the Malayan peninsula
            # and blank Eurasia. Keep the existing inland veil over the latter.
            if inland_mask(island):
                continue
            rings.append(island)
    merged = g.union_all(rings,grid_size=.0001)
    assert merged.is_valid
    return [p for p in g.get_parts(merged) if p.geom_type=='Polygon']


def classes(polys):
    """Scan conversion at sample centres. Clip only by real coastline."""
    field = np.zeros((H,W),np.uint8)
    shore = []
    for poly in polys:
        mainland = poly.area > 3e6
        west = poly.bounds[0]<=-7599.9 and poly.bounds[1]<0
        points = np.asarray(poly.exterior.coords)
        x,y = ((points-ORIGIN)/PITCH - .5).T
        x0,y0,x1,y1 = x[:-1],y[:-1],x[1:],y[1:]
        start = np.ceil(np.minimum(y0,y1)).astype(int)
        stop = np.ceil(np.maximum(y0,y1)).astype(int)
        n = stop-start
        i = np.repeat(np.arange(len(n)),n)
        row = np.arange(n.sum()) + (stop-n.cumsum())[i]
        col = np.ceil(x0[i]+(row-y0[i])*(x1[i]-x0[i])/(y1[i]-y0[i])).astype(int)
        np.bitwise_xor.at(field,(row,col.clip(0,W-1)),2 if mainland else 1)

        first,last = points[:-1],points[1:]
        valid = np.ones(len(first),bool)
        for k,pos in ((0,-7600),(0,14000),(1,-5580),(1,20020)):
            valid &= (first[:,k]!=pos)|(last[:,k]!=pos)
        if west:
            # The border between the Mekong and inland Asia is not coast.
            valid &= western_coast(first)
        shore.append(np.column_stack((x0,y0,x1,y1))[valid])
    np.bitwise_xor.accumulate(field,axis=1,out=field)
    return field,np.vstack(shore)


def distance(edges):
    """Exact near-shore distances and an eight-way sweep for inland relief."""
    grid = np.full((H,W),300.**2,np.float32)
    # Broadcast the analytical projection onto each segment over its first
    # few texels. The sign of distance is supplied by the mesh occupancy.
    for a,b,c,d in edges:
        x0,x1 = max(0,math.ceil(min(a,c)-2)),min(W,math.floor(max(a,c)+2)+1)
        y0,y1 = max(0,math.ceil(min(b,d)-2)),min(H,math.floor(max(b,d)+2)+1)
        if y1<=y0 or x1<=x0: continue
        x,y = np.arange(x0,x1)-a, np.arange(y0,y1)[:,None]-b
        dx,dy = c-a,d-b
        t = np.clip((x*dx+y*dy)/(dx*dx+dy*dy),0.,1.)
        region = grid[y0:y1,x0:x1]
        np.minimum(region,(x-dx*t)**2+(y-dy*t)**2,out=region)
    np.sqrt(grid,out=grid)
    grid *= PITCH
    for _ in range(2):
        for drift in (grid,grid[::-1]):
            for prev,line in zip(drift,drift[1:]):
                np.minimum(line,prev+PITCH,out=line)
                corners = prev+PITCH*math.sqrt(2.)
                np.minimum(line[1:],corners[:-1],out=line[1:])
                np.minimum(line[:-1],corners[1:],out=line[:-1])
        grid = grid.T.copy()
    return grid


NOISE = np.random.default_rng(1400).random((512,512),dtype=np.float32)*2.-1.


def noise(x,y):
    i,j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    u,v = smooth(x-i.astype(np.float32)),smooth(y-j.astype(np.float32))
    a,b,c,d = i&511,(i+1)&511,j&511,(j+1)&511
    return (NOISE[c,a]*(1.-u) + NOISE[c,b]*u)*(1.-v) + (NOISE[d,a]*(1.-u) + NOISE[d,b]*u)*v


# Art direction for major ridges, craters, highlands and their rain shadows.
# Longitude follows the campaign across the date line. Widths use map units.
SUMMITS = [
    (204.42,19.82,46,46,.88,0,.088), (204.39,19.475,54,49,.86,-.46,.087),
    (204.13,19.69,30,23,.68,.46,.085), (204.71,19.42,25,24,.54,.35,.15),
    (204.20,20.07,21,35,.58,-.8,0), (203.75,20.71,30,21,.86,-.18,.15),
    (203.39,20.89,16,15,.77,0,0), (200.5,22.07,31,34,.72,.15,.18),
    (202.11,21.42,37,8,.6,.81,0),(201.87,21.48,28,8,.64,1.08,0),
    (116.56,6.08,118,55,.82,-.6,0), (114.7,2.1,380,95,.49,.5,0),
    (137.16,-4.08,520,92,.76,.13,0), (144.,-5.8,640,103,.71,.37,0),
    (101.1,-.60,669,68,.59,.9,0), (110.68,-7.55,490,49,.61,.13,0),
    (115.51,-8.34,24,24,.82,0,.1), (116.46,-8.4,32,28,.77,0,.14),
    (172.67,-41.89,247,72,.72,-.63,0), (170.17,-43.59,417,52,.84,-.63,0),
    (168.23,-44.71,253,63,.74,-.70,0), (175.57,-39.28,37,37,.82,0,.1),
    (174.06,-39.30,29,29,.83,0,.05), (146.,-42.,150,98,.62,-.3,0),
    (98.62,10.2,544,55,.57,1.36,0), (94.02,19.92,416,71,.52,1.18,0),
    (165.,-21.1,255,42,.49,.66,0), (147.,-7.5,219,77,.61,.56,0)
]


def relief(x,y,d):
    # Domain-warped folded mountains with a lowland shelf. Generate every
    # octave in world space so the lighting has no relation to page edges.
    u = x + noise(x/95,y/95)*24 + noise(x/34,y/34)*5
    v = y + noise(y/116,x/116)*31 + noise(y/36,x/36)*6
    broad = noise(u/205,v/120)
    fold = 1.-np.abs(noise((u+.42*v)/88,(v-.38*u)/42))
    spine = 1.-np.abs(noise(u/32,v/27))
    n = noise(132+u/14,119+v/14)
    rough = noise(v/7,u/7)
    high = smooth(.49+.76*broad+.21*fold)
    h = .07+.51*high*(.27+.54*fold+.19*spine)
    # Low coral islands do not grow mountains on the scale of Hawaii.
    atoll = (x>4960)&(y>4375)&(y<8300)&(x>5800)
    h[atoll] *= .23
    for lon,lat,sx,sy,rise,angle,crater in SUMMITS:
        a,b = (lon-128.5)*3000/17.8,(45.8-lat)*2400/16.1
        radius = max(sx,sy)*1.6
        pick = (np.abs(x-a)<radius)&(np.abs(y-b)<radius)
        if not pick.any():continue
        vx,vy = x[pick]-a,y[pick]-b
        ca,sa = math.cos(angle),math.sin(angle)
        warp = min(sx,sy)*.11
        vx += warp*(n[pick]+.5*rough[pick])
        vy += warp*(spine[pick]-.55+.3*rough[pick])
        r = np.hypot((vx*ca+vy*sa)/sx,(vy*ca-vx*sa)/sy)
        layer = rise*np.maximum(0.,1.-r*.82)**1.4
        if crater:
            layer -= .23*smooth(1.-r/crater)
        h[pick] = np.maximum(h[pick],layer*(.92+.19*spine[pick])+.14*h[pick])
    h += (.043+.16*h)*n + (.014+.1*h)*rough + .11*spine
    slope = smooth(.72+.38*broad-.38*fold)
    h *= smooth(d/np.maximum(9.,44.*slope))
    h = np.clip(h,0.,1.)
    rain = noise(v/68,u/91)*.24 + noise(x/27,y/25)*.21
    lat = np.abs(45.8-y*16.1/2400)
    woods = .79 + rain + .15*n - .33*smooth((lat-22)/45.) - .15*h
    australia = (x>-2610)&(x<4300)&(y>8425)&(y<12660)
    dry = australia*smooth((2650.-x)/2300.)*smooth((y-8620.)/1100.)
    woods -= .54*dry
    woods -= .46*smooth((h-.42)/.38)
    woods *= smooth((68.-lat)/14.)*smooth((d-.7)/3.)
    return h,np.clip(woods,0.,1.)


def bake(polys,hashes):
    mask,edges = classes(polys)
    print('Coasts',len(edges), 'cells', np.count_nonzero(mask), flush=True)
    dist = distance(edges)
    valid = (mask==1) | ((mask==2)&(dist<FADE_END+6.)) | (dist<7.)
    rows,cols = np.where(valid)
    del valid
    print('Relief samples',len(cols),flush=True)
    image = np.zeros((H,W,4),np.uint8)
    # Unallocated texels are opaque terra incognita under the view layer.
    image[...,0]=255
    for start in range(0,len(rows),260000):
        i,j = rows[start:start+260000],cols[start:start+260000]
        x = (j.astype(np.float32)+.5)*PITCH+ORIGIN[0].item()
        y = (i.astype(np.float32)+.5)*PITCH+ORIGIN[1].item()
        d = np.where(mask[i,j]==0,-dist[i,j],dist[i,j])
        h,woods = relief(x,y,d)
        depth = np.clip((d+6.)*4.,0.,128.)
        ink = np.clip((d-FADE_BEGIN)/(FADE_END-FADE_BEGIN),0.,1.)
        depth = np.where((mask[i,j]==2)&(d>26.),137.+118.*ink,depth)
        image[i,j,0] = np.rint(depth)
        image[i,j,1] = np.rint(h*255.)
        image[i,j,3] = np.rint(woods*255.)
    del dist,mask
    def height(dx,dy):
        return image[(rows+dy).clip(0,H-1),(cols+dx).clip(0,W-1),1].astype(np.float32)/255.
    light = .81*(height(1,0)-height(-1,0)) + .61*(height(0,1)-height(0,-1))
    image[rows,cols,2] = np.rint(127.5+126.*np.tanh(5.2*light))
    active = np.zeros((H//PAGE,W//PAGE),bool)
    active[rows//PAGE,cols//PAGE] = True
    ry,rx = np.where(active)
    n = math.ceil(math.sqrt(len(ry)+1))
    stride = PAGE+2
    side = n*stride
    assert side<=4096
    index = np.zeros(active.shape+(2,),np.uint8)
    atlas = np.zeros((side,side,4),np.uint8)
    padded = np.pad(image,((1,1),(1,1),(0,0)),mode='edge')
    del image
    for k,(i,j) in enumerate(zip(ry,rx),1):
        a,b = k%n,k//n
        atlas[b*stride:(b+1)*stride,a*stride:(a+1)*stride] = padded[i*PAGE:i*PAGE+stride,j*PAGE:j*PAGE+stride]
        index[i,j] = a,b
    blob = index.tobytes()+atlas.tobytes()
    header = HEADER.pack(b'ISL1',index.shape[1],index.shape[0],side,PITCH,PAGE,*ORIGIN)
    OUTPUT.write_bytes(header+hashes+zlib.compress(blob,7))
    print('Islands',len(polys),'tiles',len(rx),'atlas',side,'raw',len(blob),'stored',OUTPUT.stat().st_size)


if __name__ == '__main__':
    raw = [(REG/r/'unknown_lands.json').read_text(encoding='utf-8-sig').strip()
           for r in ('frontier','bluewater')]
    hashes = b''.join(hashlib.sha256(text.encode()).digest() for text in raw)
    bake(polygons(raw),hashes)
