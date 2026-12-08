"""Read-only previews, atomic calls, coalition peace, objectives and AI policy."""
import copy
import unittest
from core.nation_systems import NationSystems
from core.nation_runtime import NationRuntime
from core.location_titles import LocationTitles
from core.war_campaign import WarCampaign
from core.war_runtime import WarDiplomacy


class WarDeclarationTests(unittest.TestCase):
    def fixture(self):
        owners={chr(65+i):i for i in range(9)};relations={};treaties={};penalties=[]
        system=NationSystems(10)
        titles=LocationTitles({p:dict(cores={},claims={},controller=dict(tag=f'T{i}',since_day=1)) for p,i in owners.items()},{},{})
        env=dict(NATION_SYSTEMS=system,LOCATION_TITLES=titles,territory_owner=owners,territory_controller=dict(owners),
            PLAYER_NAMES=list('ABCDEFGHI')+['Neutral'],turn_number=10,STABILITY_WAR_PENALTY=15,
            _nation_tag=lambda o:f'T{o}',log=lambda *a:None,war_goals={},WAR_CAMPAIGN=WarCampaign(),
            relation_between=lambda a,b:relations.get(tuple(sorted((a,b))),'neutral'),
            truce_active=lambda a,b:treaties.get(tuple(sorted((a,b))),{}).get('truce_until',-1)>=10,
            non_aggression_active=lambda a,b:False,opinion_between=lambda a,b:0,
            treaty_record=lambda a,b:treaties.setdefault(tuple(sorted((a,b))),{}),
            change_stability=lambda a,n,why:penalties.append((a,n)),
            player_stability={str(i):100 for i in range(9)},armies={p:10 for p in owners},AI_DIFFICULTY='Normal',
            territory_economy={p:dict(development={'Infrastructure':i}) for p,i in owners.items()})
        def relation(a,b,status):
            relations[tuple(sorted((a,b)))]=status
            if status=='war':env['WAR_CAMPAIGN'].begin(a,b,10)
            else:env['WAR_CAMPAIGN'].finish(a,b)
        env['set_relation']=relation
        return env,WarDiplomacy(env),relations,treaties,penalties

    def coalitions(self):
        e,service,relations,treaties,penalties=self.fixture();system=e['NATION_SYSTEMS']
        for a,b in [(0,1),(2,3),(4,5),(6,7)]:system.establish(a,b,'vassal',1)
        relations[0,4]='alliance';relations[2,6]='alliance'
        return e,service,relations,treaties,penalties

    def test_preview_is_pure_and_calls_vassals_but_not_tributaries(self):
        e,s,relations,treaties,penalties=self.coalitions()
        e['NATION_SYSTEMS'].establish(0,8,'tributary',1)
        before=copy.deepcopy((relations,treaties,e['NATION_SYSTEMS'].to_payload()))
        plan=s.preview(0,2,'no_cb',('capital','C'),allies=(4,))
        self.assertTrue(plan['valid']);self.assertEqual(plan['attackers'],[0,1,4,5]);self.assertEqual(plan['defenders'],[2,3,6,7])
        self.assertEqual((relations,treaties,e['NATION_SYSTEMS'].to_payload()),before)
        self.assertFalse(penalties)

    def test_cb_titles_expiry_and_goal_ownership_revalidate(self):
        e,s,_,_,_=self.fixture();titles=e['LOCATION_TITLES']
        titles.records['C']['claims']['T0']=dict(since_day=1,expires_day=11)
        self.assertTrue(s.preview(0,2,'conquest',('province','C'))['valid'])
        e['turn_number']=11
        self.assertFalse(s.preview(0,2,'conquest',('province','C'))['valid'])
        titles.records['C']['cores']['T0']=dict(since_day=1,expires_day=None)
        self.assertEqual(s.preview(0,2,'reconquest',('province','C'))['cost'],10)
        e['territory_owner']['C']=0
        self.assertFalse(s.declare(0,2,'reconquest',('province','C')))

    def test_truce_in_selected_ally_hierarchy_aborts_every_mutation(self):
        e,s,relations,treaties,penalties=self.coalitions();treaties[5,7]={'truce_until':99}
        before=copy.deepcopy((relations,treaties,e['WAR_CAMPAIGN'].to_payload()))
        self.assertFalse(s.declare(0,2,'no_cb',('battles',None),allies=(4,)))
        self.assertEqual((relations,treaties,e['WAR_CAMPAIGN'].to_payload()),before);self.assertFalse(penalties)

    def test_conflicting_alliance_declines_call_and_player_can_omit_allies(self):
        e,s,relations,_,_=self.coalitions();relations[2,4]='alliance'
        plan=s.preview(0,2,'no_cb',('battles',None))
        self.assertTrue(plan['calls'][4]);self.assertFalse(s.declare(0,2,allies=(4,)))
        self.assertTrue(s.declare(0,2,'no_cb',('battles',None),allies=()))
        self.assertNotIn((2,4),{p for p,v in relations.items() if v=='war'})

    def test_declaration_metadata_roundtrip_and_leader_peace_keep_other_wars(self):
        e,s,relations,treaties,_=self.coalitions();e['set_relation'](4,8,'war')
        self.assertTrue(s.declare(0,2,'no_cb',('province','C'),allies=(4,)))
        payload=e['WAR_CAMPAIGN'].to_payload()
        self.assertEqual(len(payload['declarations']),1)
        self.assertTrue(all('declaration' not in w for w in payload['wars'].values()))
        self.assertNotIn('pairs',next(iter(payload['declarations'].values())))
        loaded=WarCampaign.from_payload(payload,e['territory_owner'],10)
        self.assertEqual(loaded.to_payload(),payload)
        e['territory_controller']['C']=4
        runtime=NationRuntime(e);self.assertEqual(len(runtime.peace_pairs(0,2)),16)
        ended=runtime.peace_pairs(0,2)
        runtime.end_subject_war(0,2)
        self.assertEqual(relations[4,8],'war');self.assertEqual(e['territory_controller']['C'],2)
        self.assertTrue(all(relations[tuple(sorted(p))]=='neutral' for p in ended))
        self.assertEqual(relations[0,4],'alliance');self.assertEqual(relations[2,6],'alliance')
        self.assertEqual(treaties[5,7]['truce_until'],740)
        payload['declarations'][payload['wars']['0:2']['declaration_id']]['attackers'].append(2)
        with self.assertRaises(ValueError):WarCampaign.from_payload(payload,e['territory_owner'],10)

    def test_legacy_war_payload_loads_and_unreferenced_declarations_are_pruned(self):
        campaign=WarCampaign();campaign.begin(0,1,1,'A')
        payload=campaign.to_payload();payload.pop('declarations');payload['schema_version']=1
        loaded=WarCampaign.from_payload(payload,{'A':None},2)
        self.assertEqual(loaded.score(0,1),0)
        loaded.declarations['unused']={'id':'unused'};loaded.prune_declarations()
        self.assertFalse(loaded.declarations)

    def test_ally_occupation_and_battle_goal_tick_once_each_month(self):
        e,s,relations,_,_=self.coalitions();s.declare(0,2,'no_cb',('province','C'),allies=(4,))
        campaign=e['WAR_CAMPAIGN'];e['territory_controller']['C']=4
        relation_map={f'{a}:{b}':status for (a,b),status in relations.items()}
        args=(11,relation_map,e['territory_owner'],e['territory_controller'],e['territory_economy'],{})
        campaign.update(*args,month=1);self.assertEqual(campaign.breakdown(0,2)['objective'],0)
        campaign.update(12,*args[1:],month=2);self.assertEqual(campaign.breakdown(0,2)['objective'],2)
        before=campaign.to_payload();campaign.update(12,*args[1:],month=2);self.assertEqual(campaign.to_payload(),before)
        e,s,relations,_,_=self.fixture();s.declare(0,2,'no_cb',('battles',None))
        campaign=e['WAR_CAMPAIGN'];campaign.adjust(0,2,3,10)
        campaign.update(11,{'0:2':'war'},e['territory_owner'],e['territory_controller'],e['territory_economy'],{},month=1)
        campaign.update(12,{'0:2':'war'},e['territory_owner'],e['territory_controller'],e['territory_economy'],{},month=2)
        self.assertEqual(campaign.breakdown(0,2)['objective'],2)

    def test_religious_humiliation_and_pact_cost(self):
        e,s,_,_,_=self.fixture();e['PRIMARY_RELIGIONS']={'0':'Catholic','2':'Sunni Islam'}
        self.assertTrue(s.preview(0,2,'religious',('battles',None))['valid'])
        self.assertFalse(s.preview(0,2,'humiliation',('battles',None))['valid'])
        e['opinion_between']=lambda a,b:-75;e['non_aggression_active']=lambda a,b:True
        self.assertEqual(s.preview(0,2,'humiliation',('battles',None))['cost'],30)

    def test_ai_counts_enemy_allies_and_avoids_exhaustion_and_low_stability(self):
        e,s,relations,_,_=self.fixture();e['armies']['A']=30;e['armies']['C']=5
        self.assertIsNotNone(s.ai_choice(0,{2}))
        relations[2,6]='alliance';e['armies']['G']=200
        self.assertIsNone(s.ai_choice(0,{2}))
        relations.clear();relations[0,8]='war';e['armies']['I']=200
        self.assertIsNone(s.ai_choice(0,{2}))
        relations.clear();e['player_stability']['0']=20
        self.assertIsNone(s.ai_choice(0,{2}))
        e['player_stability']['0']=100;e['WAR_CAMPAIGN'].exhaustion['0']=90
        self.assertIsNone(s.ai_choice(0,{2}))

    def test_actual_ai_reviews_are_staggered_and_preserve_weekly_opportunity(self):
        import ast
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        source=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
        function=next(n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='ai_consider_diplomacy')
        days=[];reviews=[]
        class Service:
            def __init__(self,env):self.env=env
            def ai_choice(self,owner,candidates):
                reviews.append(self.env['turn_number']);return (1,dict(target=1,cb='no_cb',goal=('battles',None)),())
            def declare(self,*args):days.append(self.env['turn_number'])
        env=dict(turn_number=1,owned_by=lambda p:['A'],NEIGHBORS={'A':['B']},territory_owner={'A':0,'B':1},
            TERRITORIES={'A':(0,0,'Land'),'B':(1,0,'Land')},relation_between=lambda a,b:'neutral',
            AI_DIFFICULTY='Normal',random=SimpleNamespace(random=lambda:.2))
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),env)
        with patch('core.war_runtime.WarDiplomacy',Service):
            for day in range(3,31):env['turn_number']=day;env['ai_consider_diplomacy'](0)
        self.assertEqual(reviews,[7,14,21,28]);self.assertEqual(days,reviews)


if __name__=='__main__':unittest.main()
