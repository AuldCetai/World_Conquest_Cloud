"""Independent v209 oracles for market invalidation, batching and resumable work."""
import copy
import json
import random
import sys
import unittest
import zipfile
from pathlib import Path
from core.due_queue import DueQueue
from core.market_inputs import MarketInputs
from core.market_topology import refresh
from core.regional_markets import MarketSystem
from core.goods_market import PRICES
from core.nation_systems import NationSystems
ROOT=Path(__file__).resolve().parents[1]

def reference(filename,name):
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v209.zip') as archive:
        source=archive.read('World_Conquest_v209/core/'+filename+'.py')
    namespace={'__name__':filename+'_reference','__file__':str(ROOT/'core'/(filename+'.py'))}
    exec(compile(source,'<v209 '+filename+'>','exec'),namespace)
    return namespace[name]

class EngineSpeedTests(unittest.TestCase):
    def fixture(self,cls=MarketSystem,historical=True):
        system=cls();t={str(i):(i,0,'Land') for i in range(16)}
        n={str(i):[str(j) for j in (i-1,i+1) if 0<=j<16] for i in range(16)}
        o={p:int(p)//8 for p in t};c=dict(o)
        e=MarketInputs({p:dict(buildings=[],development={'Infrastructure':0}) for p in t})
        a={str(i):dict.fromkeys(PRICES,40) for i in range(2)}
        if historical:system.centre_definitions=[dict(id='west',province='0',name='West'),dict(id='east',province='15',name='East')]
        return system,[t,n,o,c,e,{0:'0',1:'15'},a,set(),set()]

    def test_market_refresh_matches_forced_reference_through_live_changes(self):
        for historical in (False,True):
            system,args=self.fixture(historical=historical);old=reference('regional_markets','MarketSystem')()
            old.centre_definitions=copy.deepcopy(system.centre_definitions)
            for step in range(15):
                if step==1:args[4]['0']['buildings'].append('Market')
                if step==2:args[4]['0']['development']['Infrastructure']=4
                if step==3:args[3]['2']=1
                if step==4:args[2]['3']=args[3]['3']=1
                if step==5:system.preferred={'0':['1']};args[4]['1']['buildings']=['Market']
                if step==6:args[4]['0']['buildings'].clear()
                if step==7:system.assignment_overrides={'4':'east'}
                if step==8:args[7].add('5')
                if step==9:args[8].add('6')
                if step==10:args[6]['0']['food']-=11
                if step==11:system.centre_definitions=None
                if step==12:args[5][0]='1'
                if step==13:args[1]['8']=[];args[1]['9']=[]
                old.centre_definitions=copy.deepcopy(system.centre_definitions)
                old.assignment_overrides=dict(system.assignment_overrides);old.preferred=copy.deepcopy(system.preferred)
                old._catchment_key=None
                old.rebuild(*copy.deepcopy(args));list(refresh(system,*args))
                self.assertEqual(system.to_payload(),old.to_payload(),(historical,step))
                self.assertEqual(system.assignment,old.assignment)
                for m in (system,old):
                    for market in m.markets.values():market.update(month=123,used=3)

    def test_unchanged_days_keep_items_and_only_capacity_edits_update_capacity(self):
        system,args=self.fixture();list(refresh(system,*args));ledger=system.markets;assign=system.assignment
        for _ in range(5):list(refresh(system,*args))
        self.assertIs(system.markets,ledger);self.assertIs(system.assignment,assign)
        args[4]['0']['development']['Infrastructure']=2;list(refresh(system,*args))
        self.assertIs(system.markets,ledger);self.assertEqual(system.markets[system.assignment['0']]['capacity'],30)
        args[4]['1']['buildings'].append('Market');list(refresh(system,*args))
        self.assertEqual(system.markets[system.assignment['0']]['capacity'],40)

    def test_capacity_publication_keeps_existing_day_and_explicit_action_boundaries(self):
        system,args=self.fixture();list(refresh(system,*args,capacity_epoch=(1,0)))
        key=system.assignment['0'];args[4]['1']['buildings'].append('Market')
        list(refresh(system,*args,capacity_epoch=(1,0)));self.assertEqual(system.markets[key]['capacity'],20)
        list(refresh(system,*args,capacity_epoch=(2,0)));self.assertEqual(system.markets[key]['capacity'],30)
        args[4]['0']['development']['Infrastructure']=2
        list(refresh(system,*args,capacity_epoch=(2,1)));self.assertEqual(system.markets[key]['capacity'],40)

    def test_graph_journal_tracks_in_place_connections_and_retains_plain_payload(self):
        from core.market_inputs import MapInputs
        graph=MapInputs({'A':['B'],'B':['A']});revision=graph.mutation_revision
        graph['A'].append('C');self.assertGreater(graph.mutation_revision,revision)
        revision=graph.mutation_revision;graph.update(B=['C'])
        self.assertGreater(graph.mutation_revision,revision)
        revision=graph.mutation_revision;graph['A'][:]=['B']
        self.assertGreater(graph.mutation_revision,revision)
        self.assertEqual(copy.deepcopy(graph),{'A':['B'],'B':['C']})
        self.assertIs(type(copy.deepcopy(graph)['A']),list)

    def test_nested_journal_observes_mutators_and_deepcopy_is_plain(self):
        e=MarketInputs({'A':dict(buildings=[],development={'Infrastructure':0})});r=e['A'];revision=e.revision
        r['unrest']=25;r['development']['Commerce']=8;r['buildings'].append('Farm')
        self.assertEqual(e.revision,revision)
        for mutation in (lambda:r['buildings'].extend(['Market']),lambda:r['buildings'].remove('Market'),
            lambda:r['buildings'].__setitem__(slice(None),['Market']),lambda:r['buildings'].__imul__(0),
            lambda:r['development'].update(Infrastructure=3),lambda:r['development'].pop('Infrastructure'),
            lambda:r.update(buildings=['Market']),lambda:r.pop('buildings'),
            lambda:e.update(A={'development':{'Infrastructure':7},'buildings':[]}),lambda:e.pop('A')):
            before=e.revision;mutation();self.assertGreater(e.revision,before)
        e=MarketInputs({'A':dict(buildings=['Market'],development={'Infrastructure':4})});plain=copy.deepcopy(e)
        self.assertIs(type(plain),dict);self.assertIs(type(plain['A']),dict)
        self.assertIs(type(plain['A']['buildings']),list);self.assertEqual(json.loads(json.dumps(e)),plain)
        plain['A']['buildings'].clear();self.assertEqual(e['A']['buildings'],['Market'])

    def test_rebuild_is_not_published_until_completion_and_cancel_keeps_ledger(self):
        system,args=self.fixture();system.rebuild(*args);before=system.to_payload();ledger=system.markets
        args[2]['3']=args[3]['3']=1
        steps=system.rebuild_steps(*args);next(steps);self.assertEqual(system.to_payload(),before)
        steps.close();self.assertIs(system.markets,ledger);self.assertEqual(system.to_payload(),before)
        stages=list(system.rebuild_steps(*args));self.assertTrue(stages);self.assertIsNot(system.markets,ledger)

    def test_offer_batch_matches_sequential_posting_with_invalid_and_duplicate_orders(self):
        a,args=self.fixture();b,other=self.fixture();a.rebuild(*args);b.rebuild(*other)
        key=a.primary(0);otherkey=a.primary(1)
        for m in (a,b):
            m.post_offer(otherkey,'food',35,2,1,1);m.markets[otherkey]['stock']['food']=7
        orders=[(key,'food',5,2,0,2),(key,'food',8,2,0,2),(key,'bad',1,1,0,2),
                ('missing','food',1,1,0,2),(key,'iron',2,1,0,2)]
        expected=[a.post_offer(*o) for o in orders];actual=b.post_batch(orders)
        self.assertEqual(actual,expected);self.assertEqual(a.to_payload(),b.to_payload())

    def test_due_queue_retries_retimes_cancels_and_preserves_simultaneous_order(self):
        queue=DueQueue();jobs=[dict(arrival_turn=d,id=i) for i,d in enumerate((9,3,3,20))]
        self.assertEqual(queue.ready(jobs,3),jobs[1:3]);self.assertEqual(queue.ready(jobs,4),jobs[1:3])
        self.assertEqual(queue.rebuilds,1);jobs[1]['arrival_turn']=30
        self.assertEqual(queue.ready(jobs,9),[jobs[0],jobs[2]])
        jobs.pop(2);self.assertEqual(queue.ready(jobs,10),[jobs[0]])
        self.assertEqual(queue.ready(jobs,1),[])
        jobs.clear();self.assertEqual(queue.ready(jobs,100),[]);self.assertFalse(queue.heap);self.assertFalse(queue.due)

    def test_ai_decision_memo_and_empty_ally_fast_path_match_v209(self):
        from test_war_declarations import WarDeclarationTests
        Reference=reference('war_runtime','WarDiplomacy')
        for seed in range(12):
            e,current,relations,_,_=WarDeclarationTests().fixture();rng=random.Random(seed)
            e['armies']={p:rng.randrange(1,100) for p in e['territory_owner']}
            for a in range(8):
                for b in range(a+1,9):relations[a,b]=rng.choice(['neutral']*6+['alliance','war'])
            self.assertEqual(current.ai_choice(0,set(range(1,9))),Reference(e).ai_choice(0,set(range(1,9))))

    def test_indexed_combat_and_arrival_deadlines_match_v209(self):
        from test_campaign_combat import CampaignCombatTests
        from core.campaign_combat import CampaignCombat
        fixture=CampaignCombatTests();self.addCleanup(fixture.doCleanups)
        pairs=[]
        for cls in (reference('campaign_combat','CampaignCombat'),CampaignCombat):
            env,state,key,_=fixture.fixture(attack=10,defense=12);state.campaign=cls()
            fixture.dispatch(state,key);pairs.append((env,state))
        for turn in range(2,17):
            results=[fixture.day(state,turn) for _,state in pairs]
            self.assertEqual(results[0],results[1])
            first,second=[s for _,s in pairs]
            self.assertEqual(first.campaign.to_payload(),second.campaign.to_payload())
            self.assertEqual(first.registry.to_payload(),second.registry.to_payload())
            self.assertEqual(first.orders,second.orders);self.assertEqual(first.hosts,second.hosts)

    def test_resumable_unrest_and_projects_match_v209_every_day(self):
        from core.location_titles import LocationTitles
        cls=reference('nation_systems','NationSystems');systems=[cls(3),NationSystems(3)]
        owners={str(i):i%3 for i in range(180)};controllers=dict(owners)
        economies=[{p:dict(resource='food',unrest=int(p)%80,buildings=[],development={}) for p in owners} for _ in systems]
        titles=[LocationTitles({p:dict(cores={},claims={},controller=dict(tag='T',since_day=1)) for p in owners},{},{}) for _ in systems]
        for system,title in zip(systems,titles):system.project('core',0,'0',1,owners,controllers,title,'TAG0',{'0':1000})
        for day in range(2,12):
            controllers['0']=1 if day in (3,4) else 0
            results=[]
            for i,system in enumerate(systems):
                args=(day,owners,controllers,economies[i],titles[i],lambda o:f'TAG{o}',{},dict.fromkeys(('0','1','2'),75),{},{})
                if i==0:results.append(system.advance(*args))
                else:
                    steps=system.advance_steps(*args);count=0
                    while True:
                        try:next(steps);count+=1
                        except StopIteration as done:results.append(done.value);break
                    self.assertGreaterEqual(count,3)
            self.assertEqual(results[0],results[1]);self.assertEqual(economies[0],economies[1])
            self.assertEqual(systems[0].to_payload(),systems[1].to_payload());self.assertEqual(titles[0].records,titles[1].records)

    def test_cooperative_stages_yield_before_later_nations_or_planning(self):
        from core.realtime import iter_simulation_day
        day=[1];calls=[]
        def advance():day[0]+=1;calls.append('date');yield 'date_slice'
        def maintenance(owner):
            calls.append(('first',owner));yield 'first'
            calls.append(('second',owner));yield 'second'
        ops=dict(game_over=lambda:False,day=lambda:day[0],last_day=lambda:10,finish_campaign=lambda:None,
            advance_date_steps=advance,nations=lambda:[0,1],alive=lambda p:True,player=lambda:0,
            maintenance_steps=maintenance,plan=lambda p:calls.append(('plan',p)),movement_and_combat=lambda:None,
            events=lambda:None,check_victory=lambda:None,present=lambda:None)
        steps=iter_simulation_day(ops);self.assertEqual(next(steps),'date_slice');self.assertEqual(calls,['date'])
        next(steps);self.assertEqual(calls[-1],('first',0));list(steps)
        self.assertLess(calls.index(('second',1)),calls.index(('plan',1)))

if __name__=='__main__':unittest.main()
