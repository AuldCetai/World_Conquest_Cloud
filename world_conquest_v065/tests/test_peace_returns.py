"""Peace repatriation uses current access and preserves army/regiment identity."""
import copy,unittest
from core.army_identity import ArmyRegistry
from core.movement import MovementState,dispatch_army
from core.peace_deals import prepare_military

class PeaceReturnTests(unittest.TestCase):
    def fixture(self):
        t={'Home':(0,0,'Europe'),'Near':(20,0,'Europe'),'Foreign':(10,0,'Europe'),'Middle':(5,0,'Europe')}
        owners={'Home':0,'Near':0,'Foreign':1,'Middle':1}
        graph={'Home':{'Middle'},'Middle':{'Home','Foreign'},'Foreign':{'Middle','Near'},'Near':{'Foreign'}}
        registry=ArmyRegistry();army=registry._new(0,{'infantry':3},'visiting',province='Foreign');army.regiments[0].update(men=111,morale=.61,fortitude=.82)
        state=MovementState(t,graph,owners,{}, {},[],registry=registry,controllers=dict(owners),at_war=lambda a,b:a!=b,military_access=lambda a,b:False)
        registry.project(t,state.armies,state.composition,state.hosts)
        return state,army.army_id
    def peace(self,s):return prepare_military(s,dict(s.owners),dict(s.controllers),(0,1))
    def test_nearest_connected_home_keeps_wounds_morale_identity_and_original_unchanged(self):
        s,key=self.fixture();before=copy.deepcopy(s.registry.to_payload());p=self.peace(s)
        self.assertEqual(p.registry.records[key].province,'Near');self.assertEqual(p.registry.records[key].status,'stationed')
        self.assertEqual(p.registry.records[key].regiments,s.registry.records[key].regiments)
        self.assertEqual(s.registry.to_payload(),before);self.assertEqual(set(p.registry.records),set(s.registry.records))
    def test_access_and_unrelated_war_keep_visiting_army(self):
        for permitted in ('access','war'):
            s,key=self.fixture()
            if permitted=='access':s.military_access=lambda a,b:True
            else:s.owners['Foreign']=s.controllers['Foreign']=2
            p=self.peace(s);self.assertEqual(p.registry.records[key].province,'Foreign');self.assertEqual(p.registry.records[key].status,'visiting')
    def test_inaccessible_moving_origin_returns_and_cancels_every_order(self):
        s,key=self.fixture();ok,result=dispatch_army(s,key,'Near',owner=0,turn=1,unit_days={'infantry':10});self.assertTrue(ok,result)
        p=self.peace(s);self.assertEqual(p.registry.records[key].province,'Near');self.assertEqual(p.orders,[])
    def test_occupied_home_is_excluded_and_disconnected_home_uses_distance(self):
        s,key=self.fixture();s.controllers['Near']=1;p=self.peace(s);self.assertEqual(p.registry.records[key].province,'Home')
        s,key=self.fixture();s.neighbors={p:set() for p in s.territories};s.territories['Near']=(12,0,'Europe');p=self.peace(s);self.assertEqual(p.registry.records[key].province,'Near')
    def test_no_home_keeps_army_without_occupying_or_deleting_it(self):
        s,key=self.fixture();s.owners={p:1 for p in s.territories};s.controllers=dict(s.owners);p=self.peace(s)
        self.assertEqual(p.registry.records[key].province,'Foreign');self.assertEqual(p.registry.records[key].regiments,s.registry.records[key].regiments);self.assertEqual(p.controllers,s.controllers)
    def test_ceded_home_and_multiple_stacks_return_without_merging(self):
        s,key=self.fixture();other=s.registry._new(0,{'infantry':1},'visiting',province='Foreign')
        owners=dict(s.owners,Near=1);p=prepare_military(s,owners,dict(owners),(0,1))
        self.assertEqual(p.registry.records[key].province,'Home');self.assertEqual(p.registry.records[other.army_id].province,'Home');self.assertEqual(len(p.registry.stationed['Home']),2)
