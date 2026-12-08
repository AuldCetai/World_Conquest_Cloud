"""Stable overlay IDs and retained per-role batches sharing one atlas, independent of camera."""
from pathlib import Path
from dataclasses import replace
import re
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from . import shaders

ROOT=Path(__file__).resolve().parents[1]
ARMY_MARKER_SCALE=.6
MOVEMENT_LINE_WIDTH=5.5*1.2

def sprite(item):
    kind=item.kind
    if kind in ('capital','location','fort','battle','siege','contact'):
        with Image.open(ROOT/'assets/graphics_lab'/f'{kind}.png') as asset:return asset.convert('RGBA')
    if kind=='good':
        from core.goods_visuals import load_icon
        return load_icon(item.asset,32)
    if kind=='selection':
        im=Image.new('RGBA',(144,64));d=ImageDraw.Draw(im)
        if item.asset=='moving':d.rectangle((3,3,140,60),outline='white',width=5)
        else:d.rounded_rectangle((3,6,141,58),radius=5,outline='white',width=7)
        return im
    if kind=='army' and not item.text:
        # Relationship frame around the separate, untinted national flag.
        im=Image.new('RGBA',(88,64));d=ImageDraw.Draw(im)
        d.rectangle((1,1,86,62),outline='white',width=9)
        return im
    if kind=='army' and item.text:
        # Original Tk plaque: national flag | relationship strength field | morale bar.
        count_width=max(24,6*len(item.text))*3;end=30+count_width;width=round(end+1.75*3)
        im=Image.new('RGBA',(width,42));d=ImageDraw.Draw(im)
        flag=sprite(type('Flag',(),dict(kind='flag',asset=item.asset))()).resize((30,42),Image.Resampling.LANCZOS)
        im.paste(flag,(0,0));d.rectangle((30,0,end,41),fill=tuple(round(c*255) for c in item.background),outline='#111111',width=2)
        try:font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',27)
        except OSError:font=ImageFont.load_default()
        d.text((30+count_width/2,21),item.text,anchor='mm',font=font,fill='#111111')
        d.rectangle((end,0,width-1,41),fill=tuple(round(c*255) for c in item.color),outline='#111111',width=1)
        d.rectangle((0,0,width-1,41),outline='#111111',width=1)
        return im
    if kind=='flag':
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,32}',item.asset):raise ValueError('Invalid flag tag')
        path=ROOT/'assets/flags/countries'/f'{item.asset}.png'
        if not path.is_file():path=ROOT/'assets/flags/countries/UNKN.png'
        with Image.open(path) as source:return source.convert('RGBA').resize((96,64),Image.Resampling.LANCZOS)
    if kind=='label':
        try:font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',11)
        except OSError:font=ImageFont.load_default()
        box=font.getbbox(item.text);im=Image.new('RGBA',(max(1,box[2]-box[0]+4),max(1,box[3]-box[1]+4)))
        ImageDraw.Draw(im).text((2-box[0],2-box[1]),item.text,font=font,fill='white',stroke_width=1,stroke_fill='#16232d')
        return im
    if kind in ('route','connection'):return Image.new('RGBA',(2,2),'white')
    im=Image.new('RGBA',(48,48));d=ImageDraw.Draw(im)
    if kind in ('army','location','selection','siege','contact'):
        d.ellipse((3,3,45,45),fill=None if kind in ('selection','siege','contact') else 'white',outline='white' if kind in ('selection','siege','contact') else '#17232b',width=4)
        if kind in ('siege','contact'):d.line((24,12,24,29),fill='white',width=4);d.ellipse((22,34,26,38),fill='white')
        if kind=='army' and item.text:
            try:font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',13)
            except OSError:font=ImageFont.load_default()
            d.text((24,24),item.text,anchor='mm',font=font,fill='#08121b')
    elif kind=='fort':
        d.rectangle((9,19,39,42),fill='white',outline='#15222e',width=2)
        for x in (9,21,33):d.rectangle((x,9,x+6,23),fill='white',outline='#15222e',width=2)
        d.rectangle((21,31,27,42),fill='#15222e')
    elif kind=='capital':d.regular_polygon((24,24,21),5,rotation=0,fill='white',outline='#142536')
    elif kind=='battle':
        d.line((9,9,39,39),fill='white',width=8);d.line((39,9,9,39),fill='white',width=8)
    elif kind=='arrow':d.polygon(((5,7),(43,24),(5,41)),fill='white')
    return im

