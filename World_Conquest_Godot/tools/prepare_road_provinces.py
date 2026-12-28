"""Bake continuous Japanese road strips clipped to the actual provinces.

Offline pipeline using requirements-import.txt. No changes to roads.json or
simulation. The compact render cache is deterministic and separately hashed.
"""
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
import shapely
from shapely.geometry import Polygon
import mapbox_earcut

ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/'data/scenarios/japan_1400'


def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def add_sector(point, radius, start, sweep, result, uvs):
    """Fill just the exposed arc. A full disk would double draw every junction."""
    count = max(1, int(np.ceil(abs(sweep) / (np.pi / 6))))
    angles = np.linspace(start, start + sweep, count + 1)
    unit = np.column_stack((np.cos(angles), np.sin(angles)))
    for a, b in zip(unit, unit[1:]):
        result.append([point, point + radius * a, point + radius * b])
        uvs.append([0., 0., *a, *b, 1.])


def triangles(roads, padding):
    result, uvs, terminals = [], [], {}
    for row in roads['edges']:
        points = np.asarray(row['points'], dtype=float)
        # Keep the original route vertices except explicit repeats.
        points = points[np.r_[True, np.any(np.diff(points, axis=0) != 0, axis=1)]]
        if len(points) < 2:
            continue
        radius = row['width_map_units'] * .5 + padding
        delta = np.diff(points, axis=0)
        lengths = np.linalg.norm(delta, axis=1)
        station = np.r_[0., np.cumsum(lengths)]
        direction = delta / lengths[:, None]
        normals = np.column_stack((-direction[:, 1], direction[:, 0]))
        outgoing = np.vstack((normals, normals[-1]))
        incoming = np.vstack((normals[0], normals))
        # A bisector of fixed length pinches the carriageway on bends. The
        # exact miter keeps constant width, unless it would fold a short span
        # over itself or protrude beyond a sharp corner. Use the same join
        # decision for the road and verge to avoid crossing their silhouettes.
        dot = np.clip(np.sum(incoming * outgoing, axis=1), -1., 1.)
        shoulder_radius = row['width_map_units'] * .5 + .06
        travel = shoulder_radius * np.sqrt((1. - dot) / np.maximum(1. + dot, 1e-12))
        crowded = travel[:-1] + travel[1:] >= lengths * .9
        rounded = (dot < np.cos(np.deg2rad(40))) | np.r_[False, crowded] | np.r_[crowded, False]
        rounded[[0, -1]] = False
        miter = (incoming[~rounded] + outgoing[~rounded]) / (1. + dot[~rounded, None])
        incoming[~rounded] = outgoing[~rounded] = miter
        for i in np.flatnonzero(rounded):
            before, after = direction[i-1], direction[i]
            turn = np.arctan2(before[0] * after[1] - before[1] * after[0], dot[i])
            if abs(turn) < 1e-6:
                continue
            start = np.arctan2(before[1], before[0]) - np.sign(turn) * np.pi * .5
            add_sector(points[i], radius, start, turn, result, uvs)
        for i, (s, t) in enumerate(zip(station, station[1:])):
            a, b = points[i] - radius * outgoing[i], points[i] + radius * outgoing[i]
            c, d = points[i+1] - radius * incoming[i+1], points[i+1] + radius * incoming[i+1]
            result.extend(([a, b, c], [c, b, d]))
            uvs.extend(([-1, s, 1, s, -1, t, 0], [-1, t, 1, s, 1, t, 0]))
        for point, ray in ((points[0], direction[0]), (points[-1], -direction[-1])):
            terminals.setdefault(tuple(point), []).append((np.arctan2(ray[1], ray[0]), radius))

    # Each incident strip already covers a half plane at its endpoint. The
    # only missing sector lies between rays separated by more than 180°.
    for p, rays in sorted(terminals.items()):
        rays.sort()
        rays.append((rays[0][0] + np.pi * 2, rays[0][1]))
        for (start, width), (end, other_width) in zip(rays, rays[1:]):
            sweep = end - start - np.pi
            if sweep > 1e-6:
                add_sector(np.array(p), min(width, other_width), start + .5 * np.pi, sweep, result, uvs)
    tri = np.asarray(result)
    uv = np.asarray(uvs)
    a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    area2 = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    if np.any((area2 > 0) & (uv[:, 6] == 0)):
        raise ValueError("Folded road strip before province clipping")
    nonzero = np.abs(area2) > 1e-12
    return tri[nonzero], uv[nonzero]


