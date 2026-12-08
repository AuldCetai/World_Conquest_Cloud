"""Stable army lifecycle, deterministic migration, and current-main integration."""
import copy
import json
import unittest
from core.army_identity import ArmyRegistry, UNITS
from core.movement import dispatch_stack, resolve_arrivals
from test_movement import state, composition, DAYS
import test_movement as movement_tests


def identified_state():
    current = state()
    current.registry = ArmyRegistry()
    reconcile(current)
    return current


def reconcile(current):
    current.registry.reconcile(current.territories,current.owners,current.composition,
                               current.orders,default_owner=1,armies=current.armies)


def send(current,amount=3):
    return dispatch_stack(current,'A','B',amount,owner=1,turn=100,unit_days=DAYS)


def arrive(current,turn=115):
    return resolve_arrivals(current,turn=turn,unit_days=DAYS,default_owner=1)


class ArmyIdentityTests(unittest.TestCase):
    def test_migration_is_deterministic_and_does_not_allocate_zero_garrisons(self):
        first=identified_state(); second=identified_state()
        self.assertEqual(first.registry.to_payload(),second.registry.to_payload())
        self.assertEqual(set(first.registry.stationed),{'A','B'})
        self.assertEqual(first.registry.primary_id('A'),'army-000001')
        self.assertEqual(first.registry.primary_id('B'),'army-000002')

    def test_reconcile_preserves_id_name_and_count_changes_from_legacy_gameplay(self):
        current=identified_state(); army_id=current.registry.primary_id('A')
        record=current.registry.records[army_id]; record.name='Northern Army'
        for infantry in (5,2,9):
            current.composition['A']=composition(infantry)
            current.armies['A']=infantry
            reconcile(current)
            self.assertEqual(current.registry.primary_id('A'),army_id)
            self.assertEqual(record.name,'Northern Army')
            self.assertEqual(record.composition,composition(infantry))

    def test_partial_dispatch_creates_child_and_retains_source_id(self):
        current=identified_state(); original=current.registry.primary_id('A')
        send(current)
        moving=current.orders[0]['army_id']
        self.assertNotEqual(original,moving)
        self.assertEqual(current.registry.primary_id('A'),original)
        self.assertEqual(current.registry.records[moving].parent_id,original)
        self.assertEqual(current.registry.records[original].composition,composition(4))
        self.assertEqual(current.registry.records[moving].status,'moving')
        self.assertIsNone(current.registry.records[moving].province)

    def test_full_dispatch_preserves_id_and_name_in_transit(self):
        current=identified_state(); original=current.registry.primary_id('A')
        current.registry.records[original].name='Expedition'
        send(current,7)
        self.assertEqual(current.orders[0]['army_id'],original)
        self.assertNotIn('A',current.registry.stationed)
        reconcile(current)
        self.assertEqual(current.orders[0]['army_id'],original)
        self.assertEqual(current.registry.records[original].name,'Expedition')

    def test_arrival_into_empty_province_preserves_moving_id(self):
        current=identified_state(); current.armies['B']=0; current.composition['B']=composition()
        reconcile(current); send(current,7)
        moving=current.orders[0]['army_id']; arrive(current)
        self.assertEqual(current.registry.primary_id('B'),moving)
        self.assertEqual(current.registry.records[moving].status,'stationed')
        self.assertEqual(current.registry.records[moving].composition,current.composition['B'])

    def test_arriving_army_stays_separate_from_existing_destination(self):
        current=identified_state(); target=current.registry.primary_id('B')
        current.registry.records[target].name='Defenders'
        send(current); moving=current.orders[0]['army_id']; arrivals=arrive(current)
        self.assertEqual((arrivals[0].army_id,arrivals[0].surviving_army_id),(moving,moving))
        self.assertEqual(current.registry.primary_id('B'),target)
        self.assertEqual(current.registry.records[target].name,'Defenders')
        self.assertEqual(current.registry.records[moving].status,'stationed')
        self.assertEqual(current.registry.resolve_id(moving),moving)
        self.assertEqual(sum(current.registry.records[moving].composition.values()),3)

    def test_simultaneous_empty_destination_arrivals_keep_first_arriving_id(self):
        current=identified_state(); current.armies['B']=0; current.composition['B']=composition()
        reconcile(current); send(current,1); send(current,2)
        first,second=[order['army_id'] for order in current.orders]
        arrive(current)
        self.assertEqual(current.registry.primary_id('B'),first)
        self.assertEqual(current.registry.resolve_id(second),second)

    def test_merge_alias_follows_survivor_after_later_movement(self):
        current=identified_state(); send(current); child=current.orders[0]['army_id']
        arrive(current)
        from core.army_commands import merge_armies
        survivor=merge_armies(current,current.registry.stationed['B'],1)
        dispatch_stack(current,'B','A',current.armies['B'],owner=1,turn=120,unit_days=DAYS)
        self.assertEqual(current.orders[0]['army_id'],survivor)
        arrive(current,135)
        self.assertEqual(current.registry.resolve_id(child),survivor)
        self.assertIn(survivor,current.registry.stationed['A'])

    def test_hostile_destination_returns_as_separate_army(self):
        current=identified_state(); source=current.registry.primary_id('A'); send(current)
        moving=current.orders[0]['army_id']; current.owners['B']=2; arrive(current); arrive(current,130)
        self.assertEqual(current.registry.resolve_id(moving),moving)
        self.assertEqual(current.armies['A'],7)

    def test_full_stack_return_to_empty_source_keeps_id(self):
        current=identified_state(); source=current.registry.primary_id('A'); send(current,7)
        current.owners['B']=2; arrive(current); arrive(current,130)
        self.assertEqual(current.registry.primary_id('A'),source)

    def test_both_hostile_endpoints_keep_moving_identity_and_no_enemy_reinforcement(self):
        current=identified_state(); send(current); moving=current.orders[0]['army_id']
        current.owners.update(A=2,B=2); arrive(current)
        self.assertEqual(current.armies['B'],2)
        self.assertEqual(current.registry.records[moving].status,'moving')
        self.assertEqual(current.registry.records[moving].owner,1)
        self.assertEqual(current.orders[0]['status'],'blocked')

    def test_capture_retires_previous_owner_id_and_allocates_fresh_garrison(self):
        current=identified_state(); old=current.registry.primary_id('A')
        current.owners['A']=2; reconcile(current)
        self.assertEqual(current.registry.records[old].status,'disbanded')
        self.assertNotEqual(old,current.registry.primary_id('A'))
        self.assertEqual(current.registry.records[current.registry.primary_id('A')].owner,2)

    def test_elimination_and_recruitment_never_reuse_destroyed_ids(self):
        current=identified_state(); old=current.registry.primary_id('A')
        current.armies['A']=0; current.composition['A']=composition(); reconcile(current)
        current.armies['A']=1; current.composition['A']=composition(1); reconcile(current)
        self.assertNotEqual(old,current.registry.primary_id('A'))
        self.assertEqual(current.registry.records[old].status,'disbanded')

    def test_old_orders_migrate_once_without_changing_dates_or_troops(self):
        current=state(); send(current)
        before=copy.deepcopy(current.orders[0]); current.registry=ArmyRegistry(); reconcile(current)
        migrated=current.orders[0].copy(); army_id=migrated.pop('army_id')
        self.assertEqual(before,migrated)
        payload=current.registry.to_payload(); reconcile(current)
        self.assertEqual(current.orders[0]['army_id'],army_id)
        self.assertEqual(current.registry.to_payload(),payload)

    def test_duplicate_order_hints_cannot_share_one_army_id(self):
        current=identified_state(); send(current,1); send(current,2)
        current.orders[1]['army_id']=current.orders[0]['army_id']; reconcile(current)
        self.assertNotEqual(current.orders[0]['army_id'],current.orders[1]['army_id'])

    def test_pending_armies_remain_independent_when_garrison_changes_owner(self):
        current=identified_state(); send(current); moving=current.orders[0]['army_id']
        current.owners['A']=2; reconcile(current)
        self.assertEqual(current.orders[0]['army_id'],moving)
        self.assertEqual(current.registry.records[moving].owner,1)

    def test_missing_destination_retains_same_moving_identity(self):
        current=identified_state(); send(current); moving=current.orders[0]['army_id']
        del current.composition['B']; current.territories.pop('B'); current.owners.pop('B'); arrive(current)
        self.assertEqual(current.orders[0]['army_id'],moving)
        self.assertEqual(current.registry.records[moving].status,'moving')

    def test_rejected_dispatch_does_not_change_registry_or_counter(self):
        current=identified_state(); before=current.registry.to_payload()
        self.assertFalse(send(current,0)[0])
        self.assertEqual(current.registry.to_payload(),before)

    def test_roundtrip_during_transit_preserves_ids_names_lineage_and_counter(self):
        current=identified_state(); send(current)
        moving=current.orders[0]['army_id']; current.registry.records[moving].name='Travellers'
        cloned=copy.deepcopy(current)
        cloned.registry=ArmyRegistry.from_payload(json.loads(json.dumps(current.registry.to_payload())))
        cloned.orders=json.loads(json.dumps(current.orders))
        reconcile(cloned)
        self.assertEqual(current.registry.to_payload(),cloned.registry.to_payload())
        arrive(current); arrive(cloned)
        self.assertEqual(current.registry.to_payload(),cloned.registry.to_payload())
        self.assertEqual(current.armies,cloned.armies)
        self.assertEqual(cloned.registry.records[moving].name,'Travellers')

    def test_stale_saved_counter_is_advanced_beyond_existing_ids(self):
        current=identified_state(); payload=current.registry.to_payload(); payload['next_id']=1
        restored=ArmyRegistry.from_payload(payload)
        self.assertEqual(restored.next_id,3)

    def test_malformed_metadata_is_rejected_without_touching_active_registry(self):
        current=identified_state(); valid=current.registry.to_payload()
        invalid=[]
        for key,value in (('schema_version',5),('schema_version',True),('records',[]),('next_id',True)):
            payload=copy.deepcopy(valid); payload[key]=value; invalid.append(payload)
        for field,value in (('army_id','wrong'),('owner',True),('status','lost'),('composition',{'infantry':-1}),
                            ('parent_id','army-999999'),('parent_id','army-000002'),('merged_into','army-000002'),
                            ('composition',dict(infantry=1,cavalry=0,artillery=0,unknown=3))):
            payload=copy.deepcopy(valid); payload['records']['army-000001'][field]=value; invalid.append(payload)
        for payload in invalid:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError): ArmyRegistry.from_payload(payload)
        self.assertEqual(current.registry.to_payload(),valid)

    def test_merge_cycles_are_rejected(self):
        current=identified_state(); payload=current.registry.to_payload()
        for key,record in payload['records'].items():
            record.update(status='merged',composition=dict.fromkeys(UNITS,0),province=None,
                          merged_into='army-000002' if key=='army-000001' else 'army-000001')
        with self.assertRaises(ValueError): ArmyRegistry.from_payload(payload)

    def test_registry_counts_match_stationed_and_in_transit_totals(self):
        current=identified_state(); send(current,1); send(current,2)
        for turn in (104,105,115):
            arrive(current,turn); reconcile(current)
            active=[record for record in current.registry.records.values() if record.status in ('stationed','moving')]
            expected={unit:sum(c.get(unit,0) for c in current.composition.values())+
                sum(o['composition'].get(unit,0) for o in current.orders) for unit in UNITS}
            self.assertEqual({unit:sum(a.composition[unit] for a in active) for unit in UNITS},expected)


