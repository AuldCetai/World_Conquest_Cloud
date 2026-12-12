"""Bake real road/river intersection spans for the Japan presentation layer.

No bridge is inferred from proximity alone. Connected road portions inside
measured river banks are grouped, seeded by actual centreline intersections;
this deduplicates confluences and correctly handles a junction on a river.
Deck paths follow the actual road, including its gentle bend, until both banks
plus short dry abutments. They do not change campaign movement or road data.

Requires Shapely >= 2. Run with --vendor PATH_TO_GIS_PACKAGES if needed.
--check deterministically rebuilds and compares the shipped metadata.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BANK_PADDING = .10  # Deck clearance outside the nominal river radius.
ABUTMENT = .30
# One pair of stone heads together with their short road transitions.
MIN_DRY_GAP = 2 * (ABUTMENT + .30)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def line_parts(shape):
    if shape.geom_type == "LineString":
        return [shape] if shape.length > .00001 else []
    return [part for child in getattr(shape, "geoms", []) for part in line_parts(child)]


def hit_points(shape):
    if shape.is_empty:
        return []
    if shape.geom_type == "Point":
        return [shape]
    if shape.geom_type == "LineString":
        return [shape.interpolate(.5, normalized=True)]
    return [point for part in getattr(shape, "geoms", []) for point in hit_points(part)]


def spans(roads, rivers):
    """Pure geometry core, also exercised on synthetic near-miss/junctions."""
    river_lines = [LineString(row["points"]) for row in rivers]
    banks = [line.buffer(float(row["width_map_units"])*.5+BANK_PADDING, quad_segs=12)
        for row, line in zip(rivers, river_lines)]
    river_tree, bank_tree = shapely.STRtree(river_lines), shapely.STRtree(banks)
    full_width_starts = {row["parent_id"] for row in rivers if row.get("parent_id")}
    full_width_starts.update(row["id"] for row in rivers if row.get("start_lake"))
    wet = []
    for road in roads:
        line = LineString(road["points"])
        nearby = bank_tree.query(line, predicate="intersects")
        if not len(nearby):
            continue
        local_banks = shapely.union_all([banks[i] for i in nearby])
        for part in line_parts(line.intersection(local_banks)):
            lo, hi = sorted((line.project(Point(part.coords[0])), line.project(Point(part.coords[-1]))))
            if hi-lo < .00001:
                continue
            hit_ids = river_tree.query(part, predicate="intersects")
            points = [point for index in hit_ids for point in hit_points(part.intersection(river_lines[index]))]
            # A zero-width spring tip is tapered away by the river renderer.
            # Reaches beginning at a confluence keep their full bank width.
            points = [point for point in points if any(point.distance(river_lines[index]) < .00001 and
                (river_lines[index].project(point) > .015 or rivers[index]["id"] in full_width_starts) for index in hit_ids)]
            deck = substring(line, max(0., lo-ABUTMENT), min(line.length, hi+ABUTMENT))
            wet.append({"wet": part, "deck": deck, "hits": points,
                "river_ids": {rivers[i]["id"] for i in hit_ids}, "road": road,
                "lo": lo, "hi": hi, "bank_span": hi-lo})
    if not wet:
        return []
    tree = shapely.STRtree([row["wet"] for row in wet])
    parent = list(range(len(wet)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for a, b in tree.query([row["wet"] for row in wet], predicate="intersects").T:
        if a < b:
            parent[find(b)] = find(a)
    groups = defaultdict(list)
    for index, row in enumerate(wet):
        groups[find(index)].append(row)
    # Only true crossings can seed a deck. If two such crossings on a road
    # are closer than a pair of dry abutments, share the deck rather than
    # laying two overlapping pairs of parapets down the carriageway.
    by_road = defaultdict(list)
    for group_id, rows in groups.items():
        if any(row["hits"] for row in rows):
            for row in rows:
                by_road[row["road"]["id"]].append((group_id, row))
    merged = []
    for entries in by_road.values():
        entries.sort(key=lambda entry: entry[1]["lo"])
        group_id, current = entries[0]
        for next_id, following in entries[1:]:
            if following["lo"] - current["hi"] < MIN_DRY_GAP:
                parent[find(next_id)] = find(group_id)
                current["hi"] = following["hi"]
                current["bank_span"] += following["bank_span"]
                current["hits"].extend(following["hits"])
                current["river_ids"].update(following["river_ids"])
                road_line = LineString(current["road"]["points"])
                current["deck"] = substring(road_line, max(0., current["lo"] - ABUTMENT),
                                            min(road_line.length, current["hi"] + ABUTMENT))
            else:
                merged.append((group_id, current))
                group_id, current = next_id, following
        merged.append((group_id, current))
    connected = defaultdict(list)
    for group_id, span in merged:
        connected[find(group_id)].append(span)
    return list(connected.values())


def bake(folder):
    world = read(folder/"map.json")
    geometry = read(folder/"polygons.json")["polygons"]
    roads = read(folder/"roads.json")["edges"]
    rivers = read(folder/"rivers.json")["rivers"]
    districts = read(folder/"building_districts.json")
    sites = read(folder/"settlement_sites.json")
    approaches = read(folder/"district_approaches.json")
    river_lines = [LineString(r["points"]) for r in rivers]
    river_tree = shapely.STRtree(river_lines)
    banks = shapely.union_all([line.buffer(row["width_map_units"]*.5+BANK_PADDING)
        for line, row in zip(river_lines, rivers)])
    # Quarter lanes are wholly inside their pre-baked dry disk. Audit the full
    # disk, not just one randomized layout/seed; approach segments are explicit.
    unsafe_disks = []
    for pid, site in districts.items():
        disk = Point(site[2:4]).buffer(site[4], quad_segs=32)
        if disk.intersects(banks):
            unsafe_disks.append(pid)
    if unsafe_disks:
        raise ValueError("District dry-disk contract failed: "+str(unsafe_disks))
    local_crossings = []
    for pid, endpoint in sorted(approaches.items()):
        line = LineString([sites[pid][2:4], endpoint])
        hits = river_tree.query(line, predicate="intersects")
        if len(hits):
            local_crossings.append(pid)
            roads.append({"id": "town-approach:"+pid, "points": list(line.coords),
                "width_map_units": districts[pid][4]*.028, "lane_kind": "local", "province": pid})
    provinces = []; ids = []
    for pid, rings in sorted(geometry.items()):
        if world["provinces"][pid].get("water"):
            continue
        provinces.append(shapely.union_all([Polygon(r) for r in rings])); ids.append(pid)
    tree = shapely.STRtree(provinces)
    land = shapely.union_all(provinces).buffer(.002).buffer(-.002)
    from japan_lake_water import lake_geometry, lake_sources
    land = land.difference(lake_geometry(folder)).buffer(.00002)
    shapely.prepare(land)
    bridges = []
    for group in spans(roads, rivers):
        hits = sorted({(round(point.x, 6), round(point.y, 6)) for row in group for point in row["hits"]})
        point = Point(hits[len(hits)//2])
        candidates = tree.query(point, predicate="intersects")
        if not len(candidates):
            candidates = tree.query(point.buffer(.002), predicate="intersects")
        if not len(candidates):
            raise ValueError("Crossing outside land province: "+str(point))
        pid = min(ids[i] for i in candidates)
        # A two-way graph split in midspan is one uninterrupted deck. Retain
        # only true multi-arm junctions for the renderer to join.
        joined = shapely.line_merge(shapely.MultiLineString([row["deck"] for row in group]))
        lines = line_parts(joined)
        paths = [[[round(x, 6), round(y, 6)] for x, y in line.coords] for line in lines]
        width = max(.54, max(row["road"]["width_map_units"] for row in group)+.22)
        # A bridge rail still needs to fit the authored coast/lake geometry.
        for trial in (width, .50, .42, .34):
            footprint = shapely.union_all([LineString(path).buffer(trial*.5+.18) for path in paths])
            if land.covers(footprint):
                width = trial; break
        else:
            raise ValueError("Bridge footprint would leave dry land: "+str(point))
        longest = max(lines, key=lambda line: line.length)
        start, end = longest.coords[0], longest.coords[-1]
        default = sum(world["provinces"][pid].get("development", {}).get(key, 0) for key in ("Agriculture", "Commerce", "Infrastructure"))
        bridges.append({"province": pid, "point": [point.x, point.y],
            "angle": round(math.atan2(end[1]-start[1], end[0]-start[0]), 8),
            "deck_paths": paths, "width_map_units": round(width, 6), "footprint_padding": .18,
            "bank_span": round(max(row["bank_span"] for row in group), 6),
            "deck_length": round(longest.length, 6),
            "road_ids": sorted({row["road"]["id"] for row in group}),
            "river_ids": sorted({river for row in group for river in row["river_ids"]}),
            "crossings": [list(p) for p in hits], "authored_development": default,
            "lane_kind": "local" if all(row["road"].get("lane_kind") == "local" for row in group) else "intercity"})
    # Check the final, rounded geometry used by Godot. Small abutments must
    # never leave a crossing uncovered or put two decks on the same road.
    decks = []
    for bridge in bridges:
        deck = shapely.union_all([LineString(path) for path in bridge["deck_paths"]])
        if any(Point(xy).distance(deck) > .00001 for xy in bridge["crossings"]):
            raise ValueError(f"Uncovered crossing for {bridge['road_ids']}")
        decks.append(deck)
    if decks:
        pairs = shapely.STRtree(decks).query(decks, predicate="intersects").T
        for i, j in pairs:
            if i < j and decks[i].intersection(decks[j]).length > .00001:
                raise ValueError(f"Overlapping decks at {bridges[i]['point']}")
    bridges.sort(key=lambda row: (row["province"], row["point"]))
    for index, bridge in enumerate(bridges):
        bridge["id"] = "bridge:%04d" % index
    sources = {name: digest(folder/name) for name in ("map.json", "polygons.json", "roads.json", "rivers.json", "settlement_sites.json", "building_districts.json", "district_approaches.json")}
    sources.update({path.name: digest(path) for path in lake_sources(folder)})
    result = {"schema": 1, "map_id": "japan_1400", "world_rect": [0,0,3000,2400], "bridges": bridges,
        "development_rule": {"fields": ["Agriculture", "Commerce", "Infrastructure"], "timber_minimum": 3, "mixed_minimum": 6, "stone_minimum": 10,
            "live_source": "settlement_development", "hidden_observed_province": "wood", "preview": "authored_development"},
        "provenance": {"bank_padding": BANK_PADDING, "dry_abutment": ABUTMENT,
            "method": "actual road/river centreline intersections grouped by bank interval and dry abutment clearance",
            "minimum_separate_bank_gap": MIN_DRY_GAP,
            "source_sha256": sources}, "local_lane_audit": {"dry_disks": len(districts), "unsafe_disks": 0,
                "town_approaches": len(approaches), "approach_crossing_provinces": local_crossings}}
    qa = {"bridges": len(bridges), "crossings": sum(len(b["crossings"]) for b in bridges),
        "junction_decks": sum(len(b["deck_paths"]) > 1 for b in bridges), "local_crossings": len(local_crossings),
        "max_bank_span": max(b["bank_span"] for b in bridges), "dry_disks": len(districts)}
    return result, qa


def regression():
    river = [{"id": "river", "points": [[0,-10],[0,10]], "width_map_units": 2.}]
    def road(name, points): return {"id": name, "points": points, "width_map_units": .3}
    assert len(spans([road("cross", [[-5,0],[5,0]])], river)) == 1
    assert not spans([road("near", [[.5,-5],[.5,5]])], river)
    split = [road("west", [[-5,0],[0,0]]), road("east", [[0,0],[5,0]]), road("north", [[0,0],[2,4]])]
    assert len(spans(split, river)) == 1
    confluence = river+[{"id": "tributary", "parent_id": "river", "points": [[-5,-5],[0,0]], "width_map_units": .7}]
    assert len(spans([road("cross", [[-5,0],[5,0]])], confluence)) == 1
    assert len(spans([road("overlap", [[-3,-3],[0,-3],[0,3],[3,3]])], river)) == 1
    assert len(spans([road("twice", [[-4,-4],[4,-4],[4,4],[-4,4]])], river)) == 2
    close = river + [{"id": "second", "points": [[2.55,-10],[2.55,10]], "width_map_units": 2.}]
    joint = spans([road("pair", [[-5,0],[6,0]])], close)
    assert len(joint) == len(joint[0]) == 1 and len(joint[0][0]["hits"]) == 2
    assert math.isclose(joint[0][0]["deck"].length, 5.35)
    return 8


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor", type=Path)
    parser.add_argument("--scenario", type=Path, default=ROOT/"data/scenarios/japan_1400")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.vendor:
        sys.path.insert(0, str(args.vendor))
    import shapely
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import substring
    count = regression()
    result, qa = bake(args.scenario)
    encoded = (json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    output = args.scenario/"bridges.json"
    if args.check:
        if output.read_bytes() != encoded:
            raise ValueError("Shipped bridges differ from the deterministic bake")
    else:
        output.write_bytes(encoded)
    print(json.dumps({"ok": True, "synthetic_checks": count, "sha256": hashlib.sha256(encoded).hexdigest(), "bytes": len(encoded), **qa}))
