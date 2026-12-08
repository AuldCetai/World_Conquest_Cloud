import json,unittest
from unittest.mock import patch
from core.province_changes import ChangeTrackedDict,ProvinceChangeFeed
from renderer_fixture import renderer_fixture
from test_province_refresh import FakeCanvas

class ChangeFeedTests(unittest.TestCase):
    def test_all_mutation_methods_notify_and_noops_do_not(self):
        feed=ProvinceChangeFeed(); values=ChangeTrackedDict({'A':1},feed,'owners')
        values['A']=1;values.setdefault('A',9);self.assertFalse(feed.pending)
        values.update(A=2,B=3);values|={'C':4};values.pop('B');del values['C']
        values.setdefault('D',0);values.popitem();values.clear()
        self.assertEqual(feed.pending,{'A','B','C','D'})
        self.assertFalse(values)
    def test_wrapped_maps_remain_json_compatible(self):
        feed=ProvinceChangeFeed();values=ChangeTrackedDict({'A':3},feed,'armies')
        self.assertEqual(json.loads(json.dumps(values)),{'A':3})
    def test_periodic_audit_is_kept_as_backstop(self):
        feed=ProvinceChangeFeed(audit_interval=3)
        self.assertTrue(feed.full_check('same'));feed.force_full=False
        self.assertFalse(feed.full_check('same'));self.assertTrue(feed.full_check('same'))
    def test_only_one_notified_province_is_snapshotted(self):
        env,tmp=renderer_fixture(FakeCanvas());self.addCleanup(tmp.cleanup)
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']();feed=env['PROVINCE_CHANGE_FEED'];start=feed.stats['snapshots']
            env['_draw_map_impl']();self.assertEqual(feed.stats['snapshots'],start)
            env['armies']['A']+=1;env['_draw_map_impl']()
            self.assertEqual(feed.stats['snapshots']-start,1)
    def test_unnotified_native_write_is_caught_by_audit(self):
        env,tmp=renderer_fixture(FakeCanvas());self.addCleanup(tmp.cleanup)
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']();feed=env['PROVINCE_CHANGE_FEED'];feed.audit_interval=4
            dict.__setitem__(env['armies'],'A',9)
            env['_draw_map_impl']();env['_draw_map_impl']()
            self.assertEqual(env['_MAP_PAINTED_PROVINCE_STATE']['A'].army_count,1800)
    def test_replacing_legacy_container_forces_comparison_and_rebind(self):
        env,tmp=renderer_fixture(FakeCanvas());self.addCleanup(tmp.cleanup)
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):
            env['_draw_map_impl']();env['armies']={'A':7,'B':2};env['_draw_map_impl']()
            self.assertIsInstance(env['armies'],ChangeTrackedDict)
            self.assertEqual(env['_MAP_PAINTED_PROVINCE_STATE']['A'].army_count,1400)