class MainIdentityAdapterTests(unittest.TestCase):
    def setUp(self):
        fixture=movement_tests.MovementAdapterTests(); fixture.setUp(); self.env=fixture.env

    def test_actual_normalization_keeps_identity_across_recruitment_and_losses(self):
        self.env['ensure_military_state'](); registry=self.env['ARMY_REGISTRY']
        army_id=registry.primary_id('A')
        self.env['armies']['A']+=2
        self.env['army_composition']['A']['infantry']+=2
        self.env['ensure_military_state']()
        self.assertEqual(registry.primary_id('A'),army_id)
        self.env['armies']['A']-=4
        self.env['ensure_military_state']()
        self.assertEqual(registry.primary_id('A'),army_id)
        self.assertEqual(sum(registry.records[army_id].composition.values()),5)

    def test_actual_dispatch_and_daily_arrival_link_and_resolve_ids(self):
        self.env['move_army_stack']('A','B',3)
        moving=self.env['pending_movement_orders'][0]['army_id']
        target=self.env['ARMY_REGISTRY'].primary_id('B')
        self.env['turn_number']=115; self.env['process_pending_movement_orders']()
        self.assertEqual(self.env['ARMY_REGISTRY'].resolve_id(moving),moving)
        self.assertIn(moving,self.env['ARMY_REGISTRY'].stationed['B'])
        self.assertEqual(self.env['ARMY_REGISTRY'].records[target].composition,composition(2))
        self.assertEqual(self.env['armies']['B'],5)

