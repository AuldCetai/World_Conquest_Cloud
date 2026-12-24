"""Verify shipped mine circles, hillside access tracks and scenery IDs offline."""
import numpy as np
import shapely
from PIL import Image
from shapely.geometry import LineString, Point, Polygon
from shapely.affinity import scale

from japan_lake_water import lake_geometry
from prepare_japan_clearances import DATA, GAP, CORNERS, batches, stages
from prepare_japan_harbors import port_bounds
from prepare_japan_irrigation import read
from prepare_japan_mines import coast
from prepare_japan_shoreline import sample_dem


def test_sites():
    catalog = read("mine_sites")
    sites = catalog["sites"]
    provinces = read("map")["provinces"]
    expected = {pid for pid, row in provinces.items() if row.get("habitable")}
    assert catalog["schema"] == 1 and len(sites) == 492
    assert expected - set(sites) == {"JPN-000500", "JPN-000656"} and set(sites) <= expected
    pids = list(sites)
    centers = np.array([s["center"] for s in sites.values()])
    points = shapely.points(centers)
    radii = np.array([s["radius"] for s in sites.values()])
    assert np.all((radii > .4) & (radii <= 4.)) and (radii >= 3.3).sum() > 450
    lanes = np.array([LineString(s["road"]) for s in sites.values()])
    assert {pid for pid, row in sites.items() if not row["road"]} == {"JPN-000176","JPN-000317"}
    road_network = shapely.STRtree([LineString(e["points"]) for e in read("roads")["edges"]])
    raw = read("polygons")["polygons"]
    islands = coast()
    for pid, point, radius, lane in zip(pids, points, radii, lanes):
        land = shapely.union_all([Polygon(r) for r in raw[pid]])
        assert land.contains(point) and point.distance(land.boundary) > radius + .3, pid
        inside = islands.query(point, predicate="within")
        assert len(inside) == 1 and point.distance(islands.geometries[inside[0]].boundary) > radius+.3, pid
        if lane.is_empty:
            continue
        for boundary in (land, islands.geometries[inside[0]]):
            assert boundary.contains(lane) and boundary.boundary.distance(lane) > .35, pid
        # Check the exact projected gate and the first intersection with
        # a permanent intercity route. No crossings or doubled road tails.
        xy = np.asarray(lane.coords)
        a = sites[pid]["angle"]
        right = np.array([np.cos(a), np.sin(a)])
        gate = np.array(sites[pid]["center"]) + radius*(-.15*right + .72*np.array([-right[1],right[0]]))
        assert np.linalg.norm(gate-xy[0]) < .0001, pid
        assert road_network.query(Point(xy[-1]), predicate="dwithin", distance=.0001).size, pid
        assert not road_network.query(LineString(xy[:-1]), predicate="intersects").size, pid
        assert lane.is_simple and lane.length < 40, pid
        delta = np.diff(xy, axis=0)
        tangent = delta / np.linalg.norm(delta, axis=1)[:,None]
        assert np.all((tangent[:-1]*tangent[1:]).sum(axis=1) > np.cos(np.radians(21))), pid
    for objects, distance in ((lanes,.34),(points, radii+.17)):
        a, b = shapely.STRtree(lanes).query(objects, predicate="dwithin", distance=distance)
        assert np.all(a==b), "road crosses another mine or access track"
    # Test the rounded runtime angle at both the entrance and the rear wall.
    angles = np.array([s["angle"] for s in sites.values()])
    up = np.column_stack([np.sin(angles), -np.cos(angles)]) * (.68*radii[:, None])
    with Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")) as grid:
        dem = np.asarray(grid, dtype=float)-12000
    front, z, back = [sample_dem(dem, centers + i*up, (3000,2400)) for i in (-1,0,1)]
    assert np.array_equal(np.rint(z), [s["elevation"] for s in sites.values()])
    assert np.all((front >= 0) & (front < z) & (z < back) & (z < 1850))

    def avoid(name, objects, access=True):
        index = shapely.STRtree(objects)
        hits, _ = index.query(points, predicate="dwithin", distance=radii)
        assert not len(hits), (name, [pids[i] for i in hits])
        if access:
            hits, _ = index.query(lanes, predicate="dwithin", distance=.17)
            assert not len(hits), (name, "track", [pids[i] for i in hits])

    towns = read("settlement_sites")
    for name in ("settlement_sites", "building_districts"):
        avoid(name, [Point(v[2:4]).buffer(v[4]+.08, quad_segs=48) for v in read(name).values()],
              access=name!="settlement_sites")
    avoid("lanes", [LineString([towns[pid][2:4], entry]).buffer(.28)
                    for pid, entry in read("district_approaches").items()])
    avoid("roads", [LineString(v["points"]).buffer(.5*v["width_map_units"]+.2)
                    for v in read("roads")["edges"]], access=False)
    avoid("bridges", [LineString(line).buffer(.5*v["width_map_units"]+.2)
                      for v in read("bridges")["bridges"] for line in v["deck_paths"]])
    avoid("rivers", [LineString(v["points"]).buffer(.5*v["width_map_units"]+.2)
                     for v in read("rivers")["rivers"]])
    avoid("lakes", [lake_geometry(DATA)])
    avoid("ports", [box for h in read("harbors")["harbors"] for box in port_bounds(h)])
    avoid("port lanes", [LineString(h["connector"]).buffer(.22) for h in read("harbors")["harbors"]])
    avoid("waterworks", [stage for plan in read("irrigation")["sites"].values() for stage in stages(plan)])
    avoid("Fuji", [scale(Point(1724.,1555.91).buffer(10.1), 1., 1/1.24)])

    # Reverse the survey's tree query. Each full circle must have exactly the
    # set of overlapping transformed quads and never hide a building or path.
    expected = {pid: [{}] for pid in pids}
    for kind, offset, positions, axes, tiles in batches():
        quads = shapely.polygons(positions[:,None,:] + CORNERS @ axes)
        batch = shapely.STRtree(quads)
        affected = set(zip(*batch.query(points, predicate="dwithin", distance=radii+GAP)))
        affected.update(zip(*batch.query(lanes, predicate="dwithin", distance=.17+GAP)))
        for i,j in sorted(affected):
            assert tiles is None or tiles[j] < 8 or tiles[j] == 14, (pids[i], kind, j)
            delta = expected[pids[i]][0]
            if kind == "trees":
                delta.setdefault("trees", []).append(offset + int(j))
            else:
                delta.setdefault("country", {}).setdefault(kind, []).append(int(j))
    assert catalog["clearance"] == expected
    print(f"{len(sites)} mine sites and {np.count_nonzero(~shapely.is_empty(lanes))} haul roads passed.")


if __name__ == "__main__":
    test_sites()
