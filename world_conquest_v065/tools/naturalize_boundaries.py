"""Offline shared-boundary curves: coasts, junctions, IDs and connections fixed.

Every atomic shared segment has one path used in reverse by its two polygons.
No runtime curve generation. Shapely is only an authoring/validation dependency.
"""
import argparse,bisect,collections,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def line_key(a,b):
    a,b=sorted((a,b));dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
    ux,uy=dx/length,dy/length
    return (round(ux,6),round(uy,6),round(-uy*a[0]+ux*a[1],6))

def land_chain_curves(edges,territories,groups=None,*,water=False):
    """Bend whole shared land paths instead of only long individual segments."""
    from core.country_borders import joined_land_paths
    shared={edge:tuple(sorted(names)) for edge,names in edges.items() if len(names)==2 and all((territories[p][2] in ('Sea Zone','Ocean'))==water for p in names)}
    curves={}
    for path,pair in joined_land_paths(shared).items():
        if path[0]==path[-1]:continue
        lengths=[math.dist(a,b) for a,b in zip(path,path[1:])];length=sum(lengths)
        if length<12:continue
        amplitude=min(8.,length*.07) if water else min(2.,length*.035)
        phase=int.from_bytes(hashlib.sha256(repr((pair,path[0],path[-1])).encode()).digest()[:4],'big')/2**32*math.tau
        tangents=[((b[0]-a[0])/s,(b[1]-a[1])/s) for a,b,s in zip(path,path[1:],lengths)]
        normals=[]
        for i in range(len(path)):
            left=tangents[max(0,i-1)];right=tangents[min(i,len(tangents)-1)]
            dx,dy=left[0]+right[0],left[1]+right[1];s=math.hypot(dx,dy)
            normals.append((-dy/s,dx/s) if s>1e-6 else (-right[1],right[0]))
        distance=0.;chain_keys=set()
        for index,(a,b,s) in enumerate(zip(path,path[1:],lengths)):
            points=[];count=max(1,math.ceil(s/5))
            for i in range(count+1):
                t=i/count;u=(distance+s*t)/length
                wave=amplitude*math.sin(math.pi*u)**2*(.8*math.sin(math.tau*u+phase)+.2*math.sin(math.tau*2*u+phase*.37))
                nx=normals[index][0]*(1-t)+normals[index+1][0]*t;ny=normals[index][1]*(1-t)+normals[index+1][1]*t
                point=(round(a[0]+(b[0]-a[0])*t+nx*wave,6),round(a[1]+(b[1]-a[1])*t+ny*wave,6))
                points.append(point)
            key=tuple(sorted((a,b)));curves[key]=points if a<b else list(reversed(points));distance+=s
            chain_keys.add(key)
        if groups is not None:groups.append(chain_keys)
    return curves

