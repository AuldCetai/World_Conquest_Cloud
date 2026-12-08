"""One retained, shared high-resolution glyph atlas for curved country names."""
from math import ceil
import numpy as np
from PIL import Image,ImageDraw
from .country_labels import CountryLayoutCache,font,advance

VERTEX='''#version 330
in vec2 corner;
in vec2 anchor;
in vec2 delta;
in vec2 dimensions;
in vec4 texture_rect;
in float angle;
in float font_size;
uniform vec2 viewport;
uniform vec2 pan;
uniform float zoom;
uniform vec2 label_fade;
uniform float label_cap;
out vec2 uv;
out float opacity;
void main(){
 float scale=min(zoom,label_cap/font_size);
 vec2 local=(corner-.5)*dimensions;
 float c=cos(angle),s=sin(angle);
 vec2 rotated=vec2(c*local.x-s*local.y,s*local.x+c*local.y);
 vec2 p=anchor*zoom+pan+delta*zoom+rotated*scale;
 gl_Position=vec4(p.x/viewport.x*2.-1.,1.-p.y/viewport.y*2.,0.,1.);
 uv=texture_rect.xy+corner*texture_rect.zw;
 opacity=smoothstep(label_fade.x,label_fade.y,font_size*zoom)*.70;
}'''
FRAGMENT='''#version 330
uniform sampler2D atlas;
in vec2 uv;
in float opacity;
out vec4 color;
void main(){color=texture(atlas,uv);color.a*=opacity;if(color.a<.01)discard;}
'''
class CountryLabelLayer:
    def __init__(self,ctx,geometry,cache_factory=CountryLayoutCache):
        self.ctx=ctx;self.geographic=cache_factory is not CountryLayoutCache;self.cache=cache_factory(geometry);self.key=None;self.count=0
        self.atlas_uploads=0;self.buffer_uploads=0;self.rects={};self.x=self.y=self.row=1
        self.atlas=ctx.texture((2048,2048),4,bytes(2048*2048*4));self.atlas.filter=(ctx.LINEAR,ctx.LINEAR);self.atlas.repeat_x=self.atlas.repeat_y=False
        self.program=ctx.program(vertex_shader=VERTEX,fragment_shader=FRAGMENT)
        self.quad=ctx.buffer(np.array([(0,0),(1,0),(1,1),(0,0),(1,1),(0,1)],dtype='f4').tobytes())
        self.buffer=ctx.buffer(reserve=4096*12*4)
        self.vao=ctx.vertex_array(self.program,[(self.quad,'2f','corner'),(self.buffer,'2f 2f 2f 4f 1f 1f /i','anchor','delta','dimensions','texture_rect','angle','font_size')])
    def sync(self,snapshot):
        self.cache.sync(snapshot);self._upload()
    def _glyph(self,ch):
        if ch not in self.rects:
            w=ceil(advance(ch)*96+24);h=144
            if self.x+w+1>=2048:self.x=1;self.y+=self.row+1;self.row=0
            if self.y+h+1>=2048:raise OverflowError('Country alphabet exceeds bounded glyph atlas')
            image=Image.new('RGBA',(w,h));f=font().font_variant(size=96)
            ImageDraw.Draw(image).text((w/2,h/2),ch,font=f,anchor='mm',fill='#e5e4da',stroke_width=3,stroke_fill='#15242c')
            self.atlas.write(image.tobytes(),viewport=(self.x,self.y,w,h));self.atlas_uploads+=1
            self.rects[ch]=(((self.x+.5)/2048,(self.y+.5)/2048,(w-1)/2048,(h-1)/2048),(w/96,h/96))
            self.x+=w+1;self.row=max(self.row,h)
        return self.rects[ch]
    def _upload(self):
        uploads_before=self.atlas_uploads
        labels=tuple(l for tag in sorted(self.cache.labels) for l in self.cache.labels[tag])
        if labels==self.key:return
        self.key=labels;rows=[]
        for label in labels:
            for ch,x,y,angle in label.glyphs:
                uv,(w,h)=self._glyph(ch)
                rows.append((*label.anchor,x,y,w*label.font_size,h*label.font_size,*uv,angle,label.font_size))
        if self.atlas_uploads!=uploads_before:
            self.atlas.build_mipmaps();self.atlas.filter=(self.ctx.LINEAR_MIPMAP_LINEAR,self.ctx.LINEAR)
        data=np.asarray(rows,dtype='f4').reshape((-1,12)).tobytes()
        if len(data)>self.buffer.size:self.buffer.orphan(2**(len(data)-1).bit_length())
        if data:self.buffer.write(data);self.buffer_uploads+=1
        self.count=len(rows)
    def poll(self):
        changed=self.cache.poll()
        if changed:self._upload()
        return changed
    def draw(self,camera,viewport):
        if not self.count:return
        import moderngl
        self.program['label_fade'].value=(12.,17.) if self.geographic else (8.,12.)
        self.program['label_cap'].value=32. if self.geographic else 64.
        self.program['viewport'].value=viewport;self.program['pan'].value=camera.pan;self.program['zoom'].value=camera.zoom
        self.program['atlas'].value=0;self.atlas.use(0)
        self.ctx.enable(moderngl.BLEND);self.ctx.blend_func=(moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA)
        self.vao.render(instances=self.count);self.ctx.disable(moderngl.BLEND)
    def close(self):
        self.cache.close()
        for r in (self.vao,self.buffer,self.quad,self.program,self.atlas):r.release()
