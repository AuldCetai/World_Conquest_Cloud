"""Province/Area paths use their geography, never observed political ownership.

One bounded worker batch; panning/zooming never schedules work or uploads text.
TI provinces are excluded even from the fitting geometry of an explored Area.
"""
from concurrent.futures import ThreadPoolExecutor
from math import cos,sin,atan2
from .country_labels import CountryLabel,filled_shape,advance

def fit(key,text,geometry):
    from shapely.geometry import Polygon
    parts=[p for p in getattr(geometry,'geoms',(geometry,)) if p.geom_type=='Polygon' and p.area>0]
    if not parts:return ()
    part=max(parts,key=lambda p:p.area);anchor=part.representative_point();width=sum(advance(c) for c in text)
    if not width:return ()
    x0,y0,x1,y1=part.bounds;size=min(6.,(x1-x0)*.8/(width+1),(y1-y0)*.45)
    # Curvature is deliberately shallow; every padded glyph fits the true shape.
    while size>=.3:
        cursor=-width*size/2;glyphs=[];bounds=[];span=width*size
        for ch in text:
            w=advance(ch)*size;x=cursor+w/2;cursor+=w;y=.025*span*(1-(2*x/span)**2)
            angle=atan2(-.2*x/span,1);c,s=cos(angle),sin(angle)
            quad=Polygon([(anchor.x+x+c*dx-s*dy,anchor.y+y+s*dx+c*dy) for dx,dy in ((-(w+.28*size)/2,-.76*size),((w+.28*size)/2,-.76*size),((w+.28*size)/2,.76*size),(-(w+.28*size)/2,.76*size))])
            if not part.covers(quad):break
            if ch!=' ':glyphs.append((ch,x,y,angle));bounds.append(quad.bounds)
        else:
            if not bounds:return ()
            box=(min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds))
            return (CountryLabel(key,text,(anchor.x,anchor.y),size,tuple(glyphs),box,part.area),)
        size*=.8
    return ()

class GeographicLayoutCache:
    def __init__(self,geometry,executor=None):
        self.provinces={p.id:p for p in geometry.provinces};self.executor=executor or ThreadPoolExecutor(max_workers=1,thread_name_prefix='geographic-path')
        self.own_executor=executor is None;self.future=None;self.desired={};self.labels={};self.results={};self.shapes={};self.pending={};self.builds=0;self.error=None;self.closed=False
    def sync(self,snapshot):
        desired={key:(text,tuple(p for p in ids if snapshot.visibility.get(p,2)>0)) for key,(text,ids) in snapshot.geographic_labels.items()}
        desired={k:v for k,v in desired.items() if v[1]}
        if desired==self.desired:return
        self.desired=desired
        self.labels={k:self.results[k][1] for k,v in desired.items() if k in self.results and self.results[k][0]==v}
        self.pending={k:v for k,v in desired.items() if k not in self.labels}
        if self.future:
            for k,v in self.future[0]:
                if desired.get(k)==v:self.pending.pop(k,None)
        self._start()
    def _build(self,batch):
        from shapely import union_all
        result=[]
        for key,(text,ids) in batch:
            for p in ids:
                if p not in self.shapes:self.shapes[p]=filled_shape(self.provinces[p].rings)
            result.append((key,(text,ids),fit(key,text,union_all([self.shapes[p] for p in ids]))))
        return result
    def _start(self):
        if self.closed or self.future or not self.pending:return
        batch=tuple(list(self.pending.items())[:32])
        for key,_ in batch:self.pending.pop(key)
        self.future=(batch,self.executor.submit(self._build,batch));self.builds+=len(batch)
    def poll(self):
        changed=False
        if self.future and self.future[1].done():
            _,future=self.future;self.future=None
            try:
                for key,value,labels in future.result():
                    # At most one result per group; changing modes cannot grow this
                    # beyond the map's finite province and Area groups.
                    self.results[key]=(value,labels)
                    if self.desired.get(key)==value:self.labels[key]=labels;changed=True
            except Exception as exc:
                import warnings
                self.error=str(exc);warnings.warn('Geographic label layout failed: '+str(exc),RuntimeWarning)
        self._start();return changed
    def close(self):
        self.closed=True;self.pending.clear()
        if self.own_executor:self.executor.shutdown(wait=False,cancel_futures=True)
