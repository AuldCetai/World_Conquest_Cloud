"""Derive fishery eligibility from maintained physical coasts and drawn lakes.

Exploration/sea connector links are deliberately not evidence of a shoreline.
No province geometry, ownership or existing building levels are modified.
"""
import hashlib
import json
from pathlib import Path
import shapely as g
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))

def main(root=None):
    root = Path(root or ROOT)
    def read(path):
        return json.loads((root / path).read_text(encoding="utf-8-sig"))
    world = read("data/scenarios/japan_1400/campaign_frontier.json")
    polygons = read("data/scenarios/japan_1400/polygons_current.json")["polygons"]
    for module in world["region_modules"]:
        polygons.update(read(module["geometry"].removeprefix("res://"))["polygons"])
    shapes = []
    ids = []
    for pid, p in world["provinces"].items():
        if not p.get("habitable") or p.get("water") or p.get("impassable"):
            continue
        rings = polygons.get(pid, [])
        shape = g.union_all([g.make_valid(Polygon(r)) for r in rings if len(r) >= 3])
        if shape.is_empty:
            raise ValueError("Missing land geometry: " + pid)
        ids.append(pid)
        shapes.append(shape)
    tree = g.STRtree(shapes)
    lake_shores = set()
    sources = ["data/regions/ming/water.json", "data/regions/frontier/water.json",
               "data/scenarios/japan_1400/lake_beds.json"]
    # Other modules may embed their lake artwork in the geometry catalogue.
    sources += [m["geometry"].removeprefix("res://") for m in world["region_modules"]]
    for source in sources:
        data = read(source)
        lakes = [data] if source.endswith("lake_beds.json") else data.get("lakes", [])
        for lake in lakes:
            rings = lake.get("rings", [])
            triangles = lake.get("triangles", [])
            if not rings and triangles:
                rings = [triangles[i:i+3] for i in range(0, len(triangles), 3)]
            shape = g.union_all([g.make_valid(Polygon(r)) for r in rings if len(r) >= 3])
            if not shape.is_empty:
                lake_shores.update(ids[int(i)] for i in tree.query(shape, predicate="intersects"))
    coasts = set(read("data/scenarios/japan_1400/coastal_ports.json")["coastal_provinces"])
    valid = set(ids)
    result = {"schema": 1, "fishery_sites": sorted((coasts | lake_shores) & valid),
              "lake_shores": sorted(lake_shores), "land_checked": len(ids),
              "source_sha256": {s: hashlib.sha256((root/s).read_bytes()).hexdigest()
                                for s in sources + ["data/scenarios/japan_1400/coastal_ports.json",
                                                     "data/scenarios/japan_1400/polygons_current.json"]}}
    target = root / "data/scenarios/japan_1400/fishery_sites.json"
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {len(ids)} land provinces; {len(result['fishery_sites'])} fishery sites, {len(lake_shores)} lake locations.")
    return {"land_checked": len(ids), "fishery_sites": len(result["fishery_sites"])}

if __name__ == "__main__":
    main()
