"""Bake the Japan regional road LOD from existing routes. No game state is used."""
import hashlib
import heapq
import json
import math
import struct
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def select(roads, scenario):
    """Join spaced town anchors via shortest existing paths, favouring busy roads."""
    graph = defaultdict(list)
    for i, e in enumerate(roads["edges"]):
        length = sum(map(math.dist, e["points"], e["points"][1:]))
        cost = length / (1 + .21 * math.log(e["shared_routes"]))
        graph[e["from"]].append((cost, e["to"], i))
        graph[e["to"]].append((cost, e["from"], i))
    capitals = {v.get("capital_province") for v in scenario["countries"].values()}
    towns = [n for n in roads["nodes"] if n["kind"] == "town"]
    def priority(n):
        p = scenario["provinces"][n["id"]]
        market = p.get("name", "").lower() == p.get("market")
        return (not market, n["id"] not in capitals, -len(graph[n["id"]]), n["id"])
    towns.sort(key=priority)
    chosen = defaultdict(list)
    network = set()
    ranks = {}
    # Each new terminal extends the earlier tree. An island's first town
    # starts a separate tree because there is no corresponding land route.
    for rank, spacing in enumerate((119, 68, 34, 0)):
        for node in towns:
            src = node["id"]
            points = chosen[node["landmass"]]
            if src in network or any(math.dist(node["point"], p) < spacing for p in points):
                continue
            if points:
                costs = {src: 0.}
                prev = {}
                heap = [(0., src)]
                while heap:
                    cost, loc = heapq.heappop(heap)
                    if loc in network:
                        while loc != src:
                            loc, i = prev[loc]
                            ranks.setdefault(i, rank)
                            network.add(loc)
                        break
                    if cost > costs[loc]:
                        continue
                    for step, end, i in graph[loc]:
                        new = cost + step
                        if new < costs.get(end, math.inf):
                            costs[end] = new
                            prev[end] = (loc, i)
                            heapq.heappush(heap, (new, end))
                else:
                    raise ValueError(f"No route to {src}")
            points.append(node["point"])
            network.add(src)
    return ranks


def bake():
    roads = load("roads.json")
    config = load("road_provinces.json")
    ranks = select(roads, load("map.json"))
    # The close-up cache already contains all exact province splits and UVs.
    # Locate each clipped centreline on the source by position AND station.
    cells = defaultdict(list)
    for i, edge in enumerate(roads["edges"]):
        line = edge["points"]
        dirs = [complex(b[0]-a[0], b[1]-a[1]) for a, b in zip(line, line[1:])]
        dirs = [v for v in dirs if abs(v) > 0]
        start = complex(*line[0])
        s = 0.
        for j, v in enumerate(dirs):
            def normal(k):
                a = dirs[max(0, k-1)]
                b = dirs[min(k, len(dirs)-1)]
                n = (a/abs(a) + b/abs(b)) * .5j
                return n / max(.62, abs(n)**2)
            for x in range(math.floor(min(start.real, start.real+v.real)-.20),
                           math.ceil(max(start.real, start.real+v.real)+.20)):
                for y in range(math.floor(min(start.imag, start.imag+v.imag)-.20),
                               math.ceil(max(start.imag, start.imag+v.imag)+.20)):
                    cells[x,y].append((start,v,s,normal(j),normal(j+1),i))
            s += abs(v)
            start += v

    section = next(m for m in config["meshes"] if m["name"] == "surface")
    with (ROOT / "road_provinces.bin").open("rb") as f:
        f.seek(section["offset"])
        count, indices = struct.unpack("<II", f.read(8))
        vertices = list(struct.iter_unpack("<6f", f.read(count*24)))
        triangles = struct.iter_unpack("<III", f.read(indices*4))
    # Station limits for each source segment and province. Rejoin triangle
    # halves so that only a real province boundary splits a road ribbon.
    spans = {}
    for tri in triangles:
        rows = [vertices[j] for j in tri]
        if rows[0][5]:
            continue
        cuts = []
        for a,b in zip(rows, rows[1:]+rows[:1]):
            if (a[2] < 0) != (b[2] < 0):
                t = a[2] / (a[2]-b[2])
                cuts.append(tuple(a[j]+(b[j]-a[j])*t for j in (0,1,3)))
        if len(cuts) != 2:
            continue
        x,y,s = ((a+b)*.5 for a,b in zip(*cuts))
        # A miter can offset a diagonal centreline sample up to half
        # a road width along the direction of travel.
        best = .20
        segment = None
        for record in cells[math.floor(x), math.floor(y)]:
            p,v,t,_,_,i = record
            u = min(1., max(0., (s-t)/abs(v)))
            error = abs(complex(x,y) - (p + v*u)) + abs(t+abs(v)*u-s)
            if error < best:
                segment, best = record, error
        if segment is None or segment[-1] not in ranks:
            continue
        key = (segment, int(rows[0][4]))
        lo,hi = sorted(c[2] for c in cuts)
        if key in spans:
            lo,hi = min(spans[key][0],lo), max(spans[key][1],hi)
        spans[key] = (lo,hi)

    buf = bytearray()
    included = defaultdict(float)
    for ((p,v,t,a,b,i),province), (lo,hi) in spans.items():
        if hi-lo < .0001:
            continue
        included[i] += hi-lo
        for station in (lo,hi):
            u = min(1., max(0., (station-t)/abs(v)))
            centre = p+v*u
            normal = a+(b-a)*u
            buf.extend(struct.pack("<4f", centre.real, centre.imag, normal.real, normal.imag))
        buf.extend(struct.pack("<f", province*4+ranks[i]))
    for i in ranks:
        path = roads["edges"][i]["points"]
        expected = sum(map(math.dist, path, path[1:]))
        if abs(included[i] - expected) > .001:
            raise ValueError(f"Clipped road {i} does not match the source length")
    for name in ("roads.json", "map.json"):
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == config["source_sha256"][name]
    assert hashlib.sha256((ROOT/"road_provinces.bin").read_bytes()).hexdigest() == config["binary_sha256"]
    with (ROOT / "atlas_roads.bin").open("wb") as f:
        f.write(b"JAR1" + config["binary_sha256"].encode("ascii") + buf)
    print(len(included), "existing road edges,", len(buf)//36, "clipped segments")


if __name__ == "__main__":
    bake()