class ArmyIdentitySaveLoadTests(unittest.TestCase):
    """Execute actual save/load callbacks with dialogs/rendering replaced by stubs."""
    def setUp(self):
        import ast,random,re,tempfile
        from datetime import date
        from pathlib import Path
        from types import SimpleNamespace
        from core.game_state import GameState,LegacyStateAccess
        from core.province_changes import ProvinceChangeFeed,ChangeTrackedDict
        fixture=movement_tests.MovementAdapterTests(); fixture.setUp(); self.env=fixture.env
        temporary=tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.path=Path(temporary.name)/'identity.wcgame'
        self.errors=[]; self.pauses=[]
        class LogBox:
            def get(self,*args): return ''
            def configure(self,**options): pass
            def delete(self,*args): pass
            def insert(self,*args): pass
            def see(self,*args): pass
        rng=random.Random(23)
        self.env.update(json=json,re=re,date=date,Path=Path,root=object(),SAVE_FORMAT_VERSION=39,
            random=SimpleNamespace(Random=random.Random,getstate=rng.getstate,setstate=rng.setstate,choice=rng.choice),
            GameState=GameState,LegacyStateAccess=LegacyStateAccess,
            PROVINCE_CHANGE_FEED=ProvinceChangeFeed(),ChangeTrackedDict=ChangeTrackedDict,DEFAULT_MAP_ID='test',
            filedialog=SimpleNamespace(asksaveasfilename=lambda **options:str(self.path),
                                      askopenfilename=lambda **options:str(self.path)),
            messagebox=SimpleNamespace(showinfo=lambda *args,**kwargs:None,
                showerror=lambda *args,**kwargs:self.errors.append(args)),
            ACTIVE_AI_COUNT=1,COUNTRY_TAGS=[dict(tag='ONE')],PLAYER_COUNTRY_TAG='ONE',
            COLORS=['#858585','#ff0000','#00ff00'],DEFAULT_COLORS=['#858585','#ff0000','#00ff00'],
            AI_DIFFICULTY='Normal',AI_DIFFICULTY_SETTINGS={'Normal':{}},
            MAP_FILE=self.path.parent/'map.txt',STARTING_ARMIES_MIN=2,STARTING_ARMIES_MAX=4,
            MIN_REINFORCEMENTS=3,USE_CONTINENT_BONUSES=False,CONNECTIONS=[('A','B')],
            territory_controller=self.env['territory_owner'].copy(),territory_economy={},
            player_stability={},player_budgets={},PRIMARY_CULTURES={},PRIMARY_RELIGIONS={},rebellion_history=[],
            player_treasury={},player_resources={},player_trade_history={},TRADE_ROUTES=[],TRADE_ROUTE_ID=1,
            TRADE_BLOCKADES=set(),last_economy_report={},recruitment_queues={},selected=None,phase='attack',
            reinforcements=0,fortified_this_turn=False,game_over=False,last_global_event_turn=0,
            player_event_turns={},player_events_seen={},player_secret_objectives={},player_objective_completed={},
            event_history=[],combat_source=None,combat_target=None,last_attack_dice=1,log_box=LogBox(),
            turn_history=[],player_stats={},diplomacy_relations={},diplomacy_opinions={},diplomacy_treaties={},
            war_scores={},war_goals={},war_reparations={},player_technologies={},player_governments={},
            finance_history={},map_mode_var=None,BUDGET_DEFAULTS={},TRADE_BASE_PRICES={},
            technology_definitions={},government_definitions={'tribal_council':{}},STAT_KEYS=(),
            make_empty_player_stats=lambda:{},initialize_diplomacy=lambda:None,
            relation_key=lambda a,b:f'{min(a,b)}:{max(a,b)}',ensure_economy_state=lambda:None,
            _map_option=lambda name,default=True:default,_map_detail_level=lambda:'Standard',
            RECRUIT_QUEUE_MAX_ORDERS=10,RECRUIT_QUEUE_MAX_PER_ORDER=100,UNIT_RULES={},
            set_game_speed=self.pauses.append,secret_objective_definitions=[],
            START_YEAR=1401,END_YEAR=1800,START_DATE=date(1401,1,1),MONTHS_PER_YEAR=12,
            MAX_CAMPAIGN_TURN=150000)
        for name in ('refresh_history_view','refresh_statistics_view','update_ui','process_global_event',
                     'process_player_event','check_secret_objective','preload_map_caches','toggle_experimental_map',
                     'generate_territory_economy','_initialize_national_cultures','assign_secret_objectives'):
            self.env[name]=lambda *args,**kwargs:None
        self.env.update(MAP_OWNERS={'A':1,'B':1,'C':1},DEVELOPMENT_TYPES=('Agriculture',))
        from core.location_titles import LocationTitles
        from core.nation_systems import NationSystems
        records={p:dict(cores={},claims={},controller=dict(tag='Neutral',since_day=1)) for p in self.env['TERRITORIES']}
        self.env.update(LocationTitles=LocationTitles,NationSystems=NationSystems,
            LOCATION_TITLES=LocationTitles(records,{},{}),NATION_SYSTEMS=NationSystems(len(self.env['PLAYER_NAMES'])),
            COUNTRY_BY_INDEX=self.env.get('COUNTRY_BY_INDEX',{}))

        source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
        names={'national_manpower_limits','save_game','load_game','_tuplify','setup_game','build_game_state','refresh_game_state_bindings','_bind_province_change_feed'}
        names.add('_record_army_aggregate_change')
        nodes=[node for node in ast.parse(source).body if isinstance(node,ast.FunctionDef) and node.name in names]
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<actual save/load callbacks>','exec'),self.env)

    def test_actual_file_save_and_load_preserve_ids_names_lineage_and_transit(self):
        self.env['move_army_stack']('A','B',3)
        registry=self.env['ARMY_REGISTRY']; moving=self.env['pending_movement_orders'][0]['army_id']
        registry.records[moving].name='Marching Army'
        before=registry.to_payload(); orders=copy.deepcopy(self.env['pending_movement_orders'])
        self.env['save_game'](); self.assertFalse(self.errors)
        self.env['ARMY_REGISTRY']=ArmyRegistry(); self.env['pending_movement_orders']=[]
        self.env['load_game'](); self.assertFalse(self.errors)
        self.assertEqual(self.env['ARMY_REGISTRY'].to_payload(),before)
        self.assertEqual(self.env['pending_movement_orders'],orders)
        self.assertIs(self.env['GAME_STATE'].army_registry,self.env['ARMY_REGISTRY'])
        self.assertIs(self.env['LEGACY_STATE'].army_registry,self.env['ARMY_REGISTRY'])
        self.assertEqual(self.pauses,['Paused'])
        self.env['turn_number']=115; self.env['process_pending_movement_orders']()
        self.assertEqual(self.env['ARMY_REGISTRY'].records[moving].status,'stationed')
        self.assertFalse(self.env['pending_movement_orders'])

    def test_selected_moving_army_roundtrips_and_arrives_without_identity_loss(self):
        self.env['move_army_stack']('A','B',3)
        key=self.env['pending_movement_orders'][0]['army_id']
        self.env['ARMY_SELECTION'].ids=[key]
        self.env['save_game']();self.env['ARMY_SELECTION'].clear();self.env['load_game']()
        self.assertFalse(self.errors);self.assertEqual(self.env['ARMY_SELECTION'].ids,[key])
        self.env['turn_number']=115;self.env['process_pending_movement_orders']()
        self.env['ARMY_SELECTION'].reconcile(self.env['ARMY_REGISTRY'],1)
        self.assertEqual(self.env['ARMY_SELECTION'].ids,[key])
        self.assertEqual(self.env['ARMY_REGISTRY'].records[key].status,'stationed')



    def test_invalid_identity_extension_is_rejected_before_live_state_is_replaced(self):
        self.env['ensure_military_state'](); self.env['save_game']()
        before=self.env['ARMY_REGISTRY']; armies=self.env['armies']
        saved=json.loads(self.path.read_text()); saved['army_registry']['schema_version']=99
        self.path.write_text(json.dumps(saved)); self.env['load_game']()
        self.assertEqual(len(self.errors),1)
        self.assertIs(self.env['ARMY_REGISTRY'],before)
        self.assertIs(self.env['armies'],armies)

    def test_engaged_field_battle_roundtrip_keeps_status_units_and_army_ids(self):
        self.env['territory_owner']['B']=2;self.env['territory_controller']['B']=2
        self.env['at_war']=lambda a,b:a!=b
        self.env['_resolve_field_arrival']=lambda attack,defenders,target,owner:(attack,defenders)
        self.env['ensure_military_state']();key=self.env['ARMY_REGISTRY'].primary_id('A')
        self.env['move_army_by_id'](key,'B')
        self.env['turn_number']=115;self.env['process_pending_movement_orders']()
        self.assertEqual(self.env['pending_movement_orders'][0]['status'],'engaged')
        orders=copy.deepcopy(self.env['pending_movement_orders']);records=self.env['ARMY_REGISTRY'].to_payload()
        self.env['save_game']();self.env['load_game']();self.assertFalse(self.errors)
        self.assertEqual(self.env['pending_movement_orders'],orders)
        self.assertEqual(self.env['ARMY_REGISTRY'].to_payload(),records)
        self.assertEqual(self.env['territory_controller']['B'],2)

    def test_visiting_and_occupation_armies_roundtrip_without_host_contamination(self):
        self.env['territory_owner']['B']=2;self.env['territory_controller']['B']=2
        self.env['ensure_military_state']()
        registry=self.env['ARMY_REGISTRY']
        key=registry.primary_id('A')
        registry.depart('A','B',1,registry.records[key].composition.copy(),True,army_id=key)
        registry.land(key,'B',2,merge=False,visiting=True)
        registry.project(self.env['TERRITORIES'],self.env['armies'],self.env['army_composition'],self.env['territory_controller'])
        before=registry.to_payload();self.env['ARMY_SELECTION'].ids=[key]
        self.env['save_game']();self.env['load_game']();self.assertFalse(self.errors)
        self.assertEqual(self.env['ARMY_REGISTRY'].to_payload(),before)
        self.assertEqual(self.env['armies']['B'],2)
        self.assertEqual(self.env['ARMY_SELECTION'].ids,[key])
        self.env['territory_controller']['B']=1
        host=self.env['ARMY_REGISTRY'].primary_id('B')
        for record in self.env['ARMY_REGISTRY'].records.values():
            if record.province=='B' and record.owner==2:record.composition=composition()
        self.env['armies']['B']=0;self.env['army_composition']['B']=composition()
        self.env['ensure_military_state']()
        self.assertEqual(self.env['ARMY_REGISTRY'].records[key].status,'stationed')
        self.env['save_game']();self.env['load_game']();self.assertFalse(self.errors)
        self.assertEqual(self.env['ARMY_REGISTRY'].records[key].owner,1)
        self.assertEqual(self.env['territory_owner']['B'],2)

    def test_actual_new_game_resets_registry_and_does_not_carry_old_orders(self):
        self.env['move_army_stack']('A','B',3); before=self.env['ARMY_REGISTRY']
        self.env['setup_game']()
        self.assertIsNot(before,self.env['ARMY_REGISTRY'])
        self.assertEqual(self.env['ARMY_REGISTRY'].next_id,1)
        self.assertFalse(self.env['ARMY_REGISTRY'].records)
        self.assertFalse(self.env['pending_movement_orders'])
        self.assertEqual(self.env['armies'],{'A':0,'B':0,'C':0})
        self.assertIs(self.env['GAME_STATE'].army_registry,self.env['ARMY_REGISTRY'])
