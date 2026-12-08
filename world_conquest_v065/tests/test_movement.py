from core.campaign_attrition import CampaignAttrition
from core.war_campaign import WarCampaign
from core.manpower import manpower_limits
from core.army_routes import order_route,advance_routes,cancel_route,validate_route_orders
"""Movement behavior and current main-program adapters; no Tk session needed."""
import ast
import copy
import json
import unittest
from pathlib import Path
from core.movement import MovementState, dispatch_stack, dispatch_army, resolve_arrivals, travel_days_for, COMPOSITION_ERROR
from core.turns import run_start_turn
from core.army_identity import ArmyRegistry
from core.campaign_combat import CampaignCombat
from core.army_commands import ArmySelection, ArmySelectionLayer

DAYS = {'infantry': 10, 'cavalry': 5, 'artillery': 15}


def composition(infantry=0, cavalry=0, artillery=0):
    return dict(infantry=infantry,cavalry=cavalry,artillery=artillery)


def state():
    return MovementState({'A':{},'B':{},'C':{}}, {'A':['B'],'B':['A'],'C':[]},
        {'A':1,'B':1,'C':1}, {'A':7,'B':2,'C':0},
        {'A':composition(4,2,1),'B':composition(2),'C':composition()}, [])


def dispatch(current, amount=3, source='A', target='B', turn=100):
    return dispatch_stack(current,source,target,amount,owner=1,turn=turn,unit_days=DAYS)


def resolve(current,turn):
    return resolve_arrivals(current,turn=turn,unit_days=DAYS,default_owner=1)


def totals(current):
    return {unit: sum(record.get(unit,0) for record in current.composition.values())
        + sum(order.get('composition',{}).get(unit,0) for order in current.orders) for unit in DAYS}