def naturalize(polygons,territories,*,land_focus=False,water_focus=False):
    if land_focus and water_focus:raise ValueError('Choose one boundary focus per pass')
    try:import shapely
    except ImportError:
        sys.path.append(str(ROOT.parent/'research_v104/vendor'));import shapely
    from shapely.geometry import Polygon,LineString,Point,box
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    from core.geometry_display import land_outline_segments
    edges=land_outline_segments(polygons,territories,include_water=True)
    keys=list(edges);lines=[LineString(key) for key in keys];tree=STRtree(lines)
    def shape(rs):return unary_union([Polygon(r).buffer(0) for r in rs if len(r)>=3])
    before={p:shape(rs) for p,rs in polygons.items()}
    frozen={p for p,rs in polygons.items() if any(not Polygon(r).is_valid for r in rs if len(r)>=3)}
    curves={};nodes=collections.defaultdict(set)
    for rs in polygons.values():
        for ring in rs:
            for i,raw in enumerate(ring):
                a=tuple(round(float(v),6) for v in ring[i-1]);b=tuple(round(float(v),6) for v in raw)
                if a!=b:nodes[line_key(a,b)].update((a,b))
    nodes={key:sorted(value) for key,value in nodes.items()}
    land=lambda p:territories[p][2] not in ('Sea Zone','Ocean')
    for index,((a,b),names) in enumerate(edges.items()):
        if land_focus or water_focus:continue
        length=math.dist(a,b)
        if len(names)!=2 or length<8 or any(p in frozen for p in names) or land(names[0])!=land(names[1]):continue
        amplitude=min(.8,length*.025);mid=Point((a[0]+b[0])/2,(a[1]+b[1])/2)
        for other in tree.query(mid.buffer(amplitude*5)):
            other=int(other)
            if other==index:continue
            distance=mid.distance(lines[other])
            if distance<1e-5:continue
            amplitude=min(amplitude,distance*.18)
        if amplitude<.015:continue
        phase=int.from_bytes(hashlib.sha256(repr((a,b)).encode()).digest()[:4],'big')/2**32*math.tau
        nx,ny=-(b[1]-a[1])/length,(b[0]-a[0])/length;count=max(3,math.ceil(length/3.5))
        path=[a]
        for i in range(1,count):
            t=i/count;wave=amplitude*math.sin(math.pi*t)**2*(.8*math.sin(math.tau*t+phase)+.2*math.sin(math.tau*2*t+phase*.37))
            path.append((round(a[0]+(b[0]-a[0])*t+nx*wave,6),round(a[1]+(b[1]-a[1])*t+ny*wave,6)))
        path.append(b);curves[(a,b)]=path
    groups=[]
    if land_focus or water_focus:curves=land_chain_curves(edges,territories,groups,water=water_focus)
    def grouped(keys):
        result=set(keys)
        for group in groups:
            if group&keys:result.update(group)
        return result
    locked=set(frozen)|({p for p in polygons if not land(p)} if land_focus else {p for p in polygons if land(p)} if water_focus else set())
    def build(disabled):
        result={};moves={}
        if water_focus:
            # Hole-free water is stored as filled parts. When a shared coast of
            # two water cells bends, internal fill-cut endpoints must follow it.
            for key,path in curves.items():
                if key not in disabled:moves[key[0]]=path[0];moves[key[1]]=path[-1]
        for p,rs in polygons.items():
            if p in locked:result[p]=rs;continue
            result[p]=[]
            for ring in rs:
                if len(ring)<3:result[p].append(ring);continue
                points=[]
                for i,raw in enumerate(ring):
                    a=tuple(round(float(v),6) for v in ring[i-1]);b=tuple(round(float(v),6) for v in raw)
                    if a==b:continue
                    lo,hi=sorted((a,b));values=nodes[line_key(a,b)]
                    sequence=values[bisect.bisect_left(values,lo):bisect.bisect_right(values,hi)]
                    if a>b:sequence=list(reversed(sequence))
                    for left,right in zip(sequence,sequence[1:]):
                        key=tuple(sorted((left,right)));path=curves.get(key) if key not in disabled else None
                        if path is None:points.append(moves.get(left,left))
                        else:points.extend(path[:-1] if left<right else list(reversed(path))[:-1])
                result[p].append(points)
        return result
    # Detect precision-fragile source parts before expensive overlap audits.
    noded=build(set(curves))
    locked.update(p for p,rs in noded.items() if any(not Polygon(r).is_valid for r in rs if len(r)>=3))
    disabled=grouped({key for key in curves if set(edges[key])&locked});fallback=set(locked-frozen)
    for iteration in range(12):
        result=build(disabled)
        invalid={p for p,rs in result.items() if p not in locked and any(not Polygon(r).is_valid for r in rs if len(r)>=3)}
        after={p:shape(rs) for p,rs in result.items()}
        changed={p for key in curves if key not in disabled for p in edges[key]}
        names=list(after);shape_tree=STRtree([after[p] for p in names]);overlap_bad=set()
        for p in changed-invalid:
            for index in shape_tree.query(after[p]):
                q=names[int(index)]
                if p==q or (q in changed and p>=q):continue
                if after[p].intersection(after[q]).area-before[p].intersection(before[q]).area>1e-4:overlap_bad.update((p,q))
        displaced={p for p in polygons if before[p].covers(Point(territories[p][:2])) and not after[p].covers(Point(territories[p][:2]))}
        def components(s):
            return sum(p.area>1e-7 for p in shapely.get_parts(s))
        fractured={p for p in polygons if components(after[p])>components(before[p])}
        bad=invalid|overlap_bad|displaced|fractured
        if len(polygons)>100:print(f'Curve audit {iteration}: invalid={len(invalid)} overlap={len(overlap_bad)} markers={len(displaced)} fractured={len(fractured)} locked={len(locked)}',flush=True)
        if not bad:break
        reject=grouped({key for key in curves if set(edges[key])&bad});new=reject-disabled
        if not new:
            if bad<=locked:raise ValueError('Unresolved geometry overlap: '+str(sorted(bad)[:5]))
        locked.update(bad)
        disabled.update(new);fallback.update(bad)
    else:raise ValueError('Could not validate curved topology')
    # Coasts and global coverage must not move; existing microscopic artifacts
    # are not silently repaired by this presentation-oriented map change.
    # Use the same coastline classification as presentation. Boolean province
    # unions can expose/remove pre-existing microscopic interior slits, making
    # their boundary Hausdorff distance meaningless for actual coastline motion.
    from shapely.geometry import MultiLineString
    def coastline(shapes):
        merged=unary_union([shapes[p] for p in polygons if land(p)])
        # Ignore microscopic province-join slits in this diagnostic only. They
        # are not physical coasts and are not changed here in authored geometry.
        merged=merged.buffer(.0001,join_style=2).buffer(-.0001,join_style=2)
        paths=[]
        for part in shapely.get_parts(merged):
            paths.append(list(part.exterior.coords))
            paths.extend(list(r.coords) for r in part.interiors if Polygon(r).area>.01)
        return MultiLineString(paths)
    def segments(source):
        result=[]
        for line in shapely.get_parts(source):
            coords=np.asarray(line.coords)
            if len(coords)>1:result.extend(shapely.linestrings(np.stack((coords[:-1],coords[1:]),axis=1)))
        return np.asarray(result,dtype=object)
    # GEOS discrete Hausdorff on a whole-world coast is quadratic. Index the
    # target line segments and query nearest distances in bounded batches.
    import numpy as np
    def directed_coast_distance(source,target):
        target_segments=segments(target);index=STRtree(target_segments);coords=shapely.get_coordinates(source);maximum=0.
        for start in range(0,len(coords),8192):
            points=shapely.points(coords[start:start+8192]);near=index.nearest(points)
            maximum=max(maximum,float(np.max(shapely.distance(points,target_segments[near]))))
        return maximum
    land_before=coastline(before);land_after=coastline(after)
    coast_shift=max(directed_coast_distance(land_before,land_after),directed_coast_distance(land_after,land_before))
    if coast_shift>.0005:raise ValueError(f'Coast moved: {coast_shift}')
    gap=abs(sum(p.area for p in before.values())-sum(p.area for p in after.values()))
    if gap>.05:raise ValueError(f'Coverage changed: {gap}')
    from PIL import Image,ImageDraw,ImageChops
    width=math.ceil(max(v.bounds[2] for v in before.values()))+1;height=math.ceil(max(v.bounds[3] for v in before.values()))+1
    def coverage(source):
        mask=Image.new('1',(width,height));draw=ImageDraw.Draw(mask)
        for rs in source.values():
            for ring in rs:
                if len(ring)>=3:draw.polygon([tuple(p) for p in ring],fill=1)
        return mask
    pixel_delta=ImageChops.logical_xor(coverage(polygons),coverage(result)).histogram()[-1]
    if pixel_delta>16:raise ValueError(f'Coverage raster changed: {pixel_delta} pixels')
    report=dict(curved_segments=len(curves)-len(disabled),land_curves=sum(land(edges[k][0]) for k in curves if k not in disabled),
                water_curves=sum(not land(edges[k][0]) for k in curves if k not in disabled),coast_hausdorff=coast_shift,coverage_delta=gap,
                coverage_pixel_delta=pixel_delta,frozen_existing_invalid=len(frozen),locked_fragile_provinces=sorted(p for p in locked-frozen if not land_focus or land(p)),fallback_provinces=sorted(p for p in fallback if not land_focus or land(p)),preserved_water_provinces=sum(not land(p) for p in polygons) if land_focus else None,vertices_before=sum(len(r) for rs in polygons.values() for r in rs),vertices_after=sum(len(r) for rs in result.values() for r in rs))
    return result,report

