import ast,copy,json,unittest
from pathlib import Path
from types import SimpleNamespace
from core.goods_market import PRICES,RECIPES,RESERVES,manufacture,NATURAL_GOODS
from core.war_campaign import WarCampaign
from core.regional_markets import MarketSystem
from datetime import date
from core.campaign_attrition import CampaignAttrition
from test_separate_recruitment import recruitment_fixture
import test_army_identity as identity

class FinanceCampaignIntegrationTests(unittest.TestCase):
    def test_monthly_production_keeps_integer_stock_through_economy_normalization(self):
        env=self.market();env.update(_owned_economy_snapshot=lambda owner:(['A'],10,{'wool':2.0,'food':1.0},3),
            player_economic_totals=lambda owner,**kw:(10,2,8),last_economy_report={},finance_history={},collect_market_production=lambda owner,snapshot:False)
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='collect_player_income')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<monthly production>','exec'),env)
        env['collect_player_income'](1)
        self.assertEqual(env['player_resources']['1']['wool'],2);self.assertIs(type(env['player_resources']['1']['wool']),int)
        self.assertEqual(env['player_resources']['1']['food'],11)
    def market(self):
        env,tmp,_=recruitment_fixture();self.addCleanup(tmp.cleanup)
        env.update(RESOURCE_TYPES=list(PRICES),DATA_DIR=Path(tmp.name),MAP_FILE=Path(tmp.name)/'maps'/'fixture'/'wc_world_map.txt',GOODS_PRICES=PRICES,TRADE_BASE_PRICES=PRICES,
            RESERVES=RESERVES,RECIPES=RECIPES,NATURAL_GOODS=NATURAL_GOODS,manufacture=manufacture,ACTIVE_AI_COUNT=2,
            estate_goods_reserves=lambda owner:{},alive=lambda p:p in (1,2),at_war=lambda a,b:False,ensure_economy_state=lambda:None,
            player_trade_history={},player_treasury={'1':100,'2':100},
            player_resources={'1':dict(food=10,wood=5,iron=5),'2':dict(food=20,wood=5,iron=5)},
            territory_economy={'A':{'buildings':['Market'],'development':{'Infrastructure':1}}},update_ui=lambda **kw:None)
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        names={'ensure_market_state','_market_state_steps','selected_market','market_month','post_market_offer','buy_market_offer','refresh_ai_offers','create_goods','ai_market_turn'}
        nodes=[n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name in names]
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<current finance adapters>','exec'),env)
        env.update(MARKET_ENGINE=MarketSystem(),campaign_date=lambda:date(1400,1,1),country_capital=lambda p:('', 'A' if p==1 else 'B'),military_men=lambda p:600)
        env['territory_owner']['B']=env['territory_controller']['B']=2
        env['territory_economy']['B']={'buildings':['Market'],'development':{'Infrastructure':1}}
        env['ensure_market_state']();env['refresh_ai_offers'](2)
        return env
    def test_daily_market_food_debit_survives_projection_and_resync(self):
        from core.military_logistics import consume_food,RULES
        env=self.market();env['MILITARY_RULES']=RULES
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        nodes=[n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name in ('army_food_source','territory_supply_limit')]
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<food source adapters>','exec'),env)
        key,stock=env['army_food_source']('A',1);before=stock['food']
        carry,_=consume_food(stock,1.2,0)
        self.assertEqual(env['army_food_source']('A',1)[1]['food'],before-1)
        env['MARKET_ENGINE'].project(env['player_resources']);env['ensure_market_state']()
        self.assertEqual(env['MARKET_ENGINE'].markets[key]['stock']['food'],before-1)
        self.assertAlmostEqual(carry,.2)
        self.assertGreater(env['territory_supply_limit']('A'),0)
        env['MARKET_ENGINE'].markets[key]['stock']['food']=0
        self.assertEqual(env['territory_supply_limit']('A'),0)
        self.assertEqual(env['army_food_source']('B',1)[0],key)

    def test_ai_workshop_and_food_market_use_the_same_finite_transfers(self):
        env=self.market();engine=env['MARKET_ENGINE'];local=engine.primary(1)
        engine.markets[engine.primary(2)]['stock']['food']=0;engine.project(env['player_resources'])
        self.assertTrue(engine.post_offer(local,'food',8,2,1,1)[0])
        before=sum(env['player_treasury'].values());env['ai_market_turn'](2)
        self.assertEqual(env['player_resources']['2']['tools'],0)
        self.assertEqual(env['player_resources']['2']['food'],8)
        self.assertEqual(env['player_resources']['1']['food'],2)
        self.assertEqual(sum(env['player_treasury'].values()),before)
    def test_actual_market_transfers_both_sides_and_records_counterparty(self):
        env=self.market();before=sum(env['player_treasury'].values());food=sum(s['food'] for s in env['player_resources'].values())
        self.assertTrue(env['buy_market_offer'](1,next(k for k,o in env['MARKET_ENGINE'].listings.items() if o['owner']==2 and o['good']=='food'),2)[0])
        self.assertEqual(sum(env['player_treasury'].values()),before);self.assertEqual(sum(s['food'] for s in env['player_resources'].values()),food)
        self.assertEqual(env['player_trade_history']['1'][-1]['partner'],2)
        self.assertEqual(env['player_trade_history']['2'][-1]['side'],'sell')
    def test_war_and_ai_reserve_policy_block_market_without_charging(self):
        env=self.market();before=copy.deepcopy((env['player_treasury'],env['player_resources']))
        env['at_war']=lambda a,b:True
        self.assertFalse(env['buy_market_offer'](1,next(k for k,o in env['MARKET_ENGINE'].listings.items() if o['owner']==2 and o['good']=='food'),1)[0]);self.assertEqual((env['player_treasury'],env['player_resources']),before)
        env['at_war']=lambda a,b:False
        self.assertFalse(env['buy_market_offer'](1,next(k for k,o in env['MARKET_ENGINE'].listings.items() if o['owner']==2 and o['good']=='food'),17)[0]);self.assertEqual((env['player_treasury'],env['player_resources']),before)
    def test_workshop_creation_is_executable_and_requires_facility(self):
        env=self.market();self.assertFalse(env['create_goods'](1,'tools',1)[0]);env['territory_economy']['A']['buildings'].append('Smithy');self.assertTrue(env['create_goods'](1,'tools',1)[0]);self.assertEqual(env['player_resources']['1']['tools'],1)
        env['territory_economy']['A']={'buildings':[],'development':{'Infrastructure':0}}
        self.assertFalse(env['create_goods'](1,'tools',1)[0])
    def test_current_file_roundtrip_preserves_war_exhaustion_and_attrition_fractions(self):
        fixture=identity.ArmyIdentitySaveLoadTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        env=fixture.env;env['ensure_military_state']();env['WAR_CAMPAIGN']=WarCampaign();env['ATTRITION_ENGINE']=CampaignAttrition()
        env['WAR_CAMPAIGN'].begin(1,2,100,'B');env['WAR_CAMPAIGN'].adjust(1,2,4,100,receipt='test')
        env['WAR_CAMPAIGN'].exhaustion={'1':12.5}
        key=env['ARMY_REGISTRY'].primary_id('A');reg=env['ARMY_REGISTRY'].records[key].regiments[0];reg['men']=143
        env['ATTRITION_ENGINE'].last_turn=100;env['ATTRITION_ENGINE'].carries[reg['regiment_id']]=.4
        env['ATTRITION_ENGINE'].exposure[key]=dict(province='A',days=2)
        before=(env['WAR_CAMPAIGN'].to_payload(),env['ATTRITION_ENGINE'].to_payload())
        env['save_game']();env['load_game']();self.assertFalse(fixture.errors)
        self.assertEqual((env['WAR_CAMPAIGN'].to_payload(),env['ATTRITION_ENGINE'].to_payload()),before)
        self.assertEqual(env['ARMY_REGISTRY'].records[key].regiments[0]['men'],143)
    def test_select_all_province_includes_only_player_armies(self):
        env,tmp,_=recruitment_fixture();self.addCleanup(tmp.cleanup);registry=env['ARMY_REGISTRY']
        first=registry.primary_id('A');second=registry.create_army(1,{'infantry':1},'A')
        visitor=registry._new(2,{'infantry':1},'visiting',province='A');registry.project(env['TERRITORIES'],env['armies'],env['army_composition'],env['territory_controller'])
        selected=env['select_all_province_armies']();self.assertEqual(selected,[first,second]);self.assertNotIn(visitor.army_id,selected)

    def test_posting_and_cancellation_do_not_exchange_stock_or_gold(self):
        env=self.market();engine=env['MARKET_ENGINE'];before=copy.deepcopy((env['player_treasury'],env['player_resources']))
        ok,key=env['post_market_offer'](1,'food',3,7);self.assertTrue(ok)
        self.assertEqual((env['player_treasury'],env['player_resources']),before)
        self.assertTrue(engine.cancel_offer(key,1));self.assertEqual((env['player_treasury'],env['player_resources']),before)
