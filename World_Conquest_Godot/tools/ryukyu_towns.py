"""Survey two separate town pads along the existing Ryukyu road network."""
import math
import json
from pathlib import Path

import numpy as np
import shapely as geo


def _roads(paths):
    for strips in paths.values():
        for strip in strips:
            records = np.asarray(strip)
            # Same strip including both shoulders as IntercityRoads._append_roads.
            edge = (.295 / 2 + .06) * records[:, 2:4]
            yield geo.Polygon(np.vstack((records[:, :2] - edge, (records[:, :2] + edge)[::-1]))).buffer(0)
            # The baked mesh also rounds open ends at single-road villages.
            for endpoint in (records[0], records[-1]):
                yield geo.Point(endpoint[:2]).buffer(.295 / 2 + .06)


def _pads(g, sites):
    roads = geo.union_all(list(_roads(g["road_paths"])))
    obstructions = []
    access = []
    for dock in g["harbors"]:
        # At full build the warehouses reach 1.53 inland. Reserve their
        # oriented box, so a nearby town can still connect behind the quay.
        c, s = math.cos(dock["angle"]), math.sin(dock["angle"])
        corners = np.array([[-2.42,-1.8],[2.42,-1.8],[2.42,1.05],[-2.42,1.05]])
        obstructions.append(geo.Polygon(corners @ np.array([[c,s],[-s,c]]) * dock["scale"] + dock["point"]))
        obstructions.append(geo.LineString(dock["shoreline"]).buffer(.56*dock["scale"]))
    for mine in g["mines"].values():
        obstructions.append(geo.Point(mine["center"]).buffer(1.25*mine["radius"]))
        access.append(geo.LineString(mine["road"]).buffer(.39))
    for site in sites:
        obstructions.append(geo.Point(site["point"]).buffer(.51*site["size"]))
        access.append(geo.LineString(site["path"]).buffer(.26))
    return roads, geo.union_all(obstructions), geo.union_all(access)


def _survey(land, town, lines, keepout, buildings):
    # Search close to the unmodified march destination. Use the same connected
    # land component, even in a province containing several larger islands.
    ground = land.buffer(-.15).difference(buildings)
    free = ground.difference(keepout)
    axis = np.arange(-8., 8.01, .20)
    xy = np.stack(np.meshgrid(axis, axis), axis=-1).reshape(-1, 2)
    xy = xy[np.linalg.norm(xy, axis=1) < 8.] + town
    geo.prepare(free)
    xy = xy[geo.contains_xy(free, *xy.T)]
    radius = geo.distance(geo.points(xy), free.boundary) - .025
    xy, radius = xy[radius >= .55], radius[radius >= .55]
    # Keep one generous candidate per cell. Each lane ends on the centre
    # line of an actual province strip and will remain dry at full width.
    order = np.argsort(-radius, kind="stable")
    cells = np.floor((xy[order]-town) / .56)
    order = order[np.unique(cells, axis=0, return_index=True)[1]]
    xy, radius = xy[order], radius[order]
    links = geo.shortest_line(geo.points(xy), lines)
    good = geo.contains(ground, links)
    xy, radius, links = xy[good], radius[good], links[good]
    hubs = geo.get_coordinates(geo.get_point(links, 1))
    # Prefer broad footprints close together, with short independent entries.
    spacing = np.linalg.norm(xy[:, None] - xy, axis=2)
    distance = np.linalg.norm(xy-town, axis=1)
    run = np.linalg.norm(xy-hubs, axis=1)
    size = np.minimum(radius, 3.85)
    score = np.sqrt(size) - .045 * distance - .07 * (run - size)
    pairs = score[:, None] + 1.12 * score[None, :] - .045 * spacing - .02 * distance[:, None]
    pairs[spacing < size[:, None] + size + .14] = -np.inf
    for index in np.argsort(-pairs.ravel()):
        i, j = np.unravel_index(index, pairs.shape)
        if not np.isfinite(pairs[i, j]):
            break
        if links[i].distance(geo.Point(xy[j])) < size[j]+.13:
            continue
        if links[j].distance(geo.Point(xy[i])) < size[i]+.13:
            continue
        if links[i].crosses(links[j]):
            continue
        return [(xy[k], hubs[k], size[k]) for k in (i, j)]
    raise ValueError(f"No two safe Ryukyu town pads near {town}")


def plan(g, provinces, lands, sites):
    # Each mirrored/rotated template must fit regardless of the campaign seed
    # or the set of occupied plots. Include the largest version of every lot.
    file = Path(__file__).resolve().parents[1]/"data/content/town_quarters.json"
    for template in json.loads(file.read_text(encoding="utf-8"))["layouts"]:
        assert template["lanes"][0][0] == [-.975, 0.]
        for lane in template["lanes"]:
            assert all(math.hypot(*pt)+.014 <= 1. for pt in lane)
        for lot in template["lots"] + sum(template["cottages"], []):
            assert math.hypot(*lot[:2])+lot[2]/math.sqrt(2) <= 1.
    roads, buildings, paths = _pads(g, sites)
    other_lanes = geo.union_all([geo.LineString(m["road"]) for m in g["mines"].values()]
                                + [geo.LineString(fort["path"]) for fort in sites])
    keepout = roads.buffer(.11).union(paths)
    records, clearings = {}, []
    for pid, row in provinces.items():
        town = np.array([row["x"], row["y"]])
        land = next(part for part in geo.get_parts(lands[pid]) if part.contains(geo.Point(town)))
        lines = geo.MultiLineString([[v[:2] for v in strip] for strip in g["road_paths"][pid]])
        marker, district = _survey(land, town, lines, keepout, buildings)
        marker_xy, market, first = marker
        district_xy, station, second = district
        # First street vertex in every town_quarters template, independent of seed.
        entry = district_xy + (station-district_xy) * (.975 * second / np.linalg.norm(station-district_xy))
        # Always reach the market, even for the sparsest roof layout. Give long
        # approaches a slight bend where there is room inside the reserved pad.
        t = np.linspace(0,1,10)[:,None]
        delta = marker_xy-market
        bend = np.array([-delta[1],delta[0]])*min(.054,.15/np.linalg.norm(delta))
        spur = market + t*delta + np.sin(t*math.pi)**2 * bend
        if not geo.LineString(spur).buffer(.085).within(land.difference(buildings.union(paths))):
            spur = market + t*delta
        records[pid] = dict(site=[*town.tolist(), *marker_xy.round(5).tolist(), round(float(first), 5)],
                            district=[*station.round(5).tolist(), *district_xy.round(5).tolist(), round(float(second), 5)],
                            entry=entry.round(5).tolist(), spur=spur.round(5).tolist())
        pads = [geo.Point(xy).buffer(size) for xy, _, size in (marker, district)]
        lanes = [geo.LineString(spur), geo.LineString([station, entry])]
        assert pads[0].distance(pads[1]) >= .13, pid
        for i in range(2):
            assert land.contains(pads[i]) and pads[i].disjoint(keepout) and pads[i].disjoint(buildings)
            assert lines.distance(geo.Point(lanes[i].coords[0])) < .001
            assert lanes[i].distance(pads[1-i]) >= .12
            assert land.contains(lanes[i].buffer(.09)) and lanes[i].disjoint(buildings)
            # Sharing the endpoint at the crossroads is intentional.
            assert not lanes[i].crosses(other_lanes) and lanes[i].intersection(other_lanes).length < .001
        clearings.extend(pads + [line.buffer(.18) for line in lanes])
    return records, geo.union_all(clearings)
