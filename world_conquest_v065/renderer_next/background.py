"""Existing baked background tiles, bounded decoded working set, no master resize."""
from collections import OrderedDict
from hashlib import sha256
import json
from math import ceil, floor
from pathlib import Path
from PIL import Image

class Background:
    def __init__(self, source, logical_size, limit=8):
        self.source = Path(source); self.size = logical_size; self.limit = limit
        self.folder = self.source.parent/'tiles'/self.source.stem
        self.manifest = json.loads((self.folder/'manifest.json').read_text())
        if tuple(self.manifest['logical_size']) != tuple(logical_size): raise ValueError('Background dimensions differ')
        if sha256(self.source.read_bytes()).hexdigest() != self.manifest['source_sha256']:
            raise ValueError('Baked background is stale; regenerate its tiles before previewing')
        self.cache = OrderedDict(); self.reads = 0
    def tiles(self, camera, viewport):
        levels = self.manifest['levels']; zoom = camera.zoom
        higher = [k for k in levels if float(k) >= zoom]
        key = min(higher, key=float) if higher else max(levels, key=float)
        w,h = levels[key]['size']; size = self.manifest['tile_size']
        sx,sy = w/self.size[0],h/self.size[1]; a,b,c,d = camera.view(viewport)
        for y in range(max(0,floor(b*sy/size)), min(ceil(h/size),ceil(d*sy/size))):
            for x in range(max(0,floor(a*sx/size)), min(ceil(w/size),ceil(c*sx/size))):
                right,bottom = min((x+1)*size,w),min((y+1)*size,h)
                yield (key,x,y), (x*size/sx,y*size/sy,right/sx,bottom/sy)
    def image(self, key):
        result = self.cache.pop(key,None)
        if result is None:
            level,x,y = key
            with Image.open(self.folder/level/f'{x}_{y}.png') as image: result = image.convert('RGBA')
            self.reads += 1
        self.cache[key] = result
        while len(self.cache) > self.limit: self.cache.popitem(last=False)
        return result
    @property
    def decoded_bytes(self): return sum(im.width*im.height*4 for im in self.cache.values())
