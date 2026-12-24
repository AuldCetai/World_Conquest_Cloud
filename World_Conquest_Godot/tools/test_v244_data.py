"""Focused build-gate and baked setup-map integrity checks."""
import copy
import hashlib
import json
import unittest
from pathlib import Path
from PIL import Image
from validate_ai_coverage import validate

ROOT = Path(__file__).resolve().parents[1]


class WorldSystemsDataTests(unittest.TestCase):
    def test_future_command_requires_ai_decision(self):
        source = (ROOT / 'native/simulation.hpp').read_text(encoding='utf-8')
        self.assertEqual(validate(source), 67)
        with self.assertRaisesRegex(ValueError, 'future_mechanic'):
            validate(source + '\nif(command=="future_mechanic") {}')
        catalog = json.loads((ROOT / 'data/content/ai_capabilities.json').read_text())
        changed = copy.deepcopy(catalog)
        changed['commands']['recruit']['implementation'] = ' '
        with self.assertRaisesRegex(ValueError, 'recruit'):
            validate(source, changed)

    def test_setup_images_match_current_scenarios_and_picking_ids(self):
        for scenario in json.loads((ROOT / 'data/scenarios/index.json').read_text())['scenarios']:
            if not scenario.get('ready'):
                continue
            with self.subTest(scenario=scenario['id']):
                folder = ROOT / 'Assets/campaign_previews' / scenario['id']
                manifest = json.loads((folder / 'index.json').read_text())
                source = ROOT / scenario['map'].removeprefix('res://')
                polygons = ROOT / scenario['polygons'].removeprefix('res://')
                self.assertEqual(manifest['map_sha256'], hashlib.sha256(source.read_bytes()).hexdigest())
                self.assertEqual(manifest['polygons_sha256'], hashlib.sha256(polygons.read_bytes()).hexdigest())
                world = json.loads(source.read_text())
                ids = {row['province'] for row in manifest['locations'][1:]}
                self.assertEqual(ids, {pid for pid, p in world['provinces'].items() if not p.get('water')})
                for mode in ('political', 'terrain', 'religious', 'trade', 'pick'):
                    with Image.open(folder / (mode + '.png')) as image:
                        self.assertEqual(list(image.size), manifest['size'])
                        self.assertLessEqual(image.width, 1280)
                        self.assertLessEqual(image.height, 720)
                        if mode == 'pick':
                            values = {(r + 256*g + 65536*b) for r,g,b in image.getdata()}
                            self.assertLess(max(values), len(manifest['locations']))

    def test_recommended_nations_are_playable_owners(self):
        rules = json.loads((ROOT / 'data/content/world_systems.json').read_text())
        for key, tags in rules['recommended'].items():
            world = json.loads((ROOT / 'data/scenarios' / key / 'map.json').read_text())
            owners = {p['owner'] for p in world['provinces'].values() if p.get('habitable')}
            self.assertTrue(set(tags) <= owners, key)
            self.assertTrue(all(world['countries'][t].get('playable', True) for t in tags), key)


if __name__ == '__main__':
    unittest.main()
