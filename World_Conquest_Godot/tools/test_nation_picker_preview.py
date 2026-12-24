"""Offline integrity checks for maintained, ready scenario selection previews."""
import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
NEUTRAL_TAGS = {"", "Neutral", "neutral", "NEU", "---"}


def is_water(province):
    return province.get("water", False) or province.get("terrain") in ("Ocean", "Sea Zone")


class NationPickerPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        catalog = json.loads((ROOT / "data/scenarios/index.json").read_text(encoding="utf-8"))
        cls.scenarios = []
        for entry in catalog["scenarios"]:
            if not entry.get("ready"):
                continue
            source = ROOT / entry["map"].removeprefix("res://")
            polygons = ROOT / entry["polygons"].removeprefix("res://")
            folder = ROOT / "Assets/campaign_previews" / entry["id"]
            cls.scenarios.append((entry["id"], source, polygons, folder,
                                  json.loads(source.read_text(encoding="utf-8")),
                                  json.loads((folder / "index.json").read_text(encoding="utf-8"))))

    def test_preview_sources_and_declared_image_dimensions(self):
        self.assertTrue(self.scenarios, "No ready scenarios were checked")
        for name, source, polygons, folder, _, manifest in self.scenarios:
            with self.subTest(scenario=name):
                self.assertEqual(manifest["map_sha256"], hashlib.sha256(source.read_bytes()).hexdigest(),
                                 "Scenario changed: rebuild its campaign preview")
                self.assertEqual(manifest["polygons_sha256"], hashlib.sha256(polygons.read_bytes()).hexdigest(),
                                 "Geometry changed: rebuild its campaign preview")
                size = tuple(manifest["size"])
                self.assertEqual(len(size), 2)
                self.assertTrue(all(isinstance(value, int) and value > 0 for value in size))
                images = ["political", "terrain", "religious", "trade", "pick"]
                if "label_sites" in manifest:
                    images.append("province_borders")
                for mode in images:
                    with self.subTest(mode=mode), Image.open(folder / (mode + ".png")) as image:
                        self.assertEqual(image.size, size)

    def test_pick_rows_cover_current_land_and_raster_ids_are_valid(self):
        for name, _, _, folder, world, manifest in self.scenarios:
            with self.subTest(scenario=name):
                rows = manifest["locations"]
                self.assertIsNone(rows[0], "Zero is reserved for water/background")
                ids = [row["province"] for row in rows[1:]]
                self.assertEqual(len(ids), len(set(ids)), "Pick rows must have unique province IDs")
                self.assertEqual(set(ids), {pid for pid, p in world["provinces"].items() if not is_water(p)})
                for row in rows[1:]:
                    province = world["provinces"][row["province"]]
                    self.assertEqual(row["owner"], province.get("owner", "Neutral"))
                    self.assertEqual(row["name"], province.get("name", row["province"]))
                with Image.open(folder / "pick.png") as image:
                    self.assertEqual(image.mode, "RGB")
                    pixels = image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata()
                    largest_id = max(r + 256 * g + 65536 * b for r, g, b in pixels)
                    self.assertLess(largest_id, len(rows), "Pick raster contains an unknown province index")

    def test_suggested_country_points_hit_playable_owned_land(self):
        for name, _, _, folder, world, manifest in self.scenarios:
            with self.subTest(scenario=name), Image.open(folder / "pick.png") as image:
                self.assertTrue(manifest["country_points"], "No playable country pick points were checked")
                for tag, uv in manifest["country_points"].items():
                    with self.subTest(tag=tag):
                        self.assertNotIn(tag, NEUTRAL_TAGS)
                        self.assertIn(tag, world["countries"])
                        self.assertTrue(world["countries"][tag].get("playable", True))
                        self.assertEqual(len(uv), 2)
                        self.assertTrue(all(0 <= value < 1 for value in uv))
                        r, g, b = image.getpixel((int(uv[0] * image.width), int(uv[1] * image.height)))
                        index = r + 256 * g + 65536 * b
                        self.assertGreater(index, 0)
                        self.assertLess(index, len(manifest["locations"]))
                        row = manifest["locations"][index]
                        self.assertEqual(row["owner"], tag)
                        province = world["provinces"][row["province"]]
                        self.assertEqual(province.get("owner", "Neutral"), tag)
                        self.assertTrue(province.get("habitable", False))
                        self.assertFalse(is_water(province))
                        self.assertFalse(province.get("impassable", False))


if __name__ == "__main__":
    unittest.main()
