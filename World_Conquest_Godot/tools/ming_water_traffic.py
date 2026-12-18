"""Bake Ming river traffic, public ferry landings and traversable crossings."""
from collections import Counter
import json
import math
from pathlib import Path
import struct
import zlib

import numpy as np
import shapely as geo
from shapely.ops import substring

from ming_water import OUT, dump, lines, load, project

TRACK = 96


def surveyed_bridges(module, water):
    # Use exactly the banks and deck cutoff in ming_terrain_towns.bake.
    blocked = {frozenset(pair) for pair in module["ferries"]}
    spans = [geo.LineString(r["points"]).buffer(.5*r["width"]+.26,quad_segs=3) for r in water["rivers"]]
    banks = geo.STRtree(spans)
    major = geo.STRtree([geo.LineString(r["points"]) for r in water["rivers"] if r["width"]>=1.8])
    crossings, decks = {},[]
    for pair, points in module["march_routes"].items():
        if frozenset(pair.split("|")) in blocked:
            crossings[pair] = "ferry"
            continue
        route = geo.LineString(points)
        hit = banks.query(route,predicate="intersects")
        if not len(hit): continue
        bank = spans[hit[0]] if len(hit)==1 else geo.union_all([spans[i] for i in hit])
        for piece in geo.get_parts(route.intersection(bank)):
            if piece.length<.28: continue
            decks.append(piece)
            # A road grazing the fringe keeps its small physical deck but
            # only a full major-channel crossing affects military movement.
            if len(major.query(route,predicate="crosses")):
                crossings[pair] = "bridge"
    if sum(value=="ferry" for value in crossings.values()) != len(blocked):
        raise ValueError("Missing ferry route")
    print("Ming crossings",dict(Counter(crossings.values())),len(decks),"deck sections")
    return crossings, decks


class Traffic:
    """Static landing geometry and GPU paths, using a single batch."""
    def __init__(self):
        self.vertices, self.colors, self.uv, self.indices, self.tracks = [],[],[],[],[]
        self.rng = np.random.default_rng(1400)
        self.counts = Counter()

    def strip(self, path, width, tint):
        if len(path)<2: return
        centers = np.asarray(path)
        v = np.gradient(centers,axis=0)
        v /= np.maximum(.00001,np.linalg.norm(v,axis=1)[:,None])
        side = v[:,::-1]*[1,-1]*.5*width
        start = len(self.vertices)
        self.vertices.extend(np.stack([centers-side,centers+side],axis=1).reshape(-1,2))
        self.uv.extend([[-1,-1]]*(2*len(path)))
        self.colors.extend([tint]*(2*len(path)))
        corners = start+2*np.arange(len(path)-1)[:,None]
        self.indices.extend((corners+[0,1,2,2,1,3]).ravel())

    def landing(self, end, tangent, scale):
        # Weathered boards, transverse ties and two round-ended piling caps.
        x = tangent * scale
        y = x[::-1]*[-1,1]
        a, b = end-x*.65,end+x*.57
        self.strip([a,b],.89*scale,[63,45,29,235])
        self.strip([a,b],.7*scale,[185,130,73,255])
        for step in np.linspace(-.5,.48,6):
            center = end+step*x
            self.strip([center-.33*y,center+.33*y],.088*scale,[231,183,120,255])
        for sign in (-1,1):
            for corner in [a+.24*x,b-.08*x]:
                p = corner+.36*y*sign
                self.strip([p-.10*x,p+.10*x],.19*scale,[61,38,28,255])
                self.strip([p-.063*x,p+.051*x],.105*scale,[226,178,101,255])

    def boat(self,path,style,scale):
        # A texture row starts with a style, integer cycles per shader hour,
        # random phase and length. Every other texel stores XY and unit tangent.
        lh = path.length
        speed = self.rng.uniform(.39,.66) if style==0 else self.rng.uniform(.52,.9)
        seconds = max(11,lh*2/speed+4) if style==0 else lh/speed
        samples = geo.get_coordinates(geo.line_interpolate_point(path,np.linspace(0,lh,TRACK)))
        axes = np.gradient(samples,axis=0)
        axes /= np.maximum(.00001,np.linalg.norm(axes,axis=1)[:,None])
        row = np.vstack([[style,max(1,round(3600/seconds)),self.rng.random(),scale],
                         np.column_stack((samples,axes))])
        k, idx = len(self.vertices), len(self.tracks)
        self.tracks.append(row)
        self.counts[style]+=1
        # The source AABB spans the entire route before vertex displacement.
        x,y,X,Y = path.bounds
        self.vertices.extend([(x-2,y-2),(X+2,y-2),(x-2,Y+2),(X+2,Y+2)])
        self.colors.extend([[255,255,255,255]]*4)
        self.uv.extend([(0,2*idx),(1,2*idx),(0,2*idx+1),(1,2*idx+1)])
        self.indices.extend([k,k+1,k+2,k+2,k+1,k+3])

    def encode(self):
        print("Ferryboats",self.counts[0],"junks",self.counts[1],"rafts",self.counts[2])
        if len(self.tracks)>=1024: raise ValueError("Packed UV row range exceeded")
        raw = b"".join([np.array(self.vertices,"<f4").tobytes(),
                        np.array(self.uv,"<f4").tobytes(),
                        (np.array(self.colors,"<f4")/255).tobytes(),
                        np.array(self.indices,"<i4").tobytes(),
                        np.array(self.tracks,"<f4").tobytes()])
        return struct.pack("<8s4I",b"MNGBOAT1",len(self.vertices),len(self.indices),
                           TRACK+1,len(self.tracks))+zlib.compress(raw,6)


