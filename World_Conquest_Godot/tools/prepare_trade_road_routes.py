"""Precompute physical-road lengths for every authored trade-hub pair.

Japan uses the actual retained road graph and exact centreline/province clips.
Island markets transfer at existing march landings. The commercial ferry has
no paved length and never creates an extra military adjacency.
World/NA keep working ordinary trade, but have no physical intercity dataset
and explicitly receive no road infrastructure bonus. Development/paved status
is intentionally NOT baked: C++ weights these lengths with the current state.
No C++ filesystem access or per-tick route finding is required.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import heapq
import itertools
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text(value, fallback=""):
    return value if isinstance(value, str) else fallback


def habitable(province):
    if "habitable" in province:
        return province["habitable"] is True
    return province.get("terrain") not in ("Ocean", "Sea Zone") and not province.get("impassable", False) and not province.get("uninhabited", False)


def normalize_centres(world):
    # Match economy_model's sorted nlohmann object order, string/province/centre
    # definitions, invalid-centre fallback and local:owner market fallback.
    provinces = world["provinces"]
    definitions = world.get("market_centres", {})
    first = {}
    for pid, province in sorted(provinces.items()):
        if habitable(province):
            hub = text(province.get("market")) or "local:"+text(province.get("owner"), "Neutral")
            first.setdefault(hub, pid)
    result = {}
    for hub in sorted(first.keys() | definitions.keys()):
        fallback = first.get(hub, "")
        definition = definitions.get(hub)
        if isinstance(definition, str):
            centre = definition
        elif isinstance(definition, dict):
            centre = text(definition.get("province"), text(definition.get("centre"), fallback))
        else:
            centre = fallback
        if centre not in provinces:
            centre = fallback
        if centre:
            result[hub] = centre
    return result


def line_parts(shape):
    if shape.geom_type == "LineString":
        return [shape] if shape.length > 1.e-10 else []
    return [part for child in getattr(shape, "geoms", []) for part in line_parts(child)]


def edge_provinces(road, ids, polygons, tree):
    line = LineString(road["points"])
    remaining = line
    pieces = []
    # A road exactly on a shared boundary has one stable owner for length
    # accounting, rather than counting its length twice.
    for index in sorted(tree.query(line, predicate="intersects"), key=lambda i: ids[i]):
        section = remaining.intersection(polygons[index])
        for part in line_parts(section):
            pieces.append((float(line.project(part.interpolate(.5, normalized=True))), ids[index], part.length))
        remaining = remaining.difference(polygons[index])
        if remaining.is_empty:
            break
    seam_length = 0.
    for part in line_parts(remaining):
        midpoint = part.interpolate(.5, normalized=True)
        index = int(tree.nearest(midpoint))
        # The source road bake closes .002-unit numerical province seams.
        # Never assign a genuine sea/lake gap to a convenient neighbour.
        if part.hausdorff_distance(polygons[index]) > .0021:
            # Hausdorff also measures the whole province back to the tiny line;
            # the directed samples below are the relevant conservative test.
            if any(Point(p).distance(polygons[index]) > .0021 for p in part.coords):
                raise ValueError("Road has unmappable physical gap: "+road["id"])
        pieces.append((float(line.project(midpoint)), ids[index], part.length))
        seam_length += part.length
    pieces.sort()
    weights = defaultdict(float)
    for distance, pid, length in pieces:
        weights[pid] += length
    if abs(sum(weights.values())-line.length) > .00001:
        raise ValueError("Province lengths do not partition road: "+road["id"])
    return dict(weights), [pid for _, pid, _ in pieces], seam_length


def graph_data(folder):
    roads = read(folder/"roads.json")
    world = read(folder/"map.json")
    raw = read(folder/"polygons.json")["polygons"]
    ids = sorted(pid for pid in raw if not world["provinces"][pid].get("water", False))
    polygons = [shapely.union_all([Polygon(r) for r in raw[pid] if len(r)>2]) for pid in ids]
    tree = shapely.STRtree(polygons)
    edges = {}; adjacency = defaultdict(list); seam_length = 0.
    for road in roads["edges"]:
        weights, path, seam = edge_provinces(road, ids, polygons, tree)
        length = LineString(road["points"]).length
        edges[road["id"]] = {"source": road["from"], "target": road["to"], "length": length,
            "province_lengths": weights, "path": path}
        adjacency[road["from"]].append((road["to"], length, road["id"]))
        adjacency[road["to"]].append((road["from"], length, road["id"]))
        seam_length += seam
    for links in adjacency.values():
        links.sort()
    return roads, edges, adjacency, seam_length


def shortest_paths(adjacency, source):
    distance = {source: 0.}; previous = {}; queue = [(0., source)]
    while queue:
        length, node = heapq.heappop(queue)
        if length != distance[node]:
            continue
        for other, cost, edge in adjacency.get(node, []):
            candidate = length+cost
            if candidate < distance.get(other, math.inf):
                distance[other] = candidate
                previous[other] = (node, edge)
                heapq.heappush(queue, (candidate, other))
    return distance, previous


def route_from_tree(source, target, distances, previous, edges):
    if target not in distances:
        return {"available": False, "total_length": 0., "province_lengths": {}, "path": [], "road_path": [], "node_path": [], "reason": "disconnected_land_networks"}
    road_path = []; node_path = [target]
    while node_path[-1] != source:
        node, road = previous[node_path[-1]]
        node_path.append(node); road_path.append(road)
    node_path.reverse(); road_path.reverse()
    weights = defaultdict(float); path = []
    for index, key in enumerate(road_path):
        edge = edges[key]
        for pid, length in edge["province_lengths"].items():
            weights[pid] += length
        sequence = edge["path"] if edge["source"] == node_path[index] else reversed(edge["path"])
        for pid in sequence:
            if not path or path[-1] != pid:
                path.append(pid)
    weights = {pid: round(value, 9) for pid, value in sorted(weights.items())}
    total = round(distances[target], 9)
    if weights:
        largest = max(weights, key=weights.get)
        weights[largest] = round(weights[largest]+total-sum(weights.values()), 9)
    return {"available": True, "total_length": total, "province_lengths": weights, "path": path,
        "road_path": road_path, "node_path": node_path}


def island_route(folder, source, target, roads, edges, trees, sailings):
    """Two independent dry paths. No edge or province is assigned to water."""
    from japan_strait_paths import strait_paths
    outgoing, incoming = trees
    landings = {n["id"]: n["point"] for n in roads["nodes"] if n["kind"] == "landing"}
    # Keep shipping on the nearest pair of real ramps. A longer sailing must
    # never increase the amount of road eligible for an upgrade bonus.
    choices = ((math.dist(landings[a], landings[b]), a, b)
               for a in landings if a in outgoing[0]
               for b in landings if b in incoming[0])
    match = min(choices, default=None)
    if not match:
        return None
    _, a, b = match
    pair = (a.removeprefix("landing:"), b.removeprefix("landing:"))
    if pair not in sailings:
        sailings.update(strait_paths(folder, roads, [pair]))
    points = sailings[pair]
    first = route_from_tree(source, a, *outgoing, edges)
    second = route_from_tree(target, b, *incoming, edges)
    for key in ("road_path", "node_path", "path"):
        second[key].reverse()
    weights = defaultdict(float)
    for leg in (first, second):
        for pid, length in leg["province_lengths"].items():
            weights[pid] += length
    return {"available": True, "total_length": round(first["total_length"] + second["total_length"], 9),
            "province_lengths": dict(sorted(weights.items())), "path": first["path"] + second["path"],
            "road_path": [], "node_path": [], "land_legs": [first, second],
            "sea_leg": {"from": a, "to": b, "points": points, "length": round(LineString(points).length, 9)}}


def prepare(root):
    result = {"schema": 1, "maps": {}}
    report = {}
    for scenario in ("japan_1400", "world_1400", "north_america"):
        folder = root/"data/scenarios"/scenario
        world = read(folder/"map.json")
        centres = normalize_centres(world)
        physical = scenario == "japan_1400" and (folder/"roads.json").exists()
        adapter = {"schema": 1, "map_id": scenario, "market_centres": centres,
            "has_physical_roads": physical, "routes": {}, "source_sha256": {"map.json": digest(folder/"map.json")}}
        if physical:
            roads, edges, adjacency, seams = graph_data(folder)
            adapter["source_sha256"].update({name: digest(folder/name) for name in ("roads.json", "polygons.json")})
            adapter["method"] = "Shortest dry road legs clipped to provinces, with separate unpriced sea transfers between existing landings"
            adapter["numerical_seam_tolerance"] = .0021
            adapter["numerical_seam_length"] = round(seams, 9)
            trees = {hub: shortest_paths(adjacency, pid) for hub, pid in centres.items()}
            sailings = {}
        for a, b in itertools.combinations(sorted(centres), 2):
            common = {"source": a, "target": b, "source_province": centres[a], "target_province": centres[b]}
            if physical:
                values = route_from_tree(centres[a], centres[b], *trees[a], edges)
                if not values["available"]:
                    values = island_route(folder, centres[a], centres[b], roads, edges,
                                          (trees[a], trees[b]), sailings) or values
            else:
                values = {"available": False, "total_length": 0., "province_lengths": {}, "path": [], "road_path": [], "node_path": [], "reason": "no_physical_road_dataset"}
            adapter["routes"][a+"|"+b] = {**common, **values}
        result["maps"][scenario] = adapter
        report[scenario] = {"hubs": len(centres), "pairs": len(adapter["routes"]),
            "available": sum(r["available"] for r in adapter["routes"].values()), "has_physical_roads": physical}
    return result, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.vendor:
        sys.path.insert(0, str(args.vendor))
    import shapely
    from shapely.geometry import LineString, Point, Polygon
    data, report = prepare(args.root)
    encoded = (json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    target = args.root/"data/content/trade_road_routes.json"
    if args.check:
        if target.read_bytes() != encoded:
            raise ValueError("Shipped trade road adapter differs from deterministic bake")
    else:
        target.write_bytes(encoded)
    print(json.dumps({"ok":True,"sha256":hashlib.sha256(encoded).hexdigest(),"bytes":len(encoded),"maps":report}))
