"""Reconcile visual marches and local approaches with the two baked Ming meshes.

Run after ming_terrain_towns.py and ming_water_traffic.py. Only writes the
display overlay. Province geometry, taxes, travel costs and save files are untouched.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import struct
import zlib

import numpy as np
import shapely as g

ROOT = Path(__file__).resolve().parents[1] / "data/regions/ming"
EPS = .001


def read(path):
    return json.loads(path.read_bytes())


def dry_roads(path):
    """Five stations across the ribbon, four quads per centreline segment."""
    with path.open("rb") as file:
        magic, _, _, count = struct.unpack("<8sIII", file.read(20))
        assert magic == b"MINGR001"
        for _, _, n, ni, _, size in np.frombuffer(file.read(24*count), "<i4").reshape(-1, 6):
            raw = zlib.decompress(file.read(size))
            v = np.frombuffer(raw, "<f4", n*2).reshape(-1, 2).astype(float)
            faces = np.frombuffer(raw, "<i4", ni, n*24).reshape(-1, 6)
            first = faces[faces[:, 2]-faces[:, 0] == 5, 0][::4]
            if not len(first):
                continue
            for ids in np.split(first, np.flatnonzero(np.diff(first) != 5)+1):
                ids = np.r_[ids, ids[-1]+5]
                yield .5*(v[ids]+v[ids+4])


def ferry_segments(path):
    """Static strips and moving shuttles share a batch. Board axes extend
    .65 inland and .57 seaward. Restore their common shoreline pivot.
    """
    raw = path.read_bytes()
    magic, n, ni, columns, rows = struct.unpack("<8s4I", raw[:24])
    assert magic == b"MNGBOAT1"
    data = zlib.decompress(raw[24:])
    xy = np.frombuffer(data, "<f4", n*2).reshape(-1, 2).astype(float)
    colors = np.rint(np.frombuffer(data, "<f4", n*4, n*16).reshape(-1, 4)*255).astype(int)
    starts = np.frombuffer(data, "<i4", ni, n*32).reshape(-1, 6)[:, 0]
    tracks = np.frombuffer(data, "<f4", rows*columns*4, n*32+ni*4).reshape(rows, columns, 4)
    roads, docks, voyages = [], [], []
    for ids in np.split(starts, np.flatnonzero(np.diff(starts) != 2)+1):
        tint = tuple(colors[ids[0]])
        if tint not in ((94, 67, 38, 210), (63, 45, 29, 235), (82, 60, 37, 250)):
            continue
        st = np.r_[ids, ids[-1]+2]
        line = .5*(xy[st]+xy[st+1])
        if tint[0] == 94:
            roads.append(line)
        elif tint[0] == 82:
            voyages.append(line)  # short deck instead of a boat
        else:
            docks.append((.57*line[0]+.65*line[-1])/1.22)
    shuttles = tracks[tracks[:, 0, 0] == 0]
    assert len(docks) == 2*len(shuttles)
    for i, t in enumerate(shuttles):
        voyages.append(np.vstack([docks[2*i], t[1:, :2], docks[2*i+1]]))
    return roads, voyages


def crossings(routes, ferry_keys, roads, voyages):
    """Follow alternating shore and water pieces in their baked direction."""
    pieces = (roads, voyages)
    starts = [g.STRtree(g.points([p[0] for p in group])) for group in pieces]

    def chain(start, end, side, used):
        for i in starts[side].query(g.Point(start), predicate="dwithin", distance=EPS):
            if (side, i) in used:
                continue
            line = pieces[side][i]
            if side == 0 and np.linalg.norm(line[-1]-end) < EPS:
                return line
            rest = chain(line[-1], end, 1-side, used | {(side, i)})
            if rest is not None:
                return np.vstack([line, rest[1:]])
        return None

    for key in sorted(ferry_keys):
        a, b = routes[key][0], routes[key][-1]
        path = chain(a, b, 0, set())
        assert path is not None and g.LineString(path).is_simple, key
        path[0], path[-1] = a, b
        yield key, path


def access(folder, module, roads):
    # Surveyed lanes ending on the unrounded ferry guide instead of the
    # visible ramp. Preserve their original gate and their quay footprints.
    ports = {h["province"]: h for h in module["harbors"]}
    sites = {s["province"]: s for s in read(folder/"precincts.json")["sites"]}
    tree = g.STRtree([g.LineString(p) for p in roads])
    water = read(folder/"water.json")
    wet = g.STRtree([g.LineString(r["points"]).buffer(.5*r["width"]) for r in water["rivers"]] +
                    [g.Polygon(lake["rings"][0], lake["rings"][1:]) for lake in water["lakes"]])
    result = {"route_count": len(module["march_routes"]), "ports": {}, "forts": {}, "precincts": {}}
    for kind, ids in [("ports", [1007, 2042, 2781, 4010, 4470, 5495, 5869]),
                      ("forts", [2042, 3123, 4360, 4429]), ("precincts", [2856])]:
        for number in ids:
            pid = f"JPN-{number:06d}"
            if kind == "ports":
                path = ports[pid]["connector"][::-1]
            elif kind == "forts":
                path = module["fort_sites"][pid]["path"]
            else:
                path = [sites[pid]["at"], sites[pid]["road"]]
            tip = g.Point(path[-1])
            ramp = tree.geometries[tree.nearest(tip)]
            end = np.array(g.shortest_line(tip, ramp).coords[-1])
            assert tip.distance(ramp) < 4, pid
            if kind == "precincts":
                new = np.array([path[0], end])
            else:
                start, control = np.array(path[-2:])
                if number == 4010:
                    # Lanhe now approaches the opposite side of the quay.
                    # Lead inland first rather than drawing a switchback.
                    angle = ports[pid]["angle"]
                    start = np.array(path[0])
                    control = start + .82*np.array([np.sin(angle), -np.cos(angle)])
                    path = path[:2]
                t = np.linspace(0, 1, 6)[:, None]
                bend = (1-t)**2*start + 2*t*(1-t)*control + t*t*end
                new = np.vstack([*path[:-2], bend])
            new = new.round(6)
            line = g.LineString(new)
            assert line.is_simple and ramp.distance(g.Point(new[-1])) < EPS
            assert not len(wet.query(line, predicate="dwithin", distance=.10)), pid
            assert any(g.Polygon(q).covers(line.buffer(.10)) for q in module["polygons"][pid]), pid
            result[kind][pid] = (new[::-1] if kind == "ports" else new[-1] if kind == "precincts" else new).tolist()
    return result


def build(folder):
    module = read(folder/"geometry.json")
    routes = module["march_routes"]
    ferry_keys = {"|".join(sorted(pair)) for pair in module["ferries"]}
    positions = {a: pt for key, path in routes.items() for a, pt in zip(key.split("|"), (path[0], path[-1]))}
    ids = list(positions)
    towns = g.STRtree(g.points(list(positions.values())))
    dry = list(dry_roads(folder/"roads.bin"))
    vertices = g.points(np.vstack([line[[0, -1]] for line in dry]))
    pairs = towns.nearest(vertices)
    assert np.max(g.distance(vertices, towns.geometries[pairs])) < EPS
    seen, changes = set(), {}
    for (i, j), line in zip(pairs.reshape(-1, 2), dry):
        a, b = ids[i], ids[j]
        if a > b:
            a, b, line = b, a, line[::-1]
        key = a+"|"+b
        assert key not in seen
        seen.add(key)
        if g.hausdorff_distance(g.LineString(line), g.LineString(routes[key])) > EPS:
            line[0], line[-1] = positions[a], positions[b]
            changes[key] = line
    assert seen == set(routes)-ferry_keys
    ramps, voyages = ferry_segments(folder/"water_traffic.bin")
    changes.update(crossings(routes, ferry_keys, ramps, voyages))
    sites = access(folder, module, ramps)
    metadata = json.dumps(sites, separators=(",", ":"), sort_keys=True).encode()
    output = bytearray(b"MRA1" + struct.pack("<I", len(metadata)) + metadata + struct.pack("<I", len(changes)))
    for key, line in sorted(changes.items()):
        text = key.encode()
        assert 2 <= len(line) <= 4096
        output += struct.pack("<I", len(text)) + text + struct.pack("<I", len(line))
        output += np.asarray(line, "<f4").tobytes()
    print(len(changes)-len(ferry_keys), "curved roads,", len(ferry_keys), "ferries,", len(output), "bytes")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    binary = build(args.region)
    target = ROOT/"road_alignment.bin"
    if args.check:
        if binary != target.read_bytes():
            raise SystemExit("Stale Ming road alignment")
    else:
        target.write_bytes(binary)

