import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "world_conquest_v065_game.py").read_text(encoding="utf-8")

class OccupationFeatureTests(unittest.TestCase):
    def test_owner_and_controller_are_separate_state(self):
        self.assertIn("territory_controller = {}", SOURCE)
        self.assertIn("territory_controller = territory_owner.copy()", SOURCE)
        self.assertIn('"territory_controller": territory_controller', SOURCE)

    def test_capture_changes_controller_without_overwriting_owner(self):
        engine=(ROOT/'core/campaign_combat.py').read_text()
        self.assertIn('state.controllers[province]=owner',engine)
        self.assertNotIn('state.owners[province]=owner',engine)

    def test_overlay_is_separate_and_uses_cached_polygon_masks(self):
        self.assertIn("RASTER_OCCUPATION_PACKAGE_CACHE", SOURCE)
        self.assertIn('package["masks"].get(province)', SOURCE)
        self.assertIn('prepare_tiles(package, overlay_package["image"]', SOURCE)
        tiles = (ROOT / 'core' / 'province_raster_tiles.py').read_text(encoding='utf-8-sig')
        self.assertIn("('occupation', occupation)", tiles)
        self.assertIn("registry.record(province, role, item)", tiles)

if __name__ == "__main__":
    unittest.main()
