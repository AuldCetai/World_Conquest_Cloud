"""Bounded lossless canonical border pixels, independent of Tk photo lifetime."""
from collections import OrderedDict
from time import perf_counter
import zlib

class BorderBitmaps:
    def __init__(self,limit=16*1024*1024,count=2048):
        self.limit=limit;self.count=count;self.entries=OrderedDict();self.bytes=0
        self.hits=0;self.misses=0;self.evictions=0;self.encode_ms=0.;self.decode_ms=0.
    def clear(self):
        self.entries.clear();self.bytes=0  # Keep cumulative diagnostic counters.
    def get(self,key):
        record=self.entries.pop(key,None)
        if record is None:self.misses+=1;return None
        from PIL import Image
        self.entries[key]=record;self.hits+=1;started=perf_counter()
        try:
            size,kind,payload,price=record
            return Image.new('RGBA',size,payload) if kind=='solid' else Image.frombytes('RGBA',size,zlib.decompress(payload))
        finally:self.decode_ms+=(perf_counter()-started)*1000
    def put(self,key,image):
        if self.limit<=0 or self.count<=0 or image.mode!='RGBA':return  # Preserve unsupported sampling modes unchanged.
        started=perf_counter()
        try:
            extrema=image.getextrema()
            if all(lo==hi for lo,hi in extrema):kind='solid';payload=tuple(lo for lo,hi in extrema);price=4
            else:kind='zlib';payload=zlib.compress(image.tobytes(),1);price=len(payload)
            old=self.entries.pop(key,None)
            if old:self.bytes-=old[3]
            if price>self.limit:return
            self.entries[key]=(image.size,kind,payload,price);self.bytes+=price
            while self.bytes>self.limit or len(self.entries)>self.count:
                _,old=self.entries.popitem(last=False);self.bytes-=old[3];self.evictions+=1
        finally:self.encode_ms+=(perf_counter()-started)*1000
