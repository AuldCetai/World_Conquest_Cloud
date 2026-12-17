"""Dry road ribbons and reversible sea / land marches for a Japanese island module."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import shapely as geo
from shapely.ops import nearest_points, substring

from japan_strait_paths import _round_turns, _water_path
from prepare_road_provinces import triangles, clip


NORTH = "JPN-000602"
BASE = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"
# Match intercity_roads_layer.gd, including the two shoulders of an upgraded road.
RADIUS = .295 * .5 + .06
MAX_OVERLAP = .22  # square map units, enough for a single open Y-junction


def _route(start, end, candidates, barrier, sea):
    """Reuse the mainland visibility graph, then bend spans with room to spare."""
    margin = max(15., math.dist(start, end) * .55)
    local = ((candidates >= np.minimum(start, end) - margin) &
             (candidates <= np.maximum(start, end) + margin)).all(axis=1)
    path = _water_path(start, end, candidates[local], barrier)
    if path is None:
        path = _water_path(start, end, candidates, barrier)
    if path is None:
        raise ValueError(f"No safe passage from {start} to {end}")
    rounded = _round_turns(path, barrier)
    points = [rounded[0]]
    for a, b in zip(rounded, rounded[1:]):
        length = math.dist(a, b)
        if length > (7 if sea else 2):
            t = np.linspace(0, 1, min(30, max(7, math.ceil(length / (6 if sea else 1.15)))))[:, None]
            normal = np.array([a[1] - b[1], b[0] - a[0]]) / length
            bend = np.sin(np.pi*t)**2 * (1. + (.15 if sea else .65) * np.cos(np.pi*t))
            bend *= min(12. if sea else 1.35, length * .078)
            for scale in (1., -.85, .45, -.25):
                curve = a + t * (b-a) + normal * bend * scale
                if not barrier.intersects(geo.LineString(curve)):
                    points.extend(curve[1:-1])
                    break
        points.append(b)
    line = geo.LineString(points)
    if not line.is_simple or barrier.intersects(line):
        raise ValueError(f"Unclear route from {start} to {end}")
    return line


def _strip(points):
    """Store a shared miter and running texture distance on either side of each seam."""
    xy = np.asarray(points, dtype=float)
    lengths = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    directions = np.diff(xy, axis=0) / lengths[:, None]
    left = np.vstack((directions[0], directions))
    right = np.vstack((directions, directions[-1]))
    tangent = (left + right) / np.maximum(.25, 1. + np.sum(left * right, axis=1, keepdims=True))
    normals = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    rows = np.column_stack((xy, normals, np.r_[0., np.cumsum(lengths)]))
    if not np.isfinite(rows).all():
        raise ValueError("Degenerate road segment")
    return np.round(rows, 6).tolist()


def _footprint(strip):
    """Same miter offsets and flat ends as the runtime's outer ribbon."""
    points = np.asarray(strip)
    center = points[:, :2]
    margin = points[:, 2:4] * RADIUS
    return geo.Polygon(np.vstack((center - margin, (center + margin)[::-1])))


def _turn(a, b):
    return math.degrees(math.atan2(abs(a[0]*b[1] - a[1]*b[0]), np.dot(a, b)))


def _shared_exit(line, previous, guard):
    """Branch at an existing station if two roads would run on top of each other."""
    path = np.asarray(line.coords)
    surface = _footprint(_strip(path))
    for strip in previous:
        trunk = np.asarray(strip)[:, :2]
        if math.dist(trunk[-1], path[0]) < .00001:
            trunk = trunk[::-1]
        if math.dist(trunk[0], path[0]) > .00001:
            continue
        old = geo.LineString(trunk)
        occupied = _footprint(strip)
        # Near-parallel departures can overlap for metres without ever crossing.
        if surface.intersection(occupied).area < MAX_OVERLAP and not line.crosses(old):
            continue
        options = []
        for i, fork in enumerate(trunk[1:-1], 1):
            if line.distance(geo.Point(fork)) > .85:
                continue
            for j, target in enumerate(path[1:-1], 1):
                spur = target - fork
                if not .85 <= np.linalg.norm(spur) <= 3.35:
                    continue
                opening = _turn(spur, trunk[i+1] - fork)
                arrival = _turn(spur, path[j+1] - target)
                if not 30 <= opening <= 65 or _turn(spur, fork - trunk[i-1]) > 55 or arrival > 30:
                    continue
                # Ease only the reconnecting bend. Keep the actual fork and
                # everything downstream (including the border crossing) fixed.
                bend = _round_turns([fork, target, path[j+1]], guard)
                tail = geo.LineString([*bend[:-1], *path[j+1:]])
                if not tail.is_simple or guard.intersects(tail):
                    continue
                if not old.intersection(tail).equals(geo.Point(fork)):
                    continue
                if _footprint(_strip(tail.coords)).intersection(occupied).area < MAX_OVERLAP:
                    options.append((arrival, i, j, tail))
        if not options:
            raise ValueError(f"No clear road fork near {path[0]}")
        # Prefer the gentlest return to the original route. Only the march
        # includes the shared trunk. The new mesh starts exactly at its fork.
        _, i, _, tail = min(options)
        return trunk[:i].tolist(), tail
    return [], line


