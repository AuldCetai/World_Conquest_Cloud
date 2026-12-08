"""Use the renderer's noded boundary cache in the map editor too."""
import base64,hashlib,struct,zlib

def cached_segments(document):
    cache=document.geometry.get('render_borders');names=sorted(document.rows)
    if not cache:return None
    expected=hashlib.sha256('\n'.join(names).encode()).hexdigest()
    if cache.get('schema')!=1 or cache.get('ids_sha256')!=expected:return None
    segments={}
    for x,y,u,v,a,b in struct.iter_unpack('<6f',zlib.decompress(base64.b64decode(cache['data']))):
        members=tuple(names[int(i)] for i in (a,b) if i>=0)
        # The baked network already filters decorative micro-edges. Removing
        # short water junction pieces here reopens otherwise complete chains.
        if a==b or (x-u)**2+(y-v)**2<1e-14:continue
        if len(members)==1 and document.rows[members[0]][1] in ('Sea Zone','Ocean'):continue
        edge=tuple(sorted(((x,y),(u,v))));segments[edge]=members
    return segments
