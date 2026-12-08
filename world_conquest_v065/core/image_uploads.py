"""Observational main-thread photo upload costs; no images or factories retained."""
from time import perf_counter

STATS={}
ALPHA_PROFILE=False  # Diagnostic only; no pixel scans in ordinary play.

def upload_factory(role,factory):
    def upload(image,*args,**kwargs):
        coverage=None
        if ALPHA_PROFILE:
            scanning=perf_counter();pixels=image.width*image.height
            if 'A' in image.getbands():histogram=image.getchannel('A').histogram()
            elif image.mode=='P' and 'transparency' in image.info:histogram=image.convert('RGBA').getchannel('A').histogram()
            else:histogram=None
            zero=histogram[0] if histogram is not None else 0
            opaque=histogram[255] if histogram is not None else pixels
            coverage=dict(transparent_pixels=zero,translucent_pixels=pixels-zero-opaque,
                          opaque_pixels=opaque,alpha_analysis_ms=(perf_counter()-scanning)*1000)
        started=perf_counter()
        try:
            photo=factory(image,*args,**kwargs)
        except Exception:
            record=STATS.setdefault(role,{'calls':0,'pixels':0,'ms':0.,'failures':0,'max_pixels':0,'modes':{}})
            record['failures']+=1
            raise
        else:
            record=STATS.setdefault(role,{'calls':0,'pixels':0,'ms':0.,'failures':0,'max_pixels':0,'modes':{}})
            record['calls']+=1;record['pixels']+=image.width*image.height
            record['max_pixels']=max(record['max_pixels'],image.width*image.height)
            record['modes'][image.mode]=record['modes'].get(image.mode,0)+1
            if coverage is not None:
                for key,value in coverage.items():record[key]=record.get(key,0)+value
            return photo
        finally:
            STATS[role]['ms']+=(perf_counter()-started)*1000
    return upload

def snapshot():
    return {role:{**record,'modes':dict(record['modes'])} for role,record in STATS.items()}

def difference(before,after):
    return {role:{k:record.get(k,0)-before.get(role,{}).get(k,0) for k in ('calls','pixels','ms','failures','transparent_pixels','translucent_pixels','opaque_pixels','alpha_analysis_ms')}
            for role,record in after.items()}
