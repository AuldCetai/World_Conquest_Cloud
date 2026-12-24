"""Import original v235 scenario data and assets for the Godot port."""

import argparse
import base64
from contextlib import ExitStack
import hashlib
import heapq
import json
import math
from pathlib import Path, PurePosixPath
import struct
from zipfile import ZipFile
import zlib


ROOT = Path(__file__).resolve().parents[1]
WATER = {"Ocean", "Sea Zone"}
ASSET_PREFIXES = ("Assets/backgrounds/", "Assets/flags/", "Assets/fonts/",
                  "Assets/graphics_lab/", "Assets/ui/", "Assets/event_images/")


def archive_files(archive):
    result = {}
    for member in archive.infolist():
        parts = PurePosixPath(member.filename).parts
        if member.is_dir() or len(parts) < 2:
            continue
        words = parts[2:] if parts[1] == "world_conquest_v065" else parts[1:]
        if any(word in ("..", ".") or ":" in word or "\\" in word for word in words):
            raise ValueError(f"Invalid archive path: {member.filename}")
        if words:
            result["/".join(words)] = member
    return result


def directory_files(source):
    product = source / "world_conquest_v065"
    if product.is_dir():
        source = product
    return {path.relative_to(source).as_posix(): path
            for directory in ("Assets", "data", "maps")
            for path in (source / directory).rglob("*") if path.is_file()}


def put(relative, raw):
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_bytes() != raw:
        path.write_bytes(raw)


