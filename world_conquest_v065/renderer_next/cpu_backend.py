"""Simple viewport CPU reference candidate, not the existing game renderer."""
import numpy as np
from PIL import Image,ImageDraw,ImageChops
from .gl_backend import Palette, Presenter

class CPUReference:
    def __init__(self, prepared, snapshot, background):
        self.prepared=prepared;self.background=background
        self.palette=Palette(prepared.source,snapshot)
        self.overlays=snapshot.overlays
        self.inspected=snapshot.inspected
        self.borders=snapshot.options.get('borders',True)
    def set_snapshot(self,snapshot):
        self.palette=Palette(self.prepared.source,snapshot);self.overlays=snapshot.overlays;self.borders=snapshot.options.get('borders',True);self.inspected=snapshot.inspected
    def update(self, changes): self.palette.update(changes)
    def image(self, camera, viewport):
        w,h=viewport; result=Image.new('RGBA',viewport,'#112738')
        for key,(a,b,c,d) in self.background.tiles(camera,viewport):
            left,top=map(round,camera.project((a,b)));right,bottom=map(round,camera.project((c,d)))
            if right>left and bottom>top:
                image=self.background.image(key).resize((right-left,bottom-top),Image.Resampling.BILINEAR)
                result.paste(image,(left,top))
        layer=Image.new('RGBA',viewport);draw=ImageDraw.Draw(layer)
        for i in self.prepared.query(camera.view(viewport)):
            p=self.prepared.source.provinces[i]
            if not p.land:continue
            appearance=self.palette.appearances[p.id]
            color=tuple(round(v*255) for v in appearance.color)
            parts=[[camera.project(point) for point in ring] for ring in p.rings if len(ring)>=3]
            for points in parts:draw.polygon(points,fill=color)
            if appearance.owner!=appearance.controller:
                mask=Image.new('L',viewport);md=ImageDraw.Draw(mask)
                for points in parts:md.polygon(points,fill=255)
                x=(np.arange(w)-camera.pan[0])/camera.zoom
                y=(np.arange(h)-camera.pan[1])/camera.zoom
                stripes=Image.fromarray(np.uint8((x[None,:]-y[:,None])%11<3)*255)
                mask=ImageChops.multiply(mask,stripes)
                layer.paste(tuple(round(v*255) for v in appearance.controller_color),(0,0,w,h),mask)
        result=Image.alpha_composite(result,layer);draw=ImageDraw.Draw(result)
        edges=self.prepared.borders
        if len(edges) and self.borders:
            edge_layer=Image.new('RGBA',viewport);edge_draw=ImageDraw.Draw(edge_layer)
            xy=edges[:,:4]*camera.zoom+np.array([*camera.pan,*camera.pan])
            visible=(np.maximum(xy[:,0],xy[:,2])>=-4)&(np.minimum(xy[:,0],xy[:,2])<=w+4)&(np.maximum(xy[:,1],xy[:,3])>=-4)&(np.minimum(xy[:,1],xy[:,3])<=h+4)
            for national in (False,True):
                for edge,coords in zip(edges[visible],xy[visible]):
                    a,b=int(edge[4]),int(edge[5]);coast=b<0
                    water=not coast and not self.prepared.source.provinces[a].land and not self.prepared.source.provinces[b].land
                    different=not coast and self.palette.appearances[self.prepared.source.provinces[a].id].owner!=self.palette.appearances[self.prepared.source.provinces[b].id].owner
                    if national and (not different or water):continue
                    edge_draw.line([(coords[0],coords[1]),(coords[2],coords[3])],
                              fill=(18,26,31,255) if national else (23,44,53,255) if coast else (87,122,140,100) if water else (64,87,94,145),
                              width=3 if national else 2 if coast else 1)
            result=Image.alpha_composite(result,edge_layer)
        for item in self.overlays:
            if item.kind=='connection' and self.palette.visibility.get(item.province,2)>0:
                ImageDraw.Draw(result).line((camera.project(item.point),camera.project(item.end)),fill=tuple(round(v*255) for v in item.color),width=2)
        if self.palette.visibility:
            ids=Image.new('I',viewport);id_draw=ImageDraw.Draw(ids)
            provinces=self.prepared.source.provinces
            for i in sorted(self.prepared.query(camera.view(viewport)),key=lambda i:(provinces[i].land,i)):
                for ring in provinces[i].rings:
                    if len(ring)>=3:id_draw.polygon([camera.project(p) for p in ring],fill=i+1)
            states=np.array([0,*[self.palette.visibility[p.id] for p in provinces]],dtype='u1')[np.asarray(ids)]
            fog=np.zeros((h,w,4),dtype='u1');fog[states==0]=(8,15,24,255);fog[states==1]=(57,67,74,128)
            result=Image.alpha_composite(result,Image.fromarray(fog))
        if self.inspected is not None and self.palette.visibility.get(self.inspected,2)>0:
            province=next(p for p in self.prepared.source.provinces if p.id==self.inspected)
            highlight=Image.new('RGBA',viewport);hd=ImageDraw.Draw(highlight)
            for ring in province.rings:
                if len(ring)>=3:
                    points=[camera.project(point) for point in ring]
                    hd.polygon(points,fill=(255,214,82,33));hd.line([*points,points[0]],fill=(255,214,82,242),width=2)
            result=Image.alpha_composite(result,highlight)
        from .overlays import sprite,size
        from math import atan2,degrees
        for item in sorted(self.overlays,key=lambda o:(o.layer,o.id)):
            if item.kind=='connection':continue
            if self.palette.visibility.get(item.province,2)!=2:continue
            a=camera.project(item.point);b=camera.project(item.end)
            color=tuple(round(v*255) for v in item.color)
            if item.kind=='route':ImageDraw.Draw(result).line((a,b),fill=color,width=2);continue
            image=sprite(item);dimensions=size(item,image)
            scale=camera.zoom**.5 if item.kind in ('army','flag','selection') else 1.
            image=image.resize(tuple(max(1,round(v*scale)) for v in dimensions),Image.Resampling.LANCZOS)
            if not(item.kind=='army' and item.text):image=ImageChops.multiply(image,Image.new('RGBA',image.size,color))
            if item.kind=='arrow':image=image.rotate(-degrees(atan2(b[1]-a[1],b[0]-a[0])),expand=True);a=b
            result.alpha_composite(image,(round(a[0]+item.offset[0]*scale-image.width/2),round(a[1]+item.offset[1]*scale-image.height/2)))
        return result
    def close(self):pass

class CPUPresented(Presenter):
    def __init__(self,ctx,prepared,snapshot,background):
        super().__init__(ctx);self.cpu=CPUReference(prepared,snapshot,background);self.texture=None
    def update(self,changes):self.cpu.update(changes)
    def set_snapshot(self,snapshot):self.cpu.set_snapshot(snapshot)
    def draw(self,camera,viewport):
        image=self.cpu.image(camera,viewport)
        if self.texture is None or self.texture.size!=tuple(viewport):
            if self.texture:self.texture.release()
            self.texture=self.ctx.texture(viewport,4)
        self.texture.write(image.tobytes());self.ctx.screen.use();self.ctx.viewport=(0,0,*viewport)
        p=self.quad_program
        p['rect'].value=(0,0,*viewport);p['pan'].value=(0,0);p['zoom'].value=1.
        p['viewport'].value=viewport;p['flip_y'].value=0;p['image'].value=0
        self.texture.use(0);self.quad_vao.render()
    def close(self):
        if self.texture:self.texture.release()
        super().close()
