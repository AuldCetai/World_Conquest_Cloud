"""Assign a continuous longitudinal coordinate to downstream-oriented river strips.

Distances follow the channel centreline, including only the downstream part of
a receiving reach. Across open lakes the straight inlet-to-outlet distance is
an approximation. A closed lake has no distance to sea, but does have a local
zero station so its tributaries still animate into it.
"""
from functools import lru_cache
from math import dist


def assign_flow_stations(rivers, lake_outlets):
    by_id = {row["id"]: row for row in rivers}
    if len(by_id) != len(rivers):
        raise ValueError("Duplicate river id in drainage stations")
    offsets = {}
    for key, row in by_id.items():
        points = row["points"]
        if len(points) < 2:
            raise ValueError(f"{key} has fewer than two river vertices")
        starts = [0.]
        for a, b in zip(points, points[1:]):
            starts.append(starts[-1] + dist(a, b))
        offsets[key] = starts

    def downstream_length(key, junction):
        points = by_id[key]["points"]
        # The tributary can enter partway along a receiving segment.
        best = (float("inf"), 0.)
        x, y = junction
        for index, (a, b) in enumerate(zip(points, points[1:])):
            dx, dy = b[0] - a[0], b[1] - a[1]
            sq = dx * dx + dy * dy
            if sq == 0:
                continue
            t = min(1., max(0., ((x - a[0]) * dx + (y - a[1]) * dy) / sq))
            d2 = (x - a[0] - t * dx) ** 2 + (y - a[1] - t * dy) ** 2
            station = offsets[key][index] + t * (offsets[key][index + 1] - offsets[key][index])
            best = min(best, (d2, station))
        if best[0] > .025 ** 2:
            raise ValueError(f"River junction {junction} misses downstream reach {key}")
        return offsets[key][-1] - best[1]

    visiting = set()

    @lru_cache(maxsize=None)
    def tail(id_):
        if id_ in visiting:
            raise ValueError(f"Drainage cycle at {id_}")
        visiting.add(id_)
        row = by_id[id_]
        mouth = row["points"][-1]
        parent = row.get("parent_id")
        lake = row.get("end_lake")
        if parent:
            distance, marine = tail(parent)
            distance += downstream_length(parent, mouth)
        elif lake:
            outlet = lake_outlets[lake]
            if outlet:
                distance, marine = tail(outlet)
                distance += offsets[outlet][-1] + dist(mouth, by_id[outlet]["points"][0])
            else:
                distance, marine = 0., False
        else:
            distance, marine = 0., True
        visiting.remove(id_)
        return distance, marine

    for id_, row in by_id.items():
        distance, marine = tail(id_)
        upstream = round(distance + offsets[id_][-1], 6)
        row["flow_station_at_source"] = -upstream
        row["distance_to_sea_at_source"] = upstream if marine else None
