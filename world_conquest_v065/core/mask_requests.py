"""Opt-in, bounded CPU mask request audit. Never retains raster images."""
from collections import Counter
from hashlib import sha256
from threading import RLock,current_thread
from time import perf_counter

ACTIVE=None

class MaskRequestAudit:
    def __init__(self,source_limit=4096,request_limit=16384):
        self.source_limit=source_limit;self.request_limit=request_limit
        self.sources={};self.requests={};self.lock=RLock();self.dropped=0

    def begin(self,rings,bounds,zoom,region,requester):
        with self.lock:
            source=self.sources.get(id(rings))
            if source is None:
                if len(self.sources)>=self.source_limit:
                    self.dropped+=1;return None
                # Pin the source while auditing, preventing Python id reuse. Runtime
                # geometry is immutable. Hash once to recognize equivalent copies.
                source=(rings,sha256(repr(rings).encode('utf-8')).hexdigest())
                self.sources[id(rings)]=source
            key=(source[1],tuple(bounds),zoom,None if region is None else tuple(region))
            if key not in self.requests:
                if len(self.requests)>=self.request_limit:
                    self.dropped+=1;return None
                self.requests[key]=dict(calls=0,ms=0.,repeat_ms=0.,roles=Counter(),threads=Counter(),pixels=0,inflight=0)
            self.requests[key]['inflight']+=1
        return key,requester,current_thread().name,perf_counter()

    def finish(self,token,image):
        if token is None:return
        key,requester,thread,started=token;elapsed=(perf_counter()-started)*1000
        with self.lock:
            record=self.requests[key]
            if record['calls']:record['repeat_ms']+=elapsed
            record['inflight']-=1
            record['calls']+=1;record['ms']+=elapsed
            record['roles'][requester]+=1;record['threads'][thread]+=1
            record['pixels']=image.width*image.height

    def snapshot(self):
        with self.lock:
            records=list(self.requests.items())
            roles={};full_bases=set();regional_bases=set()
            for key,r in records:
                (full_bases if key[3] is None else regional_bases).add(key[:3])
                for role,count in r['roles'].items():roles[role]=roles.get(role,0)+count
            cross=[r for _,r in records if len(r['roles'])>1]
            repeated=[r for _,r in records if r['calls']>1]
            rows=sorted(records,key=lambda row:row[1]['repeat_ms'],reverse=True)[:20]
            return dict(sources=len(self.sources),unique_requests=len(records),
                calls=sum(r['calls'] for _,r in records),inflight=sum(r['inflight'] for _,r in records),dropped=self.dropped,roles=roles,
                duplicate_calls=sum(r['calls']-1 for r in repeated),
                repeated_build_ms=sum(r['repeat_ms'] for r in repeated),
                cross_role_unique=len(cross),cross_role_calls=sum(r['calls'] for r in cross),
                cross_role_mask_bytes=sum(r['pixels'] for r in cross),
                full_region_bases=len(full_bases & regional_bases),
                top_repeated=[dict(kind='full' if k[3] is None else 'region',bounds=k[1],zoom=k[2],region=k[3],**{name:(dict(value) if isinstance(value,Counter) else value) for name,value in r.items()}) for k,r in rows if r['calls']>1])
