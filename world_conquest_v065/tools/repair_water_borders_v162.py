"""Globally noded water display borders; immutable authoritative land/water fills."""
import base64,json,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def water_partition(polygons,rows):
    from tools.australia_testing import geometry_tools
    P,_,_=geometry_tools()
    import shapely
    from shapely.strtree import STRtree
    from shapely.ops import polygonize
    from core.geometry_display import land_outline_segments
    names=sorted(p for p in polygons if rows[p][1] in ('Sea Zone','Ocean'))
    shapes=[shapely.union_all([shapely.set_precision(P(r).buffer(0),.001) for r in polygons[p]],grid_size=.001) for p in names]
    tree=STRtree(shapes);shapely.prepare(shapes)
    network=shapely.union_all([s.boundary for s in shapes],grid_size=.001)
    land=[P(r).buffer(0) for p,rings in polygons.items() if rows[p][1] not in ('Sea Zone','Ocean') for r in rings]
    land_tree=STRtree(land) if land else None
    outlines={p:[] for p in names};assigned=outside=healed=0
    for face in polygonize(network):
        point=face.representative_point();owners=[int(i) for i in tree.query(point) if shapes[int(i)].covers(point)]
        if not owners:
            nearest=int(tree.nearest(point))
            on_land=land_tree is not None and any(land[int(i)].covers(point) for i in land_tree.query(point))
            # Same bounded precision-gap policy as the established land network.
            # Never heal actual land or large real holes; this is display only.
            if not on_land and face.area<=.1 and point.distance(shapes[nearest])<=.005:
                owners=[nearest];healed+=1
            else:outside+=1;continue
        # Later sorted water IDs win actual GPU fill/ID ties. The display
        # partition must resolve overlaps with the same deterministic priority.
        owner=max(owners);outlines[names[owner]].extend([[list(p) for p in r.coords[:-1]] for r in (face.exterior,*face.interiors)]);assigned+=1
    territories={p:(float(rows[p][2]),float(rows[p][3]),rows[p][1]) for p in names}
    edges=land_outline_segments(outlines,territories,include_water=True)
    lookup={p:i for i,p in enumerate(sorted(rows))};result=[];micro=0;pairs={}
    from itertools import combinations
    for (a,b),members in edges.items():
        for left,right in combinations(sorted(members),2):pairs.setdefault((left,right),[]).append((a,b))
    # Join atomic same-owner chains before suppressing tiny edges. Dropping
    # every tiny atom separately can erase a visible run of many short pieces.
    from shapely.geometry import MultiLineString
    from shapely.ops import linemerge
    atomic=sum(len(v) for v in pairs.values())
    for (left,right),segments in sorted(pairs.items()):
        joined=linemerge(MultiLineString(segments)).simplify(.001,preserve_topology=True)
        lines=[joined] if joined.geom_type=='LineString' else list(joined.geoms)
        for line in lines:
            coords=list(line.coords)
            for a,b in zip(coords,coords[1:]):
                # Never punch a hole in a joined water chain by deleting its
                # short terminal/junction edge. Suppress only coincident points.
                if (a[0]-b[0])**2+(a[1]-b[1])**2<1e-14:micro+=1;continue
                result.append((*a,*b,lookup[left],lookup[right]))
    return result,dict(assigned_faces=assigned,outside_water_faces=outside,healed_precision_faces=healed,atomic_water_edges=atomic,water_pairs=len(result),suppressed_micro_edges=micro,display_simplification_tolerance=.001,source_fill_unchanged=True,overlap_priority='same as sorted GPU water fill order')

def main():
    import numpy as np
    from core.map_editor_document import MapDocument
    from tools.water_cleanup_v162 import MAPS
    reports={}
    for m in MAPS:
        d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');payload=d.geometry;cache=payload['render_borders'];rows=np.frombuffer(zlib.decompress(base64.b64decode(cache['data'])),dtype='<f4').reshape(-1,6)
        names=sorted(d.rows);land=np.array([d.rows[p][1] not in ('Sea Zone','Ocean') for p in names]);keep=land[rows[:,4].astype('i4')]
        shared=rows[:,5]>=0;keep[shared] |= land[rows[shared,5].astype('i4')]
        water,report=water_partition(payload['polygons'],d.rows);result=np.concatenate([rows[keep],np.asarray(water,dtype='<f4').reshape(-1,6)])
        cache.update(count=len(result),data=base64.b64encode(zlib.compress(result.astype('<f4').tobytes(),9)).decode('ascii'))
        report.update(input_water_instances=int((~keep).sum()),new_water_instances=len(water),land_border_rows_exact=True)
        payload['water_border_repair_v162']=report;d.path.with_name('province_polygons.json').write_text(json.dumps(payload,separators=(',',':')),encoding='utf-8');reports[m]=report;print(m,report,flush=True)
    (ROOT/'validation_current/water_border_repair_v162.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
if __name__=='__main__':main()