def _land_route(a, b, towns, districts, strips):
    # Plan within just these two districts. Even the .06 verge outside the
    # .295 carriageway must stay on the island, including the narrow passes.
    island = districts[a].union(districts[b])
    guard = island.envelope.buffer(1).difference(island.buffer(-.26))
    geo.prepare(guard)
    for clearance in (.85, .38, .28):
        candidates = geo.get_coordinates(island.buffer(-clearance).simplify(.05))
        try:
            line = _route(towns[a], towns[b], candidates, guard, False)
            break
        except ValueError:
            if clearance == .28:
                raise
    trunk, line = _shared_exit(line, strips[a], guard)
    approach, reverse = _shared_exit(geo.reverse(line), strips[b], guard)
    line = geo.reverse(reverse)
    # Split the path at the exact shared border so both the shader and
    # right-click picking use the local owner's province on each side.
    hits = geo.get_coordinates(line.intersection(districts[a].boundary))
    chain = [0., *sorted(set(line.project(geo.Point(p)) for p in hits)), line.length]
    points = [line.coords[0]]
    seams = [0]
    for s, t in zip(chain, chain[1:]):
        points.extend(list(substring(line, s, t).coords)[1:])
        seams.append(len(points)-1)
    if len(seams) < 3 or len(seams)%2 == 0:
        raise ValueError(f"Missing land border on {a} to {b}")
    rows = _strip(points)
    for i, (start, end) in enumerate(zip(seams, seams[1:])):
        pid = (a, b)[i%2]
        strip = rows[start:end+1]
        if not districts[pid].buffer(.00001).covers(geo.LineString([v[:2] for v in strip])):
            raise ValueError(f"Road assigned to wrong district {pid}")
        strips[pid].append(strip)
    return trunk + [v[:2] for v in rows] + approach[::-1]


def _validate_roads(strips, land, land_marches):
    """Reject doubled pavement, wet shoulders and shortcuts off the rendered roads."""
    footprints = {}
    edges = set()
    for pid, pieces in strips.items():
        for i, piece in enumerate(pieces):
            label = f"{pid}[{i}]"
            surface = _footprint(piece)
            if not surface.is_valid or not land.covers(surface):
                raise ValueError(f"Folded or wet road at {label}")
            for other, existing in footprints.items():
                if existing.intersects(surface) and existing.intersection(surface).area >= MAX_OVERLAP:
                    raise ValueError(f"Overlapping road shoulders at {other} and {label}")
            footprints[label] = surface
            for p, q in zip(piece, piece[1:]):
                edges.add(frozenset((tuple(p[:2]), tuple(q[:2]))))
    for pair, path in land_marches.items():
        for p, q in zip(path, path[1:]):
            if frozenset((tuple(p), tuple(q))) not in edges:
                raise ValueError(f"March leaves the roads on {pair} at {p}")


