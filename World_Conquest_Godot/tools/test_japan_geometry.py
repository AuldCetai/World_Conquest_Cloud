"""Independent geometry regression against an unchanged checkout scenario.

python tools/test_japan_geometry.py --reference CHECKOUT/World_Conquest_Godot/data/scenarios/japan_1400
Install tools/requirements-import.txt; never imports the smoothing/runtime generator.
Only the JSON report is written. Reference and candidate inputs are read-only.
"""
import argparse
import base64
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
import traceback
import zlib

import numpy as np
import shapely
from shapely.geometry import GeometryCollection, MultiLineString, Point, Polygon, box
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
AREA_EPS = 0.00001  # px squared on a 7,200,000 px-squared map.


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def point_key(point):
    return tuple(round(float(c), 6) for c in point)


def added_area(shape, original):
    # GEOS cannot overlay some zero-area mixed collections. Their area is
    # already exactly zero, so bypassing that overlay is mathematically exact.
    return 0. if shape.is_empty or shape.area == 0. else shape.difference(original).area


def added_length(shape, original):
    # Clipping a retained line at a new curve can perturb its final endpoint
    # below a millionth of a map pixel. Do not compare collinearity bitwise.
    return 0. if shape.is_empty or shape.length == 0. else shape.difference(original.buffer(0.000001)).length


class Scenario:
    def __init__(self, directory):
        self.directory = directory
        self.world = read(directory / "map.json")
        self.source = read(directory / "polygons.json")
        self.rings = self.source["polygons"]
        self.ids = sorted(self.rings)
        self.provinces = self.world["provinces"]
        self.hashes = {name: digest(directory / name) for name in ("map.json", "polygons.json", "render_triangles.json")}
        self.shapes = {}
        self.edges = defaultdict(set)
        self.nodes = defaultdict(set)
        self.invalid = []
        self.ring_areas = {}
        for pid, rings in self.rings.items():
            parts = []
            self.ring_areas[pid] = []
            for index, ring in enumerate(rings):
                if len(ring) < 3 or any(len(p) != 2 or not all(math.isfinite(c) for c in p) for p in ring):
                    raise ValueError(f"Invalid or empty ring: {pid}:{index}")
                polygon = Polygon(ring)
                if not polygon.is_valid or polygon.area <= 0:
                    self.invalid.append((pid, index, shapely.is_valid_reason(polygon)))
                parts.append(polygon)
                self.ring_areas[pid].append(polygon.area)
                for a, b in zip(ring, ring[1:] + ring[:1]):
                    a, b = point_key(a), point_key(b)
                    self.nodes[a].add(pid)
                    if a != b:
                        self.edges[tuple(sorted((a, b)))].add(pid)
            if not parts:
                raise ValueError(f"Empty province: {pid}")
            if self.invalid:
                raise ValueError(f"Invalid raw polygon(s): {self.invalid[:10]}")
            self.shapes[pid] = shapely.union_all(parts)
        self.items = [self.shapes[p] for p in self.ids]
        self.tree = STRtree(self.items)
        self.union = shapely.union_all(self.items)
        self.land = shapely.union_all([self.shapes[p] for p in self.ids if not self.water(p)])
        self.overlaps = {}
        pairs = self.tree.query(self.items, predicate="intersects")
        for left, right in zip(*pairs):
            if left >= right:
                continue
            intersection = self.items[left].intersection(self.items[right])
            if intersection.area > 1e-12:
                self.overlaps[(self.ids[left], self.ids[right])] = intersection
        frame = box(0, 0, self.world["width"], self.world["height"])
        self.gaps = frame.difference(self.union)
        self.stats = {
            "hashes": self.hashes, "provinces": len(self.ids),
            "rings": sum(map(len, self.rings.values())),
            "vertices": sum(len(r) for rings in self.rings.values() for r in rings),
            "unique_edges": len(self.edges), "tripoints": sum(len(owners) >= 3 for owners in self.nodes.values()),
            "raw_invalid_rings": len(self.invalid), "gap_area": self.gaps.area,
            "overlap_area": sum(g.area for g in self.overlaps.values()),
            "overlapping_pairs": len(self.overlaps), "land_area": self.land.area,
            "anchor_misses": self.anchor_misses(),
        }

    def water(self, pid):
        p = self.provinces[pid]
        return bool(p.get("water")) or p.get("terrain") in ("Ocean", "Sea Zone")

    def anchor_misses(self):
        return [pid for pid in self.ids if not self.shapes[pid].covers(Point(self.provinces[pid]["x"], self.provinces[pid]["y"]))]

    def protected_edges(self):
        # All coastline, water, multipart seams and unmatched original edges
        # stay fixed. Only genuinely two-sided land/land borders may change.
        return {(edge, tuple(sorted(owners))) for edge, owners in self.edges.items()
                if len(owners) != 2 or any(self.water(p) for p in owners)}

    def adjacency(self):
        return {tuple(sorted(owners)) for owners in self.edges.values() if len(owners) == 2}

    def anchor_ambiguities(self):
        result = set()
        for pid in self.ids:
            p = self.provinces[pid]
            point = Point(p["x"], p["y"])
            for index in self.tree.query(point):
                other = self.ids[index]
                if other != pid and self.shapes[other].covers(point):
                    result.add((pid, other))
        return result


