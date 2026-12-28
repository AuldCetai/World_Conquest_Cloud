"""Rebind retained sailing samples to new sea IDs without changing their paths."""
import hashlib
import json
import struct
import numpy as np
import shapely as g


def rebind(path, water, mapping, regions):
    raw=path.read_bytes()
    assert raw[:8]==b'WCFLEET1'
    size=struct.unpack_from('<I',raw,8)[0]
    info=json.loads(raw[12:12+size]);payload=bytearray(raw[12+size:])
    assert hashlib.sha256(payload).hexdigest()==info['sha256']
    n=info['vertices'];ni=info['indices'];cols=info['columns'];rows=len(info['routes'])*2
    verts=np.frombuffer(payload,dtype='<f4',count=n*2).reshape(-1,2)
    colors=np.frombuffer(payload,dtype='<f4',count=n*4,offset=n*16).reshape(-1,4)
    tracks=np.frombuffer(payload,dtype='<f4',offset=n*32+ni*4).reshape(rows,cols,4)
    points=np.vstack([verts,tracks[:,:,:2].reshape(-1,2)])
    ids=list(water);tree=g.STRtree(list(water.values()))
    assigned=np.full(len(points),-1,dtype=np.int32)
    for start in range(0,len(points),20000):
        batch=g.points(points[start:start+20000])
        found=tree.query(batch,predicate='within')
        assigned[found[0]+start]=found[1]
        absent=np.where(assigned[start:start+len(batch)]<0)[0]
        if len(absent):assigned[start+absent]=tree.nearest(batch[absent])
    used=sorted(set(assigned));seas=['']+[ids[i] for i in used]
    width=max(256,2**int(np.ceil(np.log2(len(seas)))))
    assert width<=4096,'Sea sight palette exceeds minimum supported texture width'
    lookup={i:j+1 for j,i in enumerate(used)}
    index=np.array([lookup[int(i)] for i in assigned])
    old_movement=tracks[:,:,:3].copy()
    colors[:,1]=index[:n]/float(width-1)
    reef=np.modf(tracks[:,:,3])[0]
    tracks[:,:,3]=index[n:].reshape(rows,cols)+reef
    assert np.array_equal(old_movement,tracks[:,:,:3]),'Sailing geometry or timing changed'
    for route in info['routes']:
        for key in ('from','to'):route[key]=mapping.get(route[key],route[key])
    info.update(seas=seas,sea_divisor=width-1,regions=regions,sha256=hashlib.sha256(payload).hexdigest())
    header=json.dumps(info,separators=(',',':'),ensure_ascii=True).encode()
    path.write_bytes(b'WCFLEET1'+struct.pack('<I',len(header))+header+payload)
    from scenery_cache_manifest import refresh
    refresh(path.resolve().parents[3], ('merchant_shipping',))
    return {'routes':len(info['routes']),'sea_cells_used':len(seas)-1,'status_texture_bytes':width*2,'sailing_samples_unchanged':True}