def waterways(traffic, water, lakes, decks):
    # Break each commercial reach at crossings. A vessel fades under a bridge
    # or merges into the stream at the next departure, never sailing over land.
    blockers = geo.STRtree([p.buffer(.48) for p in decks]+[lakes])
    for row in water["rivers"]:
        width = row["width"]
        if width < 1.8: continue
        path = geo.LineString(row["points"])
        path = substring(path,7,path.length-4)
        if path.length<12: continue
        nearby = blockers.geometries[blockers.query(path,predicate="intersects")]
        open_water = path.difference(geo.union_all(nearby))
        for stretch in lines(open_water):
            if stretch.length<14: continue
            if width<2.1 and traffic.rng.random()<.54: continue
            for i in range(math.ceil(stretch.length/104)):
                route = substring(stretch,i*104,min((i+1)*104,stretch.length))
                if route.length<14: continue
                junk = width>2.25 and traffic.rng.random()<.57
                beam = min(width*.73,traffic.rng.uniform(1.6,2.4) if junk else traffic.rng.uniform(1.02,1.56))
                if junk and traffic.rng.random()<.36: route=geo.reverse(route)
                traffic.boat(route,1 if junk else 2,beam)


def arrival(route, shore, obstacles):
    # Preserve the measured route where possible. Shift an approach inland
    # or along the bay when the original route grazes a point, pier or fort.
    coords = np.asarray(route.coords)
    phase = np.linspace(0,np.pi,len(coords))[:,None]
    direction = coords[-1]-coords[0]
    side = direction[::-1]*[-1,1]/np.linalg.norm(direction)
    def trial(guide):
        # Cut only the bend around a surveyed waypoint to soften the road.
        rounded = [guide[0]]
        for a,b,c in zip(guide,guide[1:],guide[2:]):
            p,q = b+.255*(a-b),b+.255*(c-b)
            for t in (0.,.25,.5,.75,1.):
                rounded.append((1-t)**2*p+2*t*(1-t)*b+t*t*q)
        path = geo.LineString(rounded+[guide[-1]])
        if len(obstacles.query(path,predicate="intersects")): return None
        wet = list(lines(path.difference(shore)))
        span = max((l.length for l in wet),default=0)
        if span<1.6: return None
        for leg in wet:
            if leg.length<1.24: continue
            scale = min(1.,leg.length/6.4)
            cruise = substring(leg,scale*1.63,leg.length-scale*1.63)
            if shore.intersects(cruise.buffer(.54*scale,quad_segs=3)): return None
        return path,wet,span
    best = None
    for offset in range(18):
        for sign in (-1,1):
            delta = side*offset*sign
            for curve in (np.sin(phase)**2,np.sin(phase)**.5):
                candidate = trial(coords+curve*delta)
                if candidate is None: continue
                if candidate[2] >= 3.2: return candidate[:2]
                if best is None or candidate[2] > best[2]: best = candidate
    if best is None:
        # A long headland between two occupied quays can require an S-bend.
        rng = np.random.default_rng(1400)
        cost = math.inf
        for width in (6.,9.,12.,16.):
            for _ in range(250):
                guide = coords.copy()
                guide[1:-1] += rng.uniform(-width,width,guide[1:-1].shape)
                candidate = trial(guide)
                if candidate is None or candidate[2]<3.2: continue
                if candidate[0].is_simple and candidate[0].length<cost:
                    best,cost = candidate,candidate[0].length
    if best is None: raise ValueError(f"No free water near {coords[0]}")
    return best[:2]