def process(map_id,commit=False,land_focus=False,water_focus=False):
    from core.map_data import read_map_records
    folder=ROOT/'maps'/map_id;path=folder/'province_polygons.json';payload=json.loads(path.read_text())
    rows=read_map_records(folder/'wc_world_map.txt')[2];territories={r[0]:(r[2],r[3],r[1]) for r in rows}
    result,report=naturalize(payload['polygons'],territories,land_focus=land_focus,water_focus=water_focus)
    payload['polygons']=result;payload.pop('shared_edges',None);payload.pop('water_boundaries',None);payload.pop('render_outlines',None);payload.pop('render_borders',None)
    release='v153_water' if water_focus else 'v153' if land_focus else 'v150'
    focus='water' if water_focus else 'land' if land_focus else 'interior'
    payload['boundary_style']=release+f' deterministic shared {focus} chains; fixed coasts/junctions'
    target=path if commit else ROOT/f'validation_current/naturalized_{release}_{map_id}_candidate.json'
    target.write_text(json.dumps(payload));report.update(map=map_id,committed=commit)
    report['land_focus']=land_focus
    report['water_focus']=water_focus
    (ROOT/f'validation_current/naturalized_{release}_{map_id}.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--map',required=True);parser.add_argument('--commit',action='store_true');parser.add_argument('--land-focus',action='store_true');parser.add_argument('--water-focus',action='store_true');args=parser.parse_args()
    process(args.map,args.commit,args.land_focus,args.water_focus)
