"""Bake a precision vector shore ribbon without editing gameplay geometry.

python tools/prepare_japan_shoreline.py
python tools/prepare_japan_shoreline.py --check

Requires numpy, Pillow, Shapely. Sea shore comes from the current land polygon
union; lake shore comes from the same historical lake geometry as lake_beds.
Only decorative centreline rounding is bounded to 0.22 map units. Width and
rockiness use the real project-aligned DEM. Polygon IDs, shared edges, picking,
trees, roads, islands and province meshes are untouched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
import shapely
from shapely.geometry import LineString, Polygon
from japan_lake_water import lake_geometry, lake_sources

ROOT = Path(__file__).resolve().parents[1]
STEP = 1.0
ROUND_LIMIT = .22


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parts(geometry):
    return [geometry] if geometry.geom_type == "Polygon" else list(geometry.geoms)


def sample_dem(dem, points, extent):
    xy = points / np.array(extent) * np.array([dem.shape[1], dem.shape[0]]) - .5
    x = np.clip(xy[:, 0], 0, dem.shape[1] - 1.001)
    y = np.clip(xy[:, 1], 0, dem.shape[0] - 1.001)
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = x - ix, y - iy
    return (dem[iy, ix] * (1-fx) * (1-fy) + dem[iy, ix+1] * fx * (1-fy)
            + dem[iy+1, ix] * (1-fx) * fy + dem[iy+1, ix+1] * fx * fy)


def centerline(ring, reverse=False):
    # Subpixel simplification removes redundant source sampling, not features.
    line = LineString(ring).simplify(.015, preserve_topology=True)
    coordinates = list(line.coords)
    if reverse:
        coordinates.reverse()
    points = []
    for a, b in zip(coordinates, coordinates[1:]):
        a, b = np.array(a), np.array(b)
        steps = max(1, int(np.ceil(np.linalg.norm(b-a) / STEP)))
        points.extend(a + (b-a) * (i/steps) for i in range(steps))
    original = np.asarray(points)
    if len(original) < 3:
        return original, 0., False
    smooth = sum(np.roll(original, i, axis=0) * weight
                 for i, weight in [(-2,.06),(-1,.24),(0,.40),(1,.24),(2,.06)])
    delta = smooth - original
    length = np.linalg.norm(delta, axis=1)
    # Tiny islands receive proportionately less decorative displacement.
    limit = min(ROUND_LIMIT, max(.035, np.sqrt(abs(Polygon(original).area)) / 36))
    delta *= np.minimum(1, limit / np.maximum(length, 1e-12))[:, None]
    smooth = original + delta
    valid = Polygon(smooth).is_valid and LineString(np.vstack([smooth,smooth[0]])).is_simple
    if not valid:
        return original, 0., True
    return smooth, float(np.linalg.norm(delta,axis=1).max()), False


def water_width_limit(points, normal, width, miter, dry, segments, tree):
    """Leave a real water core across narrow inlets/straits, without a raster.

    Query exact boundary segments for the first opposite bank along each
    extrusion. This also prevents a shallow-water ribbon painting over the
    other island in a narrow channel. Nearby source-coast crossings caused by
    decorative rounding are distinguished using the dry-side containment.
    """
    rays=shapely.linestrings(np.stack([points,points-normal*(width*miter)[:,None]],axis=1))
    hits=tree.query(rays,predicate="intersects")
    crossings=shapely.intersection(rays[hits[0]],segments[hits[1]])
    x,y=shapely.get_x(crossings),shapely.get_y(crossings)
    distances=np.hypot(x-points[hits[0],0],y-points[hits[0],1])
    grouped={}
    for index,distance in zip(hits[0],distances):
        if np.isfinite(distance) and distance>1e-6:grouped.setdefault(int(index),[]).append(float(distance))
    inside=shapely.contains_xy(dry,points[:,0],points[:,1])
    result=width.copy()
    for index,distances in grouped.items():
        crossings=sorted(set(round(value,6) for value in distances))
        skip=1 if inside[index] else 0
        if len(crossings)>skip:
            start=crossings[0] if skip else 0.
            opposite=crossings[skip]
            result[index]=min(result[index],max(.025,(start+.42*(opposite-start))/miter[index]))
    return result


def bake(scenario):
    source = json.loads((scenario / "map.json").read_text(encoding="utf-8-sig"))
    raw = json.loads((scenario / "polygons.json").read_text())["polygons"]
    land = shapely.union_all([Polygon(r) for pid, rings in raw.items()
                              if not source["provinces"][pid].get("water") for r in rings])
    land = shapely.orient_polygons(land)
    # All selected lakes are inland. Clipping them against province seams would
    # split Chuzenji in two and draw false banks along a shared border.
    lakes = shapely.orient_polygons(lake_geometry(scenario))
    # Fill only inherited microscopic union cracks for the query domain. The
    # actual playable polygons/cache are never changed by this visual bake.
    dry=shapely.union_all([Polygon(p.exterior) for p in parts(land)]).difference(lakes)
    edge_parts=[]
    for line in shapely.get_parts(dry.boundary):
        coordinates=np.asarray(line.coords)
        edge_parts.append(np.stack([coordinates[:-1],coordinates[1:]],axis=1))
    segments=shapely.linestrings(np.concatenate(edge_parts))
    tree=shapely.STRtree(segments)
    dem_file = scenario / "source_geography/japan_dem_z8.png"
    dem = np.asarray(Image.open(dem_file), dtype=float) - 12000
    extent = (source["width"], source["height"])
    rings = []
    # Every old internal union hole is <0.007 px²: precision seams, not shores.
    # Real water is represented explicitly by sea provinces and historical lake outlines.
    for polygon in parts(land):
        rings.append((polygon.exterior.coords, False, False))
    for polygon in parts(lakes):
        rings.append((polygon.exterior.coords, True, True))
        rings.extend((ring.coords, True, True) for ring in polygon.interiors)
    vertices, indices = [], []
    reports = []
    maximum_rounding = 0.
    rollbacks = 0
    width_limits = 0
    for ring, lake, reverse in rings:
        points, rounding, rollback = centerline(ring, reverse)
        if len(points) < 3:
            continue
        maximum_rounding = max(maximum_rounding, rounding)
        rollbacks += int(rollback)
        before = points - np.roll(points, 1, axis=0)
        after = np.roll(points, -1, axis=0) - points
        before /= np.maximum(np.linalg.norm(before,axis=1)[:,None],1e-9)
        after /= np.maximum(np.linalg.norm(after,axis=1)[:,None],1e-9)
        tangent = before + after
        tangent /= np.maximum(np.linalg.norm(tangent,axis=1)[:,None],1e-9)
        normal = np.column_stack([-tangent[:,1],tangent[:,0]])
        denominator = np.abs(np.sum(normal * np.column_stack([-after[:,1],after[:,0]]),axis=1))
        miter = np.minimum(1.5, 1/np.maximum(.3, denominator))
        z0 = sample_dem(dem, points, extent)
        uphill = sample_dem(dem, points + normal * 4, extent) - z0
        drop = z0 - sample_dem(dem, points - normal * 4, extent)
        rock = np.clip(np.maximum(uphill,0)/85,0,1)
        land_width = (.16 + .42*(1-rock)) if lake else (.22 + .66*(1-rock))
        sea_width = (.70 + 1.60*(1-rock)/(1+np.maximum(drop,0)/45)) if lake else (1.40 + 3.0*(1-rock)/(1+np.maximum(drop,0)/160))
        limited=water_width_limit(points,normal,sea_width,miter,dry,segments,tree)
        width_limits+=int(np.sum(limited<sea_width-1e-6))
        sea_width=limited
        # On the inside of a bend, adjacent offset rays converge. Stop
        # before their intersection so even a short shoreline segment cannot
        # fold a shoal or a beach back over a neighboring triangle.
        rays = normal * miter[:, None]
        next_rays = np.roll(rays, -1, axis=0)
        along = np.roll(points, -1, axis=0) - points
        def cross(a, b):
            return a[:, 0]*b[:, 1] - a[:, 1]*b[:, 0]
        determinant = cross(rays, next_rays)
        with np.errstate(divide="ignore", invalid="ignore"):
            here = cross(along, next_rays) / determinant
            there = cross(along, rays) / determinant
        for direction, width in [(1., land_width), (-1., sea_width)]:
            reach = np.stack([here, np.roll(there, 1)]) * direction
            limit = np.min(np.where(reach > 0., reach*.78, np.inf), axis=0)
            np.minimum(width, limit, out=width)
        first = len(vertices)
        for i in range(len(points)+1):
            j = i % len(points)
            for distance in [float(land_width[j]), -float(sea_width[j])]:
                position = points[j] + normal[j] * miter[j] * distance
                vertices.append([*position, distance, 0., land_width[j]/2, sea_width[j]/8, float(lake), rock[j]])
            if i:
                a = first + i*2
                indices.extend([a-2,a-1,a,a,a-1,a+1])
        reports.append({"kind":"lake" if lake else "sea", "points":len(points),
                        "rounding":rounding,"width_land":[float(land_width.min()),float(land_width.max())],
                        "width_water":[float(sea_width.min()),float(sea_width.max())]})
    values = np.asarray(vertices,dtype="<f4")
    elements = np.asarray(indices,dtype="<u4")
    assert np.isfinite(values).all() and elements.max() < len(values)
    body = struct.pack("<4sIII",b"WCSH",1,len(values),len(elements)) + values.tobytes() + elements.tobytes()
    metadata = {"schema":1,"mesh":"res://data/scenarios/japan_1400/shoreline_mesh.bin",
                "world_size":list(extent),"mesh_sha256":hashlib.sha256(body).hexdigest(),
                "source_sha256":{p.name:sha(p) for p in [scenario/"polygons.json",*lake_sources(scenario),dem_file]},
                "vertices":len(values),"triangles":len(elements)//3,"rings":reports,
                "max_decorative_rounding":maximum_rounding,"rounding_rollbacks":rollbacks,
                "opposite_bank_width_limits":width_limits,
                "visual_waterline_jitter_limit":.08,"gameplay_geometry_modified":False,
                "notes":"Only a decorative narrow vector ribbon. Same exact land/sea and lake sources as the game; no province, picking, island, road or tree changes. No animated land."}
    return body,metadata


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario",type=Path,default=ROOT/"data/scenarios/japan_1400")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    body,metadata=bake(args.scenario)
    binary=args.scenario/"shoreline_mesh.bin"
    manifest=args.scenario/"shoreline.json"
    text=json.dumps(metadata,indent=2,ensure_ascii=False)+"\n"
    if args.check:
        if binary.read_bytes()!=body or manifest.read_text(encoding="utf-8-sig")!=text:
            raise ValueError("Stored shore ribbon differs from deterministic bake")
    else:
        binary.write_bytes(body);manifest.write_text(text,encoding="utf-8")
    print(json.dumps({"checked":args.check,"vertices":metadata["vertices"],"triangles":metadata["triangles"],
                      "rings":len(metadata["rings"]),"max_rounding":metadata["max_decorative_rounding"],
                      "rollbacks":metadata["rounding_rollbacks"],"bytes":len(body),"sha256":metadata["mesh_sha256"]},indent=2))


if __name__=="__main__":main()
