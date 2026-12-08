"""Bounded disk tiles sampled in global pixel coordinates; masters stay intact."""
from collections import OrderedDict
from hashlib import sha256
import json
from math import ceil,floor
from pathlib import Path


class PyramidSource:
    def __init__(self,folder,manifest,limit=8):
        self.folder=Path(folder);self.manifest=manifest
        self.size=tuple(manifest['native_size']);self.width,self.height=self.size
        self.mode='RGB';self.info={'wc_exclusions_baked':'1'}
        self.cache=OrderedDict();self.limit=limit;self.tile_reads=0

    def load(self):pass

    @property
    def decoded_bytes(self):return sum(im.width*im.height*3 for im in self.cache.values())

    def sample_chunk(self,zoom,bounds,logical_size):
        from PIL import Image
        # Exact baked levels; other fractional zooms retain native sampling quality.
        levels=self.manifest['levels'];key=str(float(zoom))
        if key not in levels:key=max(levels,key=float)
        level=levels[key];width,height=level['size'];size=self.manifest['tile_size']
        left,top,right,bottom=bounds;target=(round(logical_size[0]*zoom),round(logical_size[1]*zoom))
        sx,sy=target[0]/width,target[1]/height
        box=(left/sx,top/sy,right/sx,bottom/sy)
        pad=ceil(max(1/sx,1/sy))+2
        crop=(max(0,floor(box[0])-pad),max(0,floor(box[1])-pad),min(width,ceil(box[2])+pad),min(height,ceil(box[3])+pad))
        region=Image.new('RGB',(crop[2]-crop[0],crop[3]-crop[1]))
        for y in range(crop[1]//size,ceil(crop[3]/size)):
            for x in range(crop[0]//size,ceil(crop[2]/size)):
                tile_key=(key,x,y);tile=self.cache.pop(tile_key,None)
                if tile is None:
                    with Image.open(self.folder/key/f'{x}_{y}.png') as source:tile=source.convert('RGB')
                    self.tile_reads+=1
                self.cache[tile_key]=tile
                region.paste(tile,(x*size-crop[0],y*size-crop[1]))
        while len(self.cache)>self.limit:self.cache.popitem(last=False)
        return region.resize((right-left,bottom-top),Image.Resampling.BILINEAR,
            box=(box[0]-crop[0],box[1]-crop[1],box[2]-crop[0],box[3]-crop[1]))


def open_pyramid(path,logical_size,limit=8):
    path=Path(path);folder=path.parent/'tiles'/path.stem;manifest_path=folder/'manifest.json'
    if not manifest_path.is_file():return None
    manifest=json.loads(manifest_path.read_text())
    if tuple(manifest['logical_size'])!=tuple(logical_size):return None
    # A replaced/modded master cannot silently use stale derived tiles.
    if manifest['source_sha256']!=sha256(path.read_bytes()).hexdigest():return None
    return PyramidSource(folder,manifest,limit)


def build_pyramid(source,folder,logical_size,scales=(1.5,3.,4.5),tile_size=512):
    from PIL import Image
    source=Path(source);folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    Image.MAX_IMAGE_PIXELS=max(Image.MAX_IMAGE_PIXELS or 0,160_000_000)
    with Image.open(source) as master:
        master.load();manifest=dict(source_sha256=sha256(source.read_bytes()).hexdigest(),
            native_size=master.size,logical_size=logical_size,tile_size=tile_size,levels={})
        for scale in scales:
            key=str(float(scale));size=tuple(round(v*scale) for v in logical_size)
            image=master if size==master.size else master.resize(size,Image.Resampling.BILINEAR)
            directory=folder/key;directory.mkdir(exist_ok=True)
            for y in range(ceil(size[1]/tile_size)):
                for x in range(ceil(size[0]/tile_size)):
                    image.crop((x*tile_size,y*tile_size,min(size[0],(x+1)*tile_size),min(size[1],(y+1)*tile_size))).save(directory/f'{x}_{y}.png',compress_level=6)
            manifest['levels'][key]={'size':size}
            if image is not master:image.close()
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
