"""Fit decorative scenery to the final visual shoreline, not province edges.
Run after the shoreline, port, road and countryside bakes. No gameplay data
or instance ordering changes. The same indices remain valid for dams/mines.
"""
import argparse
from collections import Counter
import json
import numpy as np
import shapely as geo
from prepare_japan_clearances import DATA, CORNERS, batches
from prepare_japan_harbors import port_bounds
from japan_lake_water import lake_geometry

OUTPUT = DATA / "shore_gaps.json"


def read(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8-sig"))


def coast():
    # The ends of each cross-section store signed distance, not uniform UVs.
    info = read("shoreline")
    vertices = np.fromfile(DATA / "shoreline_mesh.bin", dtype="<f4", offset=16,
                           count=info["vertices"] * 8).reshape(-1, 2, 8).astype(float)
    start, islands = 0, []
    for ring in info["rings"]:
        block = vertices[start:start + ring["points"]]
        start += len(block) + 1  # duplicated first cross-section closes each strip
        assert np.array_equal(block[0], vertices[start-1])
        if ring["kind"] == "sea":
            a, b = block[:, 0], block[:, 1]
            xy = (b[:, :2]*a[:, 2:3] - a[:, :2]*b[:, 2:3])/(a[:, 2:3]-b[:, 2:3])
            islands.append(geo.Polygon(xy))
    assert start == len(vertices)
    land = geo.MultiPolygon(islands).difference(lake_geometry(DATA))
    assert land.is_valid
    geo.prepare(land)
    return land


def bake():
    land = coast()
    quays = read("harbors")["harbors"]
    boundaries = []
    for ring in geo.get_rings(geo.get_parts(land)):
        line = geo.get_coordinates(ring)
        boundaries.extend(geo.linestrings(np.stack([line[:-1], line[1:]], axis=1)))
    banks = geo.STRtree(boundaries)
    yards = geo.STRtree([p for q in quays for p in (*port_bounds(q),
                        geo.LineString(q["shoreline"]).buffer(.28*q["scale"]),
                        geo.LineString(q["connector"]).buffer(.13))])
    roads = geo.STRtree([geo.LineString(r["points"]).buffer(.5*r["width_map_units"],quad_segs=4)
                         for r in read("roads")["edges"]])
    rivers = geo.STRtree([geo.LineString(r["points"]).buffer(.5*r["width_map_units"],quad_segs=4)
                          for r in read("rivers")["rivers"]])
    reasons = Counter()
    counts = Counter()
    output = {}

    def obstructed(footprints, report=False):
        wet = ~geo.covers(land, footprints)
        # Shore jitter never exceeds .08. Leave room for the line of sand too.
        wet[banks.query(footprints, predicate="dwithin", distance=.19)[0]] = True
        if report:
            reasons["shore"] += int(wet.sum())
        for name, index, gap in (("harbor", yards, .09), ("road", roads, .04), ("river", rivers, .12)):
            hits = index.query(footprints, predicate="dwithin", distance=gap)[0]
            wet[hits] = True
            if report:
                reasons[name] += len(np.unique(hits))
        return wet

    for key, offset, centers, axes, _ in batches():
        trees = key == "trees"
        plots = key.startswith("0:")
        kind = "trees" if trees else ("rice" if plots else "props")
        counts[kind + "_total"] += len(centers)
        if trees:
            # Include the 17% close-up growth within the reserved disk.
            axes *= 1.17
        quads = CORNERS @ axes
        remaining = np.flatnonzero(obstructed(geo.polygons(centers[:, None] + quads), True))
        if not len(remaining):
            continue
        result = output.setdefault(key, [])
        # Keep a partial field where possible. Scale about its centre including
        # the shader's .325 border, without moving onto its neighbours.
        if plots:
            for percent in (92, 82, 72, 62):
                candidate = geo.polygons(centers[remaining, None] + quads[remaining]*(percent/100.))
                blocked = obstructed(candidate)
                result.extend([int(i)+offset, percent] for i in remaining[~blocked])
                counts["trimmed"] += int((~blocked).sum())
                remaining = remaining[blocked]
                if not len(remaining):
                    break
        result.extend([int(i)+offset, 0] for i in remaining)
        counts[kind + "_hidden"] += len(remaining)
    for entries in output.values():
        entries.sort()
    print(dict(counts), dict(reasons))
    return json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = bake()
    if args.check:
        if OUTPUT.read_text() != expected:
            raise SystemExit("Run prepare_japan_shore_gaps.py to refresh the coastal clearances.")
    else:
        OUTPUT.write_text(expected, encoding="utf-8")
