"""Independently addressable province raster tiles, derived from existing masks."""


def clipped_tile(image, mask, bounds, zoom):
    """Return a transparent crop and its exact screen-space origin."""
    from PIL import Image, ImageChops
    left, top, right, bottom = bounds
    target = tuple(round(value * zoom) for value in bounds)
    size = (max(1, target[2] - target[0]), max(1, target[3] - target[1]))
    tile = image.crop(bounds).convert('RGBA')
    tile.putalpha(ImageChops.multiply(tile.getchannel('A'), mask.convert('L')))
    # Filter only the derived display tile; original masks and geometry stay intact.
    if tile.size != size:
        tile = tile.resize(size, Image.Resampling.LANCZOS)
    return tile, target[:2]


class ProvinceTileCache:
    def __init__(self):
        from core.zoom_bitmaps import ZoomBitmaps
        self.cpu=ZoomBitmaps()
        from core.zoom_photos import ZoomPhotos
        self.zoom_photos=ZoomPhotos()
        self.context = None
        self.entries = {}
        self._empty_photo = None
        self.hits = self.misses = 0
        self.mask_cache={};self.mask_bytes=0
        self.photo_sizes={};self.photo_bytes=0
        from core.graphics_budget import BUDGET
        self.budget=BUDGET
        self.cpu.limit=BUDGET.get("zoom_bitmap_mib",128)*1024*1024
        self.zoom_photos.limit=BUDGET.get("zoom_photo_mib",32)*1024*1024
        self.zoom_photos.count=BUDGET.get("zoom_photo_limit",384)

    def local(self,context,province,revision,mask,bounds,zoom,fill,occupation,factory,rings=None,relief=None):
        from core.image_uploads import upload_factory
        spec=dict(mask=mask,bounds=bounds,colors=(fill,occupation),rings=rings,relief=relief)
        self.cpu.register(context,province,revision,spec)
        key=self.zoom_photos.observe(context,province,revision,zoom)
        previous=self.zoom_photos.get(key)
        if previous is not None:return previous
        origin,first,second=self.cpu.pixels(context,province,revision,zoom,spec)
        result=(origin,self.empty_photo(factory) if fill is None else upload_factory('province',factory)(first),
                self.empty_photo(factory) if occupation is None else upload_factory('occupation',factory)(second))
        if fill is not None or occupation is not None:self.zoom_photos.put(key,result)
        return result

    def display_mask(self,rings,bounds,zoom):
        from core.geometry_display import polygon_alpha
        key=(id(rings),tuple(bounds),zoom)
        mask=self.mask_cache.pop(key,None)
        if mask is None:
            mask=polygon_alpha(rings,bounds,zoom,requester='province');self.mask_bytes+=mask.width*mask.height
        self.mask_cache[key]=mask
        while self.mask_bytes>self.budget["province_mask_mib"]*1024*1024 and len(self.mask_cache)>1:
            old=self.mask_cache.pop(next(iter(self.mask_cache)))
            self.mask_bytes-=old.width*old.height
        return mask

    def empty_photo(self, photo_factory):
        # Empty occupations need independent Canvas IDs, not duplicate bitmaps.
        if self._empty_photo is None:
            from PIL import Image
            from core.image_uploads import upload_factory
            self._empty_photo = upload_factory("transparent",photo_factory)(Image.new('RGBA', (1, 1)))
        return self._empty_photo

    def get(self, context, province, revision, build):
        if self.context != context:
            self.context = context
            self.entries.clear()
            self.mask_cache.clear();self.mask_bytes=0
            self.photo_sizes.clear();self.photo_bytes=0
        previous = self.entries.pop(province,None)
        if previous is None or previous[0] != revision:
            self.misses += 1
            try:result = build()
            except Exception:
                if previous is not None:self.entries[province]=previous
                raise
            def size(photo):
                w=getattr(photo,"width",1);h=getattr(photo,"height",1)
                return (w() if callable(w) else w)*(h() if callable(h) else h)*4
            price=sum(size(photo) for photo in result[1:])
            self.photo_bytes+=price-self.photo_sizes.get(province,0);self.photo_sizes[province]=price
            self.entries[province] = (revision, result)
        else:
            self.hits += 1;self.entries[province]=previous
        result=self.entries[province][1]
        while len(self.entries)>1 and (len(self.entries)>self.budget["province_photo_limit"] or self.photo_bytes>self.budget["province_photo_mib"]*1024*1024):
            key=next(iter(self.entries));self.entries.pop(key);self.photo_bytes-=self.photo_sizes.pop(key,0)
        return result


