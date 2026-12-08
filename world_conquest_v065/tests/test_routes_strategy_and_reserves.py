import copy,unittest
from core.army_routes import order_route,advance_routes,cancel_route,find_route,validate_route_orders
from core.army_strategy import plan_campaign
from core.manpower import manpower_limits
from core.campaign_combat import CampaignCombat
from core.movement import resolve_arrivals
from core.army_identity import ArmyRegistry
from army_ui_fixture import army_ui_fixture

class RoutesStrategyReserveTests(unittest.TestCase):
    def test_fighting_army_cannot_use_ordinary_route_to_bypass_retreat(self):
        env,s,key=self.fixture()
        s.campaign.battles['A']=dict(status='active',participants=[key])
        self.assertFalse(order_route(s,key,'C',1,1,env['UNIT_MOVEMENT_DAYS'])[0])
        self.assertFalse(s.orders)
    def test_actual_daily_manpower_callback_caps_and_uses_infrastructure(self):
        env,s,key=self.fixture();env['player_government']=lambda owner:{}
        env['territory_economy']={'A':{'development':{'Infrastructure':2}},'B':{'development':{'Infrastructure':1}}}
        # C is also controlled and contributes600 capacity /5 daily men.
        env['player_manpower']['1']=2399
        self.assertEqual(env['refresh_manpower'](1),1);self.assertEqual(env['player_manpower']['1'],2400)
        env['player_manpower']['1']=0
        self.assertEqual(env['refresh_manpower'](1),30);self.assertEqual(env['player_manpower']['1'],30)
    def fixture(self):
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup)
        env['TERRITORIES']['C']=(100,30,'Europe');env['NEIGHBORS']={'A':['B'],'B':['A','C'],'C':['B']}
        env['territory_owner']['C']=1;env['territory_controller']['C']=1
        env['armies']['C']=0;env['army_composition']['C']=dict(infantry=0,cavalry=0,artillery=0)
        env['ensure_military_state']();s=env['_movement_state']();s.campaign=CampaignCombat()
        s.at_war=lambda a,b:a!=b;s.roll=lambda a,b:1;s.fortified=lambda p:False
        return env,s,s.registry.primary_id('A')
    def test_route_advances_one_edge_with_a_fresh_travel_leg_and_morale_cost(self):
        env,s,key=self.fixture();ok,result=order_route(s,key,'C',1,1,env['UNIT_MOVEMENT_DAYS'])
        self.assertTrue(ok);self.assertEqual(result['route'],['A','B','C']);self.assertEqual(result['total_days'],20)
        self.assertAlmostEqual(s.registry.records[key].regiments[0]['morale'],.9)
        meta=[(key,s.orders[0]['waypoints'][:],False)]
        resolve_arrivals(s,turn=11,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        advance_routes(s,meta,11,env['UNIT_MOVEMENT_DAYS'])
        self.assertEqual((s.orders[0]['source'],s.orders[0]['target'],s.orders[0]['arrival_turn']),('B','C',21))
        self.assertAlmostEqual(s.registry.records[key].regiments[0]['morale'],.81)
        resolve_arrivals(s,turn=21,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        self.assertEqual(s.registry.records[key].province,'C');self.assertFalse(s.orders)
    def test_cancel_stops_at_next_safe_province_without_teleport(self):
        env,s,key=self.fixture();order_route(s,key,'C',1,1,env['UNIT_MOVEMENT_DAYS'])
        self.assertTrue(cancel_route(s,key,1));self.assertEqual(s.registry.records[key].status,'moving')
        meta=[(key,s.orders[0]['waypoints'],s.orders[0]['route_cancelled'])]
        resolve_arrivals(s,turn=11,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        advance_routes(s,meta,11,env['UNIT_MOVEMENT_DAYS'])
        self.assertEqual(s.registry.records[key].province,'B');self.assertFalse(s.orders)
    def test_access_revocation_between_legs_stops_route(self):
        env,s,key=self.fixture();s.owners['C']=s.controllers['C']=2;s.at_war=lambda a,b:False
        permission=[True];s.military_access=lambda a,b:permission[0]
        order_route(s,key,'C',1,1,env['UNIT_MOVEMENT_DAYS']);meta=[(key,['C'],False)]
        resolve_arrivals(s,turn=11,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        permission[0]=False;messages=advance_routes(s,meta,11,env['UNIT_MOVEMENT_DAYS'])
        self.assertTrue(messages);self.assertFalse(s.orders);self.assertEqual(s.registry.records[key].province,'B')
    def test_route_never_uses_hostile_intermediate_province(self):
        env,s,key=self.fixture();s.owners['B']=s.controllers['B']=2
        self.assertEqual(find_route(s,'A','C',1),[])
        self.assertEqual(find_route(s,'A','B',1),['A','B'])
    def test_route_data_rejects_nonadjacent_or_unknown_waypoints(self):
        env,s,key=self.fixture()
        for waypoints in (['missing'],['A','C'],['B']):
            with self.assertRaises(ValueError):validate_route_orders([dict(target='B',waypoints=waypoints)],s.territories,s.neighbors)
    def test_infrastructure_sets_reserve_capacity_and_daily_regeneration(self):
        owners={'A':1,'B':1,'C':2};controllers={'A':1,'B':1,'C':2}
        economy={'A':{'development':{'Infrastructure':2}},'B':{'development':{'Infrastructure':1}}}
        self.assertEqual(manpower_limits(1,owners,controllers,economy),(1800,25))
        controllers['B']=2;self.assertEqual(manpower_limits(1,owners,controllers,economy),(1000,15))
        self.assertEqual(manpower_limits(3,owners,controllers,economy),(0,0))
    def test_ai_merges_before_attacking_and_requires_actual_1000_men_for_fort(self):
        env,s,key=self.fixture();s.owners['C']=s.controllers['C']=2;s.fortified=lambda p:p=='C'
        # A600 + B400 can combine safely at the frontier; no undersized attack.
        actions=plan_campaign(s,s.campaign,1,1,env['UNIT_MOVEMENT_DAYS'])
        self.assertTrue(actions);self.assertTrue(all(target!='C' for _,target,_ in actions))
        resolve_arrivals(s,turn=11,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        actions=plan_campaign(s,s.campaign,1,11,env['UNIT_MOVEMENT_DAYS'])
        attack=[a for a in actions if a[1]=='C'];self.assertEqual(len(attack),1)
        record=s.registry.records[attack[0][0]];self.assertEqual(sum(r['men'] for r in record.regiments),1000)
    def test_ai_does_not_attack_fort_with_999_men(self):
        env,s,key=self.fixture();s.owners['C']=s.controllers['C']=2;s.fortified=lambda p:p=='C'
        s.registry.records[key].regiments[0]['men']=199
        actions=plan_campaign(s,s.campaign,1,1,env['UNIT_MOVEMENT_DAYS'])
        self.assertFalse(any(target=='C' for _,target,_ in actions))
    def test_ai_can_rally_more_armies_than_its_daily_order_budget(self):
        env,s,key=self.fixture()
        for province in 'DEF':s.territories[province]=(100,50,'Europe');s.owners[province]=s.controllers[province]=1
        s.owners['C']=s.controllers['C']=2;s.fortified=lambda p:p=='C'
        s.neighbors.update(B=list('ACDEF'),D=['B'],E=['B'],F=['B'])
        s.registry=ArmyRegistry()
        for province in 'ABDEF':s.registry.create_army(1,{'infantry':1},province)
        s.registry.project(s.territories,s.armies,s.composition,s.hosts)
        actions=plan_campaign(s,s.campaign,1,1,env['UNIT_MOVEMENT_DAYS'],max_orders=3)
        self.assertEqual(len(actions),3);self.assertTrue(all(target=='B' for _,target,_ in actions))
        resolve_arrivals(s,turn=11,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        plan_campaign(s,s.campaign,1,11,env['UNIT_MOVEMENT_DAYS'],max_orders=3)
        resolve_arrivals(s,turn=21,unit_days=env['UNIT_MOVEMENT_DAYS'],default_owner=1)
        actions=plan_campaign(s,s.campaign,1,21,env['UNIT_MOVEMENT_DAYS'],max_orders=3)
        self.assertTrue(any(target=='C' for _,target,_ in actions))