def size(item, image):
    if item.kind=='good':return (18,18)
    if item.kind=='label':return image.size
    if item.kind in ('flag','army','selection'):
        if item.kind=='flag':dimensions=(18,9)
        elif item.kind=='army':dimensions=(10+max(24,6*len(item.text))+1.75,10.5) if item.text else (22,12)
        else:dimensions=(26,15) if item.asset=='moving' else (14+max(24,6*len(item.text))+1.75,15)
        return tuple(v*ARMY_MARKER_SCALE for v in dimensions)
    pixels={'location':5,'capital':9,'fort':16,'battle':22,'contact':20,'siege':20,'route':MOVEMENT_LINE_WIDTH,'connection':2,'arrow':18}[item.kind]
    return (pixels,pixels)

class _OverlayBatch:
    def __init__(self,ctx,shared=None):
        self.ctx=ctx;self.items={};self.rects={};self.x=self.y=self.row=1;self.count=0
        self.rebuilds=0;self.atlas_uploads=0;self.buffer_uploads=0
        self.shared=shared
        self.atlas=shared.atlas if shared else ctx.texture((2048,2048),4,bytes(2048*2048*4))
        self.atlas.filter=(ctx.LINEAR,ctx.LINEAR);self.atlas.repeat_x=self.atlas.repeat_y=False
        self.program=shared.program if shared else ctx.program(vertex_shader=shaders.OVERLAY_VERTEX,fragment_shader=shaders.OVERLAY_FRAGMENT)
        self.quad=shared.quad if shared else ctx.buffer(np.array([(0,0),(1,0),(1,1),(0,0),(1,1),(0,1)],dtype='f4').tobytes())
        self.buffer=ctx.buffer(reserve=4096 if shared else 8192*17*4)
        self.vao=ctx.vertex_array(self.program,[(self.quad,'2f','corner'),
            (self.buffer,'4f 2f 4f 4f 2f 1f /i','anchors','size','texture_rect','tint','offset','mode')])
        self.post_vao=ctx.vertex_array(self.program,[(self.quad,'2f','corner'),
            (self.buffer,'4f 2f 4f 4f 2f 1f /i','anchors','size','texture_rect','tint','offset','mode')])
        self.split=0
    def _glyph(self,item):
        if self.shared is not None:return self.shared._glyph(item)
        key=(item.kind,item.text,item.asset,(item.color,item.background) if item.kind=='army' and item.text else ())
        if key not in self.rects:
            image=sprite(item);w,h=image.size
            if w>2046 or h>2046:raise ValueError('Overlay glyph too large')
            if self.x+w+1>=2048:self.x=1;self.y+=self.row+1;self.row=0
            if self.y+h+1>=2048:raise OverflowError('Atlas full')
            self.atlas.write(image.tobytes(),viewport=(self.x,self.y,w,h));self.atlas_uploads+=1
            # Sample texel centres: linear filtering must never blend a tiny
            # route glyph or flag edge with the neighbouring transparent padding.
            self.rects[key]=(((self.x+.5)/2048,(self.y+.5)/2048,(w-1)/2048,(h-1)/2048),size(item,image))
            self.x+=w+1;self.row=max(self.row,h)
        return self.rects[key]
    def sync(self,overlays,visibility):
        # Filtering again at presentation boundary prevents accidental tactical leaks.
        desired={o.id:o for o in overlays if visibility.get(o.province,2)>=(1 if o.kind=='connection' else 2)}
        if desired==self.items:return
        self.items=desired
        def rows():
            result=[]
            for item in sorted(desired.values(),key=lambda o:(o.layer,o.id)):
                uv,dimensions=self._glyph(item)
                color=(1.,1.,1.,1.) if item.kind=='army' and item.text else item.color
                if item.kind=='route' and item.points:
                    from .route_paths import smooth_path
                    path=smooth_path(item.points)
                    for start,end in zip(path,path[1:]):
                        result.append((*start,*end,*dimensions,*uv,*color,*item.offset,1))
                    # One destination arrow, aligned to the final curved segment.
                    # A separate atlas glyph/instance keeps tessellation and uploads
                    # content-driven; camera movement still changes uniforms only.
                    head=replace(item,kind='arrow',points=())
                    tangent=next((p for p in reversed(path[:-1]) if p!=path[-1]),None)
                    if tangent is not None and item.asset!='continuation':
                        head_uv,head_size=self._glyph(head)
                        result.append((*tangent,*path[-1],*head_size,*head_uv,*color,*item.offset,2))
                    continue
                result.append((*item.point,*item.end,*dimensions,*uv,*color,*item.offset,
                               1 if item.kind in ('route','connection') else 2 if item.kind=='arrow' else 3 if item.kind in ('army','flag','selection') else 0))
            return result
        try:values=rows()
        except OverflowError:
            if self.shared is not None:raise
            # Bounded atlas: repack active glyphs once, dropping obsolete text variants.
            self.rects={};self.x=self.y=self.row=1;self.rebuilds+=1;values=rows()
        array=np.asarray(values,dtype='f4').reshape((-1,17));data=array.tobytes()
        if len(data)>self.buffer.size:self.buffer.orphan(2**(len(data)-1).bit_length())
        if data:self.buffer.write(data);self.buffer_uploads+=1
        self.count=len(values)
        self.split=sum(o.layer<0 for o in desired.values())
        offset=self.split*17*4
        for name,components in (('anchors',4),('size',2),('texture_rect',4),('tint',4),('offset',2),('mode',1)):
            self.post_vao.bind(self.program[name].location,'f',self.buffer,f'{components}f',offset=offset,stride=17*4,divisor=1)
            offset+=components*4
    def hit_armies(self,point,camera):
        hits=[]
        for item in reversed(sorted(self.items.values(),key=lambda o:(o.layer,o.id))):
            if not item.army_ids or item.kind not in ('army','flag'):continue
            scale=camera.zoom**.5
            x,y=camera.project(item.point);x+=item.offset[0]*scale;y+=item.offset[1]*scale
            width,height=size(item,None)
            if abs(point[0]-x)<=width*scale/2 and abs(point[1]-y)<=height*scale/2:
                hits.extend(a for a in item.army_ids if a not in hits)
        return tuple(hits)
    def draw(self,camera,viewport,underlay=False):
        count=self.split if underlay else self.count-self.split
        if not count:return
        import moderngl
        self.program['viewport'].value=viewport;self.program['pan'].value=camera.pan;self.program['zoom'].value=camera.zoom
        self.program['atlas'].value=0;self.atlas.use(0)
        self.ctx.enable(moderngl.BLEND);self.ctx.blend_func=(moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA)
        (self.vao if underlay else self.post_vao).render(instances=count);self.ctx.disable(moderngl.BLEND)
    def close(self):
        for resource in (self.vao,self.post_vao,self.buffer):resource.release()
        if self.shared is None:
            for resource in (self.quad,self.program,self.atlas):resource.release()


