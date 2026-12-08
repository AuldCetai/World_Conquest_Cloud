"""GUI-thread province photos retained across adjacent zooms, with hard budgets."""
from collections import OrderedDict
from core.zoom_bitmaps import SCALES

class ZoomPhotos:
    def __init__(self,limit=32*1024*1024,count=384):
        self.limit=limit;self.count=count;self.bytes=0;self.entries=OrderedDict()
        self.context=None;self.zoom=None;self.revisions={};self.protected=set()
        self.hits=0;self.misses=0;self.evictions=0;self.invalidated=0
    def remove(self,key):
        record=self.entries.pop(key,None)
        if record:self.bytes-=record[1]
        self.protected.discard(key)
    def observe(self,context,province,revision,zoom):
        if context!=self.context:
            self.entries.clear();self.bytes=0;self.revisions.clear();self.protected.clear()
            self.context=context;self.zoom=None
        if zoom!=self.zoom:
            index=SCALES.index(zoom) if zoom in SCALES else -1
            allowed=set(SCALES[max(0,index-1):index+2]) if index>=0 else {zoom}
            for key in list(self.entries):
                if key[1] not in allowed:self.remove(key);self.evictions+=1
            self.zoom=zoom
            # Do not let early cold provinces evict later warm provinces in this pass.
            self.protected={key for key in self.entries if key[1]==zoom}
            reserved=0;count=0
            for key,(_,price) in reversed(self.entries.items()):
                if key[1]!=zoom and count<self.count//2 and reserved+price<=self.limit//2:
                    self.protected.add(key);reserved+=price;count+=1
        if province in self.revisions and self.revisions[province]!=revision:
            for key in list(self.entries):
                if key[0]==province:self.remove(key);self.invalidated+=1
        self.revisions[province]=revision
        return (province,zoom,revision)
    def get(self,key):
        record=self.entries.pop(key,None)
        if record:
            self.entries[key]=record;self.protected.discard(key);self.hits+=1
            return record[0]
        self.misses+=1
    def put(self,key,result):
        def size(photo):
            w=getattr(photo,'width',1);h=getattr(photo,'height',1)
            return (w() if callable(w) else w)*(h() if callable(h) else h)*4
        price=sum(size(photo) for photo in result[1:])
        if price>self.limit:return
        self.remove(key);self.entries[key]=(result,price);self.bytes+=price
        while self.bytes>self.limit or len(self.entries)>self.count:
            victim=next((k for k in self.entries if k not in self.protected and k[1]!=self.zoom),None)
            if victim is None:victim=next((k for k in self.entries if k not in self.protected),None)
            if victim is None:victim=key
            self.remove(victim);self.evictions+=1
    def prune(self,known):
        for key in list(self.entries):
            if key[0] not in known:self.remove(key)
        self.revisions={p:r for p,r in self.revisions.items() if p in known}