def _bake_mesh(region, strips, districts):
    """Clip both sides of each continuous ribbon using Japan's native road format."""
    # Reconnect strips across district seams before calculating the cap fans.
    # A branch sharing the middle of a trunk needs no extra half-circle.
    runs = [strip for pieces in strips.values() for strip in pieces]
    tails = {tuple(strip[0]):strip for strip in runs if strip[0][4] > 0}
    edges = []
    for strip in runs:
        if strip[0][4] > 0: continue
        line = list(strip)
        while tuple(line[-1]) in tails:
            line.extend(tails.pop(tuple(line[-1]))[1:])
        edges.append(dict(points=[v[:2] for v in line], width_map_units=.295))
    if tails:
        raise ValueError("Unconnected cross-border road")
    forks = {tuple(q) for edge in edges for q in edge["points"][1:-1]}
    ids = list(strips)
    shapes = [districts[pid] for pid in ids]
    binary = bytearray()
    meshes = {}
    for layer, extra in [("shoulders",.06),("surface",0.)]:
        tri, uv = triangles({"edges":edges},extra)
        keep = [not attr[6] or tuple(face[0]) not in forks for face, attr in zip(tri,uv)]
        vertices, indices, qa = clip(tri[keep],uv[keep],shapes)
        if qa["outside_province_area"] > 1e-6:
            raise ValueError(f"Wet {layer} in {region.name} road mesh: {qa}")
        meshes[layer] = [len(binary), len(vertices), indices.size]
        binary += vertices.tobytes() + indices.tobytes()
    target = region/"roads.bin"
    target.write_bytes(binary)
    return dict(path="res://data/regions/"+region.name+"/roads.bin", ids=ids,
                sha256=hashlib.sha256(binary).hexdigest(), **meshes)


def build(region, provinces, harbors):
    """Return fields for geometry.json. All pathfinding is done offline."""
    coasts = json.loads((region / "coasts.json").read_bytes())
    islands = {c["name"]: [geo.Polygon(r) for r in c["rings"]] for c in coasts}
    # Nakanoshima's existing landing is upstream of the module boundary.
    base = json.loads((BASE / "polygons.json").read_bytes())["polygons"][NORTH]
    north = [geo.Polygon(ring) for ring in base]
    land = geo.union_all(north + [p for parts in islands.values() for p in parts])
    guard = land.buffer(.2, quad_segs=4)
    offshore = land.buffer(.95, quad_segs=6)
    candidates = np.unique(geo.get_coordinates(offshore.simplify(.28)), axis=0)
    geo.prepare(guard)
    roads = json.loads((BASE / "roads.json").read_bytes())
    approach = next(e["points"] for e in roads["edges"]
                    if e["from"] == NORTH and e["to"] == "landing:" + NORTH)
    sea = nearest_points(geo.Point(approach[-1]), offshore.boundary)[1]
    approaches = {NORTH: [*approach, list(sea.coords[0])]}
    strips = defaultdict(list)
    towns, districts = {}, {}
    for h in harbors:
        pid = h["province"]
        town = np.asarray(h["connector"][0])
        towns[pid] = town
        districts[pid] = next(p for p in islands[provinces[pid]["name"]] if p.contains(geo.Point(town)))
        drive = geo.LineString(h["connector"])
        if not districts[pid].covers(drive):
            raise ValueError(f"Wet driveway in {pid}")
        strips[pid].append(_strip(h["connector"]))
        h["public_road"] = True  # One retained road even before the harbor is built.
        normal = np.array([-math.sin(h["angle"]), math.cos(h["angle"])])
        buoy = np.asarray(h["point"]) + normal * h["scale"] * 3.8
        approaches[pid] = [*h["connector"], h["point"], np.round(buoy, 6).tolist()]

    marches, land_marches = {}, {}
    pairs = {tuple(sorted((pid, n))) for pid, row in provinces.items()
             if pid in approaches for n in row["neighbors"] if n in approaches and n != pid}
    for a, b in sorted(pairs):
        if a != NORTH and districts[a].boundary.intersection(districts[b].boundary).length > .001:
            line = _land_route(a, b, towns, districts, strips)
            land_marches[a + "|" + b] = line
        else:
            start = np.asarray(approaches[a][-1])
            end = np.asarray(approaches[b][-1])
            voyage = _route(start, end, candidates, guard, True)
            line = approaches[a] + np.round(voyage.coords, 6).tolist()[1:-1] + approaches[b][::-1]
        if not geo.LineString(line).is_simple:
            raise ValueError(f"March loops on {a} to {b}")
        marches[a + "|" + b] = line
    _validate_roads(strips, land, land_marches)
    return {"road_paths": dict(strips), "march_routes": marches,
            "road_mesh": _bake_mesh(region, strips, districts)}
