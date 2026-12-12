"""Grow a single quilt of canal-fed rice terraces for a surveyed Japan dam.

The survey fixes the water budget. This offline pass only changes the layout.
A continuous bank is sampled once, so staggered cuts on opposite sides have
identical endpoints down to the last stored digit, including at T junctions.
"""
from collections import defaultdict
import heapq
import math
import random

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon


def edges(ring):
    return [tuple(sorted((p, q))) for p, q in zip(ring, ring[1:] + ring[:1])]


def contour_lots(seed, anchor, across, along, scale):
    rng = random.Random(seed)
    # Sway the long banks together as well as independently. Changing their
    # widths and staggering the shorter cross-banks avoids a rectangular grid.
    i, j = np.mgrid[0:9, -27:28]
    phase, bend, slant = (rng.uniform(-math.pi, math.pi) for _ in range(3))
    widths = np.cumsum([0.] + [rng.uniform(1.94, 3.08) for _ in range(8)])
    x = widths[i] + .72*np.sin(.29*j+phase-.42*i) + .36*np.sin(.51*j+.95*i+bend)
    y = .71*j + .42*np.sin(.25*j+.98*i+slant) + .29*np.cos(.39*j-.47*i+bend)
    mesh = np.stack([x,y], axis=-1)
    mesh = (mesh-mesh[0,27]) @ np.array([across,along])*scale + anchor
    mesh = np.round(mesh,3)
    lots = []
    for strip in range(8):
        def cross(a, b):
            p, q = mesh[strip,27+a], mesh[strip+1,27+b]
            mid = (p+q)*.5 + rng.uniform(-.135,.135)*scale*along
            return tuple(p), tuple(np.round(mid,3)), tuple(q)

        # The two ends of a cross-bank can step independently. Opposite
        # plots sometimes meet halfway down a side and share only that run.
        tilt = rng.choice((-1,0,0,1))
        first = cross(0,tilt)
        for sign in (-1,1):
            a, b = 0, tilt
            start = first
            for _ in range(8):
                c = a + sign*rng.choice((2,2,3,3,3,4,4,5))
                d = c + rng.choice((-1,0,0,1))
                d = min(max(d,b+2),b+5) if sign>0 else min(max(d,b-5),b-2)
                if max(abs(c),abs(d))>27:
                    break
                end = cross(c,d)
                west = [tuple(mesh[strip,27+k]) for k in range(c-sign,a,-sign)]
                east = [tuple(mesh[strip+1,27+k]) for k in range(b+sign,d,sign)]
                ring = list(start) + east + list(reversed(end)) + west
                # A fairly long bank provides the direction of the rice rows.
                spine = np.subtract(end[1],start[1])
                sill = np.subtract(start[2],start[0])
                axis = spine if math.hypot(*spine)>rng.uniform(.72,1.14)*math.hypot(*sill) else sill
                lots.append((ring, round(math.atan2(axis[1],axis[0]),5), rng.random()))
                a,b,start = c,d,end
    return lots


def block(lots, free, feeder, count):
    polygons = np.array([Polygon(r) for r,_,_ in lots])
    permitted = shapely.covers(free,polygons) & shapely.is_valid(polygons) & (shapely.area(polygons)>.64)
    permitted &= shapely.relate_pattern(polygons,feeder,"F********")
    origin = tuple(feeder.coords[-1])
    options = []
    for idx in np.flatnonzero(permitted):
        ring, angle, noise = lots[idx]
        center = polygons[idx].centroid
        weight = math.hypot(center.x-origin[0],center.y-origin[1]) + 2.45*noise
        options.append((weight, idx, set(ring), set(edges(ring))))

    # A contiguous run of k common edges must have k+1 common points.
    # This rejects a diagonal-only neighbour and a ring closing around a gap.
    vertices, boundary, chosen = set(), set(), []
    while len(chosen)<count:
        best = math.inf
        pick = None
        for item in options:
            weight, idx, pts, sides = item
            if not chosen:
                if origin not in pts:
                    continue
                score = weight
            else:
                common = boundary & sides
                if not common or len(pts & vertices)!=len(common)+1:
                    continue
                score = weight - min(len(common),5)*.24
            if score<best:
                best, pick = score,item
        if not pick:
            return []
        _, idx, pts, sides = pick
        vertices.update(pts)
        boundary.symmetric_difference_update(sides)
        options.remove(pick)
        chosen.append(lots[idx])
    return chosen


def branch(graph, wet, plot):
    """Shortest new ditch along the existing levees to the next parcel."""
    targets = set(plot)-wet
    frontier = [(0., p, [p]) for p in sorted(wet)]
    heapq.heapify(frontier)
    visited = set()
    while frontier:
        dist, pt, path = heapq.heappop(frontier)
        if pt in visited:
            continue
        visited.add(pt)
        if pt in targets:
            return path
        for end in graph[pt]:
            if end not in visited:
                heapq.heappush(frontier,(dist+math.dist(pt,end),end,path+[end]))
    raise ValueError("No dry bank remains for an irrigation branch")


def irrigate(lots, feeder):
    graph = defaultdict(list)
    wet = set()
    result = []
    for ring,angle,_ in lots:
        for a,b in edges(ring):
            if b not in graph[a]:
                graph[a].append(b)
                graph[b].append(a)
        canal = branch(graph,wet,ring) if result else list(feeder.coords)
        wet.update(canal)
        result.append({"plot":ring, "canal":canal, "angle":angle})
    return result


def arrange(free, crest, pool, flow, seed, count, starts):
    """Try wider terraces first. In a narrow valley tighten the contours
    instead of breaking the cluster up or moving the dam to another reach.
    """
    dry = free.difference(Polygon(pool).buffer(.30,quad_segs=5))
    dry = dry.difference(LineString(crest).buffer(.80,quad_segs=5))
    shapely.prepare(dry)
    flow = np.asarray(flow)
    lateral = np.array([-flow[1],flow[0]])
    for n,scale in enumerate((1.,1.,.92,.88,.82,.77,.71,.67,.63,.59,.56,.52,.49)):
        for side,(inlet,anchor) in enumerate(starts):
            rng = random.Random(seed*239+n*71+side)
            turn = rng.uniform(-.48,.46)
            outward = lateral*np.sign(np.dot(anchor-inlet,lateral))
            across = outward*math.cos(turn)+flow*math.sin(turn)
            along = flow*math.cos(turn)-outward*math.sin(turn)
            feeder = LineString([inlet,anchor])
            lots = contour_lots(seed*257+n*17+side,anchor,across,along,scale)
            chosen = block(lots,dry,feeder,count)
            if chosen:
                return irrigate(chosen,feeder)
    raise ValueError(f"No connected layout at JPN-{seed:06} for {count} fields")
