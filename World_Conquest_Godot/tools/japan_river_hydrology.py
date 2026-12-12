"""Join the documented lake outlets to surveyed rivers and the marine shoreline."""
import json
import math

import shapely
from shapely.geometry import LineString, Point, box
from shapely.ops import nearest_points, substring, unary_union


def sea_shore(land):
    """Use only the water component touching the outside of an enclosing frame."""
    west, south, east, north = land.bounds
    frame = box(west - 1., south - 1., east + 1., north + 1.)
    water = shapely.get_parts(frame.difference(land))
    ocean = next(part for part in water if part.intersects(frame.exterior))
    return ocean.boundary.intersection(land.boundary)


def rounded_points(line):
    return [[round(x, 5), round(y, 5)] for x, y in line.coords]


def first_contact(line, other):
    """Distance from the upstream endpoint to the first point on another shape."""
    geometry = line.intersection(other)
    if geometry.is_empty:
        return math.inf
    return min(line.project(Point(x, y)) for x, y in shapely.get_coordinates(geometry))


def fit_survey(line, outlet, lake, dry, coast):
    """Attach the surveyed river to this map's lake bank and marine shoreline.

    Small differences in source scale can place the first survey point inside
    the mapped lake, or the mouth on a reclaimed piece of coast. Constrain only
    the approach at either end, keeping the surveyed route between them.
    """
    inside = line.intersection(lake)
    start_at = max((line.project(Point(x,y)) for x,y in shapely.get_coordinates(inside)), default=0.)
    for i in range(41):
        at = start_at + i * .1
        if at > 4. or at >= line.length:
            break
        suffix = substring(line, at, line.length)
        link = LineString([outlet, suffix.coords[0]])
        if dry.covers(link) and link.length < 4.:
            coords = list(suffix.coords)
            if link.length > .0001:
                coords.insert(0, outlet)
            else:
                coords[0] = outlet
            line = LineString(coords)
            break
    else:
        raise ValueError(f"No dry approach to outlet {outlet}")
    if Point(line.coords[0]).distance(Point(outlet)) > .0001:
        raise ValueError(f"Survey misses mapped outlet at {outlet}")
    first_sea = first_contact(line, coast)
    if math.isfinite(first_sea):
        line = substring(line, 0, first_sea)
    else:
        end = Point(line.coords[-1])
        shore = nearest_points(end, coast)[1]
        if end.distance(shore) > 5.:
            raise ValueError(f"Survey ends inland near {end}")
        line = LineString([*line.coords, shore.coords[0]])
    if not dry.covers(line) or not line.is_simple:
        raise ValueError(f"Disconnected survey near {line.difference(dry)}")
    return line


def split_hitachi(rivers, outlets):
    """Give the historical Katori/Hitachi estuary its own downstream identity.

    The legacy Tone survey includes its modern diversion. The shared lower
    estuary is a separate reach so the Kinugawa is not named a 1400 Tone feeder.
    """
    outlet = next(r for r in outlets if r["start_lake"] == "chuzenji")
    main = next(r for r in rivers if r["id"] == outlet["parent_id"] and r["name"] == "Tone")
    line = LineString(main["points"])
    station = line.project(Point(outlet["points"][-1]))
    lower = dict(main, id="hitachi-estuary", name="Lower Hitachi (Katori estuary)",
                 points=rounded_points(substring(line,station,line.length)))
    for row in rivers:
        if row["parent_id"] == main["id"] and line.project(Point(row["points"][-1])) >= station:
            row["parent_id"] = lower["id"]
    main.update(points=rounded_points(substring(line,0,station)), parent_id=lower["id"], mouth="confluence")
    outlet["parent_id"] = lower["id"]
    rivers.append(lower)


def connect_lakes(rivers, land, sources, records, project):
    """Pin new outlets and truncate existing streams at their first true receiver."""
    path = sources / "lake_river_corridors.geojson"
    surveys = json.loads(path.read_text(encoding="utf-8"))["features"]
    lakes = {lake["id"]: lake for lake in records}
    if set(lakes) != {f["properties"]["lake"] for f in surveys}:
        raise ValueError("A historical lake has no surveyed outlet")
    water = unary_union([lake["geometry"] for lake in records])
    dry = land.difference(water).buffer(.000001)
    shapely.prepare(dry)
    coast = sea_shore(land)
    references = [(r["id"], LineString(r["points"])) for r in rivers if r["source"] == "natural_earth_10m"]
    outlets = []
    for feature in surveys:
        properties = feature["properties"]
        lake = lakes[properties["lake"]]
        surveyed = LineString([project(*p) for p in feature["geometry"]["coordinates"]])
        line = fit_survey(surveyed, lake["outlet"], lake["geometry"], dry, coast)
        contacts = [(first_contact(line, receiver), key) for key, receiver in references]
        at, parent = min(contacts, default=(math.inf, None))
        if math.isfinite(at):
            line = substring(line, 0, at)
        else:
            parent = None
        outlets.append({"id": "outlet-" + lake["id"], "name": properties["name"], "points": rounded_points(line),
            "width_map_units": .85, "source": "nii_mlit_river_corridor", "source_codes": properties["source_codes"],
            "start_lake": lake["id"], "parent_id": parent, "mouth": "tributary" if parent else "coast"})
    split_hitachi(rivers, outlets)
    receivers = [(r["id"], LineString(r["points"]), None) for r in outlets]
    receivers.extend((None, lake["geometry"], lake["id"]) for lake in records)

    retained = []
    for row in rivers:
        # Keep the authored receiving stem downstream of a lake discharge.
        if row["source"] == "natural_earth_10m":
            retained.append(row)
            continue
        line = LineString(row["points"])
        at, index = min((first_contact(line, shape), i) for i, (_, shape, _) in enumerate(receivers))
        if math.isfinite(at):
            if at < .05:
                continue
            parent, _, lake_id = receivers[index]
            row["parent_id"] = parent
            row["mouth"] = "lake" if lake_id else "tributary"
            if lake_id:
                row["end_lake"] = lake_id
            row["points"] = rounded_points(substring(line, 0, at))
        retained.append(row)
    # A previous tributary can meet a discarded tail beyond a corrected lake
    # outlet. Preserve every branch with a verifiable downstream connection.
    retained.extend(outlets)
    while True:
        shapes = {r["id"]: LineString(r["points"]) for r in retained}
        detached = {r["id"] for r in retained if r["parent_id"] and
                    (r["parent_id"] not in shapes or Point(r["points"][-1]).distance(shapes[r["parent_id"]]) > .02)}
        if not detached:
            break
        retained = [r for r in retained if r["id"] not in detached]
    return retained, {r["start_lake"]: r["id"] for r in outlets}
