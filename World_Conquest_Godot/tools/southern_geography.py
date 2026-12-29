"""Build the inhabited chart directly on the in-game coastline, without a second land mask.
All political partitions are gameplay approximations. No GIS libraries at runtime.
"""
from pathlib import Path
import collections, csv, json, math, struct, hashlib, zlib
import numpy as np
import shapely as g
from shapely.ops import polylabel

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/regions/southern'
ORIGIN=np.array([128.5,45.8])
SCALE=np.array([3000/17.8,-2400/16.1])
def project(lon,lat):
    return (np.array([float(lon)%360,float(lat)])-ORIGIN)*SCALE
def degrees(p):
    return np.asarray(p)/SCALE+ORIGIN

def islands():
    p=(ROOT/'data/regions/bluewater/island_silhouette.bin').read_bytes()
    assert p[:4]==b'ISG2'
    v,r,n,grid,idx,step,parts=struct.unpack_from('<7I',p,4)
    f=zlib.decompress(p[96:])
    sz=np.frombuffer(f,'<i4',r,parts*4+v*8)
    xy=np.frombuffer(f,'<f4',n*2,parts*4+v*8+r*4).reshape(-1,2).astype(float)
    pieces=[g.Polygon(z) for z in np.split(xy,np.cumsum(sz)[:-1])]
    return [s for s in pieces if s.bounds[1]<project(130,-60)[1]]

def records(file):
    if not (FOLDER/file).exists():return []
    with (FOLDER/file).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def space(p):
    x,y=degrees(p)
    if y>57 or x>180 and y>44:return 228.
    if y>40 and x<107:return 168.
    if 112<x<154 and y< -10:
        return 176. if 118<x<146 and -33<y< -17 else 132.
    if x<99 and y>27:return 112.
    if 131<x<154 and -10.7<y<1:return 87.
    if 90<x<116 and -10<y<8:return 62.
    if x>155:return 85.
    return 78.

def safe_seat(land,pt):
    if land.contains(pt) and pt.distance(land.boundary)>2.6:return pt
    if not land.contains(pt):pt=g.Point(g.get_coordinates(g.shortest_line(pt,land))[-1])
    best=g.intersection(land,pt.buffer(10))
    if best.is_empty:best=land
    piece=max((a for a in g.get_parts(best) if a.area>0),key=lambda p:p.area,default=land)
    return g.maximum_inscribed_circle(piece,tolerance=.2).interpolate(0)

def split_island(land,anchors,rng):
    # A variable-density triangular lattice with mild jitter. Warp identical
    # edge coordinates in both cells before clipping to the exact coast.
    lo,top,hi,bottom=land.bounds
    step=space(land.representative_point().coords[0])
    sites=list(anchors)
    if land.area>.92*step**2:
        g.prepare(land)
        y=top+step*.28
        while y<bottom:
            x=lo+rng.uniform(.1,.83)*space((lo,y))
            while x<hi:
                pitch=space((x,y))
                z=np.array([x,y])+rng.uniform(-.31,.31,2)*pitch
                if g.contains_xy(land,*z) and all(np.linalg.norm(z-a)>.61*pitch for a in anchors):
                    sites.append(z)
                x+=pitch
            y+=.89*space(((lo+hi)*.5,y))
    if len(sites)<2:return [land]
    vor=g.voronoi_polygons(g.MultiPoint(sites),extend_to=land.envelope.buffer(45),ordered=True)
    # Densify on a symmetric dyadic grid to avoid drift between reversed edges.
    def bend(r):
        xy=np.array(r.exterior.coords)
        x0=xy[:-1]
        delta=np.diff(xy,axis=0)
        times=np.ceil(np.linalg.norm(delta,axis=1)/8.).astype(int).clip(1,768)
        ids=np.repeat(np.arange(len(times)),times)
        u=(np.arange(len(ids))-(times.cumsum()-times)[ids])/times[ids]
        x,y=np.round(x0[ids]+u[:,None]*delta[ids],7).T
        a=x+3.85*np.sin(y/19.+np.sin(x/41.))+1.12*np.sin((x+y)/7.4)+.43*np.sin(y/3.2)
        b=y+4.16*np.sin(x/21.+np.sin(y/28.))+1.21*np.cos((x-y)/8.6)+.47*np.sin(x/3.3)
        return g.Polygon(np.round(np.stack((a,b),1),5))
    warped=[bend(p) for p in vor.geoms]
    if not g.coverage_is_valid(warped) or not g.is_valid(warped).all():
        warped=list(vor.geoms)
    patches=g.intersection(warped,land)
    fragments=[p for p in g.get_parts(patches) if p.area>1e-6 and p.geom_type=='Polygon']
    # Combine coastal shards with the neighbour sharing the longest boundary.
    tree=g.STRtree(fragments)
    group=list(range(len(fragments)))
    def leader(i):
        while group[i]!=i:i=group[i]
        return i
    for i in sorted(range(len(fragments)),key=lambda i:fragments[i].area):
        reg=fragments[i]
        if reg.area>space(reg.centroid.coords[0])**2*.18:continue
        targets=[j for j in tree.query(reg) if leader(j)!=leader(i)]
        if not targets:continue
        lengths=g.length(g.intersection(tree.geometries.take(targets),reg))
        if lengths.max()>.0001:group[leader(i)]=leader(targets[int(lengths.argmax())])
    groups=collections.defaultdict(list)
    for i,r in enumerate(fragments):groups[leader(i)].append(r)
    result=[]
    for group in groups.values():
        u=g.coverage_union_all(group)
        for reg in g.get_parts(u):
            if reg.area>1.e-6:result.append(reg)
    assert abs(sum(p.area for p in result)-land.area)<.05
    return result

