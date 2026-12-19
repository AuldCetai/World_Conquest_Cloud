"""Bake prop footprints for the frontier close-up layer.

Usage: python tools/frontier_life_sites.py
Optional --root <project> and --out <file> support standalone art checks.
Does not mutate campaign, geography, paths or saves.
"""
import argparse
import collections
import json
import math
from pathlib import Path
import random
import struct
import shapely as g

STYLES = ['isles', 'viet', 'cham', 'hills', 'steppe', 'taiga', 'arctic', 'amur', 'formosa']
GRID = 180
def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def bake(root, output):
    base = root/'data/regions/frontier'
    geo = load(base/'geometry.json')
    water = load(base/'water.json')
    world = load(root/'data/scenarios/japan_1400/campaign_frontier.json')['provinces']
    towns = geo['towns']
    ids = list(towns)
    shapes = [g.make_valid(g.MultiPolygon([g.Polygon(p) for p in geo['polygons'][id]])) for id in ids]
    land = g.STRtree(shapes)
    edges = [s.boundary for s in shapes]
    rows = collections.defaultdict(list)
    pads = []
    kinds = collections.Counter()
    def put(id, kind, pt, size, angle, reach, phase):
        x, y = pt
        rows[math.floor(x/GRID), math.floor(y/GRID)].append(
            (int(id.split('-')[-1]), kind, x, y, size, angle, reach, phase%1.))
        kinds[kind] += 1

    # Keep-out radii include the shadow or animation envelope, not just pivots.
    fixed = []
    radii = []
    def obstacle(obj, radius):
        fixed.append(obj)
        radii.append(radius)
    for id, town in towns.items():
        obstacle(g.Point(town['site'][:2]),min(9.1,town['site'][4]*.73)+.35)
        for pos in town.get('grove',[]): obstacle(g.Point(pos),1.2)
    for route in geo['march_routes'].values():
        if len(route)>1: obstacle(g.LineString([point[:2] for point in route]),.78)
    for entry in geo['fort_sites'].values():
        obstacle(g.Point(entry['point']),entry['radius']+.45)
        if len(entry.get('path',[]))>1: obstacle(g.LineString([point[:2] for point in entry['path']]),.4)
    for dock in geo['harbors']:
        obstacle(g.Point(dock['point']),6.6)
        if len(dock['connector'])>1: obstacle(g.LineString([point[:2] for point in dock['connector']]),.8)
    infra = g.STRtree(fixed)
    water_shapes = []
    for river in water['rivers']:
        water_shapes.append(g.LineString(river['points']).buffer(river['width']*.9+.55))
    for lake in water['lakes']:
        water_shapes.append(g.Polygon(lake['rings'][0],lake['rings'][1:]))
    wet = g.STRtree(water_shapes)

    def open_site(p, r):
        return not any(p.distance(fixed[j])<r+radii[j] for j in infra.query(p,predicate='dwithin',distance=r+10))
    def spot(i, at, size, low, high, attempts=28):
        for k in range(attempts):
            a = theta + k*2.39996323
            d = rng.uniform(low,high)
            x, y = at[0]+math.cos(a)*d, at[1]+math.sin(a)*d
            p = g.Point(x,y)
            if not shapes[i].contains(p) or p.distance(edges[i])<size+.25: continue
            if any(math.hypot(x-u,y-v)<size+w for u,v,w in pads): continue
            if not open_site(p,size): continue
            if len(wet.query(p,predicate='dwithin',distance=size)): continue
            pads.append((x,y,size))
            return x,y
        return None

    # Small mountain/coastal seats can have no safe approach outside the
    # ten-unit inner exclusion. Use the best inscribed free lot, checking
    # the exact infrastructure and water envelopes again after fitting.
    def pocket(i, at):
        land_pad = shapes[i].buffer(-.27).intersection(g.Point(at).buffer(31.))
        if land_pad.is_empty: return None
        keepout = [fixed[j].buffer(radii[j]+.06) for j in infra.query(land_pad,predicate='dwithin',distance=10.)]
        keepout += [water_shapes[j] for j in wet.query(land_pad,predicate='intersects')]
        clear = land_pad.difference(g.union_all(keepout))
        if clear.is_empty: return None
        disk = g.maximum_inscribed_circle(clear,tolerance=.025)
        p = g.Point(disk.coords[0])
        radius = min(3.9,disk.length*.94)
        if radius<.7 or not open_site(p,radius) or p.distance(edges[i])<radius+.25: return None
        if len(wet.query(p,predicate='dwithin',distance=radius)): return None
        pads.append((p.x,p.y,radius))
        print("Compact seat",ids[i],"clearance",round(radius,2))
        return (p.x,p.y),radius

    missed = []
    for i, id in enumerate(ids):
        pads.clear()
        town, meta = towns[id], world[id]
        col = STYLES.index(town['style'])
        rng = random.Random(town['seed']+820)
        theta = rng.uniform(-math.pi,math.pi)
        at = town['site'][:2]
        cap = town['capital']
        active = town.get('camp') or meta['owner']!='Neutral'
        north = 4<=col<=7
        desert = meta['terrain']=='Desert'
        zone = meta['frontier_chart']
        # The scale adapts at narrow peninsulas and densely developed deltas.
        if cap or (active and rng.random()<(.162 if col in [5,6] else .052)):
            for r in ([6.,4.7,3.8,2.85,2.15,None] if cap else [3.8,2.7]):
                if r is None:
                    compact = pocket(i,at)
                    if not compact: continue
                    xy, r = compact
                else:
                    xy = spot(i,at,r,10.,22. if r>3 else 29.,115 if cap else 18)
                if xy:
                    a = math.atan2(at[1]-xy[1],at[0]-xy[0])-math.pi*.5
                    kind = 3 if col==8 else col
                    if col==1 and meta['area'] not in ['Thanh Hoa'] and id!='JPN-007614': kind = 8
                    put(id,kind,xy,r*1.78,a,0,rng.random())
                    if north:
                        put(id,30,xy,r*.5,0.,0.,rng.random())
                        put(id,31,xy,.15*r,0.,0.,rng.random())
                    break
            else:
                if cap: missed.append(id)
        # Work plots and herd loops are dispersed across the province, with
        # modest density near the seat and sparser details in broad hinterlands.
        if active and not north:
            for n in range(1+int(cap)+int(meta['terrain']=='Plains')):
                r = rng.uniform(2.5,4.7)
                xy = spot(i,at,r,8.+6*n,21.+9*n)
                if not xy: continue
                a = rng.uniform(-.6,.6)
                field = 8 if col==1 else 9 if zone in ('philippines','taiwan','formosa') else 10 if col==2 else 3
                put(id,field,xy,r*1.77,a,0,rng.random())
                for m in range(1+int(r>3.7)):
                    s = 21 if m and field==8 else 22
                    dx,dy = (.29 if m else -.17)*r, (.05 if m else -.32)*r
                    pos=(xy[0]+dx*math.cos(a)-dy*math.sin(a),xy[1]+dx*math.sin(a)+dy*math.cos(a))
                    put(id,s,pos,min(.89 if m else .62,.2*r),a,.205*r,rng.random())
        if north:
            animal = 19 if desert else 16 if col==4 else 23 if col==7 else 18
            for n in range((2 if active else 1)+int(cap)):
                r = rng.uniform(4.4,6.8)
                xy = spot(i,at,r,12.+29*n,29.+38*n)
                if not xy: continue
                a = rng.uniform(-math.pi,math.pi)
                phase = rng.random()
                count = rng.randint(3,6)
                for m in range(count):
                    phi = m*math.tau/count
                    pos = (xy[0]+math.cos(phi)*r*.28,xy[1]+math.sin(phi)*r*.24)
                    kind = 17 if m==0 and col==4 and not desert and active else animal
                    put(id,kind,pos,rng.uniform(1.,1.5),a,r*.38,phase+phi*.035)
                if cap and n==0 and col==4:
                    put(id,20,xy,1.22,a,r*.11,phase+.5)
        # Scatter a little low-detail habitat near the pre-surveyed trees.
        for n, point in enumerate(town['grove'][:5]):
            if n>1 and rng.random()<.27: continue
            xy = spot(i,point,1.85,3.25,8.,9)
            if not xy: continue
            kind = (13 if n%2 else 12) if not north else (14 if col in [5,7] else 11)
            put(id,kind,xy,rng.uniform(2.5,3.15),rng.uniform(0.,math.tau),0,rng.random())
        # No all-over haze. One faint plume in open dune/tundra patches only.
        if desert or col in [5,6]:
            for n in range(3):
                xy = spot(i,at,11.,17.+37*n,34.+54*n,13)
                if xy:
                    put(id,15,xy,rng.uniform(8.5,11.),-.17 if desert else .15,5. if desert else -5.,rng.random())
        if (cap or rng.random()<.24) and not desert:
            xy = spot(i,at,7.,12.,32.,15)
            if xy:
                for n in range(3):
                    put(id,29 if north else 28,(xy[0]+.9*n,xy[1]+n*.53),rng.uniform(1.05,1.3),theta,3.2,.1+theta*.16+.018*n)

    # Drift only within a straight, obstruction-free reach of the actual river.
    # The entire vessel footprint stays on the same side of each province edge.
    boats = []
    for stream in water['rivers']:
        width = stream['width']
        if width<1.22: continue
        rng = random.Random(stream['points'][0][0])
        last = 0.
        for idx, (a,b) in enumerate(zip(stream['points'],stream['points'][1:])):
            dist=math.dist(a,b)
            last+=dist
            if last<26 or dist<5.4: continue
            if stream['points'][0][1]<1000 and (last<94 or rng.random()>.19): continue
            # Exclude short, sharp bends where the water strip narrows.
            p=stream['points'][max(0,idx-1)]
            q=stream['points'][min(idx+2,len(stream['points'])-1)]
            if any(((v[0]-u[0])*(b[0]-a[0])+(v[1]-u[1])*(b[1]-a[1]))<.80*math.dist(u,v)*dist for u,v in [(p,b),(a,q)]): continue
            mid = g.LineString([a,b]).interpolate(.5,normalized=True)
            owner = land.query(mid,predicate='within')
            if not len(owner): continue
            j = int(owner[0])
            id = ids[j]
            if not towns[id].get("camp") and world[id]["owner"]=="Neutral": continue
            span = min(9.,dist*.47)
            length = min(width*1.13,2.75)
            radius = .22*length
            angle = math.atan2(b[1]-a[1],b[0]-a[0])
            track = g.LineString([(mid.x+sgn*span*math.cos(angle),mid.y+sgn*span*math.sin(angle)) for sgn in [-1,1]])
            if track.distance(edges[j])<radius or not open_site(track,radius): continue
            if any(mid.distance(p)<26. for p in boats): continue
            boats.append(mid)
            zone = world[id]['frontier_chart']
            kind = 24 if zone=='north' else 25 if zone in ('philippines','taiwan','formosa') else 26 if width>=2. else 27
            put(id,kind,(mid.x,mid.y),length,angle,span-length*.52,rng.random())
            last=0.
    # Sail parallel to the shore off inhabited southern harbours. Each swept
    # hull is tested against every island, pier, connector, route and shoal.
    for dock in geo['harbors']:
        id = dock['province']
        zone = world[id]['frontier_chart']
        if zone=='north': continue
        rng = random.Random(towns[id]['seed'])
        if rng.random()>.59 and not towns[id]['capital']: continue
        a = dock['angle']
        along = (math.cos(a),math.sin(a))
        origin = dock['point']
        for d in [10.,13.,17.,22.,26.]:
            x,y = origin[0]-along[1]*d,origin[1]+along[0]*d
            p = g.Point(x,y)
            if any(p.distance(q)<26. for q in boats): continue
            path=g.LineString([(x+s*along[0],y+s*along[1]) for s in [-10.,10.]])
            if len(land.query(path,predicate='dwithin',distance=2.)) or not open_site(path,1.3): continue
            boats.append(p)
            put(id,25 if zone in ('philippines','taiwan','formosa') else 26,(x,y),3.7,a+rng.randrange(2)*math.pi,7.7,rng.random())
            break
    print("Unplaced capitals:",missed)
    print("Boats",len(boats),"cells",len(rows),"records",sum(kinds.values()),"kinds",sorted(kinds.items()))
    if missed: raise RuntimeError("unplaced capitals")
    with output.open("wb") as target:
        target.write(struct.pack("<8sII",b'FRLIFE01',GRID,len(rows)))
        for key, values in sorted(rows.items()):
            target.write(struct.pack("<iiI",*key,len(values)))
        for key, values in sorted(rows.items()):
            for row in values: target.write(struct.pack("<II6f",*row))


if __name__=="__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    args.add_argument("--out",type=Path)
    p = args.parse_args()
    bake(p.root,p.out or p.root/'map/frontier_life_sites.bin')
