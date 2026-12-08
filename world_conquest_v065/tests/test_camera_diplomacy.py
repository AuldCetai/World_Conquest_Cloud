"""Larger bounded retained frames and target-relative diplomatic intelligence."""
import unittest,json
from pathlib import Path
from types import SimpleNamespace
from core.camera_frame import CameraFrame
from core.diplomacy_details import overview

class PaddedCameraTests(unittest.TestCase):
    def test_all_profiles_disable_padding(self):
        data=json.loads((Path(__file__).resolve().parents[1]/'data/content/graphics_budget.json').read_text())
        self.assertEqual(data['defaults']['camera_padding'],0)
        self.assertEqual(data['profiles']['compact']['camera_padding'],0)
        self.assertEqual(data['profiles']['wide']['camera_padding'],0)
    def test_four_hundred_pixel_pan_stays_in_existing_frame(self):
        f=CameraFrame(padding=512,safety=24)
        first=f.select('map',(400,400,800,700),2,(0,0,2000,1000))
        self.assertIs(f.select('map',(600,400,1000,700),2,(0,0,2000,1000)),first)
        self.assertIsNot(f.select('map',(660,400,1060,700),2,(0,0,2000,1000)),first)
    def test_map_edge_guard_is_clipped_without_rebuild_loop(self):
        for zoom in [1.5+i*.25 for i in range(13)]:
            f=CameraFrame(padding=512,safety=24)
            first=f.select('map',(-100,-100,200,200),zoom,(0,0,300,250))
            self.assertEqual(first,(0,0,300,250))
            self.assertIs(f.select('map',(-110,-110,190,190),zoom,(0,0,300,250)),first)
    def test_completely_outside_world_is_bounded(self):
        f=CameraFrame(padding=512,safety=24)
        self.assertEqual(f.select('map',(500,600,900,900),2,(0,0,100,100)),(100,100,100,100))

class DiplomaticOverviewTests(unittest.TestCase):
    def record(self,key,owner,men,status='stationed'):
        return SimpleNamespace(army_id=key,owner=owner,status=status,regiments=[dict(men=men)])
    def data(self,**kw):
        params=dict(target=2,players=range(5),relation=lambda a,b:'alliance' if b==3 else 'war' if b==0 else 'neutral',treaties={},subjects={},day=20,records={},visible=lambda key:False)
        params.update(kw);return overview(**params)
    def test_relationships_use_selected_country_not_observer(self):
        seen=[]
        data=self.data(relation=lambda a,b:(seen.append((a,b)) or ('war' if b==4 else 'neutral')))
        self.assertTrue(all(a==2 for a,b in seen));self.assertEqual(data['groups']['War enemies'],(4,))
        self.assertFalse(data['groups']['Rivals'])
    def test_direct_subject_types_and_overlord(self):
        data=self.data(subjects={'2':dict(overlord=1,kind='vassal'),'3':dict(overlord=2,kind='tributary'),'4':dict(overlord=2,kind='vassal')})
        self.assertEqual(data['groups']['Overlord'],(1,));self.assertEqual(data['groups']['Tributaries'],(3,));self.assertEqual(data['groups']['Vassals'],(4,));self.assertEqual(data['subject_kind'],'vassal')
    def test_treaties_expire_on_correct_day(self):
        data=self.data(treaties={'1:2':dict(non_aggression_until=20,access_until=21),'2:3':dict(non_aggression_until=22)})
        self.assertEqual(data['groups']['Military access'],(1,));self.assertEqual(data['groups']['Non-aggression pacts'],(3,))
    def test_hidden_and_retired_armies_are_not_disclosed(self):
        records={k:self.record(k,o,n,status) for k,o,n,status in [('a',2,200,'moving'),('b',2,150,'stationed'),('c',2,100,'merged'),('d',1,200,'stationed')]}
        data=self.data(records=records,visible=lambda key:key=='a')
        self.assertEqual((data['army_count'],data['men'],data['regiments']),(1,200,1))
        all_known=self.data(records=records,full_strength=True)
        self.assertEqual((all_known['army_count'],all_known['men']),(2,350))
