"""Checkpoint restoration invariants and derived atlas/port consistency."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_bytes())


class MapRestore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read(ROOT/"reports/map_restore_v272/restore_manifest.json")
        cls.world = read(ROOT/"data/scenarios/japan_1400/campaign_frontier.json")

    def test_map_is_checkpoint_with_explicit_revision_only(self):
        current = dict(self.world)
        self.assertEqual(current.pop("province_setup_revision"), 272)
        self.assertEqual(current.pop("restored_from_checkpoint"), "before_v264")
        canonical = json.dumps(current, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), self.manifest["checkpoint_campaign_canonical_sha256"])
        self.assertEqual(len(current["provinces"]), 8067)
        self.assertEqual(sum(not p.get("water", False) for p in current["provinces"].values()), 7889)
        self.assertEqual(sum(p.get("urban", 0)+p.get("rural", 0) for p in current["provinces"].values()), 80970640)

    def test_all_restored_geometry_assets_match_and_links_resolve(self):
        exception = self.manifest["metadata_only_exception"]
        for path, digest in self.manifest["restored_files"].items():
            if path != exception:
                self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(), digest, path)
        ids = set(self.world["provinces"])
        for pid, p in self.world["provinces"].items():
            for kind in ["neighbors", "travel_neighbors"]:
                self.assertTrue(set(p.get(kind, [])) <= ids, (pid, kind))
        self.assertNotIn("seaways", [m["id"] for m in self.world["region_modules"]])
        for path in self.manifest["retired_paths"]:
            if not path.endswith("coastal_ports.json"):
                self.assertFalse((ROOT/path).exists(), path)

    def test_selector_uses_restored_data_and_all_other_maps_untouched(self):
        index = read(ROOT/"data/scenarios/index.json")
        self.assertEqual([x for x in index["scenarios"] if x["id"] != "japan_1400"],
                         self.manifest["preserved_other_scenarios"])
        entry = next(x for x in index["scenarios"] if x["id"] == "japan_1400")
        preview = read(ROOT/"Assets/campaign_previews/japan_1400/index.json")
        for field in ["map", "polygons"]:
            self.assertEqual(preview[field+"_sha256"], hashlib.sha256((ROOT/entry[field].removeprefix("res://")).read_bytes()).hexdigest())

    def test_current_governments_and_harbor_rules_survive(self):
        governance = read(ROOT/"data/content/country_governance.json")
        self.assertEqual(len(governance["mandate"]["reforms"]), 7)
        ports = read(ROOT/"data/scenarios/japan_1400/coastal_ports.json")
        self.assertEqual(ports["province_setup_revision"], 272)
        self.assertEqual(ports["unplaced"], [])
        coast = set(ports["coastal_provinces"])
        self.assertEqual(len(coast), len(ports["coastal_provinces"]))
        self.assertTrue(coast <= set(self.world["provinces"]))
        plans = read(ROOT/"data/scenarios/japan_1400/harbors.json")["harbors"][:]
        for pack in self.world["region_modules"]:
            plans += read(ROOT/pack["geometry"].removeprefix("res://")).get("harbors", [])
        plans += ports["harbors"]
        self.assertTrue({p["province"] for p in plans} <= coast)


if __name__ == "__main__":
    unittest.main()