def polygon_parts(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    return [p for child in getattr(g,'geoms',[]) for p in polygon_parts(child)]


def partition(triangle, candidates, shapes):
    remaining = triangle
    sections = {}
    for p in candidates:
        sections[p] = remaining.intersection(shapes[p])
        remaining = remaining.difference(shapes[p])
        if remaining.is_empty:
            break
    # Shared province edges can differ by one Float32 rounding step.
    # Give only this residual seam to the adjacent land,
    # leaving already classified triangles and genuine water gaps untouched.
    repaired = 0.
    if not remaining.is_empty:
        for p in candidates:
            band = shapes[p].buffer(.00012)
            patch = remaining.intersection(band)
            if patch.area > 0.:
                sections[p] = sections[p].union(patch)
                repaired += patch.area
                remaining = remaining.difference(band)
            if remaining.is_empty:
                break
    return sections, remaining.area, repaired


def clip(tri, uv, shapes):
    geoms = shapely.polygons(tri)
    index = shapely.STRtree(shapes)
    pairs = index.query(geoms, predicate='intersects')
    by_triangle = [[] for _ in tri]
    for t, p in pairs.T:
        by_triangle[t].append(int(p))
    chunks = []
    lost = repaired = 0.
    crossed = 0
    for t, candidates in enumerate(by_triangle):
        if len(candidates) == 1 and shapes[candidates[0]].covers(geoms[t]):
            p = candidates[0]
            chunks.append(np.column_stack((tri[t], uv[t, :6].reshape(3, 2), np.full(3, p), np.full(3, uv[t, 6]))))
            continue
        crossed += 1
        sections, unmapped, fixed = partition(geoms[t], sorted(candidates), shapes)
        lost += unmapped
        repaired += fixed
        origin = tri[t, 0]
        matrix = np.column_stack((tri[t, 1] - origin, tri[t, 2] - origin))
        inverse = np.linalg.inv(matrix)
        original_uv = uv[t, :6].reshape(3, 2)
        for p, section in sections.items():
            for poly in polygon_parts(section):
                if poly.area < 1e-12:
                    continue
                rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
                vertices = np.vstack(rings)
                ends = np.cumsum([len(r) for r in rings], dtype=np.uint32)
                indices = mapbox_earcut.triangulate_float64(vertices, ends)
                if not len(indices):
                    continue
                weights = (vertices - origin) @ inverse.T
                interpolated = original_uv[0] + weights @ (original_uv[1:] - original_uv[0])
                records = np.column_stack((vertices, interpolated, np.full(len(vertices), p), np.full(len(vertices), uv[t, 6])))
                chunks.append(records[indices])
    records=np.concatenate(chunks).astype('<f4')
    # Clipping may leave sub-pixel slivers whose vertices become collinear
    # after the actual renderer's Float32 rounding. Never ship null triangles.
    groups=records.reshape(-1,3,6)
    a=groups[:,1,:2].astype(float)-groups[:,0,:2]
    b=groups[:,2,:2].astype(float)-groups[:,0,:2]
    valid=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>1e-9
    records=groups[valid].reshape(-1,6)
    unique,indices=np.unique(records,axis=0,return_inverse=True)
    return unique.astype('<f4'), indices.astype('<u4'), {
        'clipped_source_triangles': crossed, 'outside_province_area': lost,
        'resolved_seam_area': repaired, 'source_triangles': len(tri)
    }


def main():
    roads=load(SCENARIO/'roads.json');world=load(SCENARIO/'map.json');raw=load(SCENARIO/'polygons.json')['polygons']
    ids=sorted(pid for pid in raw if not world['provinces'].get(pid,{}).get('water',False))
    shapes=[shapely.union_all([shapely.make_valid(Polygon(r)) for r in raw[pid] if len(r)>2]) for pid in ids]
    binary=bytearray(b'WRPV'+struct.pack('<I',1));meshes=[]
    for name,padding in [('shoulders',.06),('surface',0.)]:
        tri,uv=triangles(roads,padding)
        vertices,indices,qa=clip(tri,uv,shapes)
        offset=len(binary)
        binary+=struct.pack('<II',len(vertices),len(indices))+vertices.tobytes()+indices.tobytes()
        meshes.append({'name':name,'offset':offset,'vertices':len(vertices),'indices':len(indices),**qa})
    target=SCENARIO/'road_provinces.bin';target.write_bytes(binary)
    metadata = {
        'schema': 1, 'map_id': 'japan_1400',
        'binary': 'res://data/scenarios/japan_1400/road_provinces.bin',
        'binary_sha256': sha(target), 'province_ids': ids,
        'record_floats': 6, 'record_fields': ['x', 'y', 'u', 'v', 'province_index', 'round_cap'],
        'meshes': meshes, 'paved_threshold': 6,
        'source_sha256': {name: sha(SCENARIO/name) for name in ['roads.json', 'polygons.json', 'map.json']},
        'method': 'Constant-width miter and rounded joins, exposed end sectors, stable province clipping with Float32 seam closure.',
        'uv': 'Strip U across the carriageway, V in map units from edge start. Round joins use radial XY.',
    }
    metadata['road_count']=len(roads['edges'])
    metadata['point_count']=sum(len(e['points']) for e in roads['edges'])
    (SCENARIO/'road_provinces.json').write_text(json.dumps(metadata,indent=2)+'\n')
    from scenery_cache_manifest import refresh
    refresh(ROOT, ('japan_roads',))
    print(json.dumps({'bytes':len(binary),'meshes':meshes,'provinces':len(ids)}))


if __name__=='__main__':main()