def render_checks(scenario, check, prefix, skip_triangles):
    source = scenario.source
    fill = {}
    scenario.fill_outside = {}
    scenario.fill_missing = {}
    for water, key in ((False, "land_raster_cache"), (True, "water_raster_cache")):
        raw = {p: rings for p, rings in scenario.rings.items() if scenario.water(p) == water}
        wanted = hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        cache = source.get(key, {})
        check(cache.get("source_sha256") == wanted, f"{prefix}: {key} digest matches the actual raw polygons")
        rings_by_id = cache.get("polygons", {})
        check(set(rings_by_id) == set(raw), f"{prefix}: {key} has every province")
        for pid, rings in rings_by_id.items():
            polygons = [Polygon(ring) for ring in rings]
            if not polygons or any(not p.is_valid or p.area <= 0 for p in polygons):
                raise ValueError(f"Invalid rendered fill: {prefix}:{pid}")
            fill[pid] = shapely.union_all(polygons)
            band = max(float(cache.get(field, 0.)) for field in ("radius", "epsilon", "maximum_corner_extension")) + 0.000002
            raw_shape = scenario.shapes[pid]
            scenario.fill_outside[pid] = fill[pid].difference(raw_shape.buffer(band))
            scenario.fill_missing[pid] = raw_shape.difference(fill[pid].buffer(band))
    support_stats = {"outside_declared_band_area": sum(g.area for g in scenario.fill_outside.values()),
                     "missing_beyond_declared_band_area": sum(g.area for g in scenario.fill_missing.values())}
    borders = source.get("render_borders", {})
    ids_hash = hashlib.sha256("\n".join(scenario.ids).encode()).hexdigest()
    check(borders.get("ids_sha256") == ids_hash, f"{prefix}: border cache IDs match the full province set")
    data = zlib.decompress(base64.b64decode(borders.get("data", "")))
    check(len(data) == borders.get("count", -1) * 24, f"{prefix}: border cache has complete finite records")
    rows = []
    border_errors = []
    cached_interior = defaultdict(list)
    scenario.fixed_render_rows = Counter()
    for index, (ax, ay, bx, by, left, right) in enumerate(struct.iter_unpack("<6f", data)):
        if not all(math.isfinite(v) for v in (ax, ay, bx, by, left, right)):
            border_errors.append(index)
            continue
        if any(v != int(v) or not -1 <= v < len(scenario.ids) for v in (left, right)):
            border_errors.append(index)
            continue
        rows.append([round(v, 4) for v in (ax, ay, bx, by)] +
                    [scenario.ids[int(v)] if v >= 0 else "" for v in (left, right)])
        interior = False
        if left >= 0 and right >= 0:
            pair = tuple(sorted((scenario.ids[int(left)], scenario.ids[int(right)])))
            if pair[0] != pair[1] and not any(scenario.water(p) for p in pair) and (ax, ay) != (bx, by):
                interior = True
                cached_interior[pair].append(((ax, ay), (bx, by)))
        if not interior:
            scenario.fixed_render_rows[(ax, ay, bx, by, left, right)] += 1
    check(not border_errors, f"{prefix}: rendered borders have valid endpoint and owner indices", border_errors[:10])
    # This proves the live map never silently retains the old border drawing.
    check(rows == scenario.world.get("render_edges"), f"{prefix}: live render_edges exactly match the decoded geometric cache")
    scenario.rendered_land_pairs = set(cached_interior)
    raw_interior = defaultdict(list)
    for edge, owners in scenario.edges.items():
        if len(owners) == 2 and not any(scenario.water(p) for p in owners):
            raw_interior[tuple(sorted(owners))].append(edge)
    scenario.border_outside = {}
    scenario.border_missing = {}
    boundary_bands = {}
    for pair in raw_interior.keys() | cached_interior.keys():
        raw_line = MultiLineString(raw_interior[pair]) if raw_interior[pair] else GeometryCollection()
        cache_line = MultiLineString(cached_interior[pair]) if cached_interior[pair] else GeometryCollection()
        # Original adjacent rings sometimes split the same border at different
        # vertices. The exact two-owner edge index is therefore incomplete.
        # A visible edge must follow BOTH full province boundaries instead.
        for pid in pair:
            if pid not in boundary_bands:
                boundary_bands[pid] = scenario.shapes[pid].boundary.buffer(0.005)
        scenario.border_outside[pair] = cache_line.difference(boundary_bands[pair[0]]).union(cache_line.difference(boundary_bands[pair[1]]))
        scenario.border_missing[pair] = raw_line.difference(cache_line.buffer(0.005))
    support_stats["render_borders_outside_province_boundaries_length"] = sum(g.length for g in scenario.border_outside.values())
    support_stats["raw_borders_not_rendered_length"] = sum(g.length for g in scenario.border_missing.values())
    if skip_triangles:
        return {"skipped": True, **support_stats}
    triangles = read(scenario.directory / "render_triangles.json")["triangles"]
    check(set(triangles) == set(scenario.ids), f"{prefix}: baked triangles cover every province ID")
    degenerate = 0
    total = 0
    errors = []
    maximum_error = (0., "")
    for pid in scenario.ids:
        vertices = np.asarray(triangles.get(pid, []), dtype=np.float64)
        if not vertices.size or vertices.ndim != 2 or vertices.shape[1] != 2 or len(vertices) % 3 or not np.isfinite(vertices).all():
            errors.append((pid, "missing, malformed or nonfinite triangles"))
            continue
        polygons = shapely.polygons(vertices.reshape(-1, 3, 2))
        areas = shapely.area(polygons)
        degenerate += int(np.count_nonzero(areas <= 1e-12))
        total += len(polygons)
        shape = fill[pid]
        rendered = shapely.union_all(polygons)
        error = shape.symmetric_difference(rendered).area
        # Float32 mesh coordinates at map magnitude 3000 round by <0.000123px.
        # A perimeter bound accepts that rounding, never whole missing faces.
        limit = shape.length * 0.0005 + AREA_EPS
        if error > maximum_error[0]:
            maximum_error = (error, pid)
        if error > limit or rendered.is_empty or not rendered.is_valid:
            errors.append((pid, error, limit))
    check(not errors, f"{prefix}: mesh triangles cover their fresh land/water fill cache within float32 precision", errors[:10])
    return {"triangles": total, "zero_area_triangles": degenerate, **support_stats,
            "maximum_fill_error_area": maximum_error[0], "maximum_fill_error_province": maximum_error[1]}


