"""Shared coastline and district passes on the expanded Asia chart only.

The public entry point returns a new array. All coordinates remain on the
0.0001 survey grid. Run before generating geometry, roads and port artwork.
"""
from collections import defaultdict
import math

import numpy as np
import shapely as geo


def _point(x,y):
    return round(x,4),round(y,4)


def _line(a,b,t):
    return _point(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)


def _round_corner(a,o,b,angle,arm,distance=None):
    # A true tangent circle. Even an extremely narrow spit gets a smooth
    # cap without shaving a large fraction off the entire peninsular arm.
    d = min(7.5, arm*.23) if distance is None else distance
    bisector = math.cos(angle*.5)
    left = _line(o,a,d/math.dist(o,a))
    right = _line(o,b,d/math.dist(o,b))
    center = _line(o,_line(left,right,.5),1./(bisector*bisector))
    # Keep enough precision for the small-radius caps on tiny islands.
    radius = d*math.tan(.5*angle)
    start = math.atan2(left[1]-center[1],left[0]-center[0])
    dx,dy = o[0]-center[0],o[1]-center[1]
    sense = 1 if (left[0]-center[0])*dy-(left[1]-center[1])*dx>0 else -1
    sweep = (math.pi-angle)*sense
    n = (6 if radius>.13 else 4) if distance is None else max(2,math.ceil(sweep/.46))
    return [left]+[_point(center[0]+radius*math.cos(start+sweep*i/n),
                          center[1]+radius*math.sin(start+sweep*i/n)) for i in range(1,n)]+[right]


def _approach(o,shore,shared,arm):
    # Move the landing point along the coast. Both districts receive the
    # same short turn as they approach the water, with a square shore join.
    distance = min(4.5,arm*.25)
    end = _line(o,shore,distance/math.dist(o,shore))
    pivot = _line(o,shared,distance/math.dist(o,shared))
    length = math.dist(end,pivot)
    join = _line(o,shared,(distance+.6*length)/math.dist(o,shared))
    return [end]+[_line(_line(end,pivot,t),_line(pivot,join,t),t) for t in (.33,.67)]+[join]


def _parts(shape):
    return [p for p in geo.get_parts(shape) if p.geom_type=='Polygon']


def _islets(cells,points):
    # Very small scraps of clipped cells stay on the original island. Give
    # each scrap to its longest bank neighbour and preserve the common coast.
    tree = geo.STRtree(cells)
    add = defaultdict(list)
    keep = defaultdict(list)
    for i, shape in enumerate(cells):
        if shape.geom_type=='Polygon':
            continue
        for part in _parts(shape):
            if part.area<20 and -1843<part.bounds[0]<-1842 and 1071<part.bounds[1]<1072:
                # The isolated Bohai clipping sliver lies inside the Ming
                # survey envelope, 505 units away from the northern district.
                continue
            if part.area<.25 and not part.covers(geo.Point(points[i])):
                neighbors = [(part.boundary.intersection(cells[j].boundary).length,j)
                             for j in tree.query(part,predicate='touches') if j!=i]
                if neighbors and max(neighbors)[0]>.0001:
                    add[max(neighbors)[1]].append(part)
                    continue
            keep[i].append(part)
    result = cells.copy()
    for i in set(keep)|set(add):
        parts = keep[i] if i in keep else _parts(cells[i])
        result[i] = geo.coverage_union_all(parts+add[i])
    return result


def _pass(cells,shore=None,points=None):
    rings = {}
    owners = defaultdict(list)
    for i,cell in enumerate(cells):
        for j,part in enumerate(_parts(cell)):
            assert not part.interiors
            r = list(part.exterior.coords)[:-1]
            rings[i,j] = r
            for a,b in zip(r,r[1:]+r[:1]):
                owners[(a,b) if a<b else (b,a)].append((i,j))
    if shore is not None:
        # Match only open water. Exclude inland survey seams, province
        # junctions and headlands too close to another bank or settlement.
        marine = geo.STRtree(geo.get_parts(geo.segmentize(shore,10.)))
        edges = geo.STRtree(geo.linestrings(list(owners)))
        seats = geo.STRtree(geo.points(points))
    replace = {}
    borrow = {}
    for key,r in rings.items():
        for j,o in enumerate(r):
            a,b = r[j-1],r[(j+1)%len(r)]
            ax,ay = a[0]-o[0],a[1]-o[1]
            bx,by = b[0]-o[0],b[1]-o[1]
            angle = math.atan2(abs(ax*by-ay*bx),ax*bx+ay*by)
            if shore is None:
                if angle>=math.radians(20.05): continue
            elif angle>=math.radians(143.) or angle<math.radians(20.):
                continue
            arm = min(math.hypot(ax,ay),math.hypot(bx,by))
            paired = []
            for side in [a,b]:
                adjacent = owners[(o,side) if o<side else (side,o)]
                if len(adjacent)==2:
                    paired.append((side,next(k for k in adjacent if k!=key)))
            if shore is not None:
                if paired or arm<.75: continue
                point = geo.Point(o)
                if not len(marine.query(point,predicate='dwithin',distance=.82)): continue
                d = min(3.2 if o[1]<2250 else 1.85,arm*.35)
                hits = edges.query(point,predicate='dwithin',distance=2.1*d)
                if len(hits)>2:
                    clearance = np.sort(geo.distance(edges.geometries[hits],point))[2]
                    d = min(d,clearance*.44)
                if d>=.23 and not len(seats.query(point,predicate='dwithin',distance=d+.25)):
                    replace[key,j] = _round_corner(a,o,b,angle,arm,d)
            elif not paired:
                replace[key,j] = _round_corner(a,o,b,angle,arm)
            elif len(paired)==1:
                side,other = paired[0]
                path = _approach(o,b if side==a else a,side,arm)
                replace[key,j] = path[::-1] if side==a else path
                borrow[other,o,side] = path
            else:
                raise ValueError(f'Interior wedge at {o}')
    if not replace:
        return cells
    parts = defaultdict(list)
    for key,r in rings.items():
        revised = []
        for j,o in enumerate(r):
            b = r[(j+1)%len(r)]
            revised.extend(replace.get((key,j),[o]))
            revised.extend(borrow.get((key,o,b),[]))
            revised.extend(reversed(borrow.get((key,b,o),[])))
        parts[key[0]].append(geo.Polygon(revised))
    return np.array([group[0] if len(group)==1 else geo.MultiPolygon(group)
                     for group in parts.values()])


def smooth(cells,points,shore=None):
    original = np.asarray(cells)
    result = _pass(_islets(original,points))
    if shore is not None: result = _pass(result,shore,points)
    assert len(result)==len(original) and geo.is_valid(result).all()
    assert geo.coverage_is_valid(result)
    assert geo.contains_xy(result,*np.asarray(points).T).all()
    return result