def ferries(traffic, module, crossings, shore, water):
    # Disconnected stretches receive independent shuttles, joined across
    # intervening islands by short road strips. Leave open water unobscured.
    streams = geo.STRtree([geo.LineString(r["points"]).buffer(.5*r["width"]+.26,quad_segs=3) for r in water["rivers"]])
    from prepare_japan_harbors import port_bounds
    geo.prepare(shore)
    clear = [geom.buffer(.57) for h in module["harbors"] for geom in port_bounds(h)]
    clear.extend(geo.Point(f["point"]).buffer(f["radius"]*math.sqrt(2)+.44)
                 for f in module["fort_sites"].values())
    obstacles = geo.STRtree(clear)
    for pair, kind in crossings.items():
        if kind!="ferry": continue
        route = geo.LineString(module["march_routes"][pair])
        path, legs = arrival(route,shore,obstacles)
        for approach in lines(path.intersection(shore)):
            traffic.strip(approach.coords,.43,[94,67,38,210])
            traffic.strip(approach.coords,.27,[211,171,108,251])
            hits = streams.geometries[streams.query(approach,predicate="intersects")]
            if len(hits):
                for piece in lines(approach.intersection(geo.union_all(hits))):
                    traffic.strip(piece.coords,.73,[70,40,25,245])
                    traffic.strip(piece.coords,.48,[178,129,75,255])
        count = 0
        for line in legs:
            if line.length<1.24:
                traffic.strip(line.coords,.66,[82,60,37,250])
                traffic.strip(line.coords,.47,[194,153,95,255])
                continue
            # Keep even the long coastal ferries inside navigable water.
            scale = min(1.0,line.length/6.4)
            back = geo.reverse(line)
            for approach in (line,back):
                end = np.array(approach.coords[0])
                d = np.array(approach.interpolate(.21).coords[0])-end
                traffic.landing(end,d/max(1e-6,np.linalg.norm(d)),scale)
            route = substring(line,scale*1.63,line.length-scale*1.63)
            traffic.boat(route,0,scale*1.85)
            count += 1
        if not count: raise ValueError(f"No navigable water for {pair}")


def main():
    module = load(OUT/"geometry.json")
    water = load(OUT/"water.json")
    crossings,decks = surveyed_bridges(module,water)
    lakes = geo.union_all([geo.Polygon(r["rings"][0],r["rings"][1:]) for r in water["lakes"]])
    land = project(geo.geometry.shape(load(OUT/"terrain_coast.geojson")))
    traffic = Traffic()
    ferries(traffic,module,crossings,land.difference(lakes),water)
    waterways(traffic,water,lakes,decks)
    (OUT/"water_traffic.bin").write_bytes(traffic.encode())
    dump(OUT/"crossings.json",crossings)


if __name__ == "__main__":
    main()
