"""Verify the shipped shoreline, land exclusion index and scenery clearance."""
import hashlib
import struct
import zlib
import numpy as np
import shapely as g
from bake_island_relief import REG, OUTPUT
from bake_island_hydro import water_mask
from bake_island_shores import CELL, FILE


def atlas_edges(name):
    """Match both bilinear guard texels along every neighbouring page."""
    raw = (REG/'bluewater'/name).read_bytes()
    relief = name=='island_relief.bin'
    offset = 32 if relief else 36
    channels = 4 if relief else 1
    w,h,side,pitch,page = struct.unpack_from('<5I',raw,4)
    data = zlib.decompress(raw[offset+64:])
    lut = np.frombuffer(data,'u1',2*w*h).reshape(h,w,2)
    dense = np.frombuffer(data,'u1',side*side*channels,2*w*h)
    n = side//(page+2)
    assert n*(page+2)==side and np.max(lut)<n and pitch==3
    tiles = dense.reshape(n,page+2,n,page+2,channels).transpose(0,2,1,3,4)
    total = 0
    for axis in (0,1):
        a,b = (lut[:-1],lut[1:]) if axis==0 else (lut[:,:-1],lut[:,1:])
        mask = a.any(2)&b.any(2)
        def select(ids,sl):
            yi,xi = ids[mask,1],ids[mask,0]
            return tiles[yi,xi,sl,:,:] if axis==0 else tiles[yi,xi,:,sl,:]
        assert np.array_equal(select(a,slice(-2,None)),select(b,slice(0,2)))
        total += mask.sum()
    print(name,'neighbouring tile joins',total)


def area2(pts):
    v = pts.astype(float)
    a,b = v[:,1]-v[:,0],v[:,2]-v[:,0]
    return a[:,0]*b[:,1]-a[:,1]*b[:,0]


def check():
    atlas_edges('island_relief.bin')
    atlas_edges('continental_shelf.bin')
    raw = (REG/'bluewater/island_silhouette.bin').read_bytes()
    version,n,rings,lines,grid,idx,cell,batches = struct.unpack_from('<4s7I',raw)
    assert version==b'ISG2' and n%3==0 and cell==CELL
    assert raw[32:96] == b''.join(hashlib.sha256((REG/r/'unknown_lands.json').read_bytes()).digest()
                                 for r in ('frontier','bluewater'))
    data = zlib.decompress(raw[96:])
    assert len(data)==(batches+n*2+rings+lines*2+grid*4+idx)*4
    spans = np.frombuffer(data,'<i4',batches)
    assert (spans>0).all() and (spans%3==0).all() and spans.sum()==n
    triangles = np.frombuffer(data,'<f4',n*2,batches*4).reshape(-1,3,2)
    cursor = 4*batches+8*n
    lengths = np.frombuffer(data,'<i4',rings,cursor)
    assert lengths.sum()==lines and min(lengths)>=3
    cursor += rings*4
    points = np.frombuffer(data,'<f4',lines*2,cursor).reshape(-1,2)
    flat = np.split(points,np.cumsum(lengths)[:-1])
    land = g.MultiPolygon([g.Polygon(p) for p in flat])
    assert land.is_valid
    areas = area2(triangles)
    assert np.all(areas<0) or np.all(areas>0), 'Flat or inverted land'
    assert abs(np.abs(areas).sum()*.5-land.area)<.001
    g.prepare(land)
    cursor += 8*lines
    cells = np.frombuffer(data,'<i4',grid*4,cursor).reshape(-1,4)
    refs = np.frombuffer(data,'<i4',idx,cursor+grid*16)
    assert np.isfinite(triangles).all()
    assert refs.min()==2 and refs.max()==n-1 and (refs%3==2).all()
    assert np.array_equal(cells[:,2],np.cumsum(cells[:,3])-cells[:,3])
    assert cells[:,3].sum()==len(refs)
    low = np.floor(triangles.min(axis=1)/cell).astype(int)
    high = np.floor(triangles.max(axis=1)/cell).astype(int)
    assert np.array_equal(np.bincount(refs//3),np.prod(high-low+1,axis=1))
    xy = np.repeat(cells[:,:2],cells[:,3],axis=0)
    assert (xy>=low[refs//3]).all() and (xy<=high[refs//3]).all()
    print('Validated picking',len(triangles),'triangles in',len(cells),'cells')
    inland = water_mask()
    blob = FILE.read_bytes()
    magic,side,num = struct.unpack_from('<4s2I',blob)
    assert magic==b'PAL1' and side==CELL
    assert hashlib.sha256(OUTPUT.read_bytes()).digest()==blob[12:44]
    table = np.frombuffer(blob,'<i4',num*6,44).reshape(-1,6)
    offset = 44+num*24
    assert offset+table[-1,3]+table[-1,4]==len(blob)
    points = []
    strips = 0
    for x,y,kind,start,size,orig in table:
        v = np.frombuffer(zlib.decompress(blob[offset+start:offset+start+size]),'<f4')
        assert v.nbytes==orig and np.isfinite(v).all()
        if kind==0:
            rows = v.reshape(-1,12)
            old = rows[:,[3,7]]
            assert np.all(np.floor(old/side)==[x,y])
            assert (rows[:,8]>0).all()
            points.append(rows[:,[3,7,9,8]])
        else:
            assert kind==1 and orig%96==0
            assert np.isin(v[len(v)//2:],(0,1)).all()
            positions = v[:len(v)//2].reshape(-1,6,2)
            bounds = positions-[x*side,y*side]
            assert bounds.min()>=-48 and bounds.max()<=side+48, 'Surf outside streaming apron'
            assert np.all(area2(positions.reshape(-1,3,2))<0), 'Flat or inverted surf'
            shared = np.all(positions[:,2]==positions[:,4],axis=1) & np.all(positions[:,0]==positions[:,3],axis=1)
            flipped = np.all(positions[:,2]==positions[:,5],axis=1) & np.all(positions[:,1]==positions[:,3],axis=1)
            assert np.all(shared|flipped), 'Split diagonal'
            strips += orig//96
    points = np.vstack(points)
    x,y,t,radius = points.T
    keys = (x*64).astype(np.int64)+(y*64).astype(np.int64)*2097152
    assert len(keys)==len(np.unique(keys)), 'Duplicate anchors'
    # Mesh and GPU transforms use the same positions. Include the support
    # radius in the test so crowns cannot hang over the strand.
    segments = np.vstack([np.stack([b,np.roll(b,1,axis=0)],axis=1) for b in flat])
    shore = g.STRtree(g.linestrings(segments))
    banks = g.STRtree(g.get_parts(inland))
    for start in range(0,len(x),80000):
        block = slice(start,start+80000)
        centres = g.points(x[block],y[block])
        for edges in (shore,banks):
            hits,_ = edges.query(centres,predicate='dwithin',distance=radius[block]*1.055)
            assert not len(hits), 'Object crosses a shoreline or riverbank'
    assert g.contains_xy(land,x,y).all(), 'An object is offshore'
    assert not g.intersects_xy(inland,x,y).any(), 'An object is in a lake or stream'
    print('Surf segments',strips,'objects',len(t),'categories',np.bincount(t.astype(int)))
    print('PASS island visual layers')


if __name__ == '__main__':
    check()