class OverlayLayer:
    """Static layers never upload for moving armies; atlas remains shared/bounded.

    Preserve numeric layers, with moving roles above stationary roles within a
    layer. Camera changes only update uniforms. Atlas repacking invalidates all
    batches because their UV coordinates refer to the shared texture.
    """
    def __init__(self,ctx):
        self.ctx=ctx;self.owner=_OverlayBatch(ctx);self.batches={};self.items={};self.retired_uploads=0
    @property
    def atlas_uploads(self):return self.owner.atlas_uploads
    @property
    def rebuilds(self):return self.owner.rebuilds
    @property
    def buffer_uploads(self):return self.retired_uploads+sum(b.buffer_uploads for b in self.batches.values())
    @property
    def count(self):return sum(b.count for b in self.batches.values())
    @property
    def instance_buffer_bytes(self):return self.owner.buffer.size+sum(b.buffer.size for b in self.batches.values())
    def sync(self,overlays,visibility):
        desired={o.id:o for o in overlays if visibility.get(o.province,2)>=(1 if o.kind=='connection' else 2)}
        if desired==self.items:return
        groups={}
        for o in desired.values():
            moving=o.moving or o.kind in ('route','arrow','flag') or (o.kind=='army' and not o.text) or (o.kind=='selection' and o.asset=='moving')
            groups.setdefault((o.layer,moving),[]).append(o)
        def apply():
            for key in groups:
                if key not in self.batches:self.batches[key]=_OverlayBatch(self.ctx,self.owner)
            for key,batch in self.batches.items():batch.sync(groups.get(key,()),{})
        try:apply()
        except OverflowError:
            self.owner.rects={};self.owner.x=self.owner.y=self.owner.row=1;self.owner.rebuilds+=1
            # Force unchanged active batches to refresh UVs after atlas repacking.
            for batch in self.batches.values():batch.items={}
            apply()
        for key in tuple(self.batches):
            if key not in groups:
                batch=self.batches.pop(key);self.retired_uploads+=batch.buffer_uploads;batch.close()
        self.items=desired
    def draw(self,camera,viewport,underlay=False):
        for key,batch in sorted(self.batches.items()):
            if (key[0]<0)==underlay:batch.draw(camera,viewport,underlay=underlay)
    def hit_armies(self,point,camera):
        return _OverlayBatch.hit_armies(self,point,camera)
    def close(self):
        for batch in self.batches.values():batch.close()
        self.owner.close()
