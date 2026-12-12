"""Independent geometry QA for the province-clipped retained road cache."""
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
import shapely
from shapely.geometry import Polygon

ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/'data/scenarios/japan_1400'


def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))


def centerline_coverage(edges, triangles):
    """Measure gaps in the unfeathered road core on every original line segment.

    Barycentric coordinates vary linearly along the segment. Intersect each
    segment with its candidate GPU triangles and the |U| <= .48 texture core,
    then merge those intervals. Sampling pixels alone could miss a thin crack.
    """
    segments = np.concatenate([np.stack((e['points'][:-1], e['points'][1:]), axis=1) for e in edges])
    lengths = np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1)
    strips = triangles[triangles[:, 0, 5] == 0].astype(float)
    tree = shapely.STRtree(shapely.polygons(strips[:, :, :2]))
    line, face = tree.query(shapely.linestrings(segments), predicate='intersects')
    xy = strips[face, :, :2]
    # The upload format uses Float32 coordinates, evaluated here as doubles.
    transform = np.linalg.inv(xy[:, 1:] - xy[:, :1])
    weights = (segments[line] - xy[:, :1]) @ transform
    weights = np.concatenate((1. - weights.sum(axis=2, keepdims=True), weights), axis=2)
    u = np.sum(weights * strips[face, None, :, 2], axis=2, keepdims=True)
    bounds = np.concatenate((weights, .48 - u, .48 + u), axis=2)
    start, end = bounds[:, 0], bounds[:, 1]
    slope = end - start
    crossing = np.divide(-start, slope, out=np.zeros_like(start), where=slope != 0.)
    lo = np.max(np.where(slope > 0., crossing, 0.), axis=1).clip(min=0.)
    hi = np.min(np.where(slope < 0., crossing, 1.), axis=1).clip(max=1.)
    active = (hi > lo) & ~np.any((slope == 0.) & (start < 0.), axis=1)
    order = np.lexsort((lo[active], line[active]))
    last = np.zeros(len(lengths))
    gaps = np.zeros(len(lengths))
    for k in np.flatnonzero(active)[order]:
        i = line[k]
        gaps[i] = max(gaps[i], lo[k] - last[i])
        last[i] = max(last[i], hi[k])
    gaps = np.maximum(1. - last, gaps) * lengths
    return gaps


def main():
    checks=[]
    def check(value,message):
        checks.append((bool(value),message))
        if not value:print('FAIL',message)
    config=load(SCENARIO/'road_provinces.json')
    raw=load(SCENARIO/'polygons.json')['polygons']
    blob=(SCENARIO/'road_provinces.bin').read_bytes()
    check(blob[:8]==b'WRPV\x01\x00\x00\x00','binary schema')
    check(hashlib.sha256(blob).hexdigest()==config['binary_sha256'],'binary digest')
    for name,value in config['source_sha256'].items():
        check(hashlib.sha256((SCENARIO/name).read_bytes()).hexdigest()==value,'source digest '+name)
    shapes=[shapely.union_all([shapely.make_valid(Polygon(r)) for r in raw[pid] if len(r)>2]) for pid in config['province_ids']]
    edges = load(SCENARIO/'roads.json')['edges']
    segments = sum(len(e['points']) - 1 for e in edges)
    lengths = [shapely.LineString(e['points']).length for e in edges]
    totals={}
    for section in config['meshes']:
        n,m=struct.unpack_from('<II',blob,section['offset'])
        rows=np.frombuffer(blob,dtype='<f4',count=n*6,offset=section['offset']+8).reshape(-1,6)
        indices=np.frombuffer(blob,dtype='<u4',count=m,offset=section['offset']+8+n*24)
        check(np.isfinite(rows).all() and indices.max()<n,'finite vertices and valid indices '+section['name'])
        triangles=rows[indices].reshape(-1,3,6)
        province=triangles[:,:,4].astype(int)
        check(np.all(province==province[:,0,None]),'every triangle has one actual province '+section['name'])
        check(np.all((province>=0)&(province<len(shapes))),'all province indices valid '+section['name'])
        cross=triangles[:,1,:2].astype(float)-triangles[:,0,:2];other=triangles[:,2,:2].astype(float)-triangles[:,0,:2]
        areas=np.abs(cross[:,0]*other[:,1]-cross[:,1]*other[:,0])*.5
        check(np.all(areas>0),'all rendered triangles nondegenerate '+section['name'])
        # Float32 coordinates can move boundary vertices by ~0.00012 world unit.
        geometries=shapely.polygons(triangles[:,:,:2].astype(float))
        own = shapely.buffer(np.asarray(shapes, dtype=object), .0003)[province[:, 0]]
        check(np.all(shapely.covers(own,geometries)),'entire road width follows its province, including crossings '+section['name'])
        uv=rows[:,2:4]
        cap=rows[:,5]>0
        check(np.all(np.abs(uv[~cap,0])<=1.00001) and np.all(np.linalg.norm(uv[cap],axis=1)<=1.00001),'original curved strip and cap UV bounds '+section['name'])
        check(section['outside_province_area'] < 1e-8, 'no unfixed province seam remains ' + section['name'])
        # Every edge begins at V=0 and ends at its curved polyline length.
        # Province clipping interpolates V in the existing strip, never resetting it.
        station = np.sort(uv[~cap, 1])
        idx = np.searchsorted(station, lengths)
        error = np.minimum(np.abs(station[np.maximum(0, idx-1)] - lengths),
                           np.abs(station[np.minimum(len(station)-1, idx)] - lengths))
        check(abs(station[0]) < .0001 and max(error) < .0001, 'longitudinal strip stations ' + section['name'])
        gaps = centerline_coverage(edges, triangles)
        check(len(gaps) == segments and max(gaps) < .0005, 'every road centre is continuously covered ' + section['name'])
        totals[section['name']] = {'vertices': n, 'triangles': m//3, 'area': float(areas.sum()),
                                  'segments': len(gaps), 'max_core_gap_map_units': float(max(gaps))}
    result={'checks':len(checks),'passed':sum(v for v,_ in checks),'failures':[s for v,s in checks if not v],'meshes':totals}
    print(json.dumps(result));return not result['failures']


if __name__=='__main__':raise SystemExit(0 if main() else 1)
