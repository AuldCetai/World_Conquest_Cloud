"""Bounded screen-space image chunks without resizing a full zoomed map."""
from math import ceil, floor


def chunk_keys(view, zoom, size=512):
    left, top, right, bottom = view
    return [(x,y) for y in range(floor(top*zoom/size),ceil(bottom*zoom/size))
            for x in range(floor(left*zoom/size),ceil(right*zoom/size))]


class BackgroundChunks:
    def __init__(self, size=512, limit=48, role="background", upload_size=128):
        self.role=role;self.upload_size=upload_size
        self.size=size;self.limit=limit;self.cache={};self.uploads=0;self.bytes=0
        self.active={};self.active_hits=0;self.empty_photo=None
        self.sample_calls=0;self.sample_ms=0.;self.split_ms=0.;self.upload_ms=0.;self.prepare_ms=0.
        self.border_source=None;self.zoom_photos=None;self.bitmaps=None
        if role=='border':
            from core.graphics_budget import BUDGET
            from core.zoom_photos import ZoomPhotos
            self.zoom_photos=ZoomPhotos(BUDGET.get('border_zoom_photo_mib',32)*1024*1024,BUDGET.get('border_zoom_chunk_limit',128))
            from core.border_bitmaps import BorderBitmaps
            self.bitmaps=BorderBitmaps(BUDGET.get('border_bitmap_mib',16)*1024*1024,BUDGET.get('border_bitmap_limit',2048))

    def prepare(self, image, zoom, view, photo_factory, logical_size=None, retain_frame=True, keys=None):
        from PIL import Image
        from time import perf_counter
        from core.image_uploads import upload_factory
        prepare_started=perf_counter()
        def upload(bitmap):
            started=perf_counter()
            try:return upload_factory(self.role,photo_factory)(bitmap)
            finally:self.upload_ms+=(perf_counter()-started)*1000
        if self.role=='border' and image is not self.border_source:
            from core.zoom_photos import ZoomPhotos
            self.zoom_photos=ZoomPhotos(self.zoom_photos.limit,self.zoom_photos.count)
            self.cache.clear()  # Active frame/source survive until successful publication.
            self.bitmaps.clear()
        logical_width,logical_height=logical_size or image.size
        width,height=round(logical_width*zoom),round(logical_height*zoom)
        sx,sy=width/image.width,height/image.height
        frame=[];active={};photo_keys=set()
        for x,y in (chunk_keys(view,zoom,self.size) if keys is None else sorted(set(keys),key=lambda p:(p[1],p[0]))):
            left,top=max(0,x*self.size),max(0,y*self.size)
            right,bottom=min(width,(x+1)*self.size),min(height,(y+1)*self.size)
            if right<=left or bottom<=top:continue
            key=(id(image),zoom,x,y)
            if self.role=='border':key=(*key,self.upload_size)
            if logical_size is not None:key=(*key,tuple(logical_size))
            if self.zoom_photos is not None:
                photo_context=(id(image),tuple(logical_size or image.size),self.size,self.upload_size)
                photo_key=self.zoom_photos.observe(photo_context,(x,y),0,zoom);photo_keys.add((x,y))
            entry=self.cache.pop(key,None)
            if entry is None and key in self.active:
                entry=self.active[key];self.active_hits+=1
            if entry is None and self.zoom_photos is not None:
                kept=self.zoom_photos.get(photo_key)
                if kept is not None:entry=kept[0]
            if entry is None:
                bitmap_key=(zoom,(left,top,right,bottom),(logical_width,logical_height),self.size)
                bitmap=self.bitmaps.get(bitmap_key) if self.bitmaps is not None else None
                if bitmap is None:
                    sample_started=perf_counter()
                    if hasattr(image,'sample_chunk'):
                        bitmap=image.sample_chunk(zoom,(left,top,right,bottom),(logical_width,logical_height))
                    else:
                        bitmap=image.resize((right-left,bottom-top),Image.Resampling.BILINEAR,
                                            box=(left/sx,top/sy,min(image.width,right/sx),min(image.height,bottom/sy)))
                    self.sample_ms+=(perf_counter()-sample_started)*1000;self.sample_calls+=1
                    if self.bitmaps is not None:self.bitmaps.put(bitmap_key,bitmap)
                split_started=perf_counter();upload_before=self.upload_ms
                origin=(left,top)
                if self.role=='border' and bitmap.mode=='RGBA':
                    tiles=[];price=0
                    # Preserve canonical geometry rasterization. Split only the
                    # finished bitmap: changing geometry chunk bounds changes
                    # antialiased line pixels on real coastal polygons.
                    for part_y in range(0,bitmap.height,self.upload_size):
                        for part_x in range(0,bitmap.width,self.upload_size):
                            part=bitmap.crop((part_x,part_y,min(bitmap.width,part_x+self.upload_size),min(bitmap.height,part_y+self.upload_size)))
                            bounds=part.getbbox();part_origin=(left+part_x,top+part_y)
                            if bounds is None:
                                if self.empty_photo is None:
                                    self.empty_photo=upload(Image.new('RGBA',(1,1)))
                                    self.uploads+=1
                                photo=self.empty_photo;cost=4
                            else:
                                part=part.crop(bounds);part_origin=(left+part_x+bounds[0],top+part_y+bounds[1])
                                photo=upload(part)
                                self.uploads+=1;cost=part.width*part.height*4
                            tiles.append((part_origin,photo));price+=cost
                    entry=(origin,tiles,price)
                else:
                    entry=(origin,upload(bitmap),bitmap.width*bitmap.height*4)
                    self.uploads+=1
                self.split_ms+=max(0.,(perf_counter()-split_started)*1000-(self.upload_ms-upload_before))
                if self.zoom_photos is not None and isinstance(entry[1],list):
                    photos=[photo for _,photo in entry[1] if photo is not self.empty_photo]
                    if photos:self.zoom_photos.put(photo_key,(entry,*photos))
            self.cache[key]=entry
            if self.role=='border' and isinstance(entry[1],list):frame.extend(entry[1])
            else:frame.append(entry[:2])
            active[key]=entry
        # Publish only complete foreground frames. Idle warming must never
        # replace the set of images still referenced by the active Canvas.
        if retain_frame:
            self.active=active
            if self.role=='border':self.border_source=image
        if self.zoom_photos is not None:
            self.zoom_photos.prune(photo_keys | {k[0] for k in self.zoom_photos.entries})
        for key in list(self.cache)[:-self.limit]:self.cache.pop(key)
        self.bytes=sum(entry[2] for entry in self.cache.values())
        self.prepare_ms+=(perf_counter()-prepare_started)*1000
        return frame
