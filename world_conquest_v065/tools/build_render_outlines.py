"""Offline display outlines: dissolve fill cuts on a 0.001-unit precision grid.

Authoritative fill/picking rings are never edited. No Shapely runtime dependency.
"""
import json,sys,base64,zlib,hashlib,gc
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def outline_rings(rings):
    from tools.australia_testing import geometry_tools,parts
    Polygon,_,union=geometry_tools()
    from shapely import set_precision
    shape=union([set_precision(Polygon(r).buffer(0),.001) for r in rings if len(r)>=3])
    result=[]
    for polygon in parts(shape):
        result.append([list(p) for p in polygon.exterior.coords[:-1]])
        result.extend([list(p) for p in ring.coords[:-1]] for ring in polygon.interiors if Polygon(ring).area>=.001)
    return result

def land_partition(polygons,rows):
    """Node the complete land network together, including every T junction.

    Independent per-province rounding cannot align a long original edge with
    several subdivided edges. A single planar network gives both sides the same
    atomic edges. Only display borders use these faces; fills remain untouched.
    """
    from tools.australia_testing import geometry_tools
    Polygon,_,union=geometry_tools()
    import shapely
    from shapely.ops import polygonize
    from shapely.strtree import STRtree
    names=sorted(p for p in polygons if rows[p][1] not in ('Sea Zone','Ocean'))
    shapes=[union([Polygon(r).buffer(0) for r in polygons[p] if len(r)>=3]) for p in names]
    tree=STRtree(shapes)
    network=shapely.union_all([s.boundary for s in shapes],grid_size=.001)
    outlines={p:[] for p in names};assigned=healed=unassigned=0
    for face in polygonize(network):
        point=face.representative_point()
        candidates=[int(i) for i in tree.query(point) if shapes[int(i)].covers(point)]
        if candidates:
            owner=max(candidates,key=lambda i:(face.intersection(shapes[i]).area,-i))
        else:
            owner=int(tree.nearest(point))
            # Heal only precision-scale enclosed gaps, never lakes or sea areas.
            if point.distance(shapes[owner])>.005 or face.area>.1:
                unassigned+=1;continue
            healed+=1
        rings=[face.exterior,*face.interiors]
        outlines[names[owner]].extend([[list(p) for p in ring.coords[:-1]] for ring in rings])
        assigned+=1
    if any(not outlines[p] for p in names):raise ValueError('Planar borders lost a land province')
    return outlines,dict(assigned_faces=assigned,precision_gap_faces=healed,unassigned_faces=unassigned)

def build(map_id):
    path=ROOT/'maps'/map_id/'province_polygons.json';payload=json.loads(path.read_text(encoding='utf-8'))
    from core.map_data import read_map_records
    from renderer_next.contracts import Province,MapGeometry
    from renderer_next.geometry import prepare
    width,height,records=read_map_records(path.with_name('wc_world_map.txt'));rows={r[0]:r for r in records}
    outlines,partition=land_partition(payload['polygons'],rows)
    outlines.update({p:outline_rings(rings) for p,rings in payload['polygons'].items() if rows[p][1] in ('Sea Zone','Ocean')})
    provinces=tuple(Province(p,rows[p][1],payload['polygons'][p],(rows[p][2],rows[p][3]),outlines[p] or payload['polygons'][p]) for p in sorted(rows))
    prepared=prepare(MapGeometry(map_id,(width,height),'authoring',provinces))
    # Water must be globally noded, too. Independent per-cell outlines can
    # round a T-junction differently and silently lose single-owner stretches.
    from tools.repair_water_borders_v162 import water_partition
    import numpy as np
    names=sorted(rows);land=np.array([rows[p][1] not in ('Sea Zone','Ocean') for p in names])
    borders=prepared.borders;keep=land[borders[:,4].astype('i4')].copy()
    shared=borders[:,5]>=0
    keep[shared] |= land[borders[shared,5].astype('i4')]
    water,water_report=water_partition(payload['polygons'],rows)
    borders=np.concatenate([borders[keep],np.asarray(water,dtype='<f4').reshape(-1,6)])
    data=borders.astype('<f4',copy=False).tobytes()
    payload['render_borders']=dict(schema=1,ids_sha256=hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest(),count=len(borders),suppressed_micro_edges=prepared.stats['suppressed_micro_edges'],data=base64.b64encode(zlib.compress(data,9)).decode('ascii'))
    payload.pop('render_outlines',None)
    payload['render_outline_precision']=.001
    path.write_text(json.dumps(payload,separators=(',',':')),encoding='utf-8')
    report=dict(map=map_id,filled_parts=sum(len(r) for r in payload['polygons'].values()),outline_rings=sum(len(r) for r in outlines.values()),polygons_unchanged=True,border_bytes=len(data),compressed_bytes=len(payload['render_borders']['data']),partition=partition,water_partition=water_report,coast_strokes=int((borders[:,5]<0).sum()))
    del prepared,provinces,outlines,payload;gc.collect();return report

if __name__=='__main__':
    from renderer_next.source import MAINTAINED
    maps=sys.argv[1:] or list(MAINTAINED)
    report=[build(m) for m in maps]
    (ROOT/'validation_current/render_outlines_v155.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