class MovementServiceTests(unittest.TestCase):
    def test_slowest_nonempty_unit_controls_duration(self):
        for units,days in ((composition(cavalry=2),5),(composition(3,2),10),
                           (composition(artillery=1),15),(composition(2,3,1),15)):
            with self.subTest(units=units): self.assertEqual(travel_days_for(units,DAYS),days)

    def test_existing_specialist_first_split_policy(self):
        current=state()
        ok,result=dispatch(current)
        self.assertTrue(ok)
        self.assertEqual(result,dict(infantry=0,cavalry=2,artillery=1,travel_days=15))
        self.assertEqual(current.composition['A'],composition(4))
        self.assertEqual(current.armies,dict(A=4,B=2,C=0))
        self.assertEqual(current.orders[0]['arrival_turn'],115)
        self.assertEqual(current.orders[0]['departure_turn'],100)

    def test_entire_stack_leaves_source_immediately_but_not_arrives_early(self):
        current=state()
        dispatch(current,amount=7)
        self.assertEqual(current.armies['A'],0)
        self.assertEqual(current.composition['A'],composition())
        self.assertEqual(resolve(current,114),[])
        self.assertEqual(current.armies['B'],2)
        arrivals=resolve(current,115)
        self.assertEqual((arrivals[0].destination,arrivals[0].amount,arrivals[0].travel_days),('B',7,15))
        self.assertEqual(current.armies['B'],9)
        self.assertEqual(resolve(current,115),[])
        self.assertEqual(resolve(current,116),[])
        self.assertEqual(current.armies['B'],9)

    def test_rejected_amounts_leave_all_state_unchanged(self):
        for amount in (0,-1,8,True,False,1.5,'3',None):
            current=state(); before=copy.deepcopy(current)
            with self.subTest(amount=amount):
                self.assertFalse(dispatch(current,amount=amount)[0])
                self.assertEqual(current,before)

    def test_rejected_locations_and_ownership_leave_state_unchanged(self):
        cases=[('missing','B',None),('A','missing',None),('A','A',None),
               ('A','C',None),('A','B','A'),('A','B','B')]
        for source,target,enemy in cases:
            current=state()
            if enemy: current.owners[enemy]=2
            before=copy.deepcopy(current)
            with self.subTest(source=source,target=target,enemy=enemy):
                self.assertFalse(dispatch(current,source=source,target=target)[0])
                self.assertEqual(current,before)

    def test_inconsistent_unrepaired_state_rejects_without_partial_unit_removal(self):
        current=state(); current.composition['A']=composition(cavalry=1)
        before=copy.deepcopy(current)
        self.assertEqual(dispatch(current), (False,COMPOSITION_ERROR))
        self.assertEqual(current,before)

    def test_unit_conservation_through_dispatch_and_arrival(self):
        current=state(); expected=totals(current)
        for amount in (3,2):
            dispatch(current,amount=amount)
            self.assertEqual(totals(current),expected)
        resolve(current,109)
        self.assertEqual(totals(current),expected)
        resolve(current,110)
        self.assertEqual(totals(current),expected)
        resolve(current,115)
        self.assertEqual(totals(current),expected)
        for province in current.armies:
            self.assertEqual(current.armies[province],sum(current.composition[province].values()))

    def test_due_orders_use_stable_insertion_order_and_future_orders_remain(self):
        current=state()
        dispatch(current,amount=1)  # artillery, arrival 115
        dispatch(current,amount=2)  # cavalry, arrival 105
        orders_reference=current.orders
        future=current.orders[0]
        arrivals=resolve(current,105)
        self.assertEqual([a.travel_days for a in arrivals],[5])
        self.assertIs(current.orders,orders_reference)
        self.assertEqual(current.orders,[future])
        self.assertIs(current.orders[0],future)
        self.assertEqual([a.travel_days for a in resolve(current,200)],[15])

    def test_simultaneous_arrivals_merge_compositions_once(self):
        current=state()
        dispatch(current,amount=1)
        dispatch(current,amount=2)
        arrivals=resolve(current,115)
        self.assertEqual([a.amount for a in arrivals],[1,2])
        self.assertEqual(current.composition['B'],composition(2,2,1))
        self.assertFalse(current.orders)

    def test_missing_destination_retains_due_order_until_available(self):
        current=state(); dispatch(current)
        saved=current.composition.pop('B')
        order=current.orders[0]
        self.assertEqual(resolve(current,115),[])
        self.assertIs(current.orders[0],order)
        current.composition['B']=saved
        self.assertEqual(len(resolve(current,116)),1)
        self.assertFalse(current.orders)

    def test_hostile_destination_starts_a_timed_return(self):
        current=state(); dispatch(current)
        current.owners['B']=2
        self.assertEqual(resolve(current,115),[])
        self.assertEqual(current.orders[0]['arrival_turn'],130)
        self.assertEqual(resolve(current,129),[])
        arrivals=resolve(current,130)
        self.assertEqual(arrivals[0].destination,'A')
        self.assertEqual(current.armies['A'],7)
        self.assertEqual(current.armies['B'],2)

    def test_both_hostile_endpoints_hold_units_in_transit(self):
        current=state(); dispatch(current)
        current.owners.update(A=2,B=2)
        arrivals=resolve(current,115)
        self.assertEqual(arrivals,[])
        self.assertEqual(current.orders[0]['status'],'blocked')
        self.assertEqual(current.armies['B'],2)
        self.assertEqual(current.owners['B'],2)

    def test_existing_order_defaults_are_preserved(self):
        current=state(); dispatch(current)
        order=current.orders[0]
        del order['owner']; del order['travel_days']; order['amount']=999
        arrivals=resolve(current,115)
        self.assertEqual((arrivals[0].owner,arrivals[0].travel_days,arrivals[0].amount),(1,10,3))
        self.assertEqual(current.armies['B'],5)  # composition is authoritative

    def test_missing_arrival_date_remains_pending(self):
        current=state(); dispatch(current)
        del current.orders[0]['arrival_turn']
        self.assertEqual(resolve(current,1000),[])
        self.assertEqual(len(current.orders),1)

    def test_save_payload_roundtrip_preserves_transit_and_resumes_identically(self):
        current=state(); dispatch(current)
        payload=json.loads(json.dumps(dict(army_composition=current.composition,armies=current.armies,
                                          pending_movement_orders=current.orders)))
        restored=state()
        restored.composition=payload['army_composition']; restored.armies=payload['armies']
        restored.orders=payload['pending_movement_orders']
        self.assertEqual(set(restored.orders[0]), {'source','target','owner','composition','amount',
            'travel_days','departure_turn','arrival_turn'})
        self.assertEqual(resolve(current,114),resolve(restored,114))
        self.assertEqual(resolve(current,115),resolve(restored,115))
        self.assertEqual(current,restored)

    def test_replay_is_deterministic_for_identical_state_and_turns(self):
        first=state(); second=copy.deepcopy(first)
        for current in (first,second):
            dispatch(current,amount=3)
            dispatch(current,amount=2)
        for turn in (100,104,105,110,115,116):
            self.assertEqual(resolve(first,turn),resolve(second,turn))
            self.assertEqual(first,second)


