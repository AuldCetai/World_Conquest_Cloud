"""Bake a precision vector shore ribbon without editing gameplay geometry.

python tools/prepare_japan_shoreline.py
python tools/prepare_japan_shoreline.py --check

Requires numpy, Pillow, Shapely. Sea shore comes from the current land polygon
union; lake shore comes from the same historical lake geometry as lake_beds.
Marine curves ease into quays, roads and river mouths. Lakes retain the
original 0.22-unit limit. The DEM sets width and rockiness. Polygon IDs, shared edges, picking,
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
from prepare_japan_harbors import port_bounds

ROOT = Path(__file__).resolve().parents[1]
STEP = 1.0
ROUND_LIMIT = .22
SEA_LIMIT = 2.1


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


def coastal_constraints(scenario, raw, source, land):
    def read(name):
        return json.loads((scenario / name).read_text(encoding="utf-8-sig"))
    roads = read("roads.json")
    quays = read("harbors.json")["harbors"]
    rivers = read("rivers.json")["rivers"]
    # Preserve the paved footprints, the full footprint of future port levels
    # (including unbuilt ones), and the taper from river to open water.
    locks = [LineString(edge["points"]) for edge in roads["edges"]]
    locks += [shapely.Point(port["point"]) for port in roads["ports"]]
    locks += [LineString(h[key]) for h in quays for key in ["shoreline","connector"]]
    mouths = [shapely.Point(r["points"][-1]) for r in rivers if r["mouth"] == "coast"]
    # The border renderer ends at shared province vertices. Pin only these
    # junctions on the sea and let the stretches in between round freely.
    vertices = set()
    shared = set()
    for pid,rings in raw.items():
        if not source["provinces"][pid].get("water"):
            province = {tuple(p) for ring in rings for p in ring}
            shared.update(vertices & province)
            vertices.update(province)
    coast = {tuple(p) for island in parts(land) for p in island.exterior.coords}
    junctions = [shapely.Point(p) for p in sorted(coast & shared)]
    ports = shapely.STRtree([p for quay in quays for p in port_bounds(quay)])
    return shapely.STRtree(locks + mouths + junctions), shapely.STRtree(mouths), ports


def port_clearance(points, ports):
    # Limit shifts on the whole segment, including where both end points
    # are clear but the line itself grazes a corner of a protected rectangle.
    segments = shapely.linestrings(np.stack([points,np.roll(points,-1,axis=0)],axis=1))
    distances = shapely.distance(segments,ports.geometries[ports.nearest(segments)])
    return np.minimum(distances,np.roll(distances,1))


def round_tips(points, original, ports):
    # A harbor, junction or very narrow spit can pin a vertex almost exactly
    # in place. Insert a short circular fillet tangent to both legs. Using
    # equal angular steps avoids stacking samples on top of a hairpin vertex.
    delta = points-np.roll(points,1,axis=0)
    lengths = np.linalg.norm(delta,axis=1)
    incoming = delta/lengths[:,None]
    outgoing = np.roll(incoming,-1,axis=0)
    angles = np.arctan2(incoming[:,0]*outgoing[:,1]-incoming[:,1]*outgoing[:,0],
                        np.sum(incoming*outgoing,axis=1))
    cuts = np.flatnonzero(np.abs(angles)>np.deg2rad(28))
    free = port_clearance(points,ports)
    arcs, origins, start = [], [], 0
    for i in cuts:
        turn = angles[i]
        reach = min(.29,.41*min(lengths[i],lengths[(i+1)%len(points)]))
        tangent = incoming[i]
        left = np.array([-tangent[1],tangent[0]])
        steps = int(np.ceil(abs(turn)/np.deg2rad(24)))
        angles_on_arc = np.linspace(0.,turn,steps+1)[:,None]
        # Check the curve itself. A quay can be extremely close on the
        # opposite side, where it has no effect on a seaward bend.
        unit = (tangent*np.sin(angles_on_arc)+left*(1.-np.cos(angles_on_arc)))/np.tan(turn*.5) - tangent
        arc = points[i] + reach*unit
        if free[i] < reach:
            while ports.query(LineString(arc),predicate="intersects").size:
                reach *= .68
                if reach < .0005:
                    raise ValueError(f"No turning clearance at {points[i]}")
                arc = points[i] + reach*unit
        arcs += [points[start:i],arc]
        origins += [original[start:i],np.repeat(original[i:i+1],len(arc),axis=0)]
        start = i+1
    return np.vstack(arcs+[points[start:]]),np.vstack(origins+[original[start:]])


def sea_centerline(ring, constraints, ports):
    # Work in arc length rather than vertex index: a detailed cape and an
    # undersampled straight receive the same physical radius of curvature.
    path = LineString(ring).simplify(.015, preserve_topology=True)
    coords = np.asarray(path.coords)
    stations = np.r_[0., np.linalg.norm(np.diff(coords,axis=0),axis=1).cumsum()]
    length = stations[-1]
    count = max(20, int(np.ceil(length / .78)))
    step = length / count
    at = np.arange(count)*step
    original = np.column_stack([np.interp(at, stations, c) for c in coords.T])
    sigma = min(2.02, length*.068)
    def blur(arr, radius):
        reach = int(np.ceil(radius*3 / step))
        kernel = np.exp(-.5 * (np.arange(-reach,reach+1)*step/radius)**2)
        return sum(w*np.roll(arr,i-reach,axis=0) for i,w in enumerate(kernel/kernel.sum()))
    smoothed = blur(original,sigma)
    tangent = np.roll(smoothed,-1,axis=0)-np.roll(smoothed,1,axis=0)
    normal = np.column_stack([-tangent[:,1],tangent[:,0]])
    normal /= np.maximum(1e-8,np.linalg.norm(normal,axis=1)[:,None])
    # Seed separately by location, independent of order and tessellation of
    # other islands. Nonperiodic shoulders keep straight fjords from looking cut.
    seed = int.from_bytes(hashlib.sha256(coords[:1].astype("<f8").tobytes()).digest()[:4],"little")
    rng = np.random.default_rng(seed)
    undulation = blur(rng.normal(size=count),1.05)*.35 + blur(rng.normal(size=count),3.5)*.49
    delta = smoothed - original + normal * (undulation * min(1.,length/60.))[:,None]
    sample = shapely.points(original)
    clearance = shapely.distance(sample,constraints.geometries[constraints.nearest(sample)])
    ease = np.clip((clearance-.25)/2.4,0.,1.)
    freedom = ease*ease*(3.-2.*ease)
    limit = min(SEA_LIMIT, length*.085)
    magnitude = np.linalg.norm(delta,axis=1)
    delta *= (freedom * np.minimum(1.,limit/np.maximum(magnitude,1e-8)))[:,None]
    points = original + delta
    # Resampling must not cut across an inlet at a quay. Restore its exact
    # source vertices before rounding, keeping the even grid elsewhere.
    gaps = port_clearance(original,ports)
    if np.min(gaps) < .05:
        base_index = (stations[:-1]/step).astype(int) % count
        corners = stations[:-1][gaps[base_index] < .05]
        if len(corners):
            keep = np.ones(count,dtype=bool)
            nearest = np.rint(corners/step).astype(int)
            keep[nearest[np.abs(nearest*step-corners)<.12] % count] = False
            finer = np.sort(np.r_[at[keep],corners])
            points = np.column_stack([np.interp(finer,at,c,period=length) for c in points.T])
            original = np.column_stack([np.interp(finer,stations,c) for c in coords.T])
            sample = shapely.points(original)
            clearance = shapely.distance(sample,constraints.geometries[constraints.nearest(sample)])
            gaps = port_clearance(original,ports)
    # Resolve residual spikes where a fixed pier meets a free beach. Use
    # local arc midpoints and cap total drift rather than shrinking islets.
    allowance = np.minimum(limit,.035+np.maximum(0.,clearance-.14)*.66)
    allowance = np.minimum(allowance,.69*gaps)
    for _ in range(5):
        d = np.roll(points,1,axis=0)-points
        e = np.roll(points,-1,axis=0)-points
        l,r = np.linalg.norm(d,axis=1),np.linalg.norm(e,axis=1)
        bend = (d*r[:,None]+e*l[:,None]) / np.maximum(1e-8,r+l)[:,None]
        candidate = points + .56*bend - original
        points = original + candidate*np.minimum(1.,allowance/np.maximum(np.linalg.norm(candidate,axis=1),1e-8))[:,None]
    # Rounding both sides of a tiny uninhabited islet can otherwise remove
    # a third of its footprint. Return the lost area as a small outward offset.
    if length < 36. and clearance.min() > 3.:
        smoothed_shape = Polygon(points)
        missing = max(0.,Polygon(coords).area-smoothed_shape.area)
        gain = min(.55,missing/smoothed_shape.length)*min(1.,(36.-length)/12.)
        tangent = np.roll(points,-1,axis=0)-np.roll(points,1,axis=0)
        tangent /= np.maximum(1e-8,np.linalg.norm(tangent,axis=1)[:,None])
        expanded = points + gain*np.column_stack([tangent[:,1],-tangent[:,0]])
        if Polygon(expanded).is_valid:
            points = expanded
    points,original = round_tips(points,original,ports)
    delta = points-original
    if np.linalg.norm(delta,axis=1).max() > SEA_LIMIT:
        raise ValueError(f"Excessive marine displacement at {path.bounds}")
    if not Polygon(points).is_valid:
        raise ValueError(f"Invalid visual coast at {path.bounds}")
    return points,original,float(np.linalg.norm(delta,axis=1).max())


def clip_banks(points, rays, land_width, sea_width, tree):
    """Stop the shoal before the opposite island and the beach before the
    far side of the same headland. Use the actual rounded geometry; both
    limits can then be found with one signed segment intersection query.
    """
    # Search past the requested width so clipping begins gradually rather
    # than popping from full to half width where the far bank is just in range.
    # Feathered tails may meet, but the solid edge cannot cross the strait.
    fade = .72
    lines = shapely.linestrings(np.stack([points-rays*sea_width[:,None]/fade,
                                          points+rays*land_width[:,None]/fade],axis=1))
    row, edge = tree.query(lines,predicate="intersects")
    hits = shapely.intersection(lines[row],tree.geometries[edge])
    delta = np.column_stack([shapely.get_x(hits),shapely.get_y(hits)]) - points[row]
    signed = np.sum(delta*rays[row],axis=1)/np.sum(rays[row]**2,axis=1)
    for direction, width in [(1.,land_width),(-1.,sea_width)]:
        ahead = direction*signed > 1e-6
        np.minimum.at(width,row[ahead],fade*direction*signed[ahead])
    return int(np.sum(np.abs(signed)>1e-6))


def bake(scenario):
    source = json.loads((scenario / "map.json").read_text(encoding="utf-8-sig"))
    raw = json.loads((scenario / "polygons.json").read_text())["polygons"]
    land = shapely.union_all([Polygon(r) for pid, rings in raw.items()
                              if not source["provinces"][pid].get("water") for r in rings])
    land = shapely.orient_polygons(land)
    # All selected lakes are inland. Clipping them against province seams would
    # split Chuzenji in two and draw false banks along a shared border.
    lakes = shapely.orient_polygons(lake_geometry(scenario))
    dem_file = (Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")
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
    constraints, mouths, ports = coastal_constraints(scenario,raw,source,land)
    profiles = []
    for ring, lake, reverse in rings:
        if lake:
            points, rounding, rollback = centerline(ring, reverse)
            original = points
        else:
            points, original, rounding = sea_centerline(ring,constraints,ports)
            rollback = False
        if len(points) < 3:
            continue
        maximum_rounding = max(maximum_rounding, rounding)
        rollbacks += int(rollback)
        profiles.append((points,original,lake))

    segments = [np.stack((p,np.roll(p,-1,axis=0)),axis=1) for p,_,_ in profiles]
    tree = shapely.STRtree(shapely.linestrings(np.concatenate(segments)))
    for points,original,lake in profiles:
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
        # UV.y marks the old coast in local signed distance. Opaque coverage
        # only extends as far as necessary to conceal the old corner.
        offset = np.sum((original-points)*normal,axis=1)
        profile = np.ones(len(points))
        if not lake:
            # Leave a gap for the animated mouths rendered below this mesh.
            samples = shapely.points(points)
            dist = shapely.distance(samples,mouths.geometries[mouths.nearest(samples)])
            profile = .48*np.clip((2.3-dist)/1.62,0.,1.)
            land_width += 1.05 + np.maximum(0.,offset)
            sea_width = np.maximum(sea_width,1.8 + np.maximum(0.,-offset))
        width_limits += clip_banks(points,normal*miter[:,None],land_width,sea_width,tree)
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
                vertices.append([*position, distance, offset[j], land_width[j]/(2 if lake else 5), sea_width[j]/8, profile[j], rock[j]])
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
                "source_sha256":{p.name:sha(p) for p in [scenario/"polygons.json",scenario/"map.json",*lake_sources(scenario),dem_file,
                                                       scenario/"harbors.json",scenario/"roads.json",scenario/"rivers.json"]},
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
