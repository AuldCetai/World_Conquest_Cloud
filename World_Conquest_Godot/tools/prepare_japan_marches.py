"""Bake reversible visual marches for every playable Japan neighbour pair."""
import argparse
from collections import defaultdict
import hashlib
import heapq
import json
import math
from pathlib import Path
import struct

from japan_road_links import land_pairs
from japan_strait_paths import strait_paths


SCENARIO = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"


def road_graph(roads):
    graph = defaultdict(list)
    for edge in roads["edges"]:
        a, b = edge["from"], edge["to"]
        points = edge["points"]
        length = sum(map(math.dist, points, points[1:]))
        graph[a].append((b, length, points))
        graph[b].append((a, length, points[::-1]))
    return graph


def path(graph, towns, start, end):
    # Reuse the exact rendered vertices, including river decks and junctions.
    # Prefer the nearest pass over an unrelated town's main street.
    best = {start: 0.}
    queue = [(0., start)]
    parent = {}
    while queue:
        distance, node = heapq.heappop(queue)
        if node == end:
            pieces = []
            while node != start:
                node, points = parent[node]
                pieces.append(points)
            merged = [pieces[-1][0]]
            for part in reversed(pieces):
                if merged[-1] != part[0]:
                    raise ValueError(f"Unconnected junction on {start} to {end}")
                merged.extend(part[1:])
            return merged
        if best[node] != distance:
            continue
        for other, length, points in graph[node]:
            cost = distance + length + (30. if other in towns and other != end else 0.)
            if cost < best.get(other, math.inf):
                best[other] = cost
                parent[other] = node, points
                heapq.heappush(queue, (cost, other))
    raise ValueError(f"Missing land route from {start} to {end}")


def bake(folder):
    blob = (folder / "roads.json").read_bytes()
    roads = json.loads(blob)
    nodes = {n["id"]: n for n in roads["nodes"]}
    world = json.loads((folder / "map.json").read_bytes())
    sites = json.loads((folder / "settlement_sites.json").read_bytes())
    graph = road_graph(roads)
    pairs = land_pairs(world, sites)
    crossings = [(a,b) for a,b in pairs if nodes[a]["landmass"] != nodes[b]["landmass"]]
    sea = strait_paths(folder, roads, crossings)
    if set(crossings) != sea.keys():
        raise ValueError("Incomplete strait paths")
    data = bytearray(b"JMR1" + hashlib.sha256(blob).hexdigest().encode())
    data.extend(struct.pack("<I", len(pairs)))
    vertices = 0
    for a,b in pairs:
        if (a,b) in sea:
            approach = path(graph, sites, a, "landing:"+a)
            water = sea[a,b]
            exit_path = path(graph, sites, "landing:"+b, b)
            if approach[-1] != water[0] or exit_path[0] != water[-1]:
                raise ValueError(f"Landing mismatch on {a} to {b}")
            points = approach + water[1:] + exit_path[1:]
        else:
            points = path(graph, sites, a, b)
        if math.dist(points[0],sites[a][2:4]) > .00002 or math.dist(points[-1],sites[b][2:4]) > .00002:
            raise ValueError(f"Route misses a settlement on {a} to {b}")
        key = (a+"|"+b).encode()
        data.extend(struct.pack("<I",len(key)) + key)
        data.extend(struct.pack("<I",len(points)))
        for x,y in points:
            data.extend(struct.pack("<ff",x,y))
        vertices += len(points)
    print(f"{len(pairs)} neighbour pairs, {len(sea)} straits, {vertices} points, {len(data)} bytes")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = SCENARIO / "march_routes.bin"
    body = bake(SCENARIO)
    if args.check:
        if target.read_bytes() != body:
            raise ValueError("Rebake the army routes after changing roads or landings")
    else:
        target.write_bytes(body)