def partition(rows):
    lands=islands()
    rng=np.random.default_rng(140021)
    prepare=collections.defaultdict(list)
    tree=g.STRtree(lands)
    for row in rows:
        loc=project(row['lon'],row['lat'])
        pin=g.Point(loc)
        i=int(tree.nearest(pin))
        land=lands[i]
        if land.distance(pin)>90:
            print('Excluded distant seat',row['tag'],round(land.distance(pin),1));continue
        if land.area<14:
            candidates=[n for n in tree.query(pin.buffer(80)) if lands[n].area>14]
            if candidates:i=min(candidates,key=lambda n:lands[n].distance(pin))
        pos=safe_seat(lands[i],pin)
        prepare[i].append((row['tag'],np.array(pos.coords[0])))
    # Unsettled satellite rocks remain part of the nearest playable archipelago.
    start=11000
    cells={}; capitals={}; centers={}; coasts={}; small=[]
    for i,land in enumerate(lands):
        if land.area<290 and not prepare[i]:
            small.append(land);continue
        pieces=split_island(land,[p for tag,p in prepare[i]],rng)
        ids=[]
        for piece in pieces:
            key=f'JPN-{start:06d}'
            start+=1
            cells[key]=piece
            ids.append(key)
            c=g.maximum_inscribed_circle(piece,tolerance=min(.75,max(.03,math.sqrt(piece.area)/80.))).interpolate(0)
            centers[key]=np.asarray(c.coords[0])
            coasts[key]=piece.intersection(land.boundary).length>1.
        for tag,p in prepare[i]:
            choice=[key for key in ids if key not in capitals.values()]
            if not choice:raise ValueError(('two seats on one island',i,tag,ids))
            key=min(choice,key=lambda k:cells[k].distance(g.Point(p)))
            capitals[tag]=key
            centers[key]=np.array(safe_seat(cells[key],g.Point(p)).coords[0])
    keys=list(cells)
    tree=g.STRtree(list(cells.values()))
    for rock in small:
        k=keys[int(tree.nearest(rock))]
        cells[k]=g.MultiPolygon(list(g.get_parts(cells[k]))+[rock])
    assert all(g.is_valid(list(cells.values())))
    assert g.coverage_is_valid(list(cells.values()))
    assert abs(sum(p.area for p in cells.values())-sum(p.area for p in lands))<.2
    print('Provinces',len(cells),'seats',len(capitals),'minor islands',len(small),'coverage',sum(len(g.get_coordinates(p)) for p in cells.values()),flush=True)
    return cells,centers,capitals,coasts

def links(cells):
    ids=list(cells)
    shapes=list(cells.values())
    tree=g.STRtree(shapes)
    neighbors={key:[] for key in ids}
    for i,j in tree.query(shapes,predicate='touches').T:
        if j<=i:continue
        if g.intersection(shapes[i],shapes[j]).length>.0001:
            neighbors[ids[i]].append(ids[j])
            neighbors[ids[j]].append(ids[i])
    return neighbors

if __name__=='__main__':
    import sys
    cells,centers,capitals,coasts=partition(records('communities.csv'))
    neighbors=links(cells)
    if len(sys.argv)>1:
        Path(sys.argv[1]).write_text(json.dumps({k:[p.wkb_hex,*centers[k],neighbors[k],coasts[k]] for k,p in cells.items()}))

