import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import scenery_cache_manifest as cache


class CacheManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/cache.MANIFEST).parent.mkdir(parents=True)
        for name in ('input', 'output', 'other_input', 'other_output'):
            (self.root/name).write_text('AAAA', encoding='utf-8')
        self.specs = {
            'roads': {'inputs': ['input'], 'outputs': ['output'], 'repair': 'Bake roads'},
            'ports': {'inputs': ['other_input'], 'outputs': ['other_output'], 'repair': 'Bake ports'}}
        self.spec_patch = patch.object(cache, 'definitions', return_value=self.specs)
        self.spec_patch.start()
        self.addCleanup(self.spec_patch.stop)
        self.embedded_patch = patch.object(cache, 'verify_embedded')
        self.embedded = self.embedded_patch.start()
        self.addCleanup(self.embedded_patch.stop)
        cache.refresh(self.root, initialize=True)

    def test_hashes_detect_same_size_source_edits(self):
        self.assertEqual(cache.check(self.root), [])
        (self.root/'input').write_text('BBBB', encoding='utf-8')
        issues = cache.check(self.root)
        self.assertEqual([x['group'] for x in issues], ['roads'])
        self.assertIn('input', issues[0]['message'])
        self.assertEqual(issues[0]['repair'], 'Bake roads')

    def test_only_known_json_terminal_eol_can_differ(self):
        body = b'{\n"id":42}'
        for relative in sorted(cache.TERMINAL_EOL_FILES):
            with self.subTest(file=relative):
                path = self.root/relative
                path.parent.mkdir(parents=True, exist_ok=True)
                self.specs['roads']['inputs'] = [relative]
                for source, checkout in [(b'\r\n', b'\n'), (b'\n', b'\r\n')]:
                    path.write_bytes(body + source)
                    cache.refresh(self.root, ('roads',))
                    path.write_bytes(body + checkout)
                    self.assertEqual(cache.check(self.root), [])
                    self.assertEqual(path.read_bytes(), body + checkout)
                    for changed in (body, body+b'\n\n', body+b'\r\r\n',
                                    body.replace(b'42', b'43') + checkout,
                                    body.replace(b'\n', b'\r\n') + checkout):
                        path.write_bytes(changed)
                        self.assertEqual([x['group'] for x in cache.check(self.root)], ['roads'])

    def test_unrelated_json_and_binary_hashes_remain_exact(self):
        for relative in ('data/regions/ryukyu/geometry.json', 'data/regions/ming/roads.bin'):
            path = self.root/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'{}\r\n')
            self.specs['roads']['outputs'] = [relative]
            cache.refresh(self.root, ('roads',))
            path.write_bytes(b'{}\n')
            self.assertEqual([x['group'] for x in cache.check(self.root)], ['roads'])

    def test_missing_and_corrupt_outputs_are_reported(self):
        (self.root/'output').unlink()
        (self.root/'other_output').write_text('BAD!', encoding='utf-8')
        issues = cache.check(self.root)
        self.assertEqual({x['group'] for x in issues}, {'roads', 'ports'})
        self.assertTrue(all('outputs changed or missing' in x['message'] for x in issues))

    def test_only_successfully_rebuilt_group_is_refreshed(self):
        (self.root/'input').write_text('BBBB', encoding='utf-8')
        (self.root/'other_input').write_text('CCCC', encoding='utf-8')
        cache.refresh(self.root, ('roads',))
        self.assertEqual([x['group'] for x in cache.check(self.root)], ['ports'])

    def test_failed_embedded_validation_cannot_bless_stale_files(self):
        before = (self.root/cache.MANIFEST).read_bytes()
        self.embedded.side_effect = ValueError('Stale road cache')
        with self.assertRaisesRegex(ValueError, 'Stale road cache'):
            cache.refresh(self.root, ('roads',))
        self.assertEqual((self.root/cache.MANIFEST).read_bytes(), before)

    def test_new_dependency_is_not_silently_ignored(self):
        self.specs['roads']['inputs'].append('other_input')
        self.assertIn('Dependency coverage changed', cache.check(self.root)[0]['message'])

    def test_manifest_initialization_cannot_overwrite_existing_evidence(self):
        with self.assertRaisesRegex(ValueError, 'already exists'):
            cache.refresh(self.root, initialize=True)
        self.assertEqual(cache.check(self.root), [])

    def test_paths_stay_inside_the_product(self):
        with self.assertRaises(ValueError):
            cache.local(self.root, '../outside')


class CurrentSceneryTests(unittest.TestCase):
    def test_embedded_road_map_hash_accepts_git_eol_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root/cache.BASE
            folder.mkdir(parents=True)
            (root/cache.CAMPAIGN).write_bytes(b'{"region_modules":[]}')
            source = folder/'map.json'
            source.write_bytes(b'{}\r\n')
            binary = folder/'road_provinces.bin'
            binary.write_bytes(b'{}\r\n')
            info = {'source_sha256': {'map.json': cache.sha(source)},
                    'binary': (cache.BASE/binary.name).as_posix(), 'binary_sha256': cache.sha(binary)}
            (folder/'road_provinces.json').write_text(json.dumps(info), encoding='utf-8')
            source.write_bytes(b'{}\n')
            cache.verify_embedded(root, 'japan_roads')
            source.write_bytes(b'[]\n')
            with self.assertRaisesRegex(ValueError, 'Stale Japanese road sources'):
                cache.verify_embedded(root, 'japan_roads')
            source.write_bytes(b'{}\n')
            binary.write_bytes(b'{}\n')
            with self.assertRaisesRegex(ValueError, 'Corrupt Japanese road cache'):
                cache.verify_embedded(root, 'japan_roads')

    def test_current_production_cache_dependencies(self):
        self.assertEqual(cache.check(), [])
        for name in cache.definitions(cache.ROOT):
            cache.verify_embedded(cache.ROOT, name)


if __name__ == '__main__':
    unittest.main()
