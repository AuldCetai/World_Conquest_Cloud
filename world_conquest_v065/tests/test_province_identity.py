"""Names and IDs are independent; save migration covers nested/composite references."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from core.province_names import load_names, next_id, migrate_save_ids, PREFIXES
from core.map_data import read_map_records

ROOT=Path(__file__).resolve().parents[1]


class ProvinceIdentityTests(unittest.TestCase):
    def test_all_maintained_locations_have_unique_standard_ids_and_names(self):
        all_ids=set();aliases=json.loads((ROOT/'data/content/province_id_aliases.json').read_text())['maps']
        for map_id,prefix in PREFIXES.items():
            records=read_map_records(ROOT/f'maps/{map_id}/wc_world_map.txt')[2]
            ids={r[0] for r in records};names=load_names(ROOT/'data',map_id)
            self.assertEqual(ids,set(names));self.assertEqual(ids,set(aliases[map_id].values()))
            self.assertEqual(len(set(names.values())),len(names));self.assertFalse(ids&all_ids);all_ids.update(ids)
            self.assertTrue(all(re.fullmatch(prefix+r'-\d{6}',p) for p in ids))
            self.assertTrue(all(names[p]!=p and 'world_1400' not in names[p] and not re.search(r'\b(?:local|cell)\d+',names[p]) for p in ids))
        self.assertEqual(len(all_ids),5152)

    def test_nested_save_and_receipts_migrate_without_substring_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);(data/'content').mkdir()
            mapping={'Old Province':'WLD-000001','Old Province Extended':'WLD-000002'}
            (data/'content/province_id_aliases.json').write_text(json.dumps({'maps':{'world_1400':mapping}}))
            state=dict(territory_owner={'Old Province':0,'Old Province Extended':1},
                map={'territories':list(mapping),'connections':[list(mapping)]},
                projects={'claim:0:Old Province Extended':{'province':'Old Province Extended'}},
                receipts={'production:7:Old Province:Smithy':True},history=['Army of Old Province'],
                war={'objective':'Old Province'})
            result=migrate_save_ids(state,set(mapping.values()),'world_1400',data)
            self.assertEqual(result['projects']['claim:0:WLD-000002']['province'],'WLD-000002')
            self.assertIn('production:7:WLD-000001:Smithy',result['receipts'])
            self.assertEqual(result['history'],state['history']);self.assertEqual(result['war']['objective'],'WLD-000001')
            self.assertIn('Old Province',state['territory_owner'])
            self.assertIs(migrate_save_ids(result,set(mapping.values()),'world_1400',data),result)
            self.assertIs(migrate_save_ids(state,{'Other'},'world_1400',data),state)

    def test_new_editor_ids_use_next_serial_without_reusing_deleted_gaps(self):
        self.assertEqual(next_id({'WLD-000001','WLD-000013'},'world_1400'),'WLD-000014')
        self.assertEqual(next_id({'Fixture'},'japan_1400'),'JPN-000001')

    def test_editor_name_edit_is_independent_undoable_and_exported(self):
        from test_editor_memberships import MembershipTests
        fixture=MembershipTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        document=fixture.d;before=document.snapshot();row=document.rows['C'][:]
        document.set_display_name('C','River District')
        self.assertEqual(document.rows['C'],row);self.assertEqual(document.display_name('C'),'River District')
        path=document.export_configuration(Path(fixture.tmp.name)/'named')
        from core.map_editor_document import MapDocument
        self.assertEqual(MapDocument(path).display_name('C'),'River District')
        document.restore(before);self.assertEqual(document.display_name('C'),'C')


if __name__=='__main__':unittest.main()
