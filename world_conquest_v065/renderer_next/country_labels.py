"""Cached country paths from observed ownership; one bounded background job.
No Tk/GL in worker, no layout on camera changes. Stale owner results never apply.
"""
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from collections import deque
from math import atan2,cos,sin,hypot
import time

@dataclass(frozen=True)
class CountryLabel:
    tag: str
    text: str
    anchor: tuple
    font_size: float
    glyphs: tuple  # (character, local x, local y, tangent radians)
    bounds: tuple
    area: float

@lru_cache(maxsize=1)
def font():
    from PIL import ImageFont
    from pathlib import Path
    bundled = Path(__file__).resolve().parents[1] / 'assets' / 'fonts' / 'Sekuya-Regular.ttf'
    for name in (str(bundled),'C:/Windows/Fonts/georgiab.ttf','DejaVuSans.ttf'):
        try:return ImageFont.truetype(name,48)
        except OSError:pass
    return ImageFont.load_default(size=48)

@lru_cache(maxsize=512)
def advance(ch):return max(.15,font().getlength(ch)/48)

def filled_shape(rings):
    from shapely.geometry import Polygon
    from shapely import union_all,make_valid
    return union_all([make_valid(Polygon(r)) for r in rings if len(r)>=3])

def layout(tag,text,shape,scale=1.,obstacles=(),fixed_anchors=()):
    """Try interior principal-axis chords and shallow curves, then straight fallbacks.
    Every glyph's padded quad must fit inside the true owned component.
    """
    from shapely.geometry import LineString,Polygon,Point
    parts=list(shape.geoms) if shape.geom_type=='MultiPolygon' else [shape]
    parts=sorted((p for p in parts if p.geom_type=='Polygon' and p.area>4),key=lambda p:-p.area)
    result=[];width=sum(advance(ch) for ch in text)
    if not width or not parts:return ()
    for part in parts[:2]:
        if part.area<parts[0].area*.2:continue
        rect=list(part.minimum_rotated_rectangle.exterior.coords);edges=[(rect[i],rect[i+1]) for i in range(4)]
        a,b=max(edges,key=lambda e:hypot(e[0][0]-e[1][0],e[0][1]-e[1][1]));theta=atan2(b[1]-a[1],b[0]-a[0])
        while theta>1.5708:theta-=3.141592653589793
        while theta< -1.5708:theta+=3.141592653589793
        # Prefer readable horizontal paths for near-vertical holdings.
        angles=[theta,0.] if abs(theta)<1.1 else [0.,theta]
        centre=part.representative_point();radius=hypot(rect[0][0]-rect[2][0],rect[0][1]-rect[2][1])
        fixed=next((a for a in fixed_anchors if part.covers(Point(*a))),None)
        if fixed_anchors and fixed is None:continue
        candidates=[]
        for angle in angles:
            t=(cos(angle),sin(angle));n=(-t[1],t[0])
            for offset in (0.,-.12,.12,-.24,.24):
                c=(centre.x+n[0]*radius*offset,centre.y+n[1]*radius*offset)
                cut=part.intersection(LineString([(c[0]-t[0]*radius,c[1]-t[1]*radius),(c[0]+t[0]*radius,c[1]+t[1]*radius)]))
                lines=[cut] if cut.geom_type=='LineString' else [g for g in getattr(cut,'geoms',()) if g.geom_type=='LineString']
                for line in sorted((g for g in lines if not g.is_empty and g.length>1e-8),key=lambda g:-g.length)[:2]:
                    midpoint=line.interpolate(.5,normalized=True);anchor=fixed or (midpoint.x,midpoint.y)
                    base=min(8.,line.length*.82/(width+1))*scale
                    for shrink in (1.,.8,.6,.4):
                        size=base*shrink
                        if size<1.:continue
                        for curve in (.06,-.06,.025,-.025,0.):
                            span=width*size;glyphs=[];quads=[];cursor=-span/2
                            for ch in text:
                                adv=advance(ch)*size;x=cursor+adv/2;cursor+=adv
                                y=curve*span*(1.-(2*x/span)**2);slope=-8*curve*x/span
                                rotation=angle+atan2(slope,1.)
                                gx=anchor[0]+t[0]*x+n[0]*y;gy=anchor[1]+t[1]*x+n[1]*y
                                ct,st=cos(rotation),sin(rotation)
                                # Atlas tiles include outline padding; conservative tested extent.
                                halfw=(advance(ch)+.28)*size/2;halfh=.76*size
                                quad=Polygon([(gx+ct*dx-st*dy,gy+st*dx+ct*dy) for dx,dy in ((-halfw,-halfh),(halfw,-halfh),(halfw,halfh),(-halfw,halfh))])
                                if not part.covers(quad):break
                                if any(quad.distance(Point(*p))<size*.6 for p in obstacles):break
                                if ch!=' ':glyphs.append((ch,gx-anchor[0],gy-anchor[1],rotation));quads.append(quad)
                            else:
                                if not quads:continue
                                bounds=(min(q.bounds[0] for q in quads),min(q.bounds[1] for q in quads),max(q.bounds[2] for q in quads),max(q.bounds[3] for q in quads))
                                candidate=CountryLabel(tag,text,anchor,size,tuple(glyphs),bounds,part.area)
                                candidates.append((size*(1.-abs(angle)*.08),candidate))
                                break
                        if candidates:break
            if candidates:break
        if candidates:
            chosen=max(candidates,key=lambda v:v[0])[1]
            # Same-tag disconnected holdings must not produce overlapping labels.
            if not any(not(chosen.bounds[2]<r.bounds[0] or chosen.bounds[0]>r.bounds[2] or chosen.bounds[3]<r.bounds[1] or chosen.bounds[1]>r.bounds[3]) for r in result):result.append(chosen)
    return tuple(result)

