"""Fit the standard harbor plans and fishing routes to an island module."""
import base64
import json
import math
import random
import struct

import shapely as geo

from prepare_japan_harbors import choose_site, port_bounds
from prepare_japan_fishing_routes import COUNT, track


def _survey(region, provinces):
    shapes = {p["name"]: [geo.Polygon(ring) for ring in p["rings"]]
              for p in json.loads((region / "coasts.json").read_bytes())}
    land = geo.union_all([part for parts in shapes.values() for part in parts])
    geo.prepare(land)
    empty = geo.STRtree([])
    harbors, occupied = [], []
    by_name = {row["name"]: (pid, row) for pid, row in provinces.items()}
    for name in shapes:
        pid, row = by_name[name]
        town = geo.Point(row["x"], row["y"])
        district = next(p for p in shapes[row["name"]] if p.contains(town))
        coast = geo.line_merge(district.boundary.intersection(land.boundary))
        # A town anchor is always present. Omitting secondary roads makes
        # the end point deterministic even before the road cache is built.
        site = choose_site(pid, town, district, coast, land, empty, empty,
                           geo.GeometryCollection(), occupied)
        sea, yard = port_bounds(site)
        assert land.disjoint(sea) and district.covers(yard), pid
        assert district.covers(geo.LineString(site["connector"])), pid
        assert town.distance(geo.Point(site["connector"][0])) < .00001, pid
        harbors.append(site)
    if len(harbors) != len(shapes):
        raise ValueError(f"Only {len(harbors)} ports for {len(shapes)} island provinces")
    return harbors, land


def build_sites(region, provinces):
    return _survey(region, provinces)[0]


def _point(z):
    return z.real, z.imag


def _sailing(row, slot, zone, coast, quays, routes):
    """Return one closed, clearance-tested fishing run or no berth."""
    origin = complex(*row["point"])
    out = row["angle"] + math.pi / 2
    gate = origin + complex(math.cos(out), math.sin(out)) * (row["scale"] * 4.9)
    nearby = geo.STRtree([p for p in routes if p.distance(geo.Point(*row["point"])) < 48])
    rng = random.Random(f"{row['point']}/{slot}")
    sense = rng.choice((-1, 1))
    bend = rng.uniform(-.22, .22)
    start = out + (0., .72, -.72)[slot] + rng.uniform(-.15, .15)
    for radius in (5., 8., 11., 15., 19., 23.):
        for i in range(32):
            angle = start + ((i+1)//2) * (-1 if i%2 else 1) * (math.tau/32)
            anchor = gate + radius * complex(math.cos(angle), math.sin(angle))
            point = geo.Point(_point(anchor))
            if not zone.contains(point) or len(coast.query(point, predicate="dwithin", distance=4.2)):
                continue
            if len(nearby.query(point, predicate="dwithin", distance=3.65)):
                continue
            approach = geo.LineString([_point(gate), _point(anchor)])
            # The vessel stays on its loop. For sheltered inlets prefer a
            # clear straight approach, then allow one bend around a headland.
            if len(coast.query(approach, predicate="intersects")) and not any(
                not len(coast.query(geo.LineString([_point(gate), _point(gate + (anchor-gate)*f),
                                                    _point(anchor)]), predicate="intersects"))
                for f in (.35+.45j, .35-.45j, .6+.6j, .6-.6j)):
                continue
            for reach in ((10., 7., 4.) if slot == 1 else (16., 11., 7., 4.)):
                for turn in (0., .63, -.63, 1.53, -1.53):
                    points, length = track(anchor, angle+turn, reach, max(3.2, reach*.43), sense, bend)
                    line = geo.LinearRing(points)
                    if not zone.contains(line):
                        continue
                    if len(coast.query(line, predicate="dwithin", distance=4.2)):
                        continue
                    if len(quays.query(line, predicate="dwithin", distance=2.1)):
                        continue
                    if len(nearby.query(line, predicate="dwithin", distance=3.65)):
                        continue
                    routes.append(line)
                    speed = rng.uniform(1.05, 1.48) if slot == 1 else rng.uniform(1.44, 2.12)
                    laps = round(3600. * min(length / 16., speed) / length)
                    wake = min(19., (3.45 if slot == 1 else 5.2) / length * COUNT)
                    # The GPU expects 96 float pairs plus one pair for pacing.
                    packed = points.tobytes() + struct.pack("<ff", laps, wake)
                    return [round(anchor.real, 5), round(anchor.imag, 5), round(angle % math.tau, 7)], packed
    return None


def build(region, provinces):
    harbors, land = _survey(region, provinces)
    coast = geo.STRtree(list(geo.get_parts(land)))
    quays = geo.STRtree([port_bounds(row)[0] for row in harbors])
    chart = json.loads((region / "region.json").read_bytes())
    zones = [geo.box(*strip[1:]) for strip in chart["seas"]]
    routes = []
    sites = {row["province"]: [] for row in harbors}
    path_data = {pid: bytearray() for pid in sites}
    for slot in range(3):
        for row in harbors:
            pid = row["province"]
            zone = next(z for z in zones if z.contains(geo.Point(row["point"])))
            assert zone.contains(port_bounds(row)[0])
            route = _sailing(row, slot, zone.buffer(-1.85), coast, quays, routes)
            if not route:
                if slot < 2:
                    raise ValueError(f"No fishing berth {slot} for {pid}")
                continue
            spot, packed = route
            sites[pid].append([*spot, provinces[pid]["sea_id"]])
            path_data[pid].extend(packed)
    # Validate the actual quantized loops, including wraparound segments.
    for i, path in enumerate(routes):
        assert path.is_simple and all(path.distance(old) > 3.62 for old in routes[:i])
    tracks = {pid: base64.b64encode(data).decode("ascii") for pid, data in path_data.items()}
    return {"harbors": harbors, "fishing_sites": sites, "fishing_tracks": tracks}
