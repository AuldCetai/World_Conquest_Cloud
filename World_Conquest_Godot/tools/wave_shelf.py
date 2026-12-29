"""Bake water-only shading from the displayed uncharted shorelines.

Run with Python, NumPy and Shapely 2.1 in the repository. No game state, original polygons
or navigation are touched. Stores distances on active tiles and a periodic
noise field for floating ice. Re-run after changing either shoreline mask.
"""
from pathlib import Path
from hashlib import sha256
import math
import struct
import zlib
import json
import numpy as np
import shapely as g
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
REGIONS = ROOT / 'data/regions'
OUTPUT = REGIONS / 'bluewater/continental_shelf.bin'
PAGE = 32
RADIUS = 64
ICE = 512


@lru_cache(maxsize=2)
def playable(name):
    area = g.from_wkb(zlib.decompress((REGIONS/'frontier'/(name+'.wkbz')).read_bytes()))
    g.prepare(area)
    return area


def inland_mask(p):
    """Keep slivers at the Siberian survey boundary under the original veil."""
    return p.bounds[3]<3020 and (p.bounds[2]<6500 or g.intersects(playable('north'),p))


@lru_cache(maxsize=1)
def vietnam_tree():
    return g.STRtree(g.get_parts(playable('vietnam')))


def western_coast(q):
    """Walk both ways from the southern cape to Vietnam and the frame.

    Follow the true seaward arc in either winding. The remaining outline
    is a political land border and must not grow a beach or breakers.
    """
    next_q = np.roll(q,-1,axis=0)
    mid = .5*(q+next_q)
    stop = (q[:,0]<=-7599.999) & (next_q[:,0]<=-7599.999)
    hits,_ = vietnam_tree().query(g.points(mid),predicate='dwithin',distance=.75)
    stop[hits] = True
    ids = np.arange(len(q))
    walk = np.roll(ids,-np.argmax(mid[:,1]))
    barriers = walk[stop[walk]]
    assert len(barriers)>=2 and not stop[walk[0]], 'Check western survey endpoints'
    a,b = barriers[[0,-1]]
    return ((ids-b-1)%len(ids)) < ((a-b-1)%len(ids))


def source_segments(old, extra):
    """Exclude straight artificial cuts between the charts, retaining real coast."""
    cuts = []
    for shape in (old, extra):
        x, y, w, h = shape['bounds']
        cuts.extend([(0, x), (0, x + w), (1, y), (1, y + h)])
    for shape in (old, extra):
        for ring in shape['rings']:
            if inland_mask(g.Polygon(ring)): continue
            q = np.asarray(ring)
            valid = None
            if (q[:,0].min() < -7599.9 and q[:,1].min()<0 and q[:,1].max()>5000):
                valid = western_coast(q)
            for i, ((x, y), (xx, yy)) in enumerate(zip(ring, ring[1:] + ring[:1])):
                if valid is not None and not valid[i]: continue
                if (x == xx and y == yy) or any(
                        max(abs((x,y)[i]-v), abs((xx,yy)[i]-v)) < .01
                        for i, v in cuts):
                    continue
                # Original East Asian shoals already have dedicated shaders.
                if (max(y,yy) < 3300 and max(x,xx) < 7800 and
                        (min(x,xx) > -2600 or max(y,yy) < 2080)):
                    continue
                yield x, y, xx, yy