class CountryLayoutCache:
    def __init__(self,geometry,executor=None):
        self.provinces={p.id:p for p in geometry.provinces if p.land and p.label_eligible}
        self.executor=executor or ThreadPoolExecutor(max_workers=1,thread_name_prefix='country-path')
        self._own_executor=executor is None;self.future=None;self.pending={};self.desired={};self.labels={};self.shapes={};self.owner_shapes={};self.union_builds=0
        self.previous_owners={};self.ownership_dirty=set();self.anchors={};self.completed={};self.cached_results={};self.generation=0;self.builds=0;self.discarded=0;self.timings=deque(maxlen=256);self.error=None;self.closed=False
    def sync(self,snapshot):
        groups={}
        if snapshot.options.get('country_labels',False):
            for p,a in snapshot.appearances.items():
                if p in self.provinces and snapshot.visibility.get(p,2)>0 and a.owner.lower() not in ('neutral','unknown'):
                    groups.setdefault(a.owner,[]).append(p)
        # Distinguish observed transfers/colonisation from discovering more unchanged
        # territory. Current hidden owners never enter this renderer contract.
        owners={p:a.owner for p,a in snapshot.appearances.items()}
        for p,owner in owners.items():
            previous=self.previous_owners.get(p,'Unknown')
            if previous!='Unknown' and owner!='Unknown' and previous!=owner:
                self.ownership_dirty.update((previous,owner))
        self.previous_owners=owners
        desired={tag:(tuple(sorted(ids)),snapshot.country_names.get(tag,tag),snapshot.label_scale,()) for tag,ids in groups.items()}
        # Discovery can enlarge the support but must not move an already drawn name.
        for tag,key in desired.items():
            old=self.completed.get(tag)
            if old and tag not in self.ownership_dirty and set(old[0])<=set(key[0]) and old[1:]==key[1:]:
                self.completed[tag]=key
        if desired==self.desired:return
        self.desired=desired
        self.labels={tag:ls for tag,ls in self.labels.items() if self.completed.get(tag)==desired.get(tag) and tag in desired}
        for tag,key in desired.items():
            if self.completed.get(tag)==key and tag in self.cached_results:self.labels[tag]=self.cached_results[tag]
        self.pending={tag:key for tag,key in desired.items() if self.completed.get(tag)!=key or tag not in self.labels}
        if self.future and desired.get(self.future[0])==self.future[1]:self.pending.pop(self.future[0],None)
        self.generation+=1;self._start()
    def _build(self,tag,key,fixed_anchors=()):
        from shapely import union_all
        begin=time.perf_counter();ids,text,scale,obstacles=key
        for p in ids:
            if p not in self.shapes:self.shapes[p]=filled_shape(self.provinces[p].rings)
        cached=self.owner_shapes.get(tag)
        if cached is not None and cached[0]==ids:shape=cached[1]
        else:
            shape=union_all([self.shapes[p] for p in ids]);self.owner_shapes[tag]=(ids,shape);self.union_builds+=1
        labels=layout(tag,text,shape,scale,obstacles,fixed_anchors)
        return labels,(time.perf_counter()-begin)*1000
    def _start(self):
        if self.closed or self.future or not self.pending:return
        # One running job, latest desired request for each owner, no stale queue.
        tag=min(self.pending);key=self.pending.pop(tag)
        anchors=self.anchors.get(tag,()) if tag not in self.ownership_dirty else ()
        self.future=(tag,key,self.executor.submit(self._build,tag,key,anchors));self.builds+=1
    def poll(self):
        changed=False
        if self.future and self.future[2].done():
            tag,key,future=self.future;self.future=None
            try:labels,ms=future.result();self.timings.append(ms)
            except Exception as exc:
                import warnings
                self.error=str(exc);warnings.warn('Country label layout failed: '+str(exc),RuntimeWarning);labels=()
            if self.desired.get(tag)==key:
                # A temporarily unplaceable long name must not erase its anchor.
                if tag in self.ownership_dirty or not self.anchors.get(tag):self.anchors[tag]=tuple(l.anchor for l in labels)
                self.completed[tag]=key;self.labels[tag]=labels;self.cached_results[tag]=labels;self.ownership_dirty.discard(tag);changed=True
            else:self.discarded+=1
        self._start();return changed
    def close(self):
        self.closed=True;self.pending.clear()
        if self._own_executor:self.executor.shutdown(wait=False,cancel_futures=True)