def prepare_tiles(package, overlay, zoom, context, owners, controllers, cache, photo_factory, colors=None, provinces=None, retained=None):
    """Retain one active-zoom revision per province; keep Tk image references alive."""
    result = {}
    for province, (mask, bounds) in package['masks'].items():
        if provinces is not None and province not in provinces:
            continue
        if retained and province in retained:
            result[province]=retained[province];cache.hits+=1
            continue
        revision = (owners.get(province), controllers.get(province), colors.get(province) if colors is not None else None)
        def build(mask=mask, bounds=bounds, province=province):
            if colors is not None:
                fill_color, occupation_color = colors[province]
                return cache.local(context,province,revision,mask,bounds,zoom,fill_color,occupation_color,
                                   photo_factory,package.get('rings',{}).get(province),package.get('relief'))
            fill, origin = clipped_tile(package['fills'], mask, bounds, zoom)
            if controllers.get(province) == owners.get(province):
                occupation_photo = cache.empty_photo(photo_factory)
            else:
                occupation, _ = clipped_tile(overlay, mask, bounds, zoom)
                from core.image_uploads import upload_factory
                occupation_photo = upload_factory("occupation",photo_factory)(occupation)
            from core.image_uploads import upload_factory
            return origin, upload_factory("province",photo_factory)(fill), occupation_photo
        result[province] = cache.get((context, zoom), province, revision, build)
    if colors is not None:
        cache.cpu.prune(set(result))
        cache.zoom_photos.prune(set(result))
    return result


def draw_tiles(canvas, registry, tiles, borders, border_origin=(0,0), retained=None):
    """Create province-owned fill/occupation items before the shared border layer."""
    anchors = []
    next_fill=None
    for province in (reversed(sorted(tiles)) if retained else sorted(tiles)):
        if retained and province in retained.tiles:
            next_fill=retained.roles[province]['fill'][0]
            continue
        created=[]
        origin, fill, occupation = tiles[province]
        for role, photo in (('fill', fill), ('occupation', occupation)):
            item = canvas.create_image(*origin, image=photo, anchor='nw',
                tags=('province_raster', f'province_{province}', f'province_{role}_{province}'))
            registry.record(province, role, item)
            anchors.append((item, origin));created.append(item)
        if retained and next_fill:
            for item in created:canvas.tag_lower(item,next_fill)
        next_fill=created[0]
    if not retained:
        # Preserve the existing public creation order for the ordinary full path.
        pass
    border_tiles = borders if isinstance(borders, list) else [(border_origin, borders)]
    if retained and getattr(retained,'border_ids',None):return anchors
    for origin, photo in border_tiles:
        tags = ('province_raster_borders', f'province_border_chunk_{origin[0]}_{origin[1]}') if isinstance(borders, list) else ('province_raster_borders',)
        item = canvas.create_image(*origin, image=photo, anchor='nw', tags=tags)
        anchors.append((item, origin))
    return anchors


def build_local_tiles(mask, bounds, zoom, fill_color, occupation_color, photo_factory, empty_photo=None,rings=None,display_mask=None,relief=None,upload=True):
    """Build just one province without repainting whole-world PIL packages."""
    from PIL import Image, ImageDraw, ImageColor, ImageChops
    left, top, right, bottom = bounds
    if empty_photo is not None and fill_color is None and occupation_color is None:
        return (round(left*zoom),round(top*zoom)),empty_photo,empty_photo
    size = (right - left, bottom - top)
    fill = Image.new('RGBA', size, fill_color or (0, 0, 0, 0))
    if relief is not None and fill_color is not None:
        fill=Image.alpha_composite(fill,relief.crop(bounds))
    occupation = Image.new('RGBA', size)
    if occupation_color is not None:
        try:
            rgb = ImageColor.getrgb(occupation_color)
        except ValueError:
            rgb = (220, 220, 220)
        draw = ImageDraw.Draw(occupation)
        for offset in range(-size[1], size[0], 11):
            draw.line((offset, 0, offset + size[1], size[1]), fill=(*rgb, 220), width=3)
    origin = (round(left * zoom), round(top * zoom))
    target_size = (max(1, round(right * zoom) - origin[0]),
                   max(1, round(bottom * zoom) - origin[1]))
    photos = []
    for index, image in enumerate((fill, occupation)):
        if index == 1 and occupation_color is None and empty_photo is not None:
            photos.append(empty_photo)
            continue
        if rings is None:image.putalpha(ImageChops.multiply(image.getchannel('A'), mask.convert('L')))
        if image.size != target_size:
            image = image.resize(target_size, Image.Resampling.LANCZOS)
        if rings is not None:
            from core.geometry_display import polygon_alpha
            if display_mask is None:display_mask=polygon_alpha(rings,bounds,zoom,requester='province')
            image.putalpha(ImageChops.multiply(image.getchannel('A'),display_mask))
        from core.image_uploads import upload_factory
        photos.append(upload_factory("province" if index==0 else "occupation",photo_factory)(image) if upload else photo_factory(image))
    return origin, *photos
