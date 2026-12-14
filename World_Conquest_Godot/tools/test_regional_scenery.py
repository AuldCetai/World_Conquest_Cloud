"""Independent, focused invariants for the two shipped regional scenery packs."""
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

ROOT = Path(__file__).resolve().parents[1]


class RegionalScenery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = {}
        for mid in ("world_1400", "north_america"):
            folder = ROOT / "data/scenarios" / mid
            load = lambda name: json.loads((folder / name).read_text(encoding="utf-8-sig"))
            world, raw = load("map.json"), load("polygons.json")["polygons"]
            cls.maps[mid] = (folder, world, raw, load("scenery/objects.json"), load("scenery/manifest.json"))

    def test_campaign_hashes_and_standard_ids(self):
        for mid, (folder, world, raw, objects, manifest) in self.maps.items():
            with self.subTest(map=mid):
                for name, expected in manifest["province_hashes"].items():
                    self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected)
                self.assertEqual(set(world["provinces"]),set(raw))
                self.assertEqual(manifest["farmland"], "dry fields")
                self.assertFalse(manifest["campaign_mutated"])

    def test_complete_town_footprints_and_farmland(self):
        for mid, (_, world, raw, objects, _) in self.maps.items():
            shapes = {}
            def shape(pid):
                if pid not in shapes:
                    shapes[pid] = shapely.make_valid(shapely.union_all([Polygon(r) for r in raw[pid]]))
                return shapes[pid]
            for pid, row in objects["towns"].items():
                with self.subTest(map=mid, town=pid):
                    self.assertFalse(world["provinces"][pid]["water"])
                    self.assertFalse(world["provinces"][pid]["impassable"])
                    disk = Point(row["point"]).buffer(row["radius"]*.99)
                    self.assertLess(disk.difference(shape(pid)).area, 1.e-5)
            for field in objects["fields"]:
                p = world["provinces"][field["province"]]
                poly = Polygon(field["points"])
                self.assertTrue(poly.is_valid)
                self.assertGreater(poly.area, .14)
                self.assertFalse(p["impassable"] or p["water"])
                self.assertNotIn(p["terrain"], ("Desert", "Mountains", "Tundra", "Glacier"))
                self.assertLess(poly.difference(shape(field["province"]).buffer(.00002)).area, .0002)

    def test_roads_follow_existing_connections_and_stay_on_land(self):
        for mid, (_, world, raw, objects, _) in self.maps.items():
            for road in objects["roads"]:
                a, b = road["a"], road["b"]
                self.assertIn(b,world["provinces"][a]["neighbors"])
                land = shapely.make_valid(shapely.union_all([Polygon(r) for pid in (a,b) for r in raw[pid]])).buffer(.00002)
                self.assertLess(LineString(road["points"]).buffer(.045).difference(land).area, .0001)

    def test_tree_budget_and_geography_sample(self):
        for mid, (folder, world, raw, objects, _) in self.maps.items():
            trees = json.loads((folder / "scenery/trees.json").read_text())
            records = np.fromfile(folder / "scenery/trees.bin",dtype="<f4").reshape(-1,8)
            self.assertEqual(len(records),trees["count"])
            self.assertGreater(len(records),1000)
            self.assertLessEqual(len(records),100000 if mid=="world_1400" else 60000)
            self.assertTrue(np.isfinite(records).all())
            self.assertEqual(sum(r["count"] for r in trees["chunks"]),len(records))
            forests = [shapely.make_valid(Polygon(r)) for pid,p in world["provinces"].items()
                       if not p["water"] and p["vegetation"] in ("Forest","Jungle","Taiga","Woodland","Rainforest","Dense Forest") for r in raw[pid]]
            sample = records[::max(1,len(records)//2048)]
            hits = shapely.STRtree(forests).query(shapely.points(sample[:,:2]),predicate="within")
            self.assertEqual(len(np.unique(hits[0])),len(sample))
            # All records, not just the sample, remain inside map bounds.
            self.assertTrue(((records[:,0]>=0)&(records[:,0]<=world["width"])).all())
            self.assertTrue(((records[:,1]>=0)&(records[:,1]<=world["height"])).all())


if __name__ == "__main__":
    unittest.main(verbosity=2)
