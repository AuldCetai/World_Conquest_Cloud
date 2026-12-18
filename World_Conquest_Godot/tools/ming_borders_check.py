"""Audit the assembled Ming campaign, its topology, picking and hardpoints.
Run from the Godot directory with Python 3.10+, NumPy, SciPy and Shapely 2.1+.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import zlib

import numpy as np
import shapely as g

DATA = Path(__file__).resolve().parents[1] / 'data'
GRID = 128.0
GAP = 1.4


def read(path):
    return json.loads(path.read_bytes())


def pair(a,b):
    return (a,b) if a<b else (b,a)


class Report:
    def __init__(self):
        self.issues = defaultdict(list)

    def test(self,ok,label,what):
        if not ok:
            self.issues[label].append(str(what))

    def done(self):
        for label,items in self.issues.items():
            print(f'FAIL {label}: {len(items)}; examples {", ".join(items[:12])}')
        if self.issues:
            raise SystemExit(1)
        print('Ming survey, screen picking and hardpoint checks passed.')


def geometry(report,obj,ids,cells,land,sites):
    invalid = np.where(~g.is_valid(cells))[0]
    for i in invalid:
        report.test(False,'invalid district',ids[i])
    if len(invalid): report.done()
    report.test(g.coverage_is_valid(cells),'shared edge coverage','non-matching rings')
    union = g.coverage_union_all(cells)
    diff = g.symmetric_difference(union,g.set_precision(land,.0001)).area
    report.test(diff<.5,'difference from surveyed outline',round(diff,4))
    totals = np.array([len(obj['triangles'][pid])//3 for pid in ids])
    tris = np.concatenate([obj['triangles'][pid] for pid in ids]).reshape(-1,3,2)
    meshes = g.polygons(tris)
    areas = np.add.reduceat(g.area(meshes),np.cumsum(totals)-totals)
    delta = np.abs(areas-g.area(cells))
    report.test(delta.max()<.01,'triangle area mismatch',ids[int(np.argmax(delta))])
    invalid = np.flatnonzero(~g.is_valid(meshes))
    report.test(not len(invalid),'degenerate triangles',len(invalid))
    outside = np.flatnonzero(~g.covers(np.repeat(cells,totals),g.centroid(meshes)))
    report.test(not len(outside),'triangles outside district',len(outside))
    print(f'{len(ids):,} districts, {len(meshes):,} triangles, area delta {diff:.5f} square units')
    extra,areas,occupied = [],[],[]
    for pid,cell,site in zip(ids,cells,sites):
        if g.get_num_geometries(cell)==1: continue
        parts = sorted(g.get_parts(cell),key=lambda p:-p.area)
        occupied.append(pid)
        report.test(parts[0].contains(g.Point(site)),'seat off main district landmass',pid)
        extra.extend(parts[1:])
        areas.extend(p.area for p in parts[1:])
    if extra:
        mainland = max(g.get_parts(land),key=lambda p:p.area)
        inland = sum(mainland.covers(g.point_on_surface(x)) for x in extra)
        print(f'{len(occupied)} multipart districts, {len(extra)} detached parts ({inland} on mainland), '
              f'total {sum(areas):.2f}, largest {max(areas):.2f}, share {sum(areas)/union.area:.5%}')


def picking(report,ids,cells,sites,bounds):
    # Reconstruct the floor-based grid used by MapData.pick(), including
    # negative x. Land wins before the legacy sea polygons at the same XY.
    grid = defaultdict(list)
    for i,(l,t,r,b) in enumerate(np.floor(g.bounds(cells)/GRID).astype(int)):
        for y in range(t,b+1):
            for x in range(l,r+1):
                grid[x,y].append(i)
    x,y,w,h=bounds
    report.test(np.all(g.covers(g.box(x,y,x+w,y+h),cells)),'district outside world rect',bounds)
    g.prepare(cells)
    # Choose the camera from the game's world rectangle and project every
    # seat to the nearest pixel in a virtual scrolled map of that zoom.
    edge = np.min(g.distance(g.points(sites),g.boundary(cells)))
    print(f'Lowest seat clearance {edge:.3f} map units, {len(grid)} occupied pick cells')
    for zoom in (.25,1.,4.,24.):
        cam = np.array([x,y],dtype='f')
        xy = np.rint((sites.astype('f')-cam)*zoom)/zoom+cam
        indices=np.floor(xy/GRID).astype(int)
        hits=np.full(len(sites),-1)
        for i,k in enumerate(indices):
            choices=grid[tuple(k)]
            if choices:
                mask=g.contains_xy(cells[choices],*xy[i])
                if mask.any(): hits[i]=choices[int(np.flatnonzero(mask)[-1])]
        failures=np.flatnonzero(hits!=np.arange(len(ids)))
        print(f'Picking at {zoom:g}x: {len(sites)-len(failures):,}/{len(sites):,} pixel-rounded seats')
        if zoom>=1.:
            for i in failures: report.test(False,'incorrect land pick',ids[i])


def topology(report,obj,provinces,ids,land,lakes):
    keys=set(ids)
    sides=defaultdict(list)
    for pid in ids:
        for ring in obj['polygons'][pid]:
            for a,b in zip(ring,ring[1:]+ring[:1]):
                sides[pair(tuple(a),tuple(b))].append(pid)
    shared=defaultdict(float)
    outline=0.
    for x,y,u,v,a,b in obj['render_edges']:
        edge=pair((x,y),(u,v))
        sources=sides.pop(edge,[])
        length=math.dist(*edge)
        report.test(length>0,'zero-length edge',edge)
        report.test(sorted(sources)==sorted(tag for tag in [a,b] if tag in keys),'edge owner mismatch',(a,b,edge))
        if a in keys and b in keys: shared[pair(a,b)]+=length
        else: outline+=length
    report.test(not sides,'missing rendered edges',len(sides))
    graph={pid:set(provinces[pid]['neighbors']) for pid in ids}
    roads={pid:set(provinces[pid]['travel_neighbors']) for pid in ids}
    active=[]
    for (a,b),length in shared.items():
        if b in graph[a]: active.append(length)
        report.test((b in graph[a])==(length>=GAP),'neighbor shared length',(a,b,round(length,3)))
    ferries={pair(*k) for k in obj['ferries']}
    paths={pair(*k.split('|')):v for k,v in obj['march_routes'].items()}
    report.test(len(paths)==len(obj['march_routes']),'duplicated roads',len(paths))
    report.test(len(ferries)==len(obj['ferries']),'duplicated ferries',len(ferries))
    report.test(ferries.issubset(paths),'unmapped ferry',ferries-set(paths))
    for label,edges in [('neighbors',graph),('travel_neighbors',roads)]:
        for a,row in edges.items():
            report.test(len(row)==len(provinces[a][label]),'duplicate '+label,a)
            for b in row:
                report.test(a!=b and a in provinces.get(b,{}).get(label,[]),'asymmetric '+label,(a,b))
                if b not in keys: continue
                k=pair(a,b)
                report.test(k in shared or k in ferries,'non-adjacent link',(a,b))
                if label=='travel_neighbors':
                    report.test(k in paths and b in graph[a],'missing marching path',(a,b))
                else:
                    report.test(b in roads[a] or bool(roads[a]&roads[b]),'more than one detour',(a,b))
    seen=set()
    stack=[ids[0]]
    while stack:
        a=stack.pop()
        if a not in seen:
            seen.add(a)
            stack.extend((roads[a]&keys)-seen)
    report.test(len(seen)==len(keys),'disconnected travel network',len(keys-seen))
    dry = land.difference(lakes)
    g.prepare(dry)
    lengths=[]
    for key,path in obj['march_routes'].items():
        a,b=key.split('|')
        route=g.LineString(path)
        for u,v,tip in [(a,b,path[0]),(b,a,path[-1])]:
            p=provinces[u]
            report.test(math.dist(tip,(p['x'],p['y']))<.002,'route endpoint',(u,v))
            report.test(v in p['travel_neighbors'],'route not traversable',(u,v))
            report.test((v in p.get('ferry_neighbors',{}))==(pair(u,v) in ferries),'inconsistent ferry',(u,v))
        if pair(a,b) in ferries or a not in keys or b not in keys: continue
        lengths.append(route.length)
        if not dry.covers(route):
            report.test(route.difference(dry).length<.001,'road on open water',key)
    print(f'{len(shared):,} shared borders, lengths of adjacent edges {min(active):.3f} to {max(active):.3f}, '
          f'{len(shared)-len(active)} tiny stubs, outer outline {outline:.2f} units')
    print(f'{len(paths):,} routes, {len(ferries)} ferries, {len(seen):,} reached seats, '
          f'longest internal road {max(lengths):.2f} units')


def batches(report,root,sites):
    exact=[]
    with (root/'roads.bin').open('rb') as file:
        magic,step,halo,n=struct.unpack('<8sIII',file.read(20))
        report.test(magic==b'MINGR001','road data version',magic)
        rows=np.frombuffer(file.read(n*24),'<i4').reshape(n,6)
        for x,y,v,k,count,length in rows:
            raw=zlib.decompress(file.read(length))
            points=np.frombuffer(raw,'<f4',v*2).reshape(-1,2)
            bounds=np.max(np.abs(points-(np.array([x,y])+.5)*step),initial=0)
            report.test(bounds<=step*.5+halo,'batch clipped',(x,y))
            exact.extend(np.frombuffer(raw,'<f4',count*5,v*24+k*4).reshape(-1,5))
        report.test(not file.read(1),'orphan batch bytes','roads.bin')
    actual=np.array(exact)
    from ming_terrain_towns import PRIMARY
    for a,b,label in [(actual[actual[:,4]<PRIMARY,:2],sites,'towns'),(actual[actual[:,4]>=PRIMARY,:3],
            np.array(read(root/'annexes.json')),'annexes')]:
        report.test(len(a)==len(b),'batch count mismatch',label)
        if len(a)==len(b):
            from scipy.spatial import cKDTree
            dist,index=cKDTree(a).query(b)
            report.test(dist.max()<.001 and len(set(index))==len(a),'batch placement mismatch',label)


def assets(report,root,obj,land,cells,ids,water,lakes):
    walls=read(root/'frontier.json')
    slots={name:i for i,name in enumerate(ids)}
    roads=g.STRtree([g.LineString(p) for p in obj['march_routes'].values()])
    towers=[]
    gates={}
    track=[]
    for row in walls['walls']:
        line=g.LineString(row['path'])
        track.append(line.buffer(.43))
        for t in row['towers']:
            xy=g.Point(t['at'])
            label=(row['name'],t['pid'])
            report.test(line.distance(xy)<.001,'tower off wall',label)
            report.test(cells[slots[t['pid']]].covers(xy),'tower province mismatch',label)
            gap=xy.distance(roads.geometries[roads.nearest(xy)])
            if t['kind']>0: report.test(gap<.001,'gate off road',label)
            if t['kind']==2: gates[row['name']]=t
            towers.append(xy.buffer(3.1 if t['kind']==2 else 1.6))
    report.test(gates==walls['gates'],'gate index','frontier.json')
    river=[]
    for r in water['rivers']:
        pts=r['points']
        for i in range(0,len(pts)-1,28):
            river.append(g.LineString(pts[i:i+29]).buffer(r['width']*.50+.18,quad_segs=4))
    wet=g.STRtree(river+list(g.get_parts(lakes)))
    forts=[]
    for pid,fort in obj['fort_sites'].items():
        n=slots[pid]
        shape=g.Point(fort['point']).buffer(fort['radius']*math.sqrt(2))
        path=g.LineString(fort['path'])
        report.test(cells[n].covers(shape),'fort outside district',pid)
        report.test(not len(wet.query(shape,predicate='intersects')),'flooded fort',pid)
        report.test(not len(roads.query(shape,predicate='intersects')),'fort across road',pid)
        tip=g.Point(fort['path'][-1])
        report.test(roads.geometries[roads.nearest(tip)].distance(tip)<.001,'fort road disconnected',pid)
        forts.extend([shape,path.buffer(.16)])
    towns=[g.Point(t['site'][:2]).buffer(t['site'][2]) for t in obj['towns'].values()]
    indexed=g.STRtree(towns)
    report.test(not len(indexed.query(towers,predicate='intersects')[0]),'gate/town intersections','walls')
    for i,area in enumerate(towns):
        report.test(not len(wet.query(area,predicate='intersects')),'town on water',ids[i])
    annexes=np.array(read(root/'annexes.json'))
    plots=g.buffer(g.points(annexes[:,:2]),annexes[:,2],quad_segs=12)
    report.test(g.covers(land,plots).all(),'offshore annex','annexes.json')
    zones={'roads':roads,'water':wet,'forts':g.STRtree(forts),'walls':g.STRtree(track+towers),'towns':indexed}
    for key,index in zones.items():
        hit=index.query(plots,predicate='intersects')
        report.test(not hit.shape[1],'annex intersecting '+key,hit.shape[1])
    i,j=g.STRtree(plots).query(plots,predicate='intersects')
    report.test(not np.any(i<j),'overlapping annexes',int(np.sum(i<j)))
    print(f'{len(plots):,} annexes, {len(obj["fort_sites"]):,} forts, {len(towers)} towers, {len(gates)} named gates')
    if not (root/'precincts.json').exists():
        return
    records=read(root/'precincts.json')['sites']
    districts=[cells[slots[r['province']]] for r in records]
    precincts=g.buffer(g.points([r['at'] for r in records]),[r['radius'] for r in records],quad_segs=12)
    report.test(np.all(g.covers(districts,precincts)),'precinct outside district','precincts.json')
    i,j=g.STRtree(precincts).query(precincts,predicate='intersects')
    report.test(not np.any(i<j),'overlapping precincts',int(np.sum(i<j)))
    heritage_roads=g.STRtree(list(roads.geometries)+[g.LineString(f['path']) for f in obj['fort_sites'].values()])
    tips=g.points([r['road'] for r in records])
    gaps=g.distance(tips,heritage_roads.geometries[heritage_roads.nearest(tips)])
    for k in np.flatnonzero(gaps>.001): report.test(False,'precinct lane off road',records[k]['province'])
    zones['annexes']=g.STRtree(plots)
    for key,index in zones.items():
        hit=index.query(precincts,predicate='intersects')
        for n in np.unique(hit[0]):
            report.test(False,'precinct intersecting '+key,records[n]['province'])
    print(f'{len(records):,} precincts with road connections')


def main(data):
    root=data/'regions/ming'
    campaign=read(data/'scenarios/japan_1400/campaign_ming.json')
    provinces=campaign['provinces']
    ref=next(r for r in campaign['region_modules'] if r['id']=='ming')
    obj=read(root/'geometry.json')
    report=Report()
    report.test(sha256((root/'geometry.json').read_bytes()).hexdigest()==ref['sha256'],'campaign geometry SHA-256','geometry.json')
    ids=list(obj['towns'])
    report.test(set(obj['polygons'])==set(ids)==set(obj['triangles'])==set(obj['fort_sites'])==
                {k for k,p in provinces.items() if p.get('region_pack')=='ming'},'district key mismatch','geometry.json')
    sites=np.array([obj['towns'][k]['site'][:2] for k in ids])
    centers=np.array([[provinces[k]['x'],provinces[k]['y']] for k in ids])
    report.test(np.allclose(sites,centers,rtol=0,atol=.0001),'pick centers differ','campaign_ming.json')
    cells=np.array([g.MultiPolygon([g.Polygon(ring) for ring in obj['polygons'][k]]) for k in ids])
    land=g.transform(g.from_geojson((root/'terrain_coast.geojson').read_bytes()),
                     lambda xy:(xy-[128.5,45.8])*[3000/17.8,-2400/16.1])
    water=read(root/'water.json')
    lakes=g.union_all([g.Polygon(r['rings'][0],r['rings'][1:]) for r in water['lakes']])
    g.prepare(land)
    geometry(report,obj,ids,cells,land,sites)
    picking(report,ids,cells,sites,campaign['world_rect'])
    topology(report,obj,provinces,ids,land,lakes)
    batches(report,root,sites)
    assets(report,root,obj,land,cells,ids,water,lakes)
    report.done()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=DATA)
    main(parser.parse_args().data)