def run(args):
    report = {"checks": [], "failures": [], "notes": [], "reference": str(args.reference), "candidate": str(args.candidate)}
    def check(ok, name, details=None):
        record = {"ok": bool(ok), "check": name}
        if details is not None:
            record["details"] = details
        report["checks"].append(record)
        if not ok:
            report["failures"].append(record)
    reference = Scenario(args.reference)
    candidate = Scenario(args.candidate)
    report["baseline"] = reference.stats
    report["modified"] = candidate.stats
    check(candidate.ids == reference.ids == sorted(candidate.provinces), "Province IDs are unchanged in both map and raw geometry")
    check(candidate.world["provinces"] == reference.world["provinces"], "All province neighbors, ownership, city anchors and gameplay properties are unchanged")
    check(candidate.world["countries"] == reference.world["countries"], "Country definitions and capitals are unchanged")
    check((candidate.source["width"], candidate.source["height"]) == (reference.source["width"], reference.source["height"]), "Map dimensions are unchanged")
    check({p: len(r) for p, r in candidate.rings.items()} == {p: len(r) for p, r in reference.rings.items()}, "Every original island and polygon part remains present")
    check(all(candidate.rings[p] == reference.rings[p] for p in reference.ids if reference.water(p)), "Water polygons, coastlines and islands are byte-value unchanged")
    old_protected, new_protected = reference.protected_edges(), candidate.protected_edges()
    check(old_protected == new_protected, "All non-interior boundary segments remain paired or fixed; no new unmatched edges", {"missing": len(old_protected - new_protected), "added": len(new_protected - old_protected)})
    check(candidate.adjacency() == reference.adjacency(), "Geometric shared-edge adjacency is unchanged")
    moved = [(p, sorted(owners)) for p, owners in reference.nodes.items()
             if len(owners) >= 3 and candidate.nodes.get(p) != owners]
    check(not moved, "Every original tripoint stays at its original position with the same incident provinces", moved[:10])
    new_tripoints = [(p, sorted(owners)) for p, owners in candidate.nodes.items()
                     if len(owners) >= 3 and reference.nodes.get(p) != owners]
    check(not new_tripoints, "No new unintended tripoint or province-corner contact appears", new_tripoints[:10])
    new_gaps = reference.union.difference(candidate.union).area
    overlap_changes = [(pair, added_area(shape, reference.overlaps.get(pair, GeometryCollection()))) for pair, shape in candidate.overlaps.items()]
    # A moved inland border can reassign an existing microscopic coastline
    # overlap to a different land ID. Compare its physical support, while also
    # forbidding every new land/land overlap independently by province pair.
    old_overlap_support = shapely.union_all(list(reference.overlaps.values()))
    new_overlap_support = shapely.union_all(list(candidate.overlaps.values()))
    new_overlaps = added_area(new_overlap_support, old_overlap_support)
    new_land_overlaps = sum(area for pair, area in overlap_changes if not any(candidate.water(p) for p in pair))
    report["pairwise_added_overlap_area"] = sum(area for pair, area in overlap_changes)
    report["new_land_land_overlap_area"] = new_land_overlaps
    report["new_overlap_pairs"] = sorted([(pair, area) for pair, area in overlap_changes if area > 1e-10], key=lambda item: -item[1])[:20]
    report["new_gap_area"] = new_gaps
    report["new_overlap_area"] = new_overlaps
    check(new_gaps <= AREA_EPS, "No new geometric gaps beyond GEOS rounding tolerance", new_gaps)
    check(new_overlaps <= AREA_EPS and new_land_overlaps <= AREA_EPS, "No new physical or land/land overlaps beyond GEOS rounding tolerance", {"physical": new_overlaps, "land_land": new_land_overlaps})
    coast_change = reference.land.symmetric_difference(candidate.land).area
    report["land_support_change_area"] = coast_change
    check(coast_change <= AREA_EPS, "Land support, sea/lake holes and islands are preserved", coast_change)
    misses = sorted(set(candidate.anchor_misses()) - set(reference.anchor_misses()))
    check(not misses, "All previously valid province and capital anchor hits remain inside their province", misses)
    ambiguous = sorted(candidate.anchor_ambiguities() - reference.anchor_ambiguities())
    check(not ambiguous, "No new anchor/capital picking ambiguity", ambiguous[:15])
    report["changed_provinces"] = [p for p in reference.ids if reference.rings[p] != candidate.rings[p]]
    report["baseline_rendering"] = render_checks(reference, check, "original", args.skip_triangles)
    report["modified_rendering"] = render_checks(candidate, check, "modified", args.skip_triangles)
    check(candidate.fixed_render_rows == reference.fixed_render_rows, "Rendered coast, water and outside-border records are unchanged")
    check(candidate.rendered_land_pairs == reference.rendered_land_pairs, "Every original displayed land-to-land neighbor border is retained")
    new_fill_outside = sum(added_area(g, reference.fill_outside.get(p, GeometryCollection())) for p, g in candidate.fill_outside.items())
    new_fill_missing = sum(added_area(g, reference.fill_missing.get(p, GeometryCollection())) for p, g in candidate.fill_missing.items())
    report["new_fill_outside_declared_band_area"] = new_fill_outside
    report["new_fill_missing_beyond_declared_band_area"] = new_fill_missing
    check(new_fill_outside <= AREA_EPS and new_fill_missing <= AREA_EPS, "Fresh fill caches track changed raw geometry without adding support errors", {"outside": new_fill_outside, "missing": new_fill_missing})
    new_border_outside = sum(added_length(g, reference.border_outside.get(p, GeometryCollection())) for p, g in candidate.border_outside.items())
    new_border_missing = sum(added_length(g, reference.border_missing.get(p, GeometryCollection())) for p, g in candidate.border_missing.items())
    report["new_render_border_outside_raw_length"] = new_border_outside
    report["new_raw_border_not_rendered_length"] = new_border_missing
    report["new_render_border_outside_pairs"] = sorted([(pair, added_length(g, reference.border_outside.get(pair, GeometryCollection()))) for pair, g in candidate.border_outside.items()], key=lambda item: -item[1])[:20]
    check(new_border_outside <= AREA_EPS and new_border_missing <= AREA_EPS, "Rendered border curves follow the new raw shared borders without new missing stretches", {"outside": new_border_outside, "missing": new_border_missing})
    if not args.skip_triangles:
        check(report["modified_rendering"]["zero_area_triangles"] <= report["baseline_rendering"]["zero_area_triangles"], "Baked mesh degeneracies have not increased")
    report["notes"].append("Original subpixel gaps/overlaps and zero-area float32 triangles are reported explicitly, not misattributed to smoothing.")
    report["ok"] = not report["failures"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, default=ROOT / "data/scenarios/japan_1400")
    parser.add_argument("--report", type=Path, default=ROOT / "reports/japan-geometry-qa.json")
    parser.add_argument("--skip-triangles", action="store_true", help="Quick structural probe only; full acceptance must omit this flag")
    args = parser.parse_args()
    started = time.monotonic()
    try:
        report = run(args)
    except Exception as error:
        report = {"ok": False, "error": f"{type(error).__name__}: {error}", "traceback": traceback.format_exc(), "reference": str(args.reference), "candidate": str(args.candidate)}
    report["seconds"] = round(time.monotonic() - started, 3)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASS' if report['ok'] else 'FAIL'} Japan geometry: {len(report.get('checks', []))} checks in {report['seconds']}s; report {args.report}")
    for failure in report.get("failures", []):
        print("FAIL", failure["check"], failure.get("details", ""))
    if "error" in report:
        print(report["traceback"])
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
