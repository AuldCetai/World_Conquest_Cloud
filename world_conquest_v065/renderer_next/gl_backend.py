"""Retained OpenGL candidate. Construct only after a window/context exists."""
from collections import OrderedDict
import numpy as np
from . import shaders

class Palette:
    def __init__(self, geometry, snapshot):
        if snapshot.geometry_revision != geometry.revision: raise ValueError('Geometry revision differs')
        self.names = {p.id:i for i,p in enumerate(geometry.provinces)}
        if set(snapshot.appearances) != set(self.names): raise ValueError('Incomplete appearance')
        self.owners = {}; self.data = np.zeros((3,len(self.names),4),dtype='f4')
        self.appearances = dict(snapshot.appearances)
        self.update(snapshot.appearances)
        self.visibility=dict(snapshot.visibility)
        self.data[2,:,2]=[snapshot.visibility.get(p.id,2) for p in geometry.provinces]
        self.data[2,:,3]=[0. if p.land else 1. for p in geometry.provinces]
    def update(self, changes):
        if set(changes) - self.names.keys(): raise ValueError('Unknown province')
        for name,a in changes.items():
            for tag in (a.owner,a.controller):
                if tag not in self.owners: self.owners[tag] = len(self.owners)
            i = self.names[name]; self.data[0,i] = a.color; self.data[1,i] = a.controller_color
            self.data[2,i,:2] = self.owners[a.owner],self.owners[a.controller]
            self.appearances[name] = a
        return tuple(self.names[name] for name in changes)

class Presenter:
    def __init__(self, ctx):
        self.ctx = ctx
        self.quad = ctx.buffer(np.array([(0,0),(1,0),(1,1),(0,0),(1,1),(0,1)],dtype='f4').tobytes())
        self.quad_program = ctx.program(vertex_shader=shaders.QUAD_VERTEX,fragment_shader=shaders.QUAD_FRAGMENT)
        self.quad_vao = ctx.vertex_array(self.quad_program,[(self.quad,'2f','corner')])
    def quad_draw(self, texture, rect, camera, viewport, flip=False):
        p = self.quad_program
        p['rect'].value = rect; p['pan'].value = camera.pan
        p['zoom'].value = camera.zoom; p['viewport'].value = viewport
        p['flip_y'].value = int(flip); p['image'].value = 0
        texture.use(0); self.quad_vao.render()
    def close(self):
        for resource in (self.quad_vao,self.quad_program,self.quad): resource.release()

