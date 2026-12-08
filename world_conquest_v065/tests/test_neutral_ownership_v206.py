"""Focused current starting-data regressions; no renderer/performance benchmark."""
import ast
import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image
from core.map_editor_document import MapDocument
from core.map_data import read_owner_tags
from core.country_data import load_country_definitions, countries_for_scenario
from tools.neutral_ownership_v205 import apply_assignment, frozen_siberia

ROOT = Path(__file__).resolve().parents[1]


class NeutralOwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT / 'data/scenarios/neutral_ownership_1400_v206.json').read_text(encoding='utf-8'))
        cls.document = MapDocument(ROOT / 'maps/world_1400/wc_world_map.txt')
        cls.new = {i['record']['tag']: i['record'] for i in cls.report['new_tags']}
        regions = cls.document.catalogs['regions.json']['maps']['world_1400']['regions']
        cls.north_asia = set(regions['North Asia']['provinces'])

    def test_all_unlisted_bytes_preserved_including_siberia_and_existing_owners(self):
        selected = {e['province'] for e in self.report['entries']}
        lines = self.document.path.read_bytes().decode('utf-8').splitlines(keepends=True)
        unchanged = [line for line in lines if line.split('|', 1)[0].strip() not in selected]
        self.assertEqual(hashlib.sha256(''.join(unchanged).encode('utf-8')).hexdigest(),
                         self.report['unchanged_lines_sha256'])
        self.assertEqual(len(selected), 9)
        self.assertFalse(selected & self.north_asia)

    def test_only_neutral_habitable_land_changes_and_titles_remain_consistent(self):
        for entry in self.report['entries']:
            with self.subTest(province=entry['province']):
                before = entry['before_row']; after = self.document.full_row(entry['province'])
                self.assertEqual(before[4], 'Neutral')
                self.assertNotIn(before[1], ('Sea Zone', 'Ocean'))
                self.assertFalse(any(json.loads(before[12]).get(k) for k in ('impassable', 'uninhabited')))
                self.assertFalse(frozen_siberia(entry['province'], before, self.north_asia))
                self.assertEqual(after[4], entry['tag'])
                self.assertEqual(json.loads(after[10]), dict(tag=entry['tag'], since_day=1))
                cores = json.loads(after[9])
                self.assertIn(entry['tag'], cores)
                for tag, title in json.loads(before[9]).items():
                    self.assertEqual(cores[tag], title)
                for column in set(range(13)) - {4, 9, 10}:
                    self.assertEqual(after[column], before[column])
                self.assertIn(entry['source'], self.report['sources'])
                self.assertTrue(entry['rationale'])

    def test_existing_country_records_retained_exactly(self):
        records = [c for c in self.document.countries['countries'] if c['tag'] not in self.new]
        digest = hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, self.report['original_country_records_sha256'])

    def test_each_new_tag_has_owned_capital_and_connected_starting_land(self):
        catalog = self.document.countries['countries']
        self.assertEqual(len(self.new), 3)
        for tag, country in self.new.items():
            with self.subTest(tag=tag):
                self.assertEqual(sum(c['tag'] == tag for c in catalog), 1)
                capital = country['capital_provinces']['world_1400']
                owned = {p for p, row in self.document.rows.items() if row[4] == tag}
                self.assertIn(capital, owned)
                self.assertEqual(country['scenario_only'], ['world_1400'])
                visited = {capital}; pending = [capital]
                while pending:
                    for p in self.document.rows[pending.pop()][5].split(';'):
                        if p in owned - visited:
                            visited.add(p); pending.append(p)
                self.assertEqual(visited, owned)
                self.assertTrue(country['historical_sources'])
                self.assertTrue(country['historical_context'])

    def test_flags_and_capital_references_complete(self):
        flags = json.loads((ROOT / 'data/content/wc_flag_assets.json').read_text(encoding='utf-8'))['countries']
        references = json.loads((ROOT / 'data/countries/capital_reference_1400.json').read_text(encoding='utf-8'))['countries']
        for tag in self.new:
            with self.subTest(tag=tag):
                flag = ROOT / 'assets/flags/countries' / flags[tag]['file']
                self.assertEqual(hashlib.sha256(flag.read_bytes()).hexdigest(), flags[tag]['sha256'])
                with Image.open(flag) as image:
                    self.assertEqual(image.size, (384, 256)); image.verify()
                self.assertIn('placeholder', flags[tag]['notes'])
                self.assertEqual(references[tag]['historical_sources'], self.new[tag]['historical_sources'])

    def test_authoring_guard_rejects_owned_water_impassable_uninhabited_and_siberia(self):
        entry = self.report['entries'][0]; row = entry['before_row']
        for column, value in [(4, 'MING'), (1, 'Sea Zone'), (1, 'Ocean'),
                              (12, '{"impassable": true}'), (12, '{"uninhabited": true}'),
                              (2, '2200')]:
            # Last case locates the same latitude in Siberia's geographic envelope.
            candidate = list(row); candidate[column] = value
            if column == 2:
                candidate[3] = '200'
            with self.subTest(column=column, value=value), self.assertRaises(ValueError):
                apply_assignment('TEST', candidate, 'TEST', set())
        with self.assertRaises(ValueError):
            apply_assignment(entry['province'], row, 'TEST', {entry['province']})

    def test_main_player_selection_recognizes_all_new_starting_tags(self):
        # Execute the actual indexing function without launching Tk or the renderer.
        source = ast.parse((ROOT / 'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        function = next(n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == 'configure_player_country')
        _, countries = load_country_definitions(ROOT / 'data/countries/wc_country_tags_1400.json')
        _, japan = load_country_definitions(ROOT / 'data/countries/wc_japan_clans_1400.json')
        known = {c['tag']: c for c in countries}
        owners = read_owner_tags(self.document.path, known)
        for tag in self.new:
            with self.subTest(tag=tag):
                env = dict(COUNTRY_TAGS=countries, COUNTRY_BY_TAG=known,
                           BASE_COUNTRY_TAGS=countries, JAPAN_COUNTRY_TAGS=japan,
                           countries_for_scenario=countries_for_scenario)
                exec(compile(ast.Module(body=[function], type_ignores=[]), '<main country indexing>', 'exec'), env)
                env['configure_player_country'](tag, owners, self.document.path)
                self.assertEqual(env['COUNTRY_BY_INDEX'][0]['tag'], tag)
                self.assertEqual(env['COUNTRY_INDEX_BY_TAG'][tag], 0)
                self.assertEqual(env['ACTIVE_AI_COUNT'], len(owners) - 1)

    def test_new_tags_do_not_leak_into_other_campaigns(self):
        _, base = load_country_definitions(ROOT / 'data/countries/wc_country_tags_1400.json')
        _, japan = load_country_definitions(ROOT / 'data/countries/wc_japan_clans_1400.json')
        for map_id in ('north_america', 'japan_1400'):
            countries = countries_for_scenario(base, japan, ROOT / f'maps/{map_id}/wc_world_map.txt')
            self.assertFalse(set(self.new) & {c['tag'] for c in countries})

    def test_geometry_other_campaigns_and_scenario_assignments_unchanged(self):
        baseline = json.loads((ROOT / 'BASELINE_V205.json').read_text(encoding='utf-8'))
        self.assertEqual(self.report['original_map_sha256'], baseline['sha256']['maps/world_1400/wc_world_map.txt'])
        selected = [name for name in baseline['sha256']
                    if name.startswith('maps/') and name != 'maps/world_1400/wc_world_map.txt']
        selected += ['data/scenarios/regions.json', 'data/scenarios/areas.json',
                     'data/scenarios/historical_markets.json', 'data/scenarios/historical_demographics_1400.json']
        for name in selected:
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), baseline['sha256'][name])


if __name__ == '__main__':
    unittest.main()
