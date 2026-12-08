"""Round degree-two right-angle turns by transferring the same patch to a neighbour.
Country fronts, coasts, junctions, charts and corridors remain fixed. No gaps,
territory loss or runtime geometry dependencies are introduced.
"""
import base64,hashlib,json,math,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def encode(shape):
    import numpy as np,mapbox_earcut as earcut
    from tools.australia_testing import parts
    result=[]
    for p in parts(shape):
        if not p.interiors:result.append([list(v) for v in p.exterior.coords[:-1]]);continue
        contours=[p.exterior,*p.interiors];points=[v for r in contours for v in r.coords[:-1]];ends=np.cumsum([len(r.coords)-1 for r in contours],dtype='uint32')
        indices=earcut.triangulate_float64(np.asarray(points,dtype='f8'),ends).reshape(-1,3)
        result.extend([[list(points[int(i)]) for i in tri] for tri in indices])
    return result

def cut_patch(a,b,c,radius):
    from shapely.geometry import Polygon
    ux,uy=b[0]-a[0],b[1]-a[1];vx,vy=c[0]-b[0],c[1]-b[1];left=math.hypot(ux,uy);right=math.hypot(vx,vy)
    if min(left,right)<1:return None
    cosine=(ux*vx+uy*vy)/(left*right)
    if abs(cosine)>.4:return None
    radius=min(radius,.28*left,.28*right)
    if radius<.3:return None
    start=(b[0]-ux/left*radius,b[1]-uy/left*radius);end=(b[0]+vx/right*radius,b[1]+vy/right*radius)
    curve=[((1-t)**2*start[0]+2*t*(1-t)*b[0]+t*t*end[0],(1-t)**2*start[1]+2*t*(1-t)*b[1]+t*t*end[1]) for t in (0,.2,.4,.6,.8,1)]
    patch=Polygon([start,b,end,*reversed(curve[1:-1])])
    return patch if patch.is_valid and patch.area>1e-4 else None

def round_document(d):
    import numpy as np
    from tools.australia_testing import geometry_tools,parts
    geometry_tools()
    from shapely.geometry import Polygon,Point,LineString
    from core.country_borders import joined_land_paths
    _,_,union=geometry_tools();names=sorted(d.rows);cache=d.geometry['render_borders'];data=np.frombuffer(zlib.decompress(base64.b64decode(cache['data'])),dtype='<f4').reshape(-1,6)
    shapes={p:union([Polygon(r).buffer(0) for r in rs]) for p,rs in d.geometry['polygons'].items()};before=shapes.copy();segments={};protected=set()
    regions=d.catalogs['regions.json']['maps'][d.map_id];charts={p:tuple(k for k,v in regions.get('initial_known_water',{}).items() if p in v) for p in names}
    for p,row in d.rows.items():
        props=json.loads(d.full_row(p)[12])
        if props.get('impassable') or props.get('uninhabited') or 'corridor' in str(props.get('geography_kind','')) or p.startswith(('Sea Route','Sahara Hub','Andes Hub')):protected.add(p)
    for x,y,u,v,a,b in data:
        if min(a,b)<0 or a==b:continue
        p,q=names[int(a)],names[int(b)];ra,rb=d.rows[p],d.rows[q]
        if p in protected or q in protected or ra[1]!=rb[1] or ra[4]!=rb[4] or ra[7]!=rb[7] or charts[p]!=charts[q]:continue
        if (x-u)**2+(y-v)**2<.01**2:continue
        segments[tuple(sorted(((float(x),float(y)),(float(u),float(v)))))]=(p,q)
    rounded=0;changed=set();area_transferred=0.;skipped=0
    for path in joined_land_paths(segments):
        # Each path has exactly one pair of owners; retain its endpoints/junctions.
        line=LineString(path).simplify(.02,preserve_topology=True);points=list(line.coords)
        # Find the owner pair through an original path edge.
        pair=segments.get(tuple(sorted((tuple(path[0]),tuple(path[1])))))
        if not pair:continue
        p,q=pair;water=d.rows[p][1] in ('Sea Zone','Ocean')
        for a,b,c in zip(points,points[1:],points[2:]):
            wedge=cut_patch(a,b,c,6. if water else 3.)
            if wedge is None:continue
            first,second=shapes[p],shapes[q];ia=first.intersection(wedge).area;ib=second.intersection(wedge).area
            source,target=(p,q) if ia>ib else (q,p)
            if max(ia,ib)<wedge.area*.95:skipped+=1;continue
            patch=shapes[source].intersection(wedge).difference(shapes[target])
            if patch.is_empty:continue
            left=shapes[source].difference(patch);right=shapes[target].union(patch)
            if not left.is_valid or not right.is_valid or len(parts(left))>len(parts(shapes[source])) or len(parts(right))>len(parts(shapes[target])):skipped+=1;continue
            good=True
            for name,s in ((source,left),(target,right)):
                point=Point(*map(float,d.rows[name][2:4]))
                if before[name].covers(point) and not s.covers(point):good=False
            if not good:skipped+=1;continue
            old_union=shapes[source].union(shapes[target]);new_union=left.union(right)
            if old_union.symmetric_difference(new_union).area>1e-7:raise ValueError('Corner rounding changed territorial coverage')
            shapes[source]=left;shapes[target]=right;changed.update((source,target));rounded+=1;area_transferred+=patch.area
    for p in changed:
        encoded=encode(shapes[p]);decoded=union([Polygon(r) for r in encoded])
        if shapes[p].symmetric_difference(decoded).area>1e-7:raise ValueError('Rounded fill encoding changed coverage')
        d.geometry['polygons'][p]=encoded
    from tools.natural_flow_boundaries import polygon_hash
    d.geometry['natural_flow']['result_sha256']=polygon_hash(d.geometry['polygons'])
    result=dict(rounded_corners=rounded,changed_provinces=len(changed),area_transferred=area_transferred,skipped_unsafe=skipped,coverage_preserved=True,national_fronts_and_coasts_preserved=True)
    d.geometry['rounded_corners_v158']=result
    for k in ('render_borders','render_outlines'):d.geometry.pop(k,None)
    return result

def main():
    from core.map_editor_document import MapDocument
    from tools.build_render_outlines import build
    reports={}
    for m in sys.argv[1:] or ('world_1400','world_1401_1350','japan_1400','north_america'):
        d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')
        if d.geometry.get('rounded_corners_v158'):continue
        result=round_document(d);d.validate();d.path.with_name('province_polygons.json').write_text(json.dumps(d.geometry,separators=(',',':')))
        result['borders']=build(m);reports[m]=result
        (ROOT/f'validation_current/rounded_corners_v158_{m}.json').write_text(json.dumps(result,indent=2));print(m,result,flush=True)
if __name__=='__main__':main()