def shelf(origin, extent, pitch, edges):
    """World-unit distance to the closest segment, truncated offshore."""
    cols, rows = (math.ceil(n / (pitch * PAGE)) for n in extent)
    w, h = cols * PAGE, rows * PAGE
    grid = np.full((h, w), RADIUS**2, dtype=np.float32)
    longitude = np.arange(w)*pitch + pitch*.5 + origin[0]
    latitude = np.arange(h)*pitch + pitch*.5 + origin[1]
    for x, y, xx, yy in edges:
        dx, dy = xx - x, yy - y
        # Subdivide unusually long edges to bound temporary memory.
        count = max(1, math.ceil(max(abs(dx),abs(dy)) / RADIUS))
        den = dx*dx + dy*dy
        for j in range(count):
            x0,x1 = sorted((x+dx*j/count, x+dx*(j+1)/count))
            y0,y1 = sorted((y+dy*j/count, y+dy*(j+1)/count))
            start = max(0, int((x0-origin[0]-RADIUS) // pitch))
            end = min(w, math.ceil((x1-origin[0]+RADIUS)/pitch))
            top = max(0, int((y0-origin[1]-RADIUS) // pitch))
            bottom = min(h, math.ceil((y1-origin[1]+RADIUS)/pitch))
            if start>=end or top>=bottom:
                continue
            u = longitude[None, start:end] - x
            v = latitude[top:bottom, None] - y
            r = np.clip((u*dx+v*dy)/den,0.,1.)
            distance = (u-r*dx)**2 + (v-r*dy)**2
            window = grid[top:bottom,start:end]
            np.minimum(window, distance, out=window)
    np.sqrt(grid,out=grid)
    grid *= -255/RADIUS
    grid += 255
    return np.rint(grid,out=grid).astype(np.uint8)


def pack(grid):
    """One-texel seam guard on all four sides. Slot (0,0) is open ocean."""
    padded = np.pad(grid, 1)
    w, h = grid.shape[1]//PAGE, grid.shape[0]//PAGE
    size = PAGE + 2
    pages = []
    for y in range(h):
        for x in range(w):
            row = padded[y*PAGE:y*PAGE+size, x*PAGE:x*PAGE+size]
            if row.any():
                pages.append((x, y, row))
    n = math.ceil(math.sqrt(len(pages)+1))
    if n*size>4096:
        raise ValueError(f'Shelf needs coarser spacing ({len(pages)} tiles).')
    atlas = np.zeros((n*size,n*size),np.uint8)
    index = np.zeros((h,w,2),np.uint8)
    for k,(x,y,row) in enumerate(pages,1):
        a,b = k%n,k//n
        atlas[b*size:b*size+size,a*size:a*size+size] = row
        index[y,x] = (a,b)
    return index, atlas


def cracks():
    """Toroidal nearest/next-nearest crystal separation and plate tone."""
    n = 18
    rng = np.random.default_rng(1400)
    centers = rng.uniform(.06,.94,(n,n,3))
    uv = (np.arange(ICE)+.5)*n/ICE
    q = np.floor(uv).astype(np.int32)
    nearest = np.full((ICE,ICE),1e3)
    second = nearest.copy()
    tone = np.zeros_like(nearest)
    for j in (-1,0,1):
        for i in (-1,0,1):
            u,v = q[None,:]+i, q[:,None]+j
            crystal = centers[v%n,u%n]
            dist = np.hypot(u + crystal[:,:,0] - uv[None,:],v + crystal[:,:,1] - uv[:,None])
            second = np.minimum(second,np.maximum(dist,nearest))
            tone = np.where(dist<nearest,crystal[:,:,2],tone)
            nearest = np.minimum(dist,nearest)
    rg = np.dstack((np.minimum(1.,second-nearest),tone))
    return np.rint(255*rg).astype(np.uint8)


def bake(old,extra,output,hashes):
    origin, extent = extra['bounds'][:2],extra['bounds'][2:]
    pitch = 3
    grid = shelf(origin, extent,pitch,source_segments(old,extra))
    index, atlas = pack(grid)
    payload = index.tobytes()+atlas.tobytes()+cracks().tobytes()
    header = struct.pack('<4s6I2i',b'SHF2',index.shape[1],index.shape[0],
                         atlas.shape[0],pitch,PAGE,ICE,*origin)
    output.write_bytes(header+hashes+zlib.compress(payload,9))
    print('Shelf',index.shape,atlas.shape,'raw',len(payload),'compressed',output.stat().st_size)


if __name__ == '__main__':
    raw = [(REGIONS / r / 'unknown_lands.json').read_text(encoding="utf-8-sig").strip()
           for r in ('frontier', 'bluewater')]
    hashes = b''.join(sha256(text.encode('utf-8')).digest() for text in raw)
    bake(json.loads(raw[0]), json.loads(raw[1]), OUTPUT, hashes)