def write_json(relative, data):
    put(relative, json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def parse_map(raw):
    values, provinces, section = {}, {}, ""
    for row in raw.decode("utf-8-sig").splitlines():
        row = row.strip()
        if not row or row[0] in "#;":
            continue
        if row.startswith("["):
            section = row.lower()
        elif section == "[map]":
            key, value = row.split("=", 1)
            if key.strip().lower() in ("width", "height"):
                values[key.strip().lower()] = int(value)
        elif section == "[territories]":
            parts = [piece.strip() for piece in row.split("|")]
            province, continent, x, y, owner, neighbors = parts[:6]
            props = json.loads(parts[12]) if len(parts) == 13 else {}
            water = continent in WATER
            owner = owner or "Neutral"
            resource = parts[6] if len(parts) >= 7 else ("none" if water else "food")
            state = {
                "id": province, "x": float(x), "y": float(y), "continent": continent,
                "owner": owner, "controller": owner,
                "neighbors": [n for n in neighbors.split(";") if n],
                "water": water, "impassable": props.get("impassable", False),
                "habitable": not water and not (props.get("impassable") or props.get("uninhabited")),
                "terrain": parts[7] if len(parts) >= 9 else ("Ocean" if water else "Plains"),
                "vegetation": parts[8] if len(parts) >= 9 else ("None" if water else "Grassland"),
                "resource": {"horses": "livestock", "trade": "spices"}.get(resource, resource),
                "properties": props, "cores": json.loads(parts[9]) if len(parts) >= 12 else {},
                "claims": json.loads(parts[11]) if len(parts) >= 12 else {},
                "development": {key: 0 for key in ("Agriculture", "Commerce", "Infrastructure")},
                "buildings": {},
            }
            if len(parts) >= 12:
                state["controller"] = json.loads(parts[10]).get("tag", owner)
            provinces[province] = state
    return values, provinces


def market_data(centres, provinces):
    distance, assignment, queue = {}, {}, []
    hubs = {c["id"]: c for c in centres if c["province"] in provinces and provinces[c["province"]]["habitable"]}
    for hub, centre in sorted(hubs.items()):
        key = centre["province"]
        distance[key] = (0.0, hub)
        heapq.heappush(queue, (0.0, hub, key))
    while queue:
        cost, hub, source = heapq.heappop(queue)
        if distance[source] != (cost, hub):
            continue
        a = provinces[source]
        if not a["water"]:
            assignment[source] = hub
        for neighbor in a["neighbors"]:
            b = provinces[neighbor]
            if b["impassable"] or b["continent"] == "Ocean":
                continue
            travel = max(1.0, math.hypot(a["x"] - b["x"], a["y"] - b["y"]))
            if a["water"] or b["water"]:
                travel *= 2
            candidate = (cost + travel, hub)
            if candidate[0] <= hubs[hub].get("reach", math.inf) and candidate < distance.get(neighbor, (math.inf, "")):
                distance[neighbor] = candidate
                heapq.heappush(queue, (*candidate, neighbor))
    return hubs, assignment


def load_geometry(cloud_geometry, relpath, fallbacks, geometry_dir):
    if not cloud_geometry.startswith(b"version https://git-lfs.github.com/spec/v1"):
        return cloud_geometry, hashlib.sha256(cloud_geometry).hexdigest()
    wanted = next(line.rsplit(b":", 1)[-1].decode() for line in cloud_geometry.splitlines() if line.startswith(b"oid sha256:"))
    if geometry_dir:
        for root in (geometry_dir, geometry_dir / "world_conquest_v065"):
            candidate = root / relpath
            if candidate.is_file():
                raw = candidate.read_bytes()
                if hashlib.sha256(raw).hexdigest() == wanted:
                    return raw, wanted
    for archive, files in fallbacks:
        if relpath in files:
            raw = archive.read(files[relpath])
            if hashlib.sha256(raw).hexdigest() == wanted:
                return raw, wanted
    return None, wanted


def iter_render_triangles(poly, provinces):
    import mapbox_earcut
    import numpy as np

    for water, cache_key in ((False, "land_raster_cache"), (True, "water_raster_cache")):
        parts = {p: rings for p, rings in poly["polygons"].items() if provinces[p]["water"] == water}
        cache = poly.get(cache_key, {})
        digest = hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        fills = cache.get("polygons", {}) if cache.get("source_sha256") == digest else {}
        if set(fills) != set(parts) or (not water and cache.get("schema") != 1):
            fills = {}
        for key, rings in parts.items():
            vertices = []
            for ring in fills.get(key, rings):
                if len(ring) < 3:
                    continue
                xy = np.asarray(ring, dtype=np.float64)
                indices = mapbox_earcut.triangulate_float64(xy, np.array([len(ring)], dtype=np.uint32))
                vertices.append(xy[indices].astype("<f4"))
            triangles = np.concatenate(vertices) if vertices else np.empty((0, 2), dtype="<f4")
            yield key, triangles


def write_binary_geometry(relative, poly, provinces, ids):
    import numpy as np

    triangles = dict(iter_render_triangles(poly, provinces))
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("wb") as stream:
        stream.write(struct.pack("<4sII", b"WCGM", 1, len(ids)))
        for key in ids:
            rings = poly["polygons"][key]
            stream.write(struct.pack("<I", len(rings)))
            for ring in rings:
                stream.write(struct.pack("<I", len(ring)))
                stream.write(np.asarray(ring, dtype="<f8").tobytes())
            points = triangles[key]
            stream.write(struct.pack("<I", len(points)))
            stream.write(points.tobytes())
    temporary.replace(path)


def make_map(entry, read, assets, geometry, expected_hash, bake_triangles):
    scenario = entry["id"]
    dimensions, provinces = parse_map(read(entry["map_file"]))
    catalog = "wc_japan_clans_1400.json" if scenario == "japan_1400" else "wc_country_tags_1400.json"
    native_countries = json.loads(read(f"data/countries/{catalog}"))["countries"]
    names = json.loads(read("data/scenarios/province_names.json"))["maps"][scenario]
    demographics = json.loads(read("data/scenarios/historical_demographics_1400.json"))["maps"][scenario]
    areas = json.loads(read("data/scenarios/areas.json"))["maps"][scenario]["areas"]
    region_data = json.loads(read("data/scenarios/regions.json"))["maps"][scenario]
    markets = json.loads(read("data/scenarios/historical_markets.json"))["maps"][scenario]
    centres, assignment = market_data(markets, provinces)
    area_of = {p: (a["name"], a.get("region", ""), a.get("color", "#596579")) for a in areas.values() for p in a["provinces"]}
    active_tags = {p["owner"] for p in provinces.values() if p["habitable"]}
    country_order = list(dict.fromkeys(p["owner"] for p in provinces.values() if p["habitable"] and p["owner"] != "Neutral"))
    countries = {}
    for source in native_countries:
        tag = source["tag"]
        capital = source.get("capital_provinces", {}).get(scenario) or source.get("capital_province", "")
        flag = f"Assets/flags/countries/{tag}.png"
        countries[tag] = {**source, "capital": capital if capital in provinces else "",
                          "playable": tag in active_tags,
                          "flag_texture": f"res://{flag}" if flag in assets else ""}
    countries["Neutral"] = {"tag": "Neutral", "name": "Neutral", "color": "#858585", "capital": ""}
    for province, state in provinces.items():
        state["name"] = names.get(province, province)
        state["demographics"] = demographics.get(province, {})
        state["area"], state["region"], state["area_color"] = area_of.get(province, ("", "", "#596579"))
        state["region_color"] = region_data["regions"].get(state["region"], {}).get("color", "#596579")
        state["market"] = assignment.get(province, "")
    raw_map = {**dimensions, **{key: entry[key] for key in ("id", "name", "start_year")},
               "background_texture": "res://" + entry["background_file"], "countries": countries,
               "font_path": "res://Assets/fonts/Sekuya-Regular.ttf",
               "provinces": provinces, "market_centres": centres,
               "country_order": country_order,
               "terra_incognita": entry.get("terra_incognita", False),
               "initial_visibility": region_data.get("initial_visibility", {}),
               "initial_known_water": region_data.get("initial_known_water", {})}
    target = f"data/scenarios/{scenario}"
    out = {"id": scenario, "name": entry["name"], "ready": geometry is not None,
           "geometry_sha256": expected_hash, "locations": len(provinces),
           "map": f"res://{target}/map.json", "polygons": f"res://{target}/polygons.json"}
    if geometry is not None:
        obj = json.loads(geometry)
        ids = sorted(provinces)
        if set(obj["polygons"]) != set(ids):
            raise ValueError(f"Map and geometry IDs differ for {scenario}")
        binary_geometry = bake_triangles and scenario in {"world_1400", "north_america"}
        cache = obj.get("render_borders", {})
        if cache:
            if cache["ids_sha256"] != hashlib.sha256("\n".join(ids).encode()).hexdigest():
                raise ValueError(f"Stale geometric border IDs for {scenario}")
            edges = zlib.decompress(base64.b64decode(cache["data"]))
            if len(edges) != cache["count"] * 24:
                raise ValueError(f"Invalid borders for {scenario}")
            if binary_geometry:
                border_path = f"{target}/borders.bin"
                put(border_path, edges)
                raw_map["borders_binary"] = f"res://{border_path}"
            else:
                raw_map["render_edges"] = [[round(ax, 4), round(ay, 4), round(bx, 4), round(by, 4),
                                           ids[int(left)] if left >= 0 else "", ids[int(right)] if right >= 0 else ""]
                                          for ax, ay, bx, by, left, right in struct.iter_unpack("<6f", edges)]
        put(f"{target}/polygons.json", geometry)
        if binary_geometry:
            geometry_path = f"{target}/geometry.bin"
            write_binary_geometry(geometry_path, obj, provinces, ids)
            raw_map["geometry_binary"] = f"res://{geometry_path}"
        elif bake_triangles:
            triangles = {key: vertices.tolist() for key, vertices in iter_render_triangles(obj, provinces)}
            write_json(f"{target}/render_triangles.json", {"triangles": triangles})
    write_json(f"{target}/map.json", raw_map)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="v235 checkout directory or release ZIP")
    parser.add_argument("--geometry-archive", type=Path, action="append", default=[])
    parser.add_argument("--geometry-dir", type=Path)
    parser.add_argument("--bake-triangles", action="store_true", help="Use the original NumPy and earcut triangulation pipeline")
    args = parser.parse_args()
    with ExitStack() as stack:
        if args.source.is_dir():
            files = directory_files(args.source)
            read = lambda key: files[key].read_bytes()
        else:
            archive = stack.enter_context(ZipFile(args.source))
            files = archive_files(archive)
            read = lambda key: archive.read(files[key])
        if "data/content/wc_map_registry.json" not in files:
            parser.error("The source does not contain the v235 scenario registry.")
        fallbacks = []
        for path in args.geometry_archive:
            fallback = stack.enter_context(ZipFile(path))
            fallbacks.append((fallback, archive_files(fallback)))
        registry = json.loads(read("data/content/wc_map_registry.json"))["maps"]
        scenarios = []
        for entry in registry:
            geometry_path = str(PurePosixPath(entry["map_file"]).with_name("province_polygons.json"))
            geometry, wanted = load_geometry(read(geometry_path), geometry_path, fallbacks, args.geometry_dir)
            data = make_map(entry, read, files, geometry, wanted, args.bake_triangles)
            scenarios.append(data)
            print(data["id"], data["locations"], "geometry verified" if data["ready"] else "LFS geometry missing", flush=True)
        for name in sorted(files):
            if name.startswith(ASSET_PREFIXES) and not name.endswith(".npz"):
                put(name, read(name))
            if name.startswith(("data/content/", "data/events/")) and name.endswith(".json"):
                put(name, read(name))
        write_json("data/scenarios/index.json", {"scenarios": scenarios})


if __name__ == "__main__":
    main()
