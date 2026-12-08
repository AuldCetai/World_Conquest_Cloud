"""Compact positive fill parts without changing water shores or cached borders.

Cut holes open with bounded, progress-checked splits. Earcut handles only fragile
remainders, rather than serializing every ocean triangle as a separate polygon.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def encode_compact(shape,depth=0):
    from tools.australia_testing import geometry_tools,parts
    from tools.round_merged_corners_v158 import encode
    P,_,U=geometry_tools()
    from shapely.geometry import LineString
    from shapely.ops import split
    result=[]
    for p in parts(shape):
        if not p.interiors:result.append([list(v) for v in p.exterior.coords[:-1]]);continue
        if depth>=12:result.extend(encode(p));continue
        hole=max(p.interiors,key=lambda r:P(r).area);point=P(hole).representative_point();a,b,c,d=p.bounds;children=None
        for vertical in (c-a>=d-b,c-a<d-b):
            line=LineString([(point.x,b-1),(point.x,d+1)] if vertical else [(a-1,point.y),(c+1,point.y)])
            try:
                pieces=parts(split(p,line))
                if len(pieces)>1 and sum(len(q.interiors) for q in pieces)<len(p.interiors) and abs(sum(q.area for q in pieces)-p.area)<1e-6:children=pieces;break
            except Exception:continue
        if children is None:result.extend(encode(p))
        else:
            for child in children:result.extend(encode_compact(child,depth+1))
    return result

def process(map_id):
    from tools.australia_testing import geometry_tools
    P,_,U=geometry_tools()
    from core.map_data import read_map_records
    path=ROOT/f'maps/{map_id}/province_polygons.json';g=json.loads(path.read_text());_,_,rows=read_map_records(path.with_name('wc_world_map.txt'));kinds={r[0]:r[1] for r in rows};oldparts=sum(len(r) for r in g['polygons'].values());before_cache=g.get('render_borders');oldbytes=path.stat().st_size
    changed=0
    for p,rs in g['polygons'].items():
        if kinds[p] not in ('Sea Zone','Ocean') or len(rs)<8:continue
        s=U([P(r).buffer(0) for r in rs]);encoded=encode_compact(s)
        if len(encoded)>=len(rs):continue
        area=sum(abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(r,r[1:]+r[:1])))/2 for r in encoded)
        assert abs(area-s.area)<1e-5,(map_id,p,area,s.area)
        g['polygons'][p]=encoded;changed+=1
    assert g.get('render_borders')==before_cache
    g['water_fill_compaction_v160']=dict(cached_borders_retained=True,changed=changed)
    path.write_text(json.dumps(g,separators=(',',':')),encoding='utf-8');report=dict(map=map_id,changed=changed,parts_before=oldparts,parts_after=sum(len(r) for r in g['polygons'].values()),bytes_before=oldbytes,bytes_after=path.stat().st_size,cached_borders_retained=True)
    (ROOT/f'validation_current/water_compaction_v160_{map_id}.json').write_text(json.dumps(report,indent=2));print(report,flush=True)

if __name__=='__main__':
    for m in sys.argv[1:] or ('world_1400','world_1401_1350','japan_1400','north_america'):process(m)
