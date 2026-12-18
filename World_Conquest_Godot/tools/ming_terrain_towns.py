"""Bake the campaign's top-down Ming settlement atlas and road batches."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import math
import random
import struct
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely as geo

ROOT = Path(__file__).resolve().parents[1] / "data/regions/ming"
COLS = 7
VARIANTS = 6
SIZE = 256
SHEET = 160
HALO = 20
TILE = [(86,96,98), (83,92,95), (99,103,101), (86,96,93), (115,118,113)]
VERMILION = (145,64,42)
JADE = (56,113,98)
GOLD = (218,142,40)


def tone(c,k=1.,v=0):
    return tuple(int(np.clip(round(s*k+v),0,255)) for s in c)


def town(slot):
    rng = random.Random(12731+slot*1961)
    group = slot//VARIANTS
    imperial, capital, south = slot==0, group==0, group in (2,4,5)
    mountain = group==5
    scale = 3
    size = scale*SIZE
    surface = Image.new("RGBA",(size,size))
    draw = ImageDraw.Draw(surface)
    def xy(x,y):
        return (int((128+x)*scale),int((128+y)*scale))
    def path(line,c,w):
        draw.line([xy(x,y) for x,y in line],c,width=max(1,int(scale*w)),joint='curve')
    def poly(pts,c):
        draw.polygon([xy(x,y) for x,y in pts],c)
    def box(x,y,w,h,c):
        draw.rectangle([xy(x-w/2,y-h/2),xy(x+w/2,y+h/2)],c)
    def dot(x,y,r,c):
        draw.ellipse([xy(x-r,y-r),xy(x+r,y+r)],c)

    # Curved hipped roofs, projecting eaves, hip ribs, painted ridge caps.
    def roof(x,y,w,h,body,rotation=0,monument=False):
        co,si = math.cos(rotation),math.sin(rotation)
        def local(a,b):
            return x+co*a*w-si*b*h,y+si*a*w+co*b*h
        a,b,c,d = [local(i,j) for i,j in [(-.55,-.56),(.55,-.56),(.55,.56),(-.55,.56)]]
        n,e,s,v = [local(i,j) for i,j in [(0,-.45),(.45,0),(0,.45),(-.45,0)]]
        l,r = local(-.29,0),local(.29,0)
        outline = [a,n,b,e,c,s,d,v,a]
        poly([(px+1.6,py+2.3) for px,py in outline],(49,39,28,232))
        path(outline,(44,37,29),1.85 if monument else 1.24)
        poly([a,n,b,r,l],tone(body,1.26,9))
        poly([b,e,c,r],tone(body,.65))
        poly([c,s,d,l,r],tone(body,.83))
        poly([d,v,a,l],tone(body,1.04))
        border = (246,200,112) if monument else tone(body,1.28,24)
        for j in np.arange(-.235,.26,.074):
            path([local(j,-.397),local(j,.40)],tone(body,.74),.38)
        for u,w1 in ((a,l),(b,r),(d,l),(c,r)):
            path([u,w1],tone(body,1.1,14),.86)
        path([l,r],border,1.28 if monument else .83)
        if monument:
            for px,py in [a,b,c,d,l,r]:
                dot(px,py,.92,(255,208,112))
            path([d,s,c],(163,58,35),1.4)

    def tree(x,y,r):
        dot(x+1.3,y+1.8,r,(46,46,26,210))
        dot(x,y,r,(34,62,43))
        pale = rng.randrange(89,140)
        for _ in range(10):
            a = rng.uniform(0,math.tau)
            d = r*rng.uniform(.25,.68)
            dot(x+d*math.cos(a),y+d*math.sin(a),rng.uniform(.26,.46)*r,(pale-44,pale-12,pale//2))
        dot(x-r*.28,y-r*.27,.42*r,(pale,pale+17,pale//2+15))

    def pagoda(x,y,r):
        dot(x+1.6,y+2.,r+2,(53,41,23))
        for t in (1.,.72,.44):
            rim = [(x+math.cos(k*math.pi/4)*r*t,y+math.sin(k*math.pi/4)*r*t) for k in range(8)]
            for k,pt in enumerate(rim):
                poly([pt,rim[k-1],(x,y)],tone(VERMILION,.94-.41*math.sin(k*math.pi/4)))
                path([pt,(x,y)],(240,183,83),.73)
            path(rim+[rim[0]],(75,41,27),.94)
        dot(x,y,1.52,(255,206,93))

    def courtyard(x,y,w,h):
        base = rng.choice(TILE)
        if not south and rng.random()<.30: base = (135,103,76)
        box(x+1,y+1,w,h,(86,70,48))
        box(x,y,w,h,(211,185,139))
        roof(x,y-h*.28,w*.89,h*.34,base)
        for sign in (-1,1):
            if rng.random()<.13: continue
            roof(x+w*.36*sign,y+h*.13,h*.51,w*.19,tone(base,rng.uniform(.80,1.02)),math.pi/2)
        if rng.random()<.5:
            roof(x,y+h*.33,w*.43,h*.17,tone(base,.8))
        if rng.random()<.6:
            tree(x-2,y+2,rng.uniform(1.7,3.8))

    # Worn earth and garden walls fade into the surrounding painted ground.
    reach = 91 if capital else 74 if mountain else 82
    for _ in range(390):
        a = rng.uniform(0,math.tau)
        d = reach*math.sqrt(rng.random())
        x,y = math.cos(a)*d*1.04,math.sin(a)*d
        c = rng.choice([(95,97,47,215),(134,123,74,215),(181,147,92,202),(134,130,73,203)])
        dot(x,y,rng.uniform(6.,24.),c)
    surface = surface.filter(ImageFilter.GaussianBlur(radius=scale*3.4))
    draw = ImageDraw.Draw(surface)
    wall = capital or (group in (1,2) and slot%6<3)
    if slot>=36:
        # A small off-axis neighbourhood, placed beside an approach road.
        # Render the little buildings larger in the atlas for distant mips.
        if slot%3==0:
            for x,y in [(-40,-31),(31,-28),(29,32),(-39,31)]:
                courtyard(x,y,54.,49.)
        elif slot%3==1:
            courtyard(-12,-34,79.,59.)
            roof(-32,30,60.,27.,rng.choice(TILE),-.24)
            roof(38,28,57.,29.,VERMILION if slot%2 else rng.choice(TILE),.13)
            tree(58,-33,17.)
        else:
            for x,y in [(-40,-28),(24,-42),(-21,32),(47,16)]:
                roof(x,y,48.,26.,rng.choice(TILE),.25)
            tree(-49,52,16.)
            tree(45,50,10.)
        for i in range(13):
            a = rng.uniform(0,math.tau)
            x,y = math.cos(a)*86,math.sin(a)*86
            tree(x,y,rng.uniform(6.,15.))
        return surface.resize((SIZE,SIZE),Image.Resampling.LANCZOS)
    if capital:
        bounds=[(-72,-80),(65,-80),(78,-65),(78,69),(64,78),(-69,78),(-78,61),(-78,-67)]
    else:
        rx = rng.randrange(53,76)
        ry = rng.randrange(54,73)
        bounds=[(-rx+8,-ry),(rx-7,-ry),(rx,-ry+8),(rx,ry-15),(rx-9,ry),(-rx+10,ry),(-rx,ry-8),(-rx,-ry+13)]
    if not wall:
        bounds=[(x+rng.randrange(-14,12),y+rng.randrange(-12,10)) for x,y in bounds]
    soil = (178,149,102) if south else (191,157,107)
    poly(bounds,soil)
    if wall:
        path(bounds+[bounds[0]],(89,73,55),6.)
        path(bounds+[bounds[0]],(186,170,134),3.7)
        path(bounds+[bounds[0]],(129,122,105),1.35)
        for x,y in bounds[::2]:
            roof(x,y,10.,8.,(91,91,99))
    for _ in range(53 if south else 39):
        a = rng.uniform(0,math.tau)
        d = rng.uniform(81,108)
        x,y = math.cos(a)*d,math.sin(a)*d
        if abs(x)<15 or abs(y)<10: continue
        tree(x,y,rng.uniform(3.2,8.4))
    for angle in [0.,math.pi/2,math.pi,3*math.pi/2]:
        turn = rng.uniform(-.13,.14) if not wall else 0
        amt = rng.uniform(63.,82.) if not capital else 89.
        pts=[(math.cos(angle+s)*r,math.sin(angle+s)*r) for r,s in ((0,0),(39,0),(amt,turn))]
        path(pts,(139,104,67),6.)
        path(pts,(224,184,117),3.7)
    # Off-axis outer homes make each approach a little different.
    for i in range(15 if not mountain else 8):
        a = (i*.618033+rng.uniform(-.02,.02))*math.tau
        x,y = math.cos(a)*94,math.sin(a)*94
        if abs(x)<14 or abs(y)<11 or (capital and abs(x)<81 and abs(y)<80):continue
        roof(x,y,rng.uniform(10.,17.),rng.uniform(6.7,10.),rng.choice(TILE),a+math.pi*.5)
    if capital:
        for i in (-1,1):
            for x in (39.,62.):
                for y in range(-60,68,21):
                    if abs(y)<6: continue
                    courtyard(x*i,y,19.,17.)
        # Axial precinct, courtyards, red lacquer gates and audience halls.
        box(0,-6,57,124,(100,56,40))
        box(0,-6,52,120,(219,188,138))
        box(0,3,7,128,(237,209,161))
        accent = GOLD if imperial else [JADE,VERMILION,JADE,VERMILION,TILE[1]][slot-1]
        for j in (-1,1):
            for y in (-40.,1.,38.):
                roof(j*23.,y,27.,6.,VERMILION,math.pi/2)
            for y in (-54.,32.):
                tree(j*13.,y,4.)
        for y,w,h in [(-56,35,13),(-27,43,17),(4,33,13),(45,27,11)]:
            box(0,y+1,w+5,h+7,(241,212,172))
            roof(0,y,w,h,accent,monument=True)
        roof(0,76,23,11,accent,monument=True)
        pagoda(59 if slot%2 else -59,-50,10)
    else:
        spread = 41. if wall else 45.
        for i in (-1,1):
            for j in (-1,1):
                if i==-1 and j==-1:continue
                if rng.random()<(.23 if mountain else .085):
                    tree(spread*i,spread*j,8.)
                    tree((spread-10)*i,(spread+8)*j,5.)
                    continue
                x,y = i*spread+rng.uniform(-6.,6.),j*spread+rng.uniform(-4.,4.)
                if group in (3,4) and i>0 or group==5 and j<0:
                    for k in (-1,1):
                        roof(x+k*7,y-7+k*7,23.,11.,rng.choice(TILE),-.52)
                        roof(x+k*7-8,y+12+k*7,23.,10.,rng.choice(TILE),-.52)
                else:
                    courtyard(x,y,32.,29.)
                if not mountain and abs(y)<46:
                    roof(x,y-j*22,20.,8.,rng.choice(TILE),rng.uniform(-.3,.3))
        if slot%3:
            courtyard(-39,-38,30.,31.)
        else:
            pagoda(-38,-40,13.)
        for i in range(20 if not wall else 12):
            a = rng.uniform(0,math.tau)
            x,y = math.cos(a)*74,math.sin(a)*74
            if abs(x)>17 and abs(y)>17: tree(x,y,rng.uniform(2.6,6.1))
        if slot%5==1 and not wall:
            pagoda(0,2,20)
            for j in (-1,1): tree(18*j,12,5.)
        elif mountain or slot%7==0:
            roof(-3,-8,39,14,[JADE,VERMILION,TILE[1]][slot%3],.24,True)
            roof(8,12,29,12,TILE[0],.17)
            tree(-16,10,7.)
        else:
            box(0,2,43,42,(95,64,40))
            box(0,0,40,41,(216,186,130))
            for j in (-1,1):
                roof(16*j,4,23.,7.,TILE[1],math.pi/2)
            roof(0,-13,36,14,[JADE,VERMILION,TILE[1],TILE[0]][slot%4],monument=True)
            roof(0,18,18,7.,VERMILION)
        if wall:
            roof(0,bounds[4][1],18,8.,TILE[1])
    rgba = np.asarray(surface.resize((SIZE,SIZE),Image.Resampling.LANCZOS)).copy()
    yy,xx=np.mgrid[-128:128,-128:128]
    radius = np.hypot(xx,yy)
    # Soft earth tucked under courtyards, never a hard circular sticker.
    rgba[...,3] = np.rint(rgba[...,3]*np.clip((123-radius)/15.,0,1))
    grain = np.random.default_rng(42+slot).normal(1.,.049,(SIZE,SIZE,1))
    rgba[...,:3] = np.clip(rgba[...,:3]*grain,0,255)
    return Image.fromarray(rgba)


def atlas(region):
    side=COLS*SIZE
    sheet=Image.new("RGBA",(side,side))
    for i in range(COLS**2):
        sheet.paste(town(i),(i%COLS*SIZE,i//COLS*SIZE))
    with (region/'towns.bin').open('wb') as file:
        file.write(struct.pack('<II',COLS,SIZE))
        while True:
            file.write(sheet.tobytes())
            if side==1: break
            side//=2
            sheet=sheet.resize((side,side),Image.Resampling.BOX)
    return (region/'towns.bin').stat().st_size


def curved(path):
    # Round sharp elbows without taking a shortcut through adjacent water.
    if len(path)!=5: return path
    points = [path[0]]
    for a,b,c in zip(path,path[1:],path[2:]):
        u = [a[j]*.25+b[j]*.75 for j in (0,1)]
        v = [c[j]*.25+b[j]*.75 for j in (0,1)]
        points.extend((u,[(u[j]+2*b[j]+v[j])*.25 for j in (0,1)],v))
    return points+[path[-1]]


def suburbs(module,water,land,river_spans,road_lines):
    # Group small households along the actual road shoulders. Keep their
    # entire bounding circles clear of every district's water and fort.
    sites = module['towns']
    reserves = list(river_spans)+list(road_lines)
    reserves += [geo.Polygon(lake['rings'][0],lake['rings'][1:]) for lake in water['lakes']]
    reserves += [geo.LineString(path) for path in module['march_routes'].values()]
    for fort in module['fort_sites'].values():
        reserves.append(geo.Point(fort['point']).buffer(fort['radius']+.2))
        reserves.append(geo.LineString(fort['path']))
    for site in sites.values():
        x,y,r=site['site']
        reserves.append(geo.Point(x,y).buffer(r))
    lookup = geo.STRtree(reserves)
    rng = random.Random(20914)
    candidates = []
    for pair,path in module['march_routes'].items():
        p,q=pair.split('|')
        for town,seq in [(p,path),(q,path[::-1])]:
            if town not in sites: continue
            x,y,r = sites[town]['site']
            seat=sites[town]['seat']
            axis = math.atan2(seq[1][1]-y,seq[1][0]-x)
            for direction in [-1,1]:
                for j in range(2 if seat else 1):
                    size = rng.uniform(1.37,2.0) if seat else rng.uniform(1.25,1.77)
                    radial = r+size+rng.uniform(.09,1.65)+j*3.13
                    side = direction*(size+rng.uniform(.36,1.33))
                    a = x+radial*math.cos(axis)-side*math.sin(axis)
                    b = y+radial*math.sin(axis)+side*math.cos(axis)
                    angle = axis+rng.uniform(-.25,.25)
                    candidates.append((a,b,size,angle,rng.randrange(36,COLS**2),town))
    rng.shuffle(candidates)
    features = np.asarray([s[:3] for s in candidates])
    discs = geo.buffer(geo.points(features[:,:2]),features[:,2]+.32,quad_segs=6)
    clear = geo.contains(land,discs)
    mask = lookup.query(discs,predicate='intersects')[0]
    clear[mask]=False
    # Cull overlaps among accepted candidates, independent of district ID.
    nearby = geo.STRtree(discs)
    counts=defaultdict(int)
    keep=[]
    for i in np.flatnonzero(clear):
        if not clear[i]: continue
        x,y,r,angle,slot,town=candidates[i]
        site=sites[town]
        limit={1:9,2:17}.get(site['seat'],int(site['site'][2]-.45))
        if counts[town]>=limit: continue
        counts[town]+=1
        clear[nearby.query(discs[i],predicate='intersects')]=False
        keep.append((x,y,r,angle,slot))
    return keep


def reserve_edges(module,frontier):
    protected=[]
    for wall in frontier['walls']:
        protected.append(geo.LineString(wall['path']).buffer(.43))
        protected.extend(geo.Point(t['at']).buffer(3.1 if t['kind']==2 else 1.6) for t in wall['towers'])
    for fort in module['fort_sites'].values():
        protected.append(geo.Point(fort['point']).buffer(fort['radius']*math.sqrt(2)))
        protected.append(geo.LineString(fort['path']).buffer(.16))
    for port in module['harbors']:
        protected.append(geo.Point(port['point']).buffer(3.05*port['scale']))
        protected.append(geo.LineString(port['connector']).buffer(.18))
    return geo.STRtree(protected)


def bake(region):
    module = json.loads((region/'geometry.json').read_bytes())
    water = json.loads((region/'water.json').read_bytes())
    frontier = json.loads((region/'frontier.json').read_bytes())
    protected = reserve_edges(module,frontier)
    blocked = {frozenset(pair) for pair in module['ferries']}
    spans = [geo.LineString(r['points']).buffer(.5*r['width']+.26,quad_segs=3) for r in water['rivers']]
    banks = geo.STRtree(spans)
    land = geo.transform(geo.from_geojson((region/'terrain_coast.geojson').read_bytes()),
        lambda p:(p-[128.5,45.8])*[3000/17.8,-2400/16.1])
    waters = geo.STRtree(spans+[geo.Polygon(r['rings'][0],r['rings'][1:]) for r in water['lakes']])
    geo.prepare(land)
    lanes = []
    buckets = defaultdict(lambda: [[],[],[],[]])
    headings = defaultdict(list)
    halo = HALO
    bridges,roads = 0,0
    def key(x,y):
        return math.floor(x/SHEET),math.floor(y/SHEET)
    def ribbon(cell,seq,half,stops,colors):
        pos,col,idx,_ = buckets[cell]
        start = len(pos)
        n = len(stops)
        for i,(x,y) in enumerate(seq):
            ax,ay = seq[max(0,i-1)]
            bx,by = seq[min(len(seq)-1,i+1)]
            size = max(math.hypot(ax-bx,ay-by),.0001)
            dx,dy = (ay-by)*half/size,(bx-ax)*half/size
            for j,u in enumerate(stops):
                pos.append((x+dx*u,y+dy*u))
                if i and j:
                    k = start+i*n+j
                    idx.extend([k-n-1,k-n,k-1,k-1,k-n,k])
            col.extend(colors)
    road_colors = [(78,61,44,0),(106,74,45,141),(219,187,125,232),(202,166,110,218),(84,60,37,0)]
    plank_colors = [(45,34,25,186),(99,64,32,255),(210,164,92,255),(178,135,83,255),(83,58,37,254),(49,36,23,190)]
    piers = [(80,50,31,255),(235,185,118,240),(80,50,31,255)]
    for pair,points in module['march_routes'].items():
        a,b = pair.split('|')
        if frozenset([a,b]) in blocked: continue
        roads+=1
        headings[a].append(math.atan2(points[1][1]-points[0][1],points[1][0]-points[0][0]))
        headings[b].append(math.atan2(points[-2][1]-points[-1][1],points[-2][0]-points[-1][0]))
        route = geo.LineString(points)
        hit = banks.query(route,predicate='intersects')
        if not len(hit):
            arcs = curved(points)
            shape = geo.LineString(arcs)
            if (geo.contains(land,shape) and not len(waters.query(shape,predicate='intersects'))
                and not len(protected.query(route,predicate='dwithin',distance=.24))
                and not len(protected.query(shape,predicate='dwithin',distance=.24))):
                points,route = arcs,shape
        lanes.append(route)
        x,y,X,Y = route.bounds
        cell = key((x+X)*.5,(y+Y)*.5)
        halo = max(halo,math.ceil(max(X-x,Y-y)/2)+2)
        ribbon(cell,points,.273,[-1.,-.60,-.28,.44,1.],road_colors)
        if len(hit)==0: continue
        bank = spans[hit[0]] if len(hit)==1 else geo.union_all([spans[i] for i in hit])
        for piece in geo.get_parts(route.intersection(bank)):
            if piece.length<.28: continue
            bridges+=1
            seq = list(piece.coords)
            ribbon(cell,seq,.36,[-1.,-.8,-.52,.52,.8,1.],plank_colors)
            for k in range(1,min(48,int(piece.length/.29))):
                xy = piece.interpolate(k*.29)
                tangent = piece.interpolate(k*.29-.02)
                a = math.atan2(xy.y-tangent.y,xy.x-tangent.x)
                u,v = math.sin(a)*.21,math.cos(a)*.21
                ribbon(cell,[(xy.x-u,xy.y+v),(xy.x+u,xy.y-v)],.034,[-1.,1.],[(91,63,38,124)]*2)
            for first,last in [(seq[0],seq[1]),(seq[-1],seq[-2])]:
                x,y = first
                ang = math.atan2(last[1]-y,last[0]-x)
                u,v = math.sin(ang)*.39,math.cos(ang)*.39
                ribbon(cell,[(x-u,y+v),(x+u,y-v)],.096,[-1.,0.,1.],piers)
    for pid,townsite in module['towns'].items():
        x,y,r = townsite['site']
        seat = int(townsite['seat'])
        region_index = dict(Plains=1,Hills=3,Mountains=5)[townsite['terrain']]
        if y>1940 and region_index<5: region_index+=1
        seed = zlib.crc32(pid.encode())
        slot = 0 if seat==2 else (1+seed%5 if seat else region_index*VARIANTS+seed%VARIANTS)
        angles = headings[pid]
        angle = math.remainder(angles[seed%len(angles)],math.pi/2) if angles else 0
        if seat==2: angle = 0
        elif seat: angle *= .38
        buckets[key(x,y)][3].append((x,y,r,angle,slot))
    groups = suburbs(module,water,land,spans,lanes)
    groups = [row for row in groups if not len(protected.query(geo.Point(row[:2]),
             predicate='dwithin',distance=row[2]+.16))]
    for group in groups:
        buckets[key(*group[:2])][3].append(group)
    (region/'annexes.json').write_text(json.dumps([[round(x,5),round(y,5),round(r,5)]
        for x,y,r,*_ in groups],separators=(',',':'))+'\n',encoding="utf-8")
    print(len(groups),"additional courtyard clusters")
    with (region/'roads.bin').open('wb') as file:
        file.write(struct.pack('<8sIII',b'MINGR001',SHEET,halo,len(buckets)))
        file.seek(20+len(buckets)*24)
        rows = []
        for (x,y),(pos,col,idx,towns) in sorted(buckets.items()):
            raw = b''.join([np.array(pos,'<f4').tobytes(),(np.array(col,'<f4')/255).tobytes(),
                            np.array(idx,'<i4').tobytes(),np.array(towns,'<f4').tobytes()])
            block = zlib.compress(raw,3)
            rows.append((x,y,len(pos),len(idx),len(towns),len(block)))
            file.write(block)
        file.seek(20)
        file.write(np.array(rows,'<i4').tobytes())
    print(roads,'roads,',bridges,'bridge spans,',len(blocked),'ferries skipped,',len(buckets),'cells, margin',halo)


def check(region):
    assert (region/'towns.bin').stat().st_size>12000000
    with (region/'roads.bin').open('rb') as file:
        tag,cell,border,n=struct.unpack('<8sIII',file.read(20))
        assert tag==b'MINGR001' and cell==SHEET
        rows = np.frombuffer(file.read(n*24),'<i4').reshape(n,6)
        count = 0
        for x,y,nv,ni,nt,size in rows:
            data=zlib.decompress(file.read(size))
            assert len(data)==nv*24+ni*4+nt*20
            points=np.frombuffer(data,'<f4',nv*2).reshape(-1,2)
            indices=np.frombuffer(data,'<i4',ni,nv*24)
            sites=np.frombuffer(data,'<f4',nt*5,nv*24+ni*4).reshape(-1,5)
            assert np.all((indices>=0)&(indices<nv))
            assert np.all(np.abs(points-(np.array([x,y])+.5)*cell)<=cell/2+border)
            assert np.all((sites[:,4]>=0)&(sites[:,4]<COLS**2))
            count+=int(np.sum(sites[:,4]<36))
        assert not file.read(1)
    module=json.loads((region/'geometry.json').read_bytes())
    assert count==len(module['towns'])
    print('Verified',count,'towns,',rows[:,2].sum(),'vertices and',rows[:,3].sum()//3,'triangles')


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region",type=Path,default=ROOT)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--roads-only",action="store_true")
    args = parser.parse_args()
    if not args.check:
        if not args.roads_only: atlas(args.region)
        bake(args.region)
    check(args.region)
