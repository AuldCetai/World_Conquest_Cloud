"""Six revision-safe CPU zoom caches; Tk images stay on the foreground thread."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import zlib
SCALES=(1.5,2.,2.5,3.,3.75,4.5)


def build(spec,zoom):
    from PIL import Image
    from core.province_raster_tiles import build_local_tiles
    return build_local_tiles(spec['mask'],spec['bounds'],zoom,*spec['colors'],lambda image:image.copy(),
                             Image.new('RGBA',(1,1)),rings=spec['rings'],relief=spec['relief'],upload=False)


def encode(result):
    return result[0],tuple((im.size,zlib.compress(im.tobytes(),1)) for im in result[1:])


def decode(record):
    from PIL import Image
    return record[0],*(Image.frombytes('RGBA',size,zlib.decompress(data)) for size,data in record[1])


class ZoomBitmaps:
    def __init__(self,limit=128*1024*1024):
        self.limit=limit;self.bytes=0;self.entries=OrderedDict();self.specs={};self.pending=OrderedDict()
        self.context=None;self.root=None;self.handle=None;self.pool=None;self.future=None
        self.hits=0;self.builds=0;self.invalidated=0;self.completed=0;self.oversized=0;self.errors=[]
    def register(self,context,province,revision,spec):
        if self.context!=context:
            self.context=context;self.specs.clear();self.pending.clear()
        prior=self.specs.get(province)
        if prior and prior[0]==revision:return
        self.specs[province]=(revision,spec)
        for key in list(self.entries):
            if key[0]==context and key[1]==province and key[3]!=revision:
                self.bytes-=self.price(self.entries.pop(key));self.invalidated+=1
        for key in list(self.pending):
            if key[1]==province:self.pending.pop(key)
        for zoom in SCALES:
            key=(context,province,zoom,revision)
            if key not in self.entries:self.pending[key]=spec
    def prune(self,known):
        self.specs={p:value for p,value in self.specs.items() if p in known}
        for key in list(self.pending):
            if key[1] not in known:self.pending.pop(key)
        for key in list(self.entries):
            if key[0]==self.context and key[1] not in known:self.bytes-=self.price(self.entries.pop(key))
    @staticmethod
    def price(record):return sum(len(data) for size,data in record[1])
    def valid(self,key):
        return self.context==key[0] and key[1] in self.specs and self.specs[key[1]][0]==key[3]
    def publish(self,key,record):
        if not self.valid(key):return False
        previous=self.entries.pop(key,None)
        if previous:self.bytes-=self.price(previous)
        price=self.price(record)
        if price>self.limit:return False
        self.entries[key]=record;self.bytes+=price
        while self.bytes>self.limit:
            _,old=self.entries.popitem(last=False);self.bytes-=self.price(old)
        return True
    def pixels(self,context,province,revision,zoom,spec):
        self.register(context,province,revision,spec)
        key=(context,province,zoom,revision);record=self.entries.pop(key,None)
        if record:
            self.entries[key]=record;self.hits+=1;return decode(record)
        result=build(spec,zoom);self.builds+=1
        self.publish(key,encode(result));self.pending.pop(key,None)
        return result
    def warm_one(self):
        """Synchronous CPU hook for independent tests/preparation, never calls Tk."""
        if not self.pending:return False
        key,spec=self.pending.popitem(last=False)
        if self.valid(key) and key not in self.entries:self.publish(key,encode(build(spec,key[2])))
        return True
    def prioritize(self,zoom):
        """Newest camera request first; keep one already-running CPU job bounded."""
        if zoom not in SCALES:return
        target=SCALES.index(zoom)
        self.pending=OrderedDict(sorted(self.pending.items(),key=lambda pair:abs(SCALES.index(pair[0][2])-target)))
    def start(self,root,zoom=None):
        self.prioritize(zoom)
        if self.root is None:self.root=root
        if self.handle is None and (self.pending or self.future):self.handle=self.root.after(32,self.poll)
    def poll(self):
        self.handle=None
        if self.future and self.future[1].done():
            key,future=self.future;self.future=None
            try:
                if self.publish(key,future.result()):self.completed+=1
            except Exception as error:self.errors.append(str(error));self.errors=self.errors[-5:]
        while self.future is None and self.pending:
            key,spec=self.pending.popitem(last=False)
            if not self.valid(key) or key in self.entries:continue
            a,b,c,d=spec['bounds']
            if (c-a)*(d-b)*key[2]**2>4_000_000:
                self.oversized+=1;continue  # Large provinces retain exact foreground fallback.
            if self.pool is None:self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='map-pixels')
            self.future=(key,self.pool.submit(lambda s=spec,z=key[2]:encode(build(s,z))))
        if self.pending or self.future:self.handle=self.root.after(32,self.poll)
