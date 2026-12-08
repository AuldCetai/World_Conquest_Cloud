"""Screen-space derived masks and indexed, antialiased geographic outlines."""

from math import floor,ceil,sqrt
from core import mask_requests





class BoundsIndex:

    def __init__(self,bounds,cell=128):

        self.bounds=bounds;self.cell=cell;self.cells={}

        for name,(a,b,c,d) in bounds.items():

            for y in range(floor(b/cell),floor(d/cell)+1):

                for x in range(floor(a/cell),floor(c/cell)+1):self.cells.setdefault((x,y),set()).add(name)



    def query(self,view):

        a,b,c,d=view;names=set()

        for y in range(floor(b/self.cell),floor(d/self.cell)+1):

            for x in range(floor(a/self.cell),floor(c/self.cell)+1):names.update(self.cells.get((x,y),()))

        return {n for n in names if self.bounds[n][0]<=c and self.bounds[n][2]>=a and self.bounds[n][1]<=d and self.bounds[n][3]>=b}





def polygon_alpha(rings,bounds,zoom,timings=None,requester="unspecified"):

    audit=mask_requests.ACTIVE
    token=audit.begin(rings,bounds,zoom,None,requester) if audit is not None else None
    from PIL import Image,ImageDraw

    origin=(round(bounds[0]*zoom),round(bounds[1]*zoom))

    size=(max(1,round(bounds[2]*zoom)-origin[0]),max(1,round(bounds[3]*zoom)-origin[1]))

    scale=max(1,min(4,int(sqrt(8_000_000/(size[0]*size[1])))))

    if timings is not None:
        from time import perf_counter
        started=perf_counter()

    mask=Image.new('L',(size[0]*scale,size[1]*scale));draw=ImageDraw.Draw(mask)

    for ring in rings:

        if len(ring)>=3:draw.polygon([(int(x*zoom*scale)-origin[0]*scale,int(y*zoom*scale)-origin[1]*scale) for x,y in ring],fill=255)

    if timings is not None:
        timings['raster_ms']+=(perf_counter()-started)*1000
        started=perf_counter()
    result=mask.resize(size,Image.Resampling.LANCZOS) if scale>1 else mask
    if timings is not None:timings['resample_ms']+=(perf_counter()-started)*1000
    if audit is not None:audit.finish(token,result)
    return result





def land_outline_segments(geometry,territories,*,include_water=False):

    """Cancel decomposition cuts and split collinear edges before classification.



    Derived display topology only: authoritative vertices and polygons stay intact.

    A line sweep handles a long edge opposite several shorter edges.

    """

    from collections import defaultdict

    from math import hypot

    lines=defaultdict(list)

    for name,parts in geometry.items():

        if name not in territories or (not include_water and territories[name][2] in ('Sea Zone','Ocean')):continue

        for ring in parts:

            for i,point in enumerate(ring):

                a=tuple(round(float(v),6) for v in point)

                b=tuple(round(float(v),6) for v in ring[i-1])

                if a==b:continue

                a,b=sorted((a,b));dx,dy=b[0]-a[0],b[1]-a[1];length=hypot(dx,dy)

                ux,uy=dx/length,dy/length

                key=(round(ux,6),round(uy,6),round(-uy*a[0]+ux*a[1],6))

                lines[key].append((a,b,name))

    result={}

    for edges in lines.values():

        events=defaultdict(list)

        # Lexicographic endpoints are monotone along every normalized line.

        for a,b,name in edges:events[a].append((name,1));events[b].append((name,-1))

        counts={};previous=None

        for point in sorted(events):

            names=tuple(sorted(n for n,count in counts.items() if count%2))

            if previous is not None and names:result[(previous,point)]=names

            for name,delta in events[point]:counts[name]=counts.get(name,0)+delta

            previous=point

    return result





