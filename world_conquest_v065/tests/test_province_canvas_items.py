import unittest
from core.province_canvas_items import ProvinceCanvasItems


class Canvas:
    def __init__(self):
        self.calls = []
        self.next_id = 0
    def create_polygon(self, *points, **options):
        self.next_id += 1
        self.calls.append(('create', self.next_id, points))
        return self.next_id
    def delete(self, item):
        self.calls.append(('delete', item))
    def coords(self, item, *points):
        self.calls.append(('coords', item, points))
    def tag_raise(self, tag):
        self.calls.append(('raise', tag))


class PersistentItemsTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProvinceCanvasItems()
        self.canvas = Canvas()
        self.parts = ((0, 0, 4, 0, 0, 4), (5, 5, 7, 5, 5, 7))

    def test_unchanged_refresh_does_no_canvas_work(self):
        self.registry.highlight(self.canvas, 'A', self.parts)
        self.canvas.calls.clear()
        self.registry.highlight(self.canvas, 'A', self.parts)
        self.assertEqual(self.canvas.calls, [])
        self.assertEqual(self.registry.items['A']['inspection'], [1, 2])

    def test_transform_preserves_ids(self):
        self.registry.highlight(self.canvas, 'A', self.parts)
        changed = tuple(tuple(x + 10 for x in part) for part in self.parts)
        self.canvas.calls.clear()
        self.registry.highlight(self.canvas, 'A', changed)
        self.assertEqual([c[0] for c in self.canvas.calls], ['coords', 'coords', 'raise'])
        self.assertEqual(self.registry.items['A']['inspection'], [1, 2])

    def test_focus_change_only_deletes_old_highlights(self):
        self.registry.record('A', 'marker', 99)
        self.registry.highlight(self.canvas, 'A', self.parts)
        self.canvas.calls.clear()
        self.registry.highlight(self.canvas, 'B', self.parts[:1])
        self.assertEqual([c for c in self.canvas.calls if c[0] == 'delete'], [('delete', 1), ('delete', 2)])
        self.assertEqual(self.registry.items['A']['marker'], [99])
        self.assertNotIn('inspection', self.registry.items['A'])

    def test_empty_and_reset_invalidate_ids(self):
        self.registry.highlight(self.canvas, 'A', self.parts)
        self.registry.highlight(self.canvas, None, ())
        self.assertNotIn('inspection', self.registry.items['A'])
        self.registry.reset()
        self.assertEqual(self.registry.items, {})
        self.registry.highlight(self.canvas, 'A', self.parts)
        self.assertEqual(self.registry.items['A']['inspection'], [3, 4])

    def test_multiple_roles_and_parts(self):
        for role, item in [('marker', 10), ('vector_fill', 11), ('vector_fill', 12)]:
            self.registry.record('A', role, item)
        self.assertEqual(self.registry.items['A'], {'marker': [10], 'vector_fill': [11, 12]})

class IntegrationTests(unittest.TestCase):
    def test_renderer_wires_registry_lifecycle(self):
        import ast
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / 'world_conquest_v065_game.py').read_text(encoding='utf-8')
        defs = {n.name: n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}
        draw = ast.get_source_segment(source, defs['_draw_map_impl'])
        self.assertLess(draw.index('PROVINCE_CANVAS_ITEMS.reset()'), draw.index('canvas.delete("all")'))
        for role in ('marker', 'owner_ring', 'vector_fill'):
            self.assertIn('"' + role + '"', draw)
        refresh = ast.get_source_segment(source, defs['refresh_province_highlights'])
        self.assertIn('PROVINCE_CANVAS_ITEMS.highlight(canvas, focus, tuple(parts))', refresh)
        self.assertNotIn('canvas.delete', refresh)
