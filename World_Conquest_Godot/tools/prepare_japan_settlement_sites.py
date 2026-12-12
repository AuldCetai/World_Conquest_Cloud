"""Bake compact, land-safe settlement sprite anchors for the current Japan map.

Run from the existing game project (requires Shapely >= 2):
  python tools/prepare_japan_settlement_sites.py
  python tools/prepare_japan_settlement_sites.py --check

The output is {province_id: [original_x, original_y, anchor_x, anchor_y,
inradius]}. Coordinates use map units. The historical city coordinates, map
metadata, picking geometry and neighbouring provinces are never modified.

An already-safe city stays exactly in place. Otherwise the closest point of
its own connected polygon's inward offset is used. If a seven-unit disk is
impossible within eight units of the city, a bounded binary search maximises
the available clearance instead. Polygon offsets only propose candidates:
their true boundary distance and the rounded output are checked separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from shapely import union_all
from shapely.geometry import Point, Polygon, shape
from shapely.ops import nearest_points


ROOT = Path(__file__).resolve().parents[1]
POSITION_DECIMALS = 6
OFFSET_GUARD = 0.0002
MOVEMENT_GUARD = 0.00001
RENDER_GUARD = 0.001  # Conservative allowance for Vector2/mesh float32 rounding.


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def city_component(rings, city: Point) -> Polygon:
    parts = [Polygon(ring) for ring in rings]
    if any(not part.is_valid or part.area <= 0 for part in parts):
        raise ValueError("Invalid source polygon ring")
    shape = union_all(parts)
    components = [shape] if shape.geom_type == "Polygon" else list(shape.geoms)
    containing = [part for part in components if part.geom_type == "Polygon" and part.covers(city)]
    if len(containing) != 1:
        raise ValueError(f"City must belong to exactly one connected component, found {len(containing)}")
    return containing[0]


def rounded(point: Point) -> Point:
    return Point(round(point.x, POSITION_DECIMALS), round(point.y, POSITION_DECIMALS))


def inward_candidate(component: Polygon, city: Point, radius: float, limit: float):
    # Dense circular joins and a small guard handle offset chord error and
    # six-decimal output rounding. The final distance check is authoritative.
    core = component.buffer(-(radius + OFFSET_GUARD), quad_segs=128)
    if core.is_empty:
        return None
    candidate = rounded(nearest_points(city, core)[1])
    if city.distance(candidate) > limit - MOVEMENT_GUARD or not component.contains(candidate):
        return None
    if component.boundary.distance(candidate) + 1e-10 < radius:
        return None
    return candidate


def choose_anchor(component: Polygon, city: Point, desired: float, limit: float):
    original_radius = component.boundary.distance(city)
    if component.contains(city) and original_radius >= desired:
        return city, True
    candidate = inward_candidate(component, city, desired, limit)
    if candidate is not None:
        return candidate, True
    # Feasibility is monotone: growing an inward offset cannot reduce the
    # distance to it. Keep the last actually validated candidate, not an
    # interpolated point which might cross a narrow peninsula or a hole.
    lower, upper = 0.0, desired
    best = city if component.contains(city) else None
    for _ in range(25):
        radius = (lower + upper) / 2.0
        candidate = inward_candidate(component, city, radius, limit)
        if candidate is None:
            upper = radius
        else:
            lower, best = radius, candidate
    if best is None or component.boundary.distance(best) <= 0:
        raise ValueError("No positive-clearance anchor found inside the movement limit")
    return best, False


def safe_radius(actual: float) -> float:
    # Always round down, including the floating-point safety allowance.
    result = math.floor(max(0.0, actual - RENDER_GUARD) * 10000) / 10000
    if result == 0.0:
        result = math.floor(max(0.0, actual / 2) * 1e12) / 1e12
    if result <= 0 or result > actual:
        raise ValueError("Cannot encode a positive conservative inradius")
    return result


def prepare(directory: Path, desired: float, limit: float):
    world = read(directory / "map.json")
    geometry = read(directory / "polygons.json")["polygons"]
    # Authored province polygons do not cut out every real inland lake. Retain
    # all already-dry anchors, but repair a rendered anchor inside the shipped
    # world-XY Natural Earth lake excerpt without moving historical map data.
    lake_path = directory / "source_geography/natural_earth_lakes.geojson"
    lakes = union_all([shape(f["geometry"]) for f in read(lake_path)["features"]]) if lake_path.exists() else None
    sites, audit = {}, []
    for pid, province in sorted(world["provinces"].items()):
        if not province.get("habitable", False) or province.get("water", False) or province.get("terrain") in ("Ocean", "Sea Zone"):
            continue
        city = Point(float(province["x"]), float(province["y"]))
        component = city_component(geometry[pid], city)
        original_radius = component.boundary.distance(city)
        anchor, full_radius = choose_anchor(component, city, desired, limit)
        if lakes is not None and lakes.covers(anchor):
            component = component.difference(lakes)
            original_radius = component.boundary.distance(city) if component.contains(city) else 0.0
            anchor, full_radius = choose_anchor(component, city, desired, limit)
        actual = component.boundary.distance(anchor)
        radius = safe_radius(actual)
        shift = city.distance(anchor)
        values = [city.x, city.y, anchor.x, anchor.y, radius]
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"Non-finite site: {pid}")
        if not component.contains(anchor) or actual <= 0 or radius > actual or shift > limit:
            raise ValueError(f"Unsafe output site: {pid}")
        if original_radius >= desired and (anchor.x != city.x or anchor.y != city.y):
            raise ValueError(f"Already-safe historical city moved: {pid}")
        if full_radius and actual + 1e-10 < desired:
            raise ValueError(f"Target inradius was not met: {pid}")
        sites[pid] = values
        audit.append({"id": pid, "original_inradius": original_radius,
                      "inradius": radius, "actual_inradius": actual,
                      "shift": shift, "full_radius": full_radius})
    return sites, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario-dir", type=Path, default=ROOT / "data/scenarios/japan_1400")
    parser.add_argument("--output", type=Path, help="Default: SCENARIO_DIR/settlement_sites.json")
    parser.add_argument("--min-radius", type=float, default=7.0)
    parser.add_argument("--max-shift", type=float, default=8.0)
    parser.add_argument("--check", action="store_true", help="Rebuild and validate deterministically without writing")
    args = parser.parse_args()
    if not (math.isfinite(args.min_radius) and math.isfinite(args.max_shift) and args.min_radius > 0 and args.max_shift > 0):
        parser.error("Radii and movement limits must be finite and positive")
    output = args.output or args.scenario_dir / "settlement_sites.json"
    sites, audit = prepare(args.scenario_dir, args.min_radius, args.max_shift)
    encoded = (json.dumps(sites, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if args.check:
        if not output.is_file() or output.read_bytes() != encoded:
            raise ValueError("Existing settlement sites differ from the deterministic bake")
    else:
        temporary = output.with_suffix(output.suffix + ".tmp")
        temporary.write_bytes(encoded)
        temporary.replace(output)
    moved = [row for row in audit if row["shift"] > 0]
    constrained = [row for row in audit if not row["full_radius"]]
    print(json.dumps({
        "checked": args.check, "sites": len(sites), "moved": len(moved),
        "unchanged": len(sites) - len(moved), "target_radius": args.min_radius,
        "target_met": len(sites) - len(constrained), "narrow_or_shift_limited": constrained,
        "max_shift": max(row["shift"] for row in audit),
        "min_actual_radius": min(row["actual_inradius"] for row in audit),
        "min_safe_radius": min(row["inradius"] for row in audit),
        "source_polygons_sha256": hashlib.sha256((args.scenario_dir / "polygons.json").read_bytes()).hexdigest(),
        "sites_sha256": hashlib.sha256(encoded).hexdigest(),
        "bytes": len(encoded),
    }, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