class GeometryBorderSource:

    def __init__(self,geometry,territories,size):

        self.geometry={p:r for p,r in geometry.items() if territories[p][2] not in ('Sea Zone','Ocean')}

        self.size=size;self.width,self.height=size

        self.index=BoundsIndex({p:(min(x for r in rings for x,y in r),min(y for r in rings for x,y in r),max(x for r in rings for x,y in r),max(y for r in rings for x,y in r)) for p,rings in self.geometry.items()})

        self.segments=land_outline_segments(self.geometry,territories)

        self.by_province={p:set() for p in self.geometry}

        for edge,names in self.segments.items():

            for name in names:self.by_province[name].add(edge)



    def filtered(self,known):

        # Classification uses the complete land topology, including TI neighbours.

        from copy import copy

        source=copy(self)

        source.index=BoundsIndex({p:b for p,b in self.index.bounds.items() if p in known})

        return source



    def sample_chunk(self,zoom,bounds,logical_size):

        from PIL import Image,ImageDraw

        left,top,right,bottom=bounds;pad=6;scale=2

        image=Image.new('RGBA',((right-left+pad*2)*scale,(bottom-top+pad*2)*scale));draw=ImageDraw.Draw(image)

        edges=set()

        for p in self.index.query(((left-pad)/zoom,(top-pad)/zoom,(right+pad)/zoom,(bottom+pad)/zoom)):edges.update(self.by_province[p])

        edges=sorted(edges)
        # Province boundaries stay quiet at overview; coasts have a dark foundation.

        for coast in (True,False):

            for edge in edges:

                if (len(self.segments[edge])==1)!=coast:continue

                points=[(int(x*zoom*scale)-(left-pad)*scale,int(y*zoom*scale)-(top-pad)*scale) for x,y in edge]

                if coast:

                    draw.line(points,fill='#172c35',width=round(2.2*scale))

                    draw.line(points,fill='#8da3a4',width=round(.8*scale))

                else:draw.line(points,fill=(65,87,94,145 if zoom<2.5 else 185),width=max(1,round(min(1.1,.30+.19*zoom)*scale)))

        image=image.resize((right-left+pad*2,bottom-top+pad*2),Image.Resampling.LANCZOS)

        return image.crop((pad,pad,right-left+pad,bottom-top+pad))





def large_polygon_region(rings,bounds,zoom,region,timings=None,requester="unspecified"):

    """Crop the canonical raster grid with bounded Lanczos support.



    Supersampling is selected from FULL source dimensions. Integer output

    alignment and four pixels of support preserve the full resize coefficients.

    Clamp support to source bounds so source-edge resampling stays identical.

    """

    audit=mask_requests.ACTIVE
    token=audit.begin(rings,bounds,zoom,region,requester) if audit is not None else None
    from PIL import Image,ImageDraw

    origin=(round(bounds[0]*zoom),round(bounds[1]*zoom))

    size=(max(1,round(bounds[2]*zoom)-origin[0]),max(1,round(bounds[3]*zoom)-origin[1]))

    scale=max(1,min(4,int(sqrt(8_000_000/(size[0]*size[1])))))

    a,b,c,d=region

    left=max(0,a-4);top=max(0,b-4)

    right=min(size[0],c+4);bottom=min(size[1],d+4)

    result=Image.new('L',(c-a,d-b))

    if right<=left or bottom<=top:
        if audit is not None:audit.finish(token,result)
        return result

    if timings is not None:
        from time import perf_counter
        started=perf_counter()

    mask=Image.new('L',((right-left)*scale,(bottom-top)*scale));draw=ImageDraw.Draw(mask)

    for ring in rings:

        if len(ring)>=3:draw.polygon([(int(x*zoom*scale)-(origin[0]+left)*scale,int(y*zoom*scale)-(origin[1]+top)*scale) for x,y in ring],fill=255)

    if timings is not None:
        timings['raster_ms']+=(perf_counter()-started)*1000
        started=perf_counter()
    if scale>1:mask=mask.resize((right-left,bottom-top),Image.Resampling.LANCZOS)

    result.paste(mask,(left-a,top-b))
    if timings is not None:timings['resample_ms']+=(perf_counter()-started)*1000

    if audit is not None:audit.finish(token,result)
    return result

