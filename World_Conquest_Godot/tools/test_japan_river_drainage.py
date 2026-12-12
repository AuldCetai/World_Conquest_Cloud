"""Verify the shipped source-to-sea topology independently of the river baker."""
import json
import unittest

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from japan_lake_water import lake_records
from japan_river_hydrology import sea_shore
from prepare_japan_rivers import ROOT, land_geometry, project


class RiverDrainage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = ROOT / "data/scenarios/japan_1400"
        def read(name):
            return json.loads((folder / name).read_text(encoding="utf-8"))
        network = read("rivers.json")
        cls.rows = {r["id"]: r for r in network["rivers"]}
        cls.lines = {k: LineString(r["points"]) for k,r in cls.rows.items()}
        cls.lakes = {lake["id"]: lake for lake in lake_records(folder)}
        cls.outlets = network["lake_outlets"]
        _, land = land_geometry(read("map.json"), read("polygons.json"))
        cls.coast = sea_shore(land)

    def test_island_in_lake_is_not_sea(self):
        mainland = Polygon(box(0,0,20,20).exterior.coords, [box(3,3,17,17).exterior.coords])
        island_in_lake = box(8,8,12,12)
        sea_island = box(23,8,24,10)
        coast = sea_shore(unary_union([mainland, island_in_lake, sea_island]))
        self.assertGreater(coast.distance(island_in_lake), 7.)
        self.assertGreater(coast.distance(Point(3,10)), 2.)
        self.assertAlmostEqual(coast.distance(Point(23,9)), 0.)
        self.assertAlmostEqual(coast.distance(Point(0,8)), 0.)

    def test_every_drawn_channel_flows_downstream_to_the_sea(self):
        for key in self.rows:
            with self.subTest(reach=key):
                current, seen = key, set()
                while True:
                    self.assertNotIn(current, seen, "drainage cycle")
                    seen.add(current)
                    row, line = self.rows[current], self.lines[current]
                    end = Point(row["points"][-1])
                    self.assertGreater(line.length, 0)
                    remaining = row["distance_to_sea_at_source"] - line.length
                    self.assertAlmostEqual(-row["flow_station_at_source"], row["distance_to_sea_at_source"], places=5)
                    if row["parent_id"]:
                        current = row["parent_id"]
                        self.assertLess(self.lines[current].distance(end), .02)
                        downstream = self.rows[current]["distance_to_sea_at_source"] - self.lines[current].project(end)
                    elif row.get("end_lake"):
                        lake = self.lakes[row["end_lake"]]
                        self.assertLess(lake["geometry"].boundary.distance(end), .02)
                        current = self.outlets[lake["id"]]
                        downstream = self.rows[current]["distance_to_sea_at_source"] + end.distance(Point(lake["outlet"]))
                    else:
                        self.assertEqual(row["mouth"], "coast")
                        self.assertLess(self.coast.distance(end), .02)
                        self.assertAlmostEqual(remaining, 0., places=4)
                        break
                    self.assertAlmostEqual(remaining, downstream, places=4)

    def test_historical_lakes_have_one_outflow_to_their_bay(self):
        targets = {"biwa": (135.426,34.656), "towada": (141.463,40.602), "toya": (140.836,42.473),
                   "inawashiro": (139.071,37.9477), "chuzenji": (140.852,35.741)}
        self.assertEqual(set(targets), set(self.outlets))
        for lake, target in targets.items():
            with self.subTest(lake=lake):
                discharges = [r for r in self.rows.values() if r.get("start_lake") == lake]
                self.assertEqual([r["id"] for r in discharges], [self.outlets[lake]])
                row = discharges[0]
                self.assertLess(Point(row["points"][0]).distance(Point(self.lakes[lake]["outlet"])), .001)
                seen = set()
                while row["parent_id"]:
                    self.assertNotIn(row["id"], seen)
                    seen.add(row["id"])
                    row = self.rows[row["parent_id"]]
                self.assertEqual(row["mouth"], "coast")
                self.assertLess(Point(row["points"][-1]).distance(Point(project(*target))), 6.)
        self.assertEqual(self.rows[self.outlets["chuzenji"]]["parent_id"], "hitachi-estuary")
        open_water = unary_union([r["geometry"].buffer(-.0001) for r in self.lakes.values()])
        self.assertLess(sum(line.intersection(open_water).length for line in self.lines.values()), .001)


if __name__ == "__main__":
    unittest.main()
