"""Offline visual roads on the real Japan DEM; no campaign movement changes.

These are deterministic geographic reconstructions, not surveyed historical
roads. All rendered town anchors are terminals. Relief-weighted neighbour paths
and an inland network per island favour low passes/valleys, share trunks,
and keep each occupied landmass independent. Mapped lake polygons are
explicit obstacles. The shipped JSON is sufficient for the retained renderer.

Requires numpy, Pillow, Shapely >= 2. First lake extraction also uses PyShp.
    python tools/prepare_japan_roads.py --vendor PATH_TO_GIS_PACKAGES
First extraction: append --lakes-zip PATH_TO_ne_10m_lakes.zip
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import heapq
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 3000, 2400
GRID = 3.0
MAX_RADIUS = .29  # .44 surface + .06 shoulder, plus .01 precision guard.


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def parts(shape):
    return [p for p in shapely.get_parts(shape) if p.geom_type == "Polygon" and p.area > 0]


def prepare_lake_source(folder, archive):
    path = folder / "source_geography/natural_earth_lakes.geojson"
    if archive:
        import shapefile
        features = []
        reader = shapefile.Reader(str(archive))
        for item in reader.iterShapeRecords():
            west, south, east, north = item.shape.bbox
            if east < 128.5 or west > 146.3 or north < 29.7 or south > 45.8:
                continue
            geo = item.shape.__geo_interface__
            shape = shapely.geometry.shape(geo)
            if not shape.is_valid:
                shape = shapely.make_valid(shape)
            projected = shapely.ops.transform(lambda x, y, z=None: ((np.asarray(x)-128.5)*WIDTH/17.8,
                (45.8-np.asarray(y))*HEIGHT/16.1), shape)
            features.append({"type": "Feature", "geometry": shapely.geometry.mapping(projected),
                "properties": {"name": item.record.as_dict().get("name"), "source": "Natural Earth 5.0.0"}})
        write_json(path, {"type": "FeatureCollection", "coordinate_system": "game-world-xy",
            "source_archive_sha256": digest(archive), "source_url": "https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-lakes/",
            "license": "Natural Earth public domain", "features": features})
    if not path.exists():
        raise ValueError("Offline Natural Earth Japanese lakes excerpt required; use --lakes-zip on first run")



class Dem:
    def __init__(self, path):
        self.data = np.asarray(Image.open(path), dtype=np.float64) - 12000.
        self.h, self.w = self.data.shape

    def sample(self, points):
        points = np.asarray(points, dtype=np.float64)
        x = np.clip(points[:, 0]*self.w/WIDTH-.5, 0, self.w-1.00001)
        y = np.clip(points[:, 1]*self.h/HEIGHT-.5, 0, self.h-1.00001)
        ix, iy = x.astype(int), y.astype(int)
        tx, ty = x-ix, y-iy
        return (self.data[iy, ix]*(1-tx)*(1-ty) + self.data[iy, ix+1]*tx*(1-ty)
            + self.data[iy+1, ix]*(1-tx)*ty + self.data[iy+1, ix+1]*tx*ty)


class Union:
    def __init__(self, count):
        self.parent = list(range(count))

    def find(self, item):
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        self.parent[b] = a
        return True


def port_for(poly, towns, dem):
    # Sample actual exterior coast, then step inland. Lake holes are never ports.
    safe = poly.buffer(-MAX_RADIUS-.03)
    shore = poly.exterior
    count = max(24, min(1600, math.ceil(shore.length/3)))
    coast = [shore.interpolate(shore.length*i/count) for i in range(count)]
    candidates = [shapely.ops.nearest_points(p, safe)[1] for p in coast]
    xy = np.array([(p.x, p.y) for p in candidates])
    heights = np.maximum(0, dem.sample(xy))
    best = None
    for i, point in enumerate(candidates):
        distance, town = min((point.distance(Point(t["point"])), t["id"]) for t in towns)
        # A low coastal landing reasonably close to settlement, rather than a
        # long high-cliff route toward an arbitrary compass direction.
        cost = distance*(1.+heights[i]/600.) + heights[i]*.05
        candidate = (cost, point.x, point.y, town)
        if best is None or candidate < best:
            best = candidate
    return {"id": "port:"+best[3], "kind": "port", "province": best[3],
        "point": [best[1], best[2]], "landmass": towns[0]["landmass"],
        "town": best[3], "kind_detail": "inland_shore_terminus"}


def make_graph(poly, terminals, dem, step, rivers):
    legal = poly.buffer(-MAX_RADIUS)
    shapely.prepare(legal)
    west, north, east, south = legal.bounds
    gx0, gy0 = math.floor(west/step), math.floor(north/step)
    nx, ny = math.ceil(east/step)-gx0+1, math.ceil(south/step)-gy0+1
    yy, xx = np.mgrid[0:ny, 0:nx]
    xy = np.column_stack(((xx.ravel()+gx0+.5)*step, (yy.ravel()+gy0+.5)*step))
    # Local jitter breaks long lattice diagonals and keeps the paths from
    # sharing a grid with the DEM-derived stream centrelines.
    xy += np.random.default_rng(140021).uniform(-.17*step, .17*step, xy.shape)
    keep = shapely.contains_xy(legal, xy[:, 0], xy[:, 1])
    xy = xy[keep]
    raster = np.full((ny, nx), -1, dtype=np.int32)
    raster.ravel()[keep] = np.arange(len(xy))
    links = []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        ya, yb = max(0, -dy), min(ny, ny-dy)
        xa, xb = max(0, -dx), min(nx, nx-dx)
        a = raster[ya:yb, xa:xb].ravel()
        b = raster[ya+dy:yb+dy, xa+dx:xb+dx].ravel()
        valid = (a >= 0) & (b >= 0)
        a, b = a[valid], b[valid]
        segment = shapely.linestrings(np.stack((xy[a], xy[b]), axis=1))
        valid = shapely.covers(legal, segment)
        links.extend(zip(a[valid].tolist(), b[valid].tolist()))
    coordinates = xy.tolist()
    # Towns can be coastal: their connectors use their own exact clearance;
    # normal cartographic sites are far enough inland for the full road width.
    for terminal in terminals:
        start = np.asarray(terminal["point"])
        order = np.argsort(np.sum((xy-start)**2, axis=1))[:96]
        node = len(coordinates)
        terminal["graph_node"] = node
        coordinates.append(start.tolist())
        connected = 0
        for neighbor in order:
            line = LineString([start, xy[neighbor]])
            if legal.covers(line):
                links.append((node, int(neighbor)))
                connected += 1
                if connected >= 8:
                    break
        # Tiny islands may have no raster sample but two terminal points can
        # still share a completely dry direct connector.
        for previous in terminals:
            if previous is terminal:
                break
            if legal.covers(LineString([start, previous["point"]])):
                if np.linalg.norm(start-np.asarray(previous["point"])) <= step*3 or not connected:
                    links.append((node, previous["graph_node"]))
    xy = np.asarray(coordinates)
    heights = np.maximum(0, dem.sample(xy))
    adjacency = [[] for _ in coordinates]
    pairs = np.asarray(links, dtype=int)
    midpoints = (xy[pairs[:, 0]]+xy[pairs[:, 1]])*.5
    middle_heights = np.maximum(0, dem.sample(midpoints))
    water_cost = rivers.cost(xy, pairs)
    for pair_index, (a, b) in enumerate(links):
        length = math.dist(coordinates[a], coordinates[b])
        if length < 1.e-7:
            cost = .00001
        else:
            midpoint = middle_heights[pair_index]
            grade = max(abs(heights[a]-midpoint), abs(heights[b]-midpoint))/(length*.5*640.)
            average_height = (heights[a]+2*midpoint+heights[b])*.25
            if length > step*1.5:
                # Terminal attachments must not jump over a ridge just because
                # both endpoints happen to sit in low ground.
                sections = max(2, math.ceil(length/1.5))
                samples = np.linspace(xy[a], xy[b], sections+1)
                local = np.maximum(0, dem.sample(samples))
                grade = max(grade, float(np.max(np.abs(np.diff(local))))/(length/sections*640.))
                average_height = float(np.mean(local))
            if grade > .55:
                continue
            cost = length*(1.+average_height*.0006+18.*grade+200.*grade*grade)
        cost += water_cost[pair_index]
        adjacency[a].append((b, cost))
        adjacency[b].append((a, cost))
    return xy, adjacency, legal


def route_network(xy, adjacency, terminals, pairs):
    count = len(xy)
    distance = np.full(count, np.inf)
    parent = np.full(count, -1, dtype=np.int32)
    source = np.full(count, -1, dtype=np.int32)
    queue = []
    for label, terminal in enumerate(terminals):
        node = terminal["graph_node"]
        source[node] = label
        distance[node] = 0.
        heapq.heappush(queue, (0., node))
    while queue:
        dist, node = heapq.heappop(queue)
        if dist != distance[node]:
            continue
        for other, cost in adjacency[node]:
            candidate = dist+cost
            if candidate < distance[other]:
                distance[other] = candidate
                source[other] = source[node]
                parent[other] = node
                heapq.heappush(queue, (candidate, other))
    boundaries = {}
    for a, links in enumerate(adjacency):
        for b, cost in links:
            if b <= a or source[a] < 0 or source[b] < 0 or source[a] == source[b]:
                continue
            pair = tuple(sorted((int(source[a]), int(source[b]))))
            candidate = (float(distance[a]+cost+distance[b]), a, b)
            if pair not in boundaries or candidate < boundaries[pair]:
                boundaries[pair] = candidate
    from japan_road_links import connect_neighbours
    ordered = sorted(boundaries.items(), key=lambda item: (item[1], item[0]))
    union = Union(len(terminals))
    for (a,b), _ in ordered:
        union.join(a,b)
    if len({union.find(i) for i in range(len(terminals))}) != 1:
        return None
    used = connect_neighbours(xy, adjacency, terminals, pairs, ordered)
    vertices = {node for edge in used for node in edge}
    return used, len(used)-len(vertices)+1


def curved(points, factor):
    if len(points) < 3 or factor == 0:
        return points
    result = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        a, b, c = np.array(a), np.array(b), np.array(c)
        incoming, outgoing = b-a, c-b
        la, lc = np.linalg.norm(incoming), np.linalg.norm(outgoing)
        radius = min(3., la*factor, lc*factor)
        first, last = b-incoming/la*radius, b+outgoing/lc*radius
        result.append(first.tolist())
        for t in (.25, .5, .75, 1.):
            result.append(((1-t)**2*first+2*(1-t)*t*b+t*t*last).tolist())
    result.append(points[-1])
    return result


def compress(xy, used, terminals, landmass, poly, rivers):
    graph = defaultdict(set)
    for a, b in used:
        graph[a].add(b); graph[b].add(a)
    mandatory = {t["graph_node"]: t for t in terminals}
    ends = set(mandatory) | {node for node, links in graph.items() if len(links) != 2}
    nodes = {}
    def name(node):
        if node not in nodes:
            record = mandatory.get(node)
            nodes[node] = {"id": record["id"] if record else "j:%d:%d" % (landmass, node),
                "kind": record["kind"] if record else "junction", "point": [round(float(v), 5) for v in xy[node]], "landmass": landmass}
            if record and "province" in record:
                nodes[node]["province"] = record["province"]
        return nodes[node]["id"]
    done = set(); edges = []
    for first in sorted(ends):
        for second in sorted(graph[first]):
            key = tuple(sorted((first, second)))
            if key in done:
                continue
            path = [first, second]; usage = used[key]; done.add(key)
            previous, current = first, second
            while current not in ends:
                other = next(node for node in graph[current] if node != previous)
                key = tuple(sorted((current, other)))
                done.add(key); usage = max(usage, used[key]); path.append(other)
                previous, current = current, other
            raw = LineString(xy[path])
            width = min(.44, .27+.025*math.log2(1+usage))
            radius = width*.5+.06
            simpler = raw.simplify(.70)
            if not poly.covers(simpler.buffer(radius, quad_segs=5)):
                simpler = raw
            line = raw
            baseline = rivers.penalty(raw)
            for factor in (.46, .29, .12, 0.):
                candidate = LineString(curved(list(simpler.coords), factor)).simplify(.065)
                if candidate.is_simple and poly.covers(candidate.buffer(radius+.00002, quad_segs=5)) and rivers.penalty(candidate) <= baseline + .3:
                    line = candidate; break
            points = [[round(float(v), 5) for v in p] for p in line.coords]
            if not poly.covers(LineString(points).buffer(radius, quad_segs=5)):
                points = [[round(float(v), 6) for v in p] for p in raw.coords]
            edges.append({"id": "road:%d:%d" % (landmass, len(edges)), "from": name(first), "to": name(current),
                "points": points, "width_map_units": round(width, 5), "landmass": landmass, "shared_routes": usage})
    return list(nodes.values()), edges


def soften_switchbacks(edges, dry, rivers):
    # A safety fallback to the raw grid, or a terminal attached a few steps
    # behind a junction, can leave a sharp reversal on an otherwise smooth
    # road. Round these corners locally, preserving every shared endpoint.
    tree = shapely.STRtree([LineString(e["points"]) for e in edges])
    shapely.prepare(dry)
    for index, edge in enumerate(edges):
        points = edge["points"]
        radius = edge["width_map_units"] * .5 + .06
        for i in range(len(points)-2, 0, -1):
            a, b, c = points[i-1:i+2]
            before, after = np.subtract(b, a), np.subtract(c, b)
            dot = np.dot(before, after)
            scale = np.linalg.norm(before) * np.linalg.norm(after)
            if dot >= .60 * scale:
                continue
            # A very acute spur between two nearby junctions can disappear
            # entirely. Never cut across a channel, the coast or another road.
            choices = []
            if dot < 0:
                choices.append([a,c])
            for factor in (.45, .26):
                choices.append(list(LineString(curved([a,b,c],factor)).simplify(.015).coords))
            for choice in choices:
                section = LineString(choice)
                if rivers.penalty(section) > .0 or not dry.covers(section.buffer(radius+.002)):
                    continue
                corridor = Polygon([a,b,c])
                if any(other != index and not tree.geometries[other].touches(corridor)
                       for other in tree.query(corridor, predicate="intersects")):
                    continue
                trial = points[:i] + [[round(x,6),round(y,6)] for x,y in choice[1:-1]] + points[i+1:]
                if LineString(trial).is_simple:
                    points = trial
                    break
        edge["points"] = points


def weld_crossings(nodes, edges):
    # Eight-neighbour grid diagonals and independently rounded gentle bends can
    # cross away from an original grid vertex. Node the finished geometry, so
    # every visible meeting is also an exact shared topological junction.
    originals = [LineString(edge["points"]) for edge in edges]
    tree = shapely.STRtree(originals)
    merged = shapely.union_all(originals)
    lines = sorted([line for line in shapely.get_parts(merged) if line.length > .00001],
        key=lambda line: (min(line.coords[0], line.coords[-1]), max(line.coords[0], line.coords[-1]), line.length))
    records = {tuple(round(v, 6) for v in node["point"]): node for node in nodes}
    selected = {}; result = []
    for line in lines:
        origin = edges[int(tree.nearest(line.interpolate(.5, normalized=True)))]
        points = [[round(v, 6) for v in p] for p in line.coords]
        endpoint_ids = []
        for point in (points[0], points[-1]):
            key = tuple(point)
            if key not in records:
                records[key] = {"id": "cross:%06d" % len(records), "kind": "junction", "point": point, "landmass": origin["landmass"]}
            record = records[key]
            selected[record["id"]] = record
            endpoint_ids.append(record["id"])
        result.append({**origin, "id": "road:%06d" % len(result), "from": endpoint_ids[0], "to": endpoint_ids[1], "points": points})
    return sorted(selected.values(), key=lambda n: n["id"]), result


def main(args):
    folder = args.scenario
    world = json.loads((folder/"map.json").read_text(encoding="utf-8"))
    geometry = json.loads((folder/"polygons.json").read_text(encoding="utf-8"))["polygons"]
    sites = json.loads((folder/"settlement_sites.json").read_text())
    original = shapely.union_all([Polygon(r) for pid, rings in geometry.items()
        if not world["provinces"][pid].get("water") for r in rings if len(r) >= 3])
    land = original.buffer(.002).buffer(-.002)
    from japan_lake_water import lake_geometry, lake_sources
    prepare_lake_source(folder, args.lakes_zip)
    lakes = lake_geometry(folder)
    dry = land.difference(lakes)
    masses = sorted(parts(dry), key=lambda p: (-p.area, p.centroid.x, p.centroid.y))
    dem_path = (Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")
    dem = Dem(dem_path)
    groups = defaultdict(list)
    for pid, site in sorted(sites.items()):
        point = Point(site[2:4])
        index = next((i for i, poly in enumerate(masses) if poly.covers(point)), None)
        if index is None:
            raise ValueError("Rendered town lies in external lake/sea: "+pid)
        groups[index].append({"id": pid, "kind": "town", "province": pid, "point": site[2:4], "landmass": index})
    from japan_road_links import RiverCrossings, land_pairs, ferry_terminals
    rivers = RiverCrossings(json.loads((folder/"rivers.json").read_text(encoding="utf-8"))["rivers"])
    pairs = land_pairs(world, sites)
    pairs += ferry_terminals(groups, masses, pairs, rivers)
    all_nodes, all_edges, ports, network = [], [], [], []
    for mass, towns in sorted(groups.items()):
        poly = masses[mass]
        port = port_for(poly, [t for t in towns if t["kind"] == "town"], dem)
        terminals = towns+[port]
        result = None
        for step in (GRID, GRID*.5, GRID*.25):
            xy, adjacency, legal = make_graph(poly, terminals, dem, min(step, max(.3, math.sqrt(poly.area)/12.)), rivers)
            result = route_network(xy, adjacency, terminals, pairs)
            if result is not None:
                break
        if result is None:
            raise ValueError("Could not connect all towns on landmass %d" % mass)
        used, loops = result
        nodes, edges = compress(xy, used, terminals, mass, poly, rivers)
        all_nodes.extend(nodes); all_edges.extend(edges)
        ports.append({k: v for k, v in port.items() if k != "graph_node"})
        network.append({"landmass": mass, "towns": sum(n["kind"] == "town" for n in towns), "loops": loops, "routing_nodes": len(xy), "step": step})
        print("landmass", mass, "towns", len(towns), "roads", len(edges), "grid", len(xy), flush=True)
    soften_switchbacks(all_edges, dry, rivers)
    all_nodes, all_edges = weld_crossings(all_nodes, all_edges)
    source = {name: digest(folder/name) for name in ("map.json", "polygons.json", "settlement_sites.json", "rivers.json")}
    source["japan_dem_z8.png"] = digest(dem_path)
    source.update({path.name: digest(path) for path in lake_sources(folder)})
    result = {"schema": 1, "map_id": "japan_1400", "width": WIDTH, "height": HEIGHT, "world_rect": [0,0,WIDTH,HEIGHT],
        "nodes": all_nodes, "edges": all_edges, "ports": ports, "landmasses": network,
        "provenance": {"method": "deterministic DEM-weighted sparse reconstruction, not surveyed historical roads",
            "routing": "Neighbour paths with relief and river costs, shared valley trunks and dry strait approaches",
            "elevation_metres_per_world_unit": 640, "source_sha256": source,
            "town_anchor": "settlement_sites[province][2:4]", "shoulder_padding": .06,
            "island_policy": "separate connected land network, dry shore terminus, no over-water connection"}}
    qa = validate(result, dry, original, lakes, sites, dem)
    if not qa["ok"]:
        raise ValueError(json.dumps(qa))
    write_json(folder/"roads.json", result)
    write_json(args.report, qa)
    print(json.dumps({"sha256": digest(folder/"roads.json"), **qa}), flush=True)


def validate(data, dry, original, lakes, sites, dem):
    adjacency = defaultdict(set)
    nodes = {n["id"]: n for n in data["nodes"]}
    bad_endpoints, outside_length, outside_area, lake_length = 0, 0., 0., 0.
    grades = []; total_length = 0.
    # Match the scenario's existing river bake: close only sub-.002 source
    # boundary seams. Keep the unadjusted measurement in the QA report too.
    original_guard, dry_guard = original.buffer(.002), dry.buffer(.00001)
    shapely.prepare(original_guard); shapely.prepare(dry_guard)
    raw_guard = original.buffer(.00001)
    shapely.prepare(raw_guard)
    raw_outside = 0.
    for edge in data["edges"]:
        a, b = edge["from"], edge["to"]
        adjacency[a].add(b); adjacency[b].add(a)
        line = LineString(edge["points"])
        footprint = line.buffer(edge["width_map_units"]*.5+.06, quad_segs=8)
        if not original_guard.covers(line):
            outside_length += line.difference(original_guard).length
        if not raw_guard.covers(line):
            raw_outside += line.difference(raw_guard).length
        if not dry_guard.covers(footprint):
            outside_area += footprint.difference(dry_guard).area
        lake_length += line.intersection(lakes).length
        bad_endpoints += math.dist(edge["points"][0], nodes[a]["point"]) > .00002 or math.dist(edge["points"][-1], nodes[b]["point"]) > .00002
        total_length += line.length
        samples = np.array([line.interpolate(i*line.length/max(1, math.ceil(line.length/1.5))).coords[0]
            for i in range(max(1, math.ceil(line.length/1.5))+1)])
        heights = dem.sample(samples)
        lengths = np.linalg.norm(np.diff(samples, axis=0), axis=1)
        grades.extend((np.abs(np.diff(heights))/(np.maximum(lengths, .00001)*640.)).tolist())
    components = {}; next_id = 0
    for start in nodes:
        if start in components:
            continue
        stack = [start]
        while stack:
            node = stack.pop()
            if node in components:
                continue
            components[node] = next_id
            stack.extend(adjacency[node]-components.keys())
        next_id += 1
    per_mass = defaultdict(set)
    for node in nodes.values():
        per_mass[node["landmass"]].add(components[node["id"]])
    wrong_towns = [pid for pid, site in sites.items() if pid not in nodes or math.dist(nodes[pid]["point"], site[2:4]) > .00002 or not adjacency[pid]]
    lines = [LineString(e["points"]) for e in data["edges"]]
    tree = shapely.STRtree(lines)
    unwelded = 0
    for i, j in tree.query(lines, predicate="intersects").T:
        if i >= j:
            continue
        a, b = data["edges"][i], data["edges"][j]
        common = set((a["from"], a["to"])) & set((b["from"], b["to"]))
        expected = shapely.union_all([Point(nodes[node]["point"]).buffer(.00002) for node in common])
        if not lines[i].intersection(lines[j]).difference(expected).is_empty:
            unwelded += 1
    qa = {"ok": not wrong_towns and not bad_endpoints and not unwelded and outside_length < .0001 and outside_area < .0001 and lake_length < .0001 and all(len(c)==1 for c in per_mass.values()),
        "towns": len(sites), "connected_towns": len(sites)-len(wrong_towns), "land_networks": next_id,
        "occupied_landmasses": len(per_mass), "ports": len(data["ports"]), "nodes": len(nodes), "edges": len(data["edges"]),
        "points": sum(len(e["points"]) for e in data["edges"]), "road_length": round(total_length, 3),
        "outside_original_land_length": outside_length, "outside_dry_footprint_area": outside_area, "in_lake_length": lake_length,
        "source_numerical_seam_tolerance": .002, "raw_unclosed_source_outside_length": raw_outside,
        "bad_endpoints": bad_endpoints, "unwelded_crossings": unwelded, "wrong_towns": wrong_towns, "grade_median": float(np.median(grades)), "grade_p95": float(np.percentile(grades,95)), "grade_max": max(grades)}
    return qa


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path)
    parser.add_argument("--scenario", type=Path, default=ROOT/"data/scenarios/japan_1400")
    parser.add_argument("--lakes-zip", type=Path)
    parser.add_argument("--report", type=Path, default=ROOT.parent.parent.parent/"japan_roads_qa.json")
    args = parser.parse_args()
    if args.vendor:
        sys.path.insert(0, str(args.vendor))
    import numpy as np
    import shapely
    import shapely.geometry
    import shapely.ops
    from shapely.geometry import LineString, Point, Polygon
    from PIL import Image
    main(args)