class MovementAdapterTests(unittest.TestCase):
    def setUp(self):
        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        names={'movement_order_message','national_manpower_limits','_movement_state','move_army_by_id','move_army_stack','process_pending_movement_orders','ensure_military_state','_sync_army_registry'}
        nodes=[node for node in ast.parse(source).body if isinstance(node,ast.FunctionDef) and node.name in names]
        current=state(); self.messages=[]
        self.env=dict(CampaignAttrition=CampaignAttrition,WarCampaign=WarCampaign,validate_route_orders=validate_route_orders,manpower_limits=manpower_limits,order_route=order_route,advance_routes=advance_routes,cancel_route=cancel_route,CampaignCombat=CampaignCombat,ARMY_SELECTION=ArmySelection(),ArmySelection=ArmySelection,ArmyRegistry=ArmyRegistry,ARMY_REGISTRY=ArmyRegistry(),MovementState=MovementState,dispatch_stack=dispatch_stack,dispatch_army=dispatch_army,resolve_arrivals=resolve_arrivals,
            COMPOSITION_ERROR=COMPOSITION_ERROR,TERRITORIES=current.territories,NEIGHBORS=current.neighbors,
            territory_owner=current.owners,territory_controller=current.owners.copy(),armies=current.armies,army_composition=current.composition,
            pending_movement_orders=current.orders,PLAYER=1,PLAYER_NAMES=['Neutral','Player','Enemy'],
            player_manpower={},UNIT_MOVEMENT_DAYS=DAYS,turn_number=100,
            location_display_name=str,log=self.messages.append)
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<movement adapters>','exec'),self.env)

    def test_main_dispatch_adapter_preserves_api_and_schedules_order(self):
        ok,result=self.env['move_army_stack']('A','B',3)
        self.assertTrue(ok); self.assertEqual(result['travel_days'],15)
        self.assertEqual(len(self.env['pending_movement_orders']),1)
        self.assertFalse(self.messages)

    def test_rejected_dispatch_preserves_orders(self):
        before=list(self.env['pending_movement_orders'])
        self.assertFalse(self.env['move_army_stack']('A','B',0)[0])
        self.assertEqual(self.env['pending_movement_orders'],before)

    def test_legacy_composition_is_normalized_before_service_state_is_created(self):
        self.env['army_composition']=None
        ok,result=self.env['move_army_stack']('A','B',3)
        self.assertTrue(ok)
        self.assertEqual(result,dict(infantry=3,cavalry=0,artillery=0,travel_days=10))
        self.assertEqual(self.env['army_composition']['A'],composition(4))

    def test_daily_adapter_uses_validated_state_without_world_repair(self):
        self.env['move_army_stack']('A','B',1)
        self.env['move_army_stack']('A','B',2)
        self.env['turn_number']=115
        calls=[]; normalize=self.env['ensure_military_state']
        def counted(): calls.append(True); normalize()
        self.env['ensure_military_state']=counted
        self.env['process_pending_movement_orders']()
        self.assertEqual(len(calls),0)
        self.assertEqual(len(self.messages),2)
        self.assertEqual(self.env['armies']['B'],5)
        self.assertFalse(self.env['pending_movement_orders'])

    def test_pending_orders_do_not_log_early(self):
        self.env['move_army_stack']('A','B',3)
        self.env['process_pending_movement_orders']()
        self.assertFalse(self.messages)

    def test_empty_daily_adapter_has_no_normalization_or_other_effects(self):
        self.env['army_composition']=None
        self.env['process_pending_movement_orders']()
        self.assertIsNone(self.env['army_composition'])
        self.assertFalse(self.messages)

    def test_arrivals_are_processed_by_existing_daily_turn_sequence(self):
        self.env['move_army_stack']('A','B',3)
        self.env['turn_number']=115
        observed=[]
        ops={name:(lambda *args:None) for name in ('reset_turn_state','log','process_global_event','process_player_event','process_recruitment_queue')}
        ops.update(refresh_manpower=lambda player:0,game_over=lambda:False,player=lambda:1,turn_number=lambda:115,current_year=lambda:1401,
            is_month_start=lambda:False,process_pending_movement_orders=self.env['process_pending_movement_orders'],
            update_ui=lambda:observed.append(self.env['armies']['B']))
        run_start_turn(ops)
        self.assertEqual(observed,[5])
        self.assertFalse(self.env['pending_movement_orders'])
        self.assertEqual(self.messages,['Army arrived at B after 15 days in transit.'])
