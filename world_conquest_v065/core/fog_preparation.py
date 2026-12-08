"""Cancellable, bounded CPU-only speculative fog tile preparation."""
from time import perf_counter
from core.camera_frame import IdlePrefetch
from core.raster_chunks import chunk_keys

class _DeferredRoot:
    """Let the requested frame paint before the first speculative job."""
    def __init__(self,root):self.root=root
    def after_idle(self,callback):return self.root.after(32,callback)
    def after(self,delay,callback):return self.root.after(delay,callback)
    def after_cancel(self,handle):return self.root.after_cancel(handle)

class FogPreparation:
    def __init__(self,root,on_error=None):
        self.scheduler=IdlePrefetch(_DeferredRoot(root),on_error)
        self.completed=0;self.skipped=0;self.total_ms=0.;self.max_ms=0.
        self.last_zoom=None

    def cancel(self):
        self.scheduler.cancel()

    def schedule(self,fog,known,visible,zoom,levels,view,valid):
        direction=-1 if self.last_zoom is not None and zoom<self.last_zoom else 1
        self.last_zoom=zoom
        targets=sorted((v for v in levels if v!=zoom),key=lambda v:(abs(v-zoom),0 if (v-zoom)*direction>0 else 1))
        if not targets:self.cancel();return
        target=targets[0];known=frozenset(known);visible=frozenset(visible)
        geometry=fog.geometry
        keys=list(chunk_keys(view,target,fog.size))
        cx=(view[0]+view[2])*target/2/fog.size;cy=(view[1]+view[3])*target/2/fog.size
        keys.sort(key=lambda key:((key[0]+.5-cx)**2+(key[1]+.5-cy)**2,key))
        def warm(key):
            if fog.geometry is not geometry or not valid():self.skipped+=1;return
            started=perf_counter()
            try:
                if fog.warm_bitmap(known,visible,target,key):self.completed+=1
                else:self.skipped+=1
            finally:
                elapsed=(perf_counter()-started)*1000
                self.total_ms+=elapsed;self.max_ms=max(self.max_ms,elapsed)
        self.scheduler.schedule([lambda key=key:warm(key) for key in keys[:4]])
