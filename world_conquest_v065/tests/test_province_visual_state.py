"""State coverage and integration checks; no Tk display required."""
import ast
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from core.province_visual_state import ProvinceVisualState

SOURCE = Path(__file__).resolve().parents[1] / "world_conquest_v065_game.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
DEFS = {node.name: node for node in TREE.body if isinstance(node, ast.FunctionDef)}


def sample(**changes):
    baseline = dict(present=True, owner=1, controller=1, fill_color="#123456",
        occupation_color=None, owner_ring_color="#123456", marker_color="#123456",
        selected=False, inspected=False, capital_tags=(), army_count=3,
        army_owner_color="#123456", label=None, border_enabled=True,
        movement=(), mode="Political")
    baseline.update(changes)
    return ProvinceVisualState(**baseline)


class ProvinceVisualStateTests(unittest.TestCase):
    def test_fields_are_independently_comparable(self):
        baseline = sample()
        variants = dict(owner=2, controller=2, fill_color="#eeeeee",
            occupation_color="#abcdef", owner_ring_color="#aaaaaa",
            marker_color="#bbbbbb", selected=True, inspected=True,
            capital_tags=("FRA",), army_count=5, army_owner_color="#ddd",
            label="Paris", border_enabled=False,
            movement=(("A", "B", "1", 4, 200),), mode="Ownership (polygons)",
            present=False)
        for field, value in variants.items():
            with self.subTest(field=field):
                self.assertNotEqual(baseline, sample(**{field: value}))
        self.assertEqual(baseline, sample())

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            sample().owner = 7

    def test_tracker_stores_full_snapshots(self):
        tracker = DEFS["_track_dirty_provinces"]
        calls = [node for node in ast.walk(tracker) if isinstance(node, ast.Call)]
        self.assertTrue(any(isinstance(call.func, ast.Name) and call.func.id == "_province_map_visible_state" for call in calls))

    def test_snapshot_is_canvas_independent(self):
        snapshot = DEFS["_province_map_visible_state"]
        self.assertFalse(any(isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                and n.value.id == "canvas" for n in ast.walk(snapshot)))

    def test_pending_set_is_not_cleared_by_tracking(self):
        tracker = DEFS["_track_dirty_provinces"]
        self.assertFalse(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "dirty"
                and n.func.attr in ("clear", "pop") for n in ast.walk(tracker)))


if __name__ == "__main__":
    unittest.main()
