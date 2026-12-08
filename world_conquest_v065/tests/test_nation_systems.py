import copy
import unittest
from core.nation_systems import NationSystems,RULES
from core.location_titles import LocationTitles,dated_records
from core.army_identity import ArmyRegistry
from core.movement import MovementState,edge_travel_days


class NationSystemTests(unittest.TestCase):
    def setUp(self):
        self.system=NationSystems(4)
        self.owners={'A':0,'B':1,'C':2,'Water':3}
        self.controllers=dict(self.owners)
        self.records={p:dict(cores={},claims={},controller=dict(tag='Neutral',since_day=1)) for p in self.owners}
        self.titles=LocationTitles(self.records,{},{});self.gold={str(i):500 for i in range(4)}
        self.economy={p:dict(resource='none' if p=='Water' else 'food',unrest=0,development={},buildings=[]) for p in self.owners}
    def project(self,kind='claim',p='B',owner=0):
        return self.system.project(kind,owner,p,1,self.owners,self.controllers,self.titles,f'TAG{owner}',self.gold,p=='Water')
    def day(self,day,exhaustion=None):
        return self.system.advance(day,self.owners,self.controllers,self.economy,self.titles,
            lambda owner:f'TAG{owner}',exhaustion or {},{'0':75,'1':75,'2':75,'3':75},{},{})
    def test_claim_completion_expiry_and_war_justification(self):
        self.assertTrue(self.project()[0]);self.assertEqual(self.gold['0'],500-RULES['claim_cost'])
        for day in range(2,92):self.day(day)
        self.assertTrue(self.system.justified(0,1,self.owners,self.titles,'TAG0',91))
        claim=self.titles.active('B','claims',91)['TAG0']
        self.assertFalse(self.system.justified(0,1,self.owners,self.titles,'TAG0',claim['expires_day']))
    def test_own_subject_overlord_and_water_claims_are_rejected_without_charging(self):
        before=copy.deepcopy(self.gold)
        self.assertFalse(self.project(p='A')[0]);self.assertFalse(self.project(p='Water')[0])
        self.system.establish(0,1,'vassal',1)
        self.assertFalse(self.project()[0]);self.assertFalse(self.project(p='A',owner=1)[0])
        self.assertEqual(self.gold,before)
    def test_core_uses_configured_active_days_pauses_under_occupation_and_lowers_unrest(self):
        self.economy['A']['unrest']=70
        self.assertTrue(self.project('core','A')[0]);self.day(2)
        self.controllers['A']=1
        for day in range(3,8):self.day(day)
        self.assertEqual(next(iter(self.system.projects.values()))['progress'],1)
        self.controllers['A']=0
        for day in range(8,RULES['coring_days']+6):self.day(day)
        due=RULES['coring_days']+6
        self.assertFalse(self.titles.active('A','cores',due-1))
        previous=self.economy['A']['unrest'];self.day(due)
        self.assertIn('TAG0',self.titles.active('A','cores',due))
        self.assertLess(self.economy['A']['unrest'],previous)
    def test_restored_normal_timers_and_old_testing_save_clock(self):
        self.assertEqual((RULES['claim_days'],RULES['coring_days']),(90,180))
        self.assertFalse(RULES['testing_project_timers']['active'])
        self.project();self.day(2);self.day(3)
        self.assertFalse(self.titles.active('B','claims',3))
        payload=self.system.to_payload()
        job=next(iter(payload['projects'].values()));job['required_days']=3
        loaded=NationSystems.from_payload(payload,4,self.owners)
        self.assertEqual(next(iter(loaded.projects.values()))['required_days'],90)
        self.assertEqual(next(iter(loaded.projects.values()))['progress'],2)
    def test_core_cancels_if_location_is_lost(self):
        self.project('core','A');self.owners['A']=1;self.day(2)
        self.assertFalse(self.system.projects)
    def test_repeated_day_does_not_advance_projects_or_rebellion(self):
        self.project();self.day(2);before=self.system.to_payload();self.day(2)
        self.assertEqual(self.system.to_payload(),before)
    def test_vassals_join_war_but_tributaries_do_not(self):
        self.assertTrue(self.system.establish(0,1,'vassal',1)[0])
        self.assertTrue(self.system.establish(0,2,'tributary',1)[0])
        self.assertEqual(self.system.war_participants(0),{0,1})
        self.assertTrue(self.system.militarily_related(0,1));self.assertFalse(self.system.militarily_related(0,2))
    def test_contract_cycles_and_overwriting_existing_subject_are_rejected(self):
        self.system.establish(0,1,'vassal',1)
        self.assertFalse(self.system.establish(1,0,'vassal',1)[0])
        self.assertFalse(self.system.establish(2,1,'tributary',1)[0])
    def test_both_subject_types_pay_finite_gold_once_per_month(self):
        self.system.establish(0,1,'vassal',1);self.system.establish(0,2,'tributary',1)
        total=sum(self.gold.values())
        self.assertEqual(self.system.tribute(1,100,self.gold,1),10)
        self.assertEqual(self.system.tribute(2,100,self.gold,1),5)
        self.assertEqual(self.gold['0'],515);self.assertEqual(sum(self.gold.values()),total)
        before=dict(self.gold);self.assertEqual(self.system.tribute(1,100,self.gold,1),0);self.assertEqual(self.gold,before)
    def test_high_unrest_creates_one_rebellion_and_water_never_rebels(self):
        self.economy['A']['unrest']=100;self.economy['Water']['unrest']=100
        self.system.rebel_progress['A']=99;self.system.rebel_progress['Water']=99
        events=self.day(2,{'0':100})
        self.assertIn(('rebellion','A',0),events);self.assertNotIn('Water',self.system.rebellions)
        self.assertNotIn(('rebellion','A',0),self.day(3,{'0':100}))
    def test_cored_land_has_lower_unrest_target_than_uncored_land(self):
        self.titles.records['A']['cores']['TAG0']=dict(since_day=1,expires_day=None)
        for day in range(2,62):self.day(day)
        self.assertLess(self.economy['A']['unrest'],self.economy['B']['unrest'])
    def test_estates_are_bounded_and_high_taxes_reduce_commoner_loyalty(self):
        for month in range(1,25):self.system.monthly(0,month,self.gold,{'taxation':100})
        from core.estate_goods import active_kinds
        values=self.system.estates['0'];active=set(active_kinds(self.system,0,RULES))
        self.assertEqual(active,{'crown','nobility','burghers','clergy','commoners'})
        self.assertEqual(values['clansmen'],RULES['estates']['clansmen'])
        self.assertLess(values['commoners']['loyalty'],50)
        self.assertAlmostEqual(sum(values[k]['power'] for k in active),100)
    def test_hiring_assignment_upkeep_and_retirement(self):
        registry=ArmyRegistry();first=registry.create_army(0,{'infantry':3},'A');other=registry.create_army(1,{'infantry':3},'B')
        ok,key=self.system.hire(0,1,self.gold,lambda a,b:b);self.assertTrue(ok)
        self.assertEqual(self.gold['0'],450);self.assertFalse(self.system.assign(0,other,key,registry)[0])
        self.assertTrue(self.system.assign(0,first,key,registry)[0]);self.assertEqual(self.system.leader_for(first)['shock'],2)
        self.system.monthly(0,1,self.gold,{});self.assertEqual(self.gold['0'],448)
        self.system.monthly(0,1,self.gold,{});self.assertEqual(self.gold['0'],448)
        self.day(self.system.leaders[key]['until_day']);self.assertFalse(self.system.assignments)
    def test_maneuver_changes_travel_but_keeps_slowest_unit_rule(self):
        state=MovementState({'A':(0,0,'Land'),'B':(1,0,'Land')},{},{},{},{},[],leader_for=lambda key:{'maneuver':2})
        days={'infantry':10,'cavalry':5,'artillery':15}
        self.assertEqual(edge_travel_days(state,'A','B',{'infantry':3,'artillery':1},days),15)
        self.assertEqual(edge_travel_days(state,'A','B',{'infantry':3,'artillery':1},days,'army-1'),14)
    def test_save_roundtrip_is_deep_and_rejects_cycles_or_bad_estates(self):
        self.system.establish(0,1,'vassal',1);self.project(p='C')
        payload=self.system.to_payload();loaded=NationSystems.from_payload(payload,4,self.owners)
        self.assertEqual(loaded.to_payload(),payload)
        payload['estates']['0']['clergy']['loyalty']=-1
        with self.assertRaises(ValueError):NationSystems.from_payload(payload,4,self.owners)
        self.assertGreaterEqual(loaded.estates['0']['clergy']['loyalty'],0)
        payload=self.system.to_payload();payload['subjects']['0']=dict(overlord=1,kind='vassal',since_day=1)
        with self.assertRaises(ValueError):NationSystems.from_payload(payload,4,self.owners)


