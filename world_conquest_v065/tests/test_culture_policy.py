"""Identity uniqueness, cooldown, weighted development, unrest and foreign estates."""
import copy,json,unittest
from pathlib import Path
from core.nation_systems import NationSystems,RULES
from core.culture_policy import development_shares,identity,cultural_unrest,effective_loyalty,active_foreign
from core.historical_demographics import load_profiles,demographic_parts
from core.map_data import read_map_records

ROOT=Path(__file__).resolve().parents[1]

class CulturePolicyTests(unittest.TestCase):
    def setUp(self):
        self.s=NationSystems(2);identity(self.s,0,'English');self.present={'English':{'percentage':60},'Welsh':{'percentage':40}}
    def change(self,direction=1,day=1):return self.s.change_acceptance(0,'Welsh',direction,day,self.present)
    def test_three_day_country_cooldown_and_exactly_one_primary(self):
        self.assertTrue(self.change()[0]);self.assertEqual(self.s.culture_status(0,'Welsh'),'Accepted')
        before=self.s.to_payload();self.assertFalse(self.change(day=3)[0]);self.assertEqual(before,self.s.to_payload())
        self.assertTrue(self.change(day=4)[0]);self.assertTrue(self.change(day=7)[0])
        self.assertEqual(self.s.culture_status(0,'Welsh'),'Primary');self.assertEqual(self.s.culture_status(0,'English'),'Integrated')
        self.assertEqual(sum(self.s.culture_status(0,c)=='Primary' for c in self.present),1)
        self.assertFalse(self.s.change_acceptance(0,'Welsh',-1,10,self.present)[0])
    def test_six_levels_and_non_present_culture_rejects_without_consuming_cooldown(self):
        self.assertFalse(self.s.change_acceptance(0,'French',1,1,self.present)[0])
        self.assertTrue(self.change(-1)[0]);self.assertEqual(self.s.culture_status(0,'Welsh'),'Discriminated')
        self.assertTrue(self.change(-1,4)[0]);self.assertEqual(self.s.culture_status(0,'Welsh'),'Hostile')
        self.assertFalse(self.change(-1,7)[0])
    def test_development_weighting_uses_legal_land_and_normalizes_mixed_provinces(self):
        owners=dict(A=0,B=0,C=1,S=0,Z=0)
        economy={'A':dict(development={'A':9},demographics={'cultures':{'English':75,'Welsh':25}}),
            'B':dict(development={'A':1},demographics={'cultures':{'Welsh':100}}),
            'C':dict(development={'A':100},demographics={'cultures':{'Other':100}}),
            'S':dict(resource='none',development={'A':100},demographics={'cultures':{'Other':100}}),
            'Z':dict(development={'A':0},demographics={'cultures':{'Other':100}})}
        shares=development_shares(0,owners,economy)
        self.assertEqual(shares['English']['percentage'],67.5);self.assertEqual(shares['Welsh']['percentage'],32.5)
        self.assertAlmostEqual(sum(r['development'] for r in shares.values()),10)
        self.assertNotIn('Other',shares)
    def test_acceptance_changes_weighted_provincial_unrest(self):
        parts={'English':60,'Welsh':40};neutral=cultural_unrest(self.s,0,parts)
        self.change();self.assertLess(cultural_unrest(self.s,0,parts),neutral)
        self.change(-1,4);self.change(-1,7);self.change(-1,10)
        self.assertGreater(cultural_unrest(self.s,0,parts),neutral)
    def test_absence_of_population_cannot_be_promoted_or_form_an_estate(self):
        shares=development_shares(0,{'A':0,'B':0},{
            'A':dict(development={'A':10},demographics={'cultures':{'Uninhabited Arctic':100}}),
            'B':dict(development={'A':2},demographics={'cultures':{'English':100}})})
        self.assertEqual(shares,{'English':dict(development=2.,percentage=100.)})
        self.assertFalse(self.s.change_acceptance(0,'Uninhabited Arctic',1,1,shares)[0])
    def test_actual_daily_unrest_uses_acceptance_and_privilege_loyalty(self):
        from core.location_titles import LocationTitles
        titles=LocationTitles({'A':dict(cores={'TAG0':dict(since_day=1,expires_day=None)},claims={},controller=dict(tag='TAG0',since_day=1))},{},{})
        outcomes=[]
        for status in ('Accepted','Hostile'):
            system=NationSystems(1);identity(system,0,'English');system.culture_acceptance['0']['Welsh']=status
            economy={'A':dict(resource='food',unrest=0,demographics={'cultures':{'Welsh':100}})}
            for day in range(1,61):system.advance(day,{'A':0},{'A':0},economy,titles,lambda owner:'TAG0',{}, {'0':75},{},{})
            outcomes.append(economy['A']['unrest'])
        self.assertLess(outcomes[0],outcomes[1])
    def test_foreign_estates_share_power_and_privileges_and_suspend_below_accepted(self):
        self.assertFalse(self.s.accept_foreign_estate(0,'Welsh','nobility',self.present)[0])
        self.change();self.assertTrue(self.s.accept_foreign_estate(0,'Welsh','nobility',self.present)[0])
        estate=self.s.foreign_estates['0']['Welsh Nobility']
        self.assertAlmostEqual(sum(v['power'] for v in self.s.estates['0'].values())+estate['power'],100)
        self.assertFalse(self.s.accept_foreign_estate(0,'Welsh','nobility',self.present)[0])
        self.assertFalse(self.s.accept_foreign_estate(0,'Welsh','crown',self.present)[0])
        for name in ('nobility','Welsh Nobility'):
            self.assertTrue(self.s.toggle_privilege(0,name,'land_rights')[0])
            value=self.s.estates['0'][name] if name=='nobility' else estate
            self.assertEqual(effective_loyalty(value,'nobility',RULES),55)
            self.s.toggle_privilege(0,name,'land_rights');self.assertEqual(effective_loyalty(value,'nobility',RULES),50)
        self.change(-1,4);self.assertFalse(active_foreign(self.s,0,estate))
        self.assertFalse(self.s.toggle_privilege(0,'Welsh Nobility','land_rights')[0])
    def test_save_roundtrip_validates_status_privileges_and_clock(self):
        self.change();self.s.accept_foreign_estate(0,'Welsh','clergy',self.present)
        self.s.toggle_privilege(0,'Welsh Clergy','temple_endowments')
        payload=self.s.to_payload();loaded=NationSystems.from_payload(payload,2,{'A'})
        self.assertEqual(loaded.to_payload(),payload)
        for mutate in (lambda d:d['culture_acceptance']['0'].__setitem__('Welsh','Primary'),
            lambda d:d['culture_changes'].__setitem__('0',-1),
            lambda d:d['foreign_estates']['0']['Welsh Clergy']['privileges'].append('land_rights')):
            bad=copy.deepcopy(payload);mutate(bad)
            with self.assertRaises(ValueError):NationSystems.from_payload(bad,2,{'A'})
    def test_crown_is_first_and_household_loyalty_stays_unchanged(self):
        self.assertEqual(next(iter(self.s.estates['0'])),'crown')
        treasury={'0':100};self.s.monthly(0,1,treasury,{'taxation':100,'cultural':100})
        self.assertEqual(self.s.estates['0']['crown']['loyalty'],50)

