"""Check each Japan paddy expansion from the shipped coordinates and Godot float32s.

Run with tools/requirements-import.txt. Optionally compare an older survey
with --baseline path/to/irrigation.json to ensure existing saves keep their sites.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon


DATA = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400/irrigation.json"


def check_site(site, precision):
    fields = site["fields"]
    if not fields or len(fields) != site["capacity"]:
        return "capacity mismatch"
    block = banks = water = None
    pool = Polygon(np.asarray(site["pool"], dtype=precision))
    edges = set()
    for level, field in enumerate(fields, 1):
        plot = Polygon(np.asarray(field["plot"], dtype=precision))
        canal = LineString(np.asarray(field["canal"], dtype=precision))
        if not plot.is_valid or plot.area <= 0 or not canal.is_simple or not canal.length:
            return f"level {level} has invalid geometry"
        ring = list(plot.exterior.coords)
        sides = {frozenset((a, b)) for a, b in zip(ring, ring[1:]) if a != b}
        if level > 1:
            if sides.isdisjoint(edges):
                return f"level {level} lacks a shared side"
            if not block.relate_pattern(plot, "F********"):
                return f"level {level} overlaps earlier plots"
        edges.update(sides)
        block = plot if block is None else block.union(plot)
        if block.geom_type != "Polygon" or block.interiors or not block.is_valid:
            return f"level {level} splits the block or encloses a hole"

        # Interior borders disappear from the union. Retain all visible banks
        # separately so later branches can follow the shared levees.
        banks = plot.boundary if banks is None else banks.union(plot.boundary)
        source = pool if level == 1 else water
        if not source.covers(Point(canal.coords[0])) or not plot.boundary.covers(Point(canal.coords[-1])):
            return f"level {level} has a detached canal"
        if level == 1:
            feeder = LineString(canal.coords[:2])
        if not feeder.relate_pattern(plot, "F********"):
            return f"level {level} cuts across the inlet"
        run = canal.coords[1:] if level == 1 else canal.coords[:]
        if len(run) > 1 and not banks.covers(LineString(run)):
            return f"level {level} canal leaves the field edges"
        water = canal if water is None else water.union(canal)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))["sites"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plans", type=Path, default=DATA)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    sites = read(args.plans)
    if not sites:
        raise SystemExit("Empty survey")
    if args.baseline:
        old = read(args.baseline)
        if sites.keys() != old.keys():
            raise SystemExit("Site list changed")
        for pid, row in sites.items():
            if any(row[key] != old[pid][key] for key in ("capacity", "dam", "river", "pool")):
                raise SystemExit(f"{pid} changed dam, river, reservoir or capacity")
    failures = []
    for precision in (np.float64, np.float32):
        for pid, site in sites.items():
            error = check_site(site, precision)
            if error:
                failures.append(f"{pid} {precision.__name__} {error}")
    if failures:
        raise SystemExit(f"{len(failures)} site/precision failures\n" + "\n".join(failures[:5]))
    total = sum(len(site["fields"]) for site in sites.values())
    print(f"PASS {len(sites)} sites, {total} build levels in both published and float32 coordinates")


if __name__ == "__main__":
    main()
