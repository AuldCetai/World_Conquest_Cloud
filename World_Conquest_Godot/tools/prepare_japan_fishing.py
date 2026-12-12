"""Bake fishing places for Japanese ports. Run after harbors and march routes."""
import argparse
import json
import math
import random
import struct

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from japan_strait_paths import _coast
from prepare_japan_harbors import FOLDER, load, port_bounds

# The largest rotating 2 x 3.6 map-unit quad and all wave displacement fit
# inside this disk. Leave another 2.1 units for the natural coast shader.
RADIUS = 2.5


def marches():
    with (FOLDER / "march_routes.bin").open("rb") as stream:
        if stream.read(4) != b"JMR1":
            raise ValueError("Unsupported Japan march format")
        stream.read(64)

        def count():
            return struct.unpack("<I", stream.read(4))[0]

        for _ in range(count()):
            stream.read(count())
            coords = np.frombuffer(stream.read(count() * 8), "<f4").reshape(-1, 2)
            yield LineString(coords)


def bake():
    ports = load("harbors")["harbors"]
    land = _coast(FOLDER)
    shapely.prepare(land)
    obstacles = shapely.STRtree([port_bounds(row)[0] for row in ports] + list(marches()))
    chart = load("polygons")["polygons"]
    water = {pid: shapely.union_all([Polygon(r) for r in chart[pid] if len(r) >= 3])
             for pid, row in load("map")["provinces"].items() if row.get("water") and pid in chart}
    zones = shapely.STRtree(list(water.values()))
    ids = list(water)
    sites = {}
    reserved = []
    for row in ports:
        if row["narrow"] or row["scale"] < .64:
            continue
        pid = row["province"]
        rng = random.Random(pid)
        along = complex(math.cos(row["angle"]), math.sin(row["angle"]))
        origin = complex(*row["point"])
        mouth = origin + along * 3.5j * row["scale"]
        boats = []
        side = rng.choice([-1, 1])
        offsets = [(side * rng.uniform(3, 6), rng.uniform(8, 10)),
                   (-side * rng.uniform(5, 9), rng.uniform(6, 9)),
                   (-side * rng.uniform(1, 5), rng.uniform(11, 14))]
        offsets.extend((rng.uniform(-11, 11), rng.uniform(6, 15)) for _ in range(14))
        for x, y in offsets:
            p = origin + complex(x, y) * along
            coords = [round(p.real, 4), round(p.imag, 4)]
            spot = Point(coords)
            if any(math.dist(coords, other) < 5.7 for other in reserved):
                continue
            if shapely.dwithin(land, spot, RADIUS + 2.3):
                continue
            if len(obstacles.query(spot, predicate="dwithin", distance=RADIUS + .3)):
                continue
            if land.intersects(LineString([(mouth.real, mouth.imag), coords])):
                continue
            # The entire boat, including its wake, belongs to one fog cell.
            cells = zones.query(spot.buffer(RADIUS, quad_segs=12), predicate="within")
            if len(cells) != 1:
                continue
            heading = row["angle"] + side * math.pi * .5 + rng.uniform(-.78, .78)
            boats.append([*coords, round(heading % math.tau, 5), ids[cells[0]]])
            reserved.append(coords)
            side *= -1
            if len(boats) == 3:
                break
        if boats:
            sites[pid] = boats
    return {"schema": 1, "sites": sites}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = bake()
    path = FOLDER / "fishing.json"
    if args.check:
        if load("fishing") != result:
            raise SystemExit("Fishing sites do not match the current ports, coast and crossings")
    else:
        path.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(result["sites"]), "ports,", sum(map(len, result["sites"].values())), "safe fishing sites")