class LocationHistoryTests(unittest.TestCase):
    def test_occupation_clock_survives_save_and_restarts_on_controller_change(self):
        records={'A':dict(cores={},claims={},controller=dict(tag='TAG0',since_day=1))}
        titles=LocationTitles(records,{'A':'TAG0'},{'A':'TAG0'})
        titles.observe('A','TAG0','TAG1',12);titles.observe('A','TAG0','TAG1',18)
        self.assertEqual(titles.occupations['A']['since_day'],12)
        loaded=LocationTitles.from_payload(titles.to_payload(),{'A'},{'TAG0','TAG1','TAG2'})
        loaded.observe('A','TAG0','TAG2',25);self.assertEqual(loaded.occupations['A']['since_day'],25)
        loaded.observe('A','TAG0','TAG0',30);self.assertFalse(loaded.occupations)
    def test_claim_expiry_is_exclusive_and_invalid_dates_are_rejected(self):
        records={'A':dict(cores={},claims={'TAG0':dict(since_day=4,expires_day=10)},controller=dict(tag='TAG0',since_day=1))}
        t=LocationTitles(records,{},{});self.assertFalse(t.active('A','claims',3))
        self.assertIn('TAG0',t.active('A','claims',9));self.assertFalse(t.active('A','claims',10))
        with self.assertRaises(ValueError):dated_records({'TAG0':dict(since_day=5,expires_day=4)})

