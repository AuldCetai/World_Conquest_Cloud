"""Bake two distance fields against the final *rendered* road curves and footprints.

Each leaf cell covers exactly the same UVs as its terrain tile, with a shared
half-unit sampling lattice and enough overlap for bilinear filtering. The red
channel measures road proximity, green is signed distance to the village edge.
No runtime scans of districts or route polylines are needed.
"""
import json
from pathlib import Path
import math
import struct
import sys
import zlib
import numpy as np
from scipy.spatial import cKDTree

ROOT=Path(__file__).resolve().parents[1]/'data/regions/ming'
CELL=128
DENSITY=2
ROAD=3.0
GARDEN=5.0
INNER=2.0

def read(name):
    return json.loads((ROOT/name).read_bytes())


def axes():
    # The five across-strip vertices and six indices per quad follow the
    # format used by ming_road_interaction.gd. Skip bridge decorations.
    blocks=[]
    with (ROOT/'roads.bin').open('rb') as f:
        version,step,halo,n=struct.unpack('<8sIII',f.read(20))
        assert version==b'MINGR001'
        for x,y,v,k,count,length in np.frombuffer(f.read(n*24),'<i4').reshape(n,6):
            raw=zlib.decompress(f.read(length))
            points=np.frombuffer(raw,'<f4',v*2).reshape(-1,2).astype(float)
            idx=np.frombuffer(raw,'<i4',k,v*24).reshape(-1,6)
            rows=idx[:,2]-idx[:,0]
            starts=idx[rows==5,0][::4]
            if len(starts):
                blocks.append(np.stack([.5*(points[starts+j]+points[starts+j+4]) for j in [0,5]],1))
    return np.vstack(blocks)


def survey():
    module=read('geometry.json')
    discs=[t['site'] for t in module['towns'].values()]+read('annexes.json')
    links=[]
    def road(points):
        if len(points)>1: links.extend(zip(points,points[1:]))
    for p in module['harbors']:
        discs.append([*p['point'],p['scale']*3.1])
        road(p['connector'])
    for p in read('precincts.json')['sites']:
        discs.append([*p['at'],p['radius']*.91])
        road([p['at'],p['road']])
    for tower in read('frontier.json')['walls']:
        road(tower['path'])
        for t in tower['towers']:
            discs.append([*t['at'],[1.4,1.94,3.][t['kind']]])
    for p in read('imperial_sites.json')['sites']:
        discs.append([*p['at'],p['scale']*(3 if p['kind']=='gate' else 5.2)])
        road(p.get('path',[]))
    # Do not cut holes for proposed fort positions on empty ground.
    from ming_paths import segments
    paths=np.concatenate([axes(),np.asarray(links),segments()])
    start,end=paths[:,0,:],paths[:,1,:]
    count=np.maximum(1,np.ceil(np.linalg.norm(end-start,axis=1)*6).astype(int))
    seg=np.repeat(np.arange(len(count)),count+1)
    index=np.arange(len(seg))-(np.cumsum(count+1)-count-1)[seg]
    xy=start[seg]+(end-start)[seg]*(index/count[seg])[:,None]
    return np.asarray(discs),xy


def raster(x,y,pad,discs,road_tree,town_tree):
    side=CELL*DENSITY+pad*2
    center=np.array([x+CELL/2,y+CELL/2])
    r=math.sqrt(2)*(CELL/2+pad/DENSITY)
    ix=road_tree.query_ball_point(center,r+ROAD+.1,p=np.inf)
    out=np.zeros((side,side,2),np.uint8)
    if ix:
        grid=(np.arange(side)+.5-pad)/DENSITY
        samples=np.stack(np.meshgrid(x+grid,y+grid),-1)
        dist=cKDTree(road_tree.data[ix]).query(samples,distance_upper_bound=ROAD)[0]
        out[:,:,0]=np.rint((1-np.minimum(dist/ROAD,1))*255).astype('u1')
    for j in town_tree.query_ball_point(center,r+18):
        a,b,radius=discs[j]
        a=(a-x)*DENSITY+pad-.5
        b=(b-y)*DENSITY+pad-.5
        limit=(radius+GARDEN)*DENSITY+1
        lo=max(0,int(a-limit)); hi=min(side,int(a+limit+1))
        top=max(0,int(b-limit)); bottom=min(side,int(b+limit+1))
        if hi<=lo or top>=bottom: continue
        d=np.hypot(np.arange(lo,hi)-a,np.arange(top,bottom)[:,None]-b)/DENSITY-radius
        values=np.rint(np.clip((GARDEN-d)/(GARDEN+INNER),0,1)*255).astype('u1')
        piece=out[top:bottom,lo:hi,1]
        np.maximum(piece,values,out=piece)
    return out


def main(check):
    index=read('terrain_index.json')
    assert index['cell']==CELL
    discs,points=survey()
    road_tree=cKDTree(points)
    town_tree=cKDTree(discs[:,:2])
    print(len(discs),'footprints',len(points),'street samples')
    rows=index['detail']
    path=ROOT/'clearings.bin'
    with path.open('rb' if check else 'wb') as f:
        prefix=struct.pack('<8sI',b'MINGC001',len(rows))
        if check:
            assert f.read(12)==prefix
            sizes=np.frombuffer(f.read(4*len(rows)),'<u4')
        else:
            f.write(prefix)
            f.seek(12+4*len(rows))
            sizes=[]
        for i,row in enumerate(rows):
            x,y,_,_,rate=row[:5]
            pad=4*DENSITY//rate
            raw=raster(x,y,pad,discs,road_tree,town_tree).tobytes()
            if check:
                assert zlib.decompress(f.read(sizes[i]))==raw,(x,y)
            else:
                data=zlib.compress(raw,4)
                f.write(data)
                sizes.append(len(data))
        if check:
            assert not f.read(1)
        else:
            f.seek(12)
            f.write(np.asarray(sizes,'<u4').tobytes())
    print(len(rows),'cells',path.stat().st_size,'bytes', 'verified' if check else 'baked')


if __name__=='__main__':
    main('--check' in sys.argv)
