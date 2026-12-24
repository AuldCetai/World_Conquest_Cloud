"""Focused offline regression: country-only strokes must never alter pick IDs."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image

SPEC = importlib.util.spec_from_file_location('preview_generator', Path(__file__).with_name('prepare_campaign_previews.py'))
GEN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GEN)


class PreviewBorders(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_root = GEN.ROOT
        GEN.ROOT = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(setattr, GEN, 'ROOT', self.original_root)
        self.world = {'width': 300, 'height': 100, 'countries': {
            'AAAA': {'color': '#aacc88', 'capital': 'p1'}, 'BBBB': {'color': '#cc9988', 'capital': 'p3'}},
            'provinces': {name: {'owner': tag, 'x': x, 'y': 50, 'habitable': True,
                'terrain': 'Plains', 'resource': 'food'} for name, tag, x in [('p1', 'AAAA', 50), ('p2', 'AAAA', 150), ('p3', 'BBBB', 250)]},
            'render_edges': [[100, 0, 100, 100, 'p1', 'p2'], [200, 0, 200, 100, 'p2', 'p3'], [0, 0, 0, 100, 'p1', '']]}
        self.geometry = {'polygons': {name: [[[x, 0], [x + 100, 0], [x + 100, 100], [x, 100]]]
            for name, x in [('p1', 0), ('p2', 100), ('p3', 200)]}}

    def test_exact_exterior_edge_filter(self):
        self.assertEqual(list(GEN.country_exterior_edges(self.world)), [(200, 0, 200, 100), (0, 0, 0, 100)])
        self.world['provinces']['p1']['water'] = True
        self.world['provinces']['p2']['terrain'] = 'Sea Zone'
        self.assertEqual(list(GEN.country_exterior_edges(self.world)), [(200, 0, 200, 100)])

    def bake(self):
        folder = GEN.ROOT / 'data/content'
        folder.mkdir(parents=True)
        (folder / 'religion_colors.json').write_text('{"colors":{}}')
        (GEN.ROOT / 'map.json').write_text(json.dumps(self.world))
        (GEN.ROOT / 'polygons.json').write_text(json.dumps(self.geometry))
        GEN.prepare({'id': 'fixture', 'map': 'res://map.json', 'polygons': 'res://polygons.json'})
        output = GEN.ROOT / 'Assets/campaign_previews/fixture'
        return output, json.loads((output / 'index.json').read_text())

    def test_no_interior_stroke_in_any_mode_and_country_edge_visible(self):
        output, manifest = self.bake()
        scale = manifest['size'][0] / self.world['width']
        for mode in ('political', 'terrain', 'religious', 'trade'):
            with self.subTest(mode=mode), Image.open(output / (mode + '.png')) as image:
                self.assertEqual(image.getpixel((round(100 * scale), 100)), image.getpixel((round(99 * scale), 100)))
                self.assertEqual(image.getpixel((round(200 * scale), 100)), (23, 37, 43))
        self.assertEqual(manifest['border_scope'], 'country_exterior')
        self.assertEqual(manifest['country_border_segments'], 2)

    def test_distinct_province_pick_ids_and_verified_country_points(self):
        output, manifest = self.bake()
        with Image.open(output / 'pick.png') as image:
            left = image.getpixel((200, 100))
            middle = image.getpixel((600, 100))
            self.assertNotEqual(left, middle, 'same-owner fills must retain independent province IDs')
            for tag, uv in manifest['country_points'].items():
                rgb = image.getpixel((int(uv[0] * image.width), int(uv[1] * image.height)))
                index = rgb[0] + rgb[1] * 256 + rgb[2] * 65536
                self.assertEqual(manifest['locations'][index]['owner'], tag)

    def test_unplayable_country_has_no_suggested_pick_point(self):
        self.world['countries']['BBBB']['playable'] = False
        _, manifest = self.bake()
        self.assertEqual(set(manifest['country_points']), {'AAAA'})


if __name__ == '__main__':
    unittest.main()
