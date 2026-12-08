"""Revision-cached fog/TI chunks; base geography and simulation stay complete."""
from math import floor,ceil
from time import perf_counter
from .raster_chunks import chunk_keys


class FogChunks:
    def __init__(self,size=512,limit=48):
        self.size=size;self.limit=limit;self.geometry=None;self.cache={};self.entries={}
        self.source_masks={};self.bounds={};self.uploads=0;self.context=None;self.frame=None
        self.scaled_masks={};self.mask_bytes=0
        self.solid_photos={};self.entry_hits=0;self.solid_hits=0;self.retained_photos={}
        self.index_cache={};self.index_builds=0
        self.bitmaps={};self.bitmap_bytes=0;self.bitmap_limit=32*1024*1024;self.bitmap_entry_limit=4096
        self.bitmap_hits=0;self.bitmap_builds=0;self.bitmap_evictions=0
        self.bitmap_ms=0.;self.canvas_ms=0.;self.bitmap_calls=0
        self.profile_stages=False
        self.stage_ms=dict.fromkeys(('mask_ms','raster_ms','resample_ms','alpha_ms','composite_ms','compression_ms','decode_ms'),0.)
        self.region_builds=0;self.region_peak_pixels=0;self.upload_ms=0.;self.upload_pixels=0
        from core.zoom_photos import ZoomPhotos
        from core.graphics_budget import BUDGET
        self.zoom_photos=ZoomPhotos(BUDGET.get('fog_photo_mib',32)*1024*1024,BUDGET.get('fog_photo_limit',64))

    def reset(self):
        self.entries={};self.context=None;self.frame=None

    def prepare_geometry(self,geometry,masks=None):
        if geometry is not self.geometry:
            self.geometry=geometry;self.cache={};self.source_masks={};self.frame=None;self.retained_photos={}
            self.scaled_masks={}
            self.index_cache={}
            self.bitmaps={};self.bitmap_bytes=0
            from core.zoom_photos import ZoomPhotos
            self.zoom_photos=ZoomPhotos(self.zoom_photos.limit,self.zoom_photos.count)
            self.bounds={p:(floor(min(x for r in rings for x,y in r)),floor(min(y for r in rings for x,y in r)),ceil(max(x for r in rings for x,y in r))+2,ceil(max(y for r in rings for x,y in r))+2) for p,rings in geometry.items() if any(len(r)>=3 for r in rings)}
        if masks:self.source_masks.update(masks)

    def warm_scale(self,geometry,known,visible,zoom,masks=None,progress=None):
        """CPU-only startup preparation, using the same canonical bitmap keys."""
        self.prepare_geometry(geometry,masks)
        count=0
        for index,(key,provinces) in enumerate(self._index(zoom).items(),1):
            deps=tuple((p,'unknown' if p not in known else 'fog') for p in provinces if p not in visible)
            if not deps:continue
            signature=(id(geometry),zoom,key,deps)
            if signature not in self.bitmaps:self._bitmap(signature,deps,zoom,key);count+=1
            self._trim()
            if progress and index%16==0:progress()
        return count

    def refresh(self,canvas,geometry,known,visible,zoom,pan,view=None,photo_factory=None,masks=None,prefetch=False):
        from PIL import Image
        # view=None intentionally covers all map geometry, not only the camera.
        self.prepare_geometry(geometry,masks)
        if view is None:
            view=(min(b[0] for b in self.bounds.values()),min(b[1] for b in self.bounds.values()),max(b[2] for b in self.bounds.values()),max(b[3] for b in self.bounds.values())) if self.bounds else (0,0,0,0)
        keys=tuple(chunk_keys(view,zoom,self.size))
        revision=(id(geometry),zoom,keys,frozenset(known),frozenset(visible))
        if not prefetch and self.frame==revision and self.context==tuple(pan):return
        index=self._index(zoom)
        desired={};photo_provinces=set()
        for key in keys:
            left,top=key[0]*self.size,key[1]*self.size
            right,bottom=left+self.size,top+self.size
            dependencies=[]
            for p in index.get(key,()):
                if p in visible:continue
                dependencies.append((p,'unknown' if p not in known else 'fog'))
            dependencies=tuple(dependencies)
            if not dependencies:continue
            signature=(id(geometry),zoom,key,dependencies)
            photo_province=(key,dependencies);photo_provinces.add(photo_province)
            photo_key=self.zoom_photos.observe(id(geometry),photo_province,0,zoom)
            cached=self.cache.pop(signature,None)
            old=self.entries.get(key)
            retained=self.retained_photos.get(key)
            if cached is None and old and old[0]==signature:
                cached=(old[2],True);self.entry_hits+=1
            elif cached is None and retained and retained[0]==signature:
                cached=(retained[1],True);self.entry_hits+=1
            if cached is None:
                kept=self.zoom_photos.get(photo_key)
                if kept is not None:cached=(kept[1],True)
            if cached is None:
                bitmap=self._bitmap(signature,dependencies,zoom,key)
                # Empty bounding boxes (e.g. island gaps) need no Canvas item.
                if bitmap.getbbox() is None:
                    cached=(None,False)
                else:
                    extrema=bitmap.getextrema()
                    solid=tuple(lo for lo,hi in extrema) if all(lo==hi for lo,hi in extrema) else None
                    photo=self.solid_photos.pop(solid,None) if solid is not None else None
                    if photo is None:
                        from core.image_uploads import upload_factory
                        uploaded=perf_counter()
                        photo=upload_factory('fog',photo_factory)(bitmap)
                        self.upload_ms+=(perf_counter()-uploaded)*1000
                        self.upload_pixels+=bitmap.width*bitmap.height;self.uploads+=1
                    else:self.solid_hits+=1
                    if solid is not None:
                        self.solid_photos[solid]=photo
                        for old_solid in list(self.solid_photos)[:-8]:self.solid_photos.pop(old_solid)
                    cached=(photo,True)
                    if solid is None:self.zoom_photos.put(photo_key,(None,photo))
            self.cache[signature]=cached
            if cached[1]:desired[key]=(signature,cached[0],dependencies)
        self.zoom_photos.prune(photo_provinces | {k[0] for k in self.zoom_photos.entries})
        if prefetch:
            self._trim()
            return
        canvas_started=perf_counter()
        for key in self.entries.keys()-desired.keys():canvas.delete(self.entries[key][1])
        retained={}
        for key,(signature,photo,deps) in desired.items():
            old=self.entries.get(key)
            tags=('intelligence_chunk',f'intelligence_chunk_{key[0]}_{key[1]}')+(('terra_incognita',) if any(k=='unknown' for _,k in deps) else ())+(('fog_of_war',) if any(k=='fog' for _,k in deps) else ())
            if old and canvas.type(old[1])=='image':
                item=old[1]
                if old[0]!=signature:canvas.itemconfigure(item,image=photo,tags=tags)
                if self.context!=tuple(pan):canvas.coords(item,key[0]*self.size+pan[0],key[1]*self.size+pan[1])
            else:item=canvas.create_image(key[0]*self.size+pan[0],key[1]*self.size+pan[1],anchor='nw',image=photo,tags=tags)
            retained[key]=(signature,item,photo)
        self.canvas_ms+=(perf_counter()-canvas_started)*1000
        self.entries=retained;self.frame=revision;self.context=tuple(pan)
        self.retained_photos={key:(entry[0],entry[2]) for key,entry in retained.items()}
        self._trim()

    def _index(self,zoom):
        index=self.index_cache.pop(zoom,None)
        if index is None:
            index={}
            for p,b in self.bounds.items():
                a,c,d,e=(round(v*zoom) for v in b)
                for y in range(floor((c-1)/self.size),floor((e+1)/self.size)+1):
                    for x in range(floor((a-1)/self.size),floor((d+1)/self.size)+1):index.setdefault((x,y),[]).append(p)
            index={key:tuple(sorted(names)) for key,names in index.items()}
            self.index_builds+=1
        self.index_cache[zoom]=index
        for old in list(self.index_cache)[:-3]:self.index_cache.pop(old)
        return index

    def diagnostics(self):
        """Cumulative phase counters; Canvas timing excludes deferred Tk paint.

        Bitmap timing includes mask construction/compression or cached decode.
        Warm-up calls count too: take snapshots around the operation of interest.
        """
        return dict(bitmap_ms=self.bitmap_ms,canvas_ms=self.canvas_ms,
                    upload_ms=self.upload_ms,bitmap_calls=self.bitmap_calls,
                    bitmap_builds=self.bitmap_builds,bitmap_hits=self.bitmap_hits,
                    uploads=self.uploads,upload_pixels=self.upload_pixels,**self.stage_ms)

    def _bitmap(self,signature,dependencies,zoom,key):
        started=perf_counter();self.bitmap_calls+=1
        try:return self._build_bitmap(signature,dependencies,zoom,key)
        finally:self.bitmap_ms+=(perf_counter()-started)*1000

    def _build_bitmap(self,signature,dependencies,zoom,key):
        from PIL import Image
        import zlib
        geometry=self.geometry
        cached=self.bitmaps.pop(signature,None)
        if cached is not None:
            self.bitmaps[signature]=cached;self.bitmap_hits+=1
            started=perf_counter() if self.profile_stages else 0
            if cached[0]=='solid':image=Image.new('RGBA',(self.size,self.size),cached[1])
            else:image=Image.frombytes('RGBA',(self.size,self.size),zlib.decompress(cached[1]))
            if self.profile_stages:self.stage_ms['decode_ms']+=(perf_counter()-started)*1000
            return image
        left,top=key[0]*self.size,key[1]*self.size
        right,bottom=left+self.size,top+self.size
        bitmap=Image.new('RGBA',(self.size,self.size))
        for p,kind in dependencies:
            b=self.source_masks[p][1] if p in self.source_masks else self.bounds[p]
            origin=(round(b[0]*zoom),round(b[1]*zoom))
            width=max(1,round(b[2]*zoom)-origin[0]);height=max(1,round(b[3]*zoom)-origin[1])
            padding=1 if kind=='unknown' else 0
            local_left=max(left,origin[0]-padding);local_top=max(top,origin[1]-padding)
            local_right=min(right,origin[0]+width+padding);local_bottom=min(bottom,origin[1]+height+padding)
            if local_right<=local_left or local_bottom<=local_top:continue
            region=(local_left-1-origin[0],local_top-1-origin[1],local_right+1-origin[0],local_bottom+1-origin[1])
            started=perf_counter() if self.profile_stages else 0
            if width*height>262_144:
                from core.geometry_display import large_polygon_region
                alpha=large_polygon_region(geometry[p],b,zoom,region,timings=self.stage_ms if self.profile_stages else None,requester='fog')
                self.region_builds+=1;self.region_peak_pixels=max(self.region_peak_pixels,alpha.width*alpha.height)
            else:
                mask_key=(p,id(geometry),zoom,b)
                scaled=self.scaled_masks.pop(mask_key,None)
                if scaled is None:
                    from core.geometry_display import polygon_alpha
                    scaled=polygon_alpha(geometry[p],b,zoom,timings=self.stage_ms if self.profile_stages else None,requester='fog')
                self.scaled_masks[mask_key]=scaled
                alpha=scaled.crop(region).convert('L')
            if self.profile_stages:
                self.stage_ms['mask_ms']+=(perf_counter()-started)*1000
                started=perf_counter()
            if kind=='unknown':
                from core.fog_alpha import dilate3
                alpha=dilate3(alpha)
            else:alpha=alpha.point(lambda value:value*128//255)
            alpha=alpha.crop((1,1,local_right-local_left+1,local_bottom-local_top+1))
            if self.profile_stages:
                self.stage_ms['alpha_ms']+=(perf_counter()-started)*1000
                started=perf_counter()
            covered=alpha.getbbox()
            if covered is None:
                if self.profile_stages:self.stage_ms['composite_ms']+=(perf_counter()-started)*1000
                continue
            alpha=alpha.crop(covered)
            layer=Image.new('RGBA',alpha.size,'#080f18' if kind=='unknown' else '#39434a');layer.putalpha(alpha)
            bitmap.alpha_composite(layer,(local_left-left+covered[0],local_top-top+covered[1]))
            if self.profile_stages:self.stage_ms['composite_ms']+=(perf_counter()-started)*1000
        started=perf_counter() if self.profile_stages else 0
        extrema=bitmap.getextrema()
        if all(lo==hi for lo,hi in extrema):
            record=('solid',tuple(lo for lo,hi in extrema),4)
        else:
            payload=zlib.compress(bitmap.tobytes(),1)
            record=('zlib',payload,len(payload))
        self.bitmaps[signature]=record;self.bitmap_bytes+=record[2];self.bitmap_builds+=1
        while self.bitmap_bytes>self.bitmap_limit or len(self.bitmaps)>self.bitmap_entry_limit:
            old=self.bitmaps.pop(next(iter(self.bitmaps)))
            self.bitmap_bytes-=old[2];self.bitmap_evictions+=1
        if self.profile_stages:self.stage_ms['compression_ms']+=(perf_counter()-started)*1000
        return bitmap

    def warm_bitmap(self,known,visible,zoom,key):
        """CPU only: one tile, <=32 dependencies and500k estimated mask pixels."""
        if self.geometry is None:return False
        deps=tuple((p,'unknown' if p not in known else 'fog')
                   for p in self._index(zoom).get(key,()) if p not in visible)
        signature=(id(self.geometry),zoom,key,deps)
        if not deps or signature in self.bitmaps:return False
        pixels=0
        for p,kind in deps:
            b=self.source_masks[p][1] if p in self.source_masks else self.bounds[p]
            area=max(1,round(b[2]*zoom)-round(b[0]*zoom))*max(1,round(b[3]*zoom)-round(b[1]*zoom))
            pixels+=min(area,(self.size+2)**2)
        if len(deps)>32 or pixels>500000:return False
        self._bitmap(signature,deps,zoom,key);self._trim()
        return True

    def _trim(self):
        for key in list(self.cache)[:-self.limit]:self.cache.pop(key)
        self.mask_bytes=sum(((im.width+7)//8)*im.height if im.mode=="1" else im.width*im.height for im in self.scaled_masks.values())
        while self.mask_bytes>32*1024*1024 and len(self.scaled_masks)>1:
            old=self.scaled_masks.pop(next(iter(self.scaled_masks)))
            self.mask_bytes-=((old.width+7)//8)*old.height if old.mode=="1" else old.width*old.height

    def prefetch_chunk(self, known, visible, zoom, key, photo_factory):
        """Bound fog warm-up to32 dependencies and500k uncached mask pixels.

        No Canvas calls, context changes or publication of a painted frame.
        Keep large uncached sources in the foreground, even when regional
        rendering would fit: extending idle coverage needs separate validation.
        """
        if self.geometry is None or zoom not in self.index_cache:
            return False
        dependencies=[p for p in self.index_cache[zoom].get(key,()) if p not in visible]
        if len(dependencies)>32:
            return False
        pixels=0
        for p in dependencies:
            b=self.source_masks[p][1] if p in self.source_masks else self.bounds[p]
            width=max(1,round(b[2]*zoom)-round(b[0]*zoom));height=max(1,round(b[3]*zoom)-round(b[1]*zoom))
            if (p,id(self.geometry),zoom,b) not in self.scaled_masks:pixels+=width*height
        if pixels>500000:
            return False
        x,y=key;size=self.size
        view=(x*size/zoom,y*size/zoom,(x+1)*size/zoom,(y+1)*size/zoom)
        self.refresh(None,self.geometry,known,visible,zoom,(0,0),view,photo_factory,prefetch=True)
        return True