class GLRenderer(Presenter):
    def __init__(self, ctx, prepared, snapshot, background, texture_limit=64*1024*1024, target=None):
        super().__init__(ctx)
        from .visual_profile import profile,border_lod
        self.profile=profile(snapshot.options.get('graphics_profile','Office'));self.relief_enabled=snapshot.options.get('visual_relief',True)
        texture_limit=self.profile['texture_mib']*1024*1024
        self.lod_rows=border_lod(prepared.source);self.lod_edges=None;self.lod_vao=None
        self.prepared = prepared; self.background = background; self.target = target or ctx.screen
        self.palette = Palette(prepared.source,snapshot)
        self.palette_texture = ctx.texture((len(self.palette.names),3),4,self.palette.data.tobytes(),dtype='f4')
        self.palette_texture.filter = (ctx.NEAREST,ctx.NEAREST)
        self.vertices = ctx.buffer(prepared.vertices.tobytes() or bytes(12))
        self.edges = ctx.buffer(prepared.borders.tobytes() or bytes(24))
        self.fill_program = ctx.program(vertex_shader=shaders.FILL_VERTEX,fragment_shader=shaders.FILL_FRAGMENT)
        self.fill_vao = ctx.vertex_array(self.fill_program,[(self.vertices,'2f 1f','position','province_id')])
        self.id_vertices=ctx.buffer(prepared.all_vertices.tobytes() or bytes(12))
        self.id_program=ctx.program(vertex_shader=shaders.FILL_VERTEX,fragment_shader=shaders.ID_FRAGMENT)
        self.id_vao=ctx.vertex_array(self.id_program,[(self.id_vertices,'2f 1f','position','province_id')])
        self.fog_program=ctx.program(vertex_shader=shaders.QUAD_VERTEX,fragment_shader=shaders.FOG_FRAGMENT)
        self.fog_vao=ctx.vertex_array(self.fog_program,[(self.quad,'2f','corner')])
        self.highlight_program=ctx.program(vertex_shader=shaders.QUAD_VERTEX,fragment_shader=shaders.HIGHLIGHT_FRAGMENT)
        self.highlight_vao=ctx.vertex_array(self.highlight_program,[(self.quad,'2f','corner')])
        self.hovered=None;self.inspected=None
        self.id_texture=None;self.id_frame=None;self.id_key=None
        self.overlay_layer=None;self.country_label_layer=None;self.geographic_label_layer=None
        self.border_program = ctx.program(vertex_shader=shaders.BORDER_VERTEX,fragment_shader=shaders.BORDER_FRAGMENT)
        # Instanced screen-width quads; no driver-dependent wide GL_LINES.
        corners = np.array([(0,-1),(1,-1),(1,1),(0,-1),(1,1),(0,1)],dtype='f4')
        self.border_quad = ctx.buffer(corners.tobytes())
        self.border_vao = ctx.vertex_array(self.border_program,
            [(self.border_quad,'2f','corner'),(self.edges,'4f 2f /i','edge','neighbours')])
        if self.lod_rows is not None:
            self.lod_edges=ctx.buffer(self.lod_rows.tobytes());self.lod_vao=ctx.vertex_array(self.border_program,[(self.border_quad,'2f','corner'),(self.lod_edges,'4f 2f /i','edge','neighbours')])
        self.textures = OrderedDict(); self.texture_limit = texture_limit; self.texture_bytes = 0
        self.uploads = 0; self.palette_uploads = 0; self.background_frame = None
        self.background_texture = None; self.background_key = None; self.viewport = None
        self.set_snapshot(snapshot)
    def update(self, changes):
        for i in self.palette.update(changes):
            pixels = np.ascontiguousarray(self.palette.data[:,i,:])
            self.palette_texture.write(pixels.tobytes(),viewport=(i,0,1,3))
            self.palette_uploads += 1
    def set_snapshot(self,snapshot):
        from .visual_profile import profile
        self.profile=profile(snapshot.options.get('graphics_profile','Office'));self.relief_enabled=snapshot.options.get('visual_relief',True)
        self.texture_limit=self.profile['texture_mib']*1024*1024
        self.background.limit=self.profile['decoded_tiles']
        while len(getattr(self.background,'cache',{}))>self.background.limit:self.background.cache.popitem(last=False)
        while self.texture_bytes>self.texture_limit and len(self.textures)>1:
            _,old=self.textures.popitem(last=False);self.texture_bytes-=old.width*old.height*4;old.release()
        if snapshot.geometry_revision!=self.prepared.source.revision:raise ValueError('Geometry revision differs')
        if snapshot.appearances.keys()!=self.palette.names.keys():raise ValueError('Incomplete snapshot')
        changed={p:a for p,a in snapshot.appearances.items() if self.palette.appearances[p]!=a}
        self.update(changed)
        for name,i in self.palette.names.items():
            value=snapshot.visibility.get(name,2)
            if self.palette.data[2,i,2]!=value:
                self.palette.data[2,i,2]=value
                self.palette_texture.write(np.ascontiguousarray(self.palette.data[:,i,:]).tobytes(),viewport=(i,0,1,3))
                self.palette_uploads+=1
        self.palette.visibility=dict(snapshot.visibility)
        self.inspected=snapshot.inspected
        self.borders_enabled=snapshot.options.get('borders',True)
        if self.overlay_layer is None:
            from .overlays import OverlayLayer
            self.overlay_layer=OverlayLayer(self.ctx)
        self.overlay_layer.sync(snapshot.overlays,snapshot.visibility)
        if snapshot.options.get('country_labels',False) and self.country_label_layer is None:
            from .country_label_layer import CountryLabelLayer
            self.country_label_layer=CountryLabelLayer(self.ctx,self.prepared.source)
        if self.country_label_layer:self.country_label_layer.sync(snapshot)
        if snapshot.geographic_labels and self.geographic_label_layer is None:
            from .country_label_layer import CountryLabelLayer
            from .geographic_labels import GeographicLayoutCache
            self.geographic_label_layer=CountryLabelLayer(self.ctx,self.prepared.source,GeographicLayoutCache)
        if self.geographic_label_layer:self.geographic_label_layer.sync(snapshot)
    def _tile(self, key):
        texture = self.textures.pop(key,None)
        if texture is None:
            image = self.background.image(key)
            texture = self.ctx.texture(image.size,4,image.tobytes())
            texture.filter = (self.ctx.LINEAR,self.ctx.LINEAR)
            texture.repeat_x = texture.repeat_y = False
            self.texture_bytes += image.width*image.height*4; self.uploads += 1
        self.textures[key] = texture
        while self.texture_bytes > self.texture_limit and len(self.textures)>1:
            _,old = self.textures.popitem(last=False)
            self.texture_bytes -= old.width*old.height*4; old.release()
        return texture
    def draw(self, camera, viewport):
        if tuple(viewport) != self.viewport:
            if self.background_frame: self.background_frame.release(); self.background_texture.release()
            if self.id_frame:self.id_frame.release();self.id_texture.release()
            self.id_texture=self.ctx.texture(viewport,4)
            self.id_texture.filter=(self.ctx.NEAREST,self.ctx.NEAREST)
            self.id_frame=self.ctx.framebuffer([self.id_texture]);self.id_key=None
            self.background_texture = self.ctx.texture(viewport,4)
            self.background_texture.filter = (self.ctx.LINEAR,self.ctx.LINEAR)
            self.background_frame = self.ctx.framebuffer([self.background_texture])
            self.viewport = tuple(viewport); self.background_key = None
        if self.background_key != camera:
            self.background_frame.use(); self.ctx.viewport = (0,0,*viewport)
            self.ctx.clear(.067,.153,.22,1.)
            for key,(a,b,c,d) in self.background.tiles(camera,viewport):
                self.quad_draw(self._tile(key),(a,b,c-a,d-b),camera,viewport)
            self.background_key = camera
        self.target.use(); self.ctx.viewport = (0,0,*viewport)
        # A full-screen copy uses identity pixels, independently of configured map zooms.
        p = self.quad_program
        p['rect'].value=(0,0,*viewport);p['pan'].value=(0,0);p['zoom'].value=1.
        p['viewport'].value=viewport;p['flip_y'].value=1;p['image'].value=0
        self.background_texture.use(0);self.quad_vao.render()
        self.palette_texture.use(1);self.background_texture.use(0)
        p = self.fill_program
        p['viewport'].value=viewport;p['pan'].value=camera.pan;p['zoom'].value=camera.zoom
        p['palette'].value=1;p['background'].value=0
        p['relief_strength'].value=self.profile['relief'] if self.relief_enabled else 0.
        p['political_opacity'].value=self.profile['political_opacity']
        if len(self.prepared.vertices):self.fill_vao.render(vertices=len(self.prepared.vertices))
        p = self.border_program
        p['viewport'].value=viewport;p['pan'].value=camera.pan;p['zoom'].value=camera.zoom;p['palette'].value=1
        p['border_widths'].value=(self.profile['province_width'],self.profile['nation_width'],self.profile['coast_width'])
        import moderngl
        self.ctx.enable(moderngl.BLEND);self.ctx.blend_func=(moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA)
        for national in (0,1):
            p['national'].value=national
            if self.borders_enabled and len(self.prepared.borders):
                use_lod=self.lod_vao is not None and camera.zoom<=self.profile['lod_zoom']
                (self.lod_vao if use_lod else self.border_vao).render(instances=len(self.lod_rows) if use_lod else len(self.prepared.borders))
        self.ctx.disable(moderngl.BLEND)
        if self.overlay_layer:self.overlay_layer.draw(camera,viewport,underlay=True)
        if self.palette.visibility or self.inspected is not None or self.hovered is not None:
            if self.id_key!=camera:
                self.id_frame.use();self.ctx.clear(0,0,0,0)
                p=self.id_program
                p['viewport'].value=viewport;p['pan'].value=camera.pan;p['zoom'].value=camera.zoom
                self.id_vao.render(vertices=len(self.prepared.all_vertices));self.id_key=camera
            self.target.use();self.id_texture.use(0);self.palette_texture.use(1)
            p=self.fog_program
            p['rect'].value=(0,0,*viewport);p['pan'].value=(0,0);p['zoom'].value=1.;p['viewport'].value=viewport
            p['ids'].value=0;p['palette'].value=1
            import moderngl
            self.ctx.enable(moderngl.BLEND);self.ctx.blend_func=(moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA)
            if self.palette.visibility:self.fog_vao.render()
            if self.inspected is not None or self.hovered is not None:
                p=self.highlight_program
                p['rect'].value=(0,0,*viewport);p['pan'].value=(0,0);p['zoom'].value=1.;p['viewport'].value=viewport
                p['ids'].value=0;p['palette'].value=1
                p['inspected'].value=self.palette.names.get(self.inspected,-1);p['hovered'].value=self.palette.names.get(self.hovered,-1)
                self.highlight_vao.render()
            self.ctx.disable(moderngl.BLEND)
        if self.country_label_layer:self.country_label_layer.draw(camera,viewport)
        if self.geographic_label_layer:self.geographic_label_layer.draw(camera,viewport)
        if self.overlay_layer:self.overlay_layer.draw(camera,viewport)
    def poll_labels(self):
        country=self.country_label_layer.poll() if self.country_label_layer else False
        geography=self.geographic_label_layer.poll() if self.geographic_label_layer else False
        return country or geography
    def close(self):
        if self.lod_vao:self.lod_vao.release();self.lod_edges.release()
        if self.country_label_layer:self.country_label_layer.close()
        if self.geographic_label_layer:self.geographic_label_layer.close()
        if self.overlay_layer:self.overlay_layer.close()
        if self.id_frame:self.id_frame.release();self.id_texture.release()
        for texture in self.textures.values():texture.release()
        if self.background_frame:self.background_frame.release();self.background_texture.release()
        for resource in (self.fill_vao,self.border_vao,self.fill_program,self.border_program,
                         self.vertices,self.edges,self.border_quad,self.palette_texture,
                         self.id_vertices,self.id_program,self.id_vao,self.fog_program,self.fog_vao,self.highlight_program,self.highlight_vao):resource.release()
        super().close()
