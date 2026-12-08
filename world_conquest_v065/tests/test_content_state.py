import json
import tempfile
import unittest
from pathlib import Path

from core.content_data import load_map_registry, load_connection_types, load_location_names, resolve_map_paths
from core.game_state import GameState, LegacyStateAccess


class ContentDataTests(unittest.TestCase):
    def test_registry_validation_and_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root / 'registry.json'
            registry.write_text(json.dumps({'maps': [
                {'id': 'world_1400', 'map_file': 'maps/world.txt', 'background_file': 'assets/bg.png'}
            ]}), encoding='utf-8')
            raw, definitions = load_map_registry(registry)
            self.assertIn('world_1400', definitions)
            map_path, bg_path = resolve_map_paths(root, definitions['world_1400'])
            self.assertEqual(map_path, root / 'maps/world.txt')
            self.assertEqual(bg_path, root / 'assets/bg.png')

    def test_registry_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'registry.json'
            path.write_text(json.dumps({'maps': [
                {'id': 'a', 'map_file': 'a'}, {'id': 'a', 'map_file': 'b'}
            ]}), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_map_registry(path, default_map_id='a')

    def test_connection_type_normalization(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'types.json'
            path.write_text(json.dumps({'A|B': 'SEA', 'B|C': 'road'}), encoding='utf-8')
            self.assertEqual(load_connection_types(path), {'A|B': 'sea', 'B|C': 'land'})

    def test_location_name_parser(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'names.txt'
            path.write_text('\ufeff# comment\nA| Alpha\ninvalid\nB | Beta | Extra\n', encoding='utf-8')
            self.assertEqual(load_location_names(path), {'A': 'Alpha', 'B': 'Beta | Extra'})


class GameStateTests(unittest.TestCase):
    def make_state(self):
        territories = {'A': {}, 'B': {}}
        owners = {'A': 0, 'B': 1}
        armies = {'A': 2, 'B': 0}
        relations = {'0:1': 'war'}
        return GameState(territories, [('A', 'B')], {'A': ['B'], 'B': ['A']}, owners,
                         armies, relations, {}, {}, {}, {})

    def test_legacy_accessors_share_references(self):
        state = self.make_state()
        legacy = LegacyStateAccess(state)
        legacy.territory_owner['A'] = 1
        self.assertEqual(state.territory_owner['A'], 1)
        self.assertIs(legacy.armies, state.armies)

    def test_reference_validation(self):
        state = self.make_state()
        state.armies['UNKNOWN'] = 1
        self.assertTrue(any('Army entry' in issue for issue in state.validate_references()))
        self.assertEqual(state.validate_references()[:1], ["Army entry references unknown province: UNKNOWN"])


if __name__ == '__main__':
    unittest.main()
