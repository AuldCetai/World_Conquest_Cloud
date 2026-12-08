"""Conservative screen-error-bounded LOD for vector drawing, never simulation."""
from collections import Counter
from math import hypot,floor,sqrt


def simple_ring(points):
    """Reject crossing/touching nonadjacent edges using bounded spatial bins."""
    n=len(points)
    left=min(p[0] for p in points);top=min(p[1] for p in points)
    span=max(max(p[0] for p in points)-left,max(p[1] for p in points)-top)
    cell=max(span/max(1,sqrt(n)),1e-9);bins={};edges=list(zip(points,points[1:]+points[:1]))
    def orientation(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    for i,(a,b) in enumerate(edges):
        keys=[(x,y) for x in range(floor((min(a[0],b[0])-left)/cell),floor((max(a[0],b[0])-left)/cell)+1)
              for y in range(floor((min(a[1],b[1])-top)/cell),floor((max(a[1],b[1])-top)/cell)+1)]
        candidates={j for key in keys for j in bins.get(key,())}
        for j in candidates:
            if j in ((i-1)%n,(i+1)%n):continue
            c,d=edges[j]
            if max(a[0],b[0])<min(c[0],d[0]) or max(c[0],d[0])<min(a[0],b[0]) or max(a[1],b[1])<min(c[1],d[1]) or max(c[1],d[1])<min(a[1],b[1]):continue
            if orientation(a,b,c)*orientation(a,b,d)<=0 and orientation(c,d,a)*orientation(c,d,b)<=0:return False
        for key in keys:bins.setdefault(key,[]).append(i)
    return True


def simplify_path(points,tolerance,protected=frozenset()):
    points=[tuple(p) for p in points]
    if len(points)<5:return points
    # Small islands and near-zero-area slivers retain all original vertices.
    area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1])))/2
    if area<64*tolerance*tolerance:return points
    anchors={i for i,p in enumerate(points) if p in protected}
    anchors.update((0,max(range(len(points)),key=lambda i:hypot(points[i][0]-points[0][0],points[i][1]-points[0][1]))))
    def reduce(path):
        if len(path)<3:return path
        a,b=path[0],path[-1];dx,dy=b[0]-a[0],b[1]-a[1];den=dx*dx+dy*dy
        def distance(p):
            t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)) if den else 0
            return hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)
        index=max(range(1,len(path)-1),key=lambda i:distance(path[i]))
        if distance(path[index])<=tolerance:return [a,b]
        return reduce(path[:index+1])[:-1]+reduce(path[index:])
    result=[];ordered=sorted(anchors)
    for i,start in enumerate(ordered):
        end=ordered[(i+1)%len(ordered)]
        path=points[start:end+1] if end>start else points[start:]+points[:end+1]
        result.extend(reduce(path)[:-1])
    if len(set(result))<3:return points
    # Reject winding reversals; original records remain the fallback.
    original=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))
    reduced=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(result,result[1:]+result[:1]))
    return result if original*reduced>0 and (len(result)==len(points) or simple_ring(result)) else points


class DrawingGeometry:
    def __init__(self):self.source=None;self.cache={};self.protected=set();self.stats={};self.excluded=None
    def prepare(self,geometry,zoom,excluded=(),provinces=None):
        excluded=frozenset(excluded)
        if geometry is not self.source or excluded!=self.excluded:
            counts=Counter(point for name,rings in geometry.items() if name not in excluded for point in {tuple(p) for ring in rings for p in ring})
            self.protected={p for p,count in counts.items() if count>1}
            self.source=geometry;self.cache={};self.excluded=excluded
        key=(zoom,frozenset(excluded))
        desired=set(geometry) if provinces is None else set(provinces)
        entry=self.cache.pop(key,{})
        self.cache[key]=entry
        missing=desired-self.cache[key].keys()
        if missing:
            # At most0.2 screen pixels; finer zooms retain more coastline points.
            paths={p:[ring if p in excluded else simplify_path(ring,.2/zoom,self.protected) for ring in geometry[p]] for p in missing}
            self.cache[key].update({p:[tuple(v for point in ring for v in point) for ring in rings] for p,rings in paths.items()})
            for old in list(self.cache)[:-3]:self.cache.pop(old)
        self.stats=dict(source_vertices=sum(len(r) for p in desired for r in geometry[p]),drawing_vertices=sum(len(r)//2 for p in desired for r in self.cache[key][p]),max_screen_error=.2)
        return self.cache[key]