class HistoricalProfileTests(unittest.TestCase):
    def test_every_land_province_has_valid_deterministic_authored_profiles(self):
        for scenario in ('world_1400','world_1401_1350','europe_1400','north_america','japan_1400'):
            rows=read_map_records(ROOT/'maps'/scenario/'wc_world_map.txt')[2]
            territories={r[0]:(r[2],r[3],r[1]) for r in rows}
            profiles=load_profiles(ROOT/'data/scenarios/historical_demographics_1400.json',scenario,territories)
            for p,r in territories.items():
                cultures,religions=demographic_parts(profiles,p)
                if r[2] in ('Sea Zone','Ocean'):self.assertFalse(cultures);self.assertFalse(religions)
                else:
                    self.assertAlmostEqual(sum(cultures.values()),100);self.assertAlmostEqual(sum(religions.values()),100)
                    self.assertFalse({'Northlander','Old Faith','Sun Cult'}&set(cultures|religions))
    def test_japanese_syncretism_and_ainu_are_not_modern_christian_assignments(self):
        data=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text())['maps']['japan_1400']
        self.assertEqual(data['JP-Yamashiro']['cultures'],{'Japanese':100})
        self.assertEqual(data['JP-Yamashiro']['religions'],{'Buddhist-Shinto syncretism':100})
        self.assertTrue(any('Ainu' in r['cultures'] for r in data.values()))
    def test_golden_horde_does_not_inherit_a_catholic_european_fallback(self):
        data=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text())['maps']['world_1401_1350']
        countries=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text())['countries']
        capital=next(c['capital_provinces']['world_1401_1350'] for c in countries if c['tag']=='GOLD')
        self.assertIn('Tatar',data[capital]['cultures'])
        self.assertGreater(data[capital]['religions']['Sunni Islam'],50)
        self.assertTrue(all(r['rule']!='Broad continental fallback' for r in data.values()))

if __name__=='__main__':unittest.main()
