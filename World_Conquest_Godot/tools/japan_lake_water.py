"""Observed natural lakes and their surface outlets in Japan scenario world coordinates."""
import json

import shapely
from shapely.geometry import Point, shape


def lake_sources(folder):
    source = folder / "source_geography"
    return [source / "natural_earth_lakes.geojson", source / "historical_lakes.geojson"]


def lake_records(folder):
    natural_file, historical_file = lake_sources(folder)
    historical = json.loads(historical_file.read_text(encoding="utf-8"))
    biwa = historical["existing_lake"]
    natural = json.loads(natural_file.read_text(encoding="utf-8"))
    existing = next(f for f in natural["features"] if f["properties"]["name"] == biwa["source_name"])
    features = [(biwa, existing["geometry"])]
    features.extend((f["properties"], f["geometry"]) for f in historical["features"])
    records = []
    for metadata, raw in features:
        geometry = shape(raw)
        bank = geometry.exterior
        outlet = bank.interpolate(bank.project(Point(metadata["outlet_anchor"])))
        records.append({"id": metadata["id"], "name": metadata["name"], "geometry": geometry,
                        "outlet": [outlet.x, outlet.y], "outlet_name": metadata["outlet_name"]})
    return records


def lake_geometry(folder):
    return shapely.union_all([record["geometry"] for record in lake_records(folder)])
