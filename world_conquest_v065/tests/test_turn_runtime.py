"""Current cooperative day execution and incremental army compatibility views."""
import unittest,ast
from pathlib import Path
from core.turn_stepper import TurnStepper
from core.army_identity import ArmyRegistry
from core.army_projection import CompositionView
from core.province_changes import ProvinceChangeFeed,ChangeTrackedDict

class TurnRuntimeTests(unittest.TestCase):
    def test_runner_yields_and_finishes_once_in_order(self):
        work=[];queue=[];done=[]
        def steps():
            for i in range(13):work.append(i);yield i
        runner=TurnStepper(steps(),lambda delay,cb:queue.append((delay,cb)),lambda:done.append(True),self.fail,max_steps=4)
        runner.start();self.assertEqual(work,list(range(4)));self.assertFalse(done)
        while queue:
            delay,cb=queue.pop(0);self.assertEqual(delay,1);cb()
        self.assertEqual(work,list(range(13)));self.assertEqual(done,[True]);self.assertFalse(runner.active)
    def test_shutdown_invalidates_queued_work(self):
        queue=[];done=[]
        runner=TurnStepper(iter(range(20)),lambda d,cb:queue.append(cb),lambda:done.append(True),self.fail,max_steps=4)
        runner.start();runner.close();queue.pop()();self.assertFalse(done)
    def test_failure_does_not_continue_or_commit(self):
        queue=[];errors=[];done=[]
        def steps():yield 1;raise ValueError('bad state')
        runner=TurnStepper(steps(),lambda d,cb:queue.append(cb),lambda:done.append(True),errors.append)
        runner.start();self.assertEqual(len(errors),1);self.assertFalse(done);self.assertFalse(queue)
    def test_budget_yields_after_expensive_phase(self):
        clock=[0.];queue=[]
        def steps():
            for i in range(3):clock[0]+=.020;yield i
        runner=TurnStepper(steps(),lambda d,cb:queue.append(cb),lambda:None,self.fail,clock=lambda:clock[0])
        runner.start();self.assertEqual(runner.last_stage,0);self.assertEqual(len(queue),1)
        self.assertAlmostEqual(runner.max_slice_ms,20.)
    def fixture(self):
        r=ArmyRegistry();feed=ProvinceChangeFeed();territories=ChangeTrackedDict({'A':1,'B':1,'C':1},feed,'map')
        def dirty(p,field=None):r._legacy_dirty.add(p)
        owners=ChangeTrackedDict({'A':0,'B':0,'C':0},feed,'owner');armies=ChangeTrackedDict({'A':2,'B':0,'C':0},feed,'army')
        counts=CompositionView({p:dict(infantry=armies[p],cavalry=0,artillery=0) for p in territories},dirty)
        feed.listeners.append(dirty)
        r.reconcile(territories,owners,counts,[],0,armies)
        r.bind_journal(territories,owners,armies,counts);r.reconcile(territories,owners,counts,[],0,armies)
        return r,territories,owners,armies,counts
    def test_unchanged_journal_skips_legacy_deltas_and_keeps_views(self):
        r,t,o,a,c=self.fixture();before=c['C'];calls=[];original=r._legacy_delta
        r._legacy_delta=lambda *args:(calls.append(args),original(*args))[-1]
        r.reconcile(t,o,c,[],0,a)
        self.assertFalse(calls);self.assertIs(c['C'],before)
    def test_nested_legacy_writes_keep_id_and_update_only_touched_province(self):
        r,t,o,a,c=self.fixture();key=r.primary_id('A');untouched=c['C']
        c['A']['infantry']+=1;a['A']+=1;r.reconcile(t,o,c,[],0,a)
        self.assertEqual(r.primary_id('A'),key);self.assertEqual(r.records[key].composition['infantry'],3)
        self.assertEqual(len([x for x in r.records[key].regiments if x['men']>0]),3)
        self.assertIs(c['C'],untouched)
    def test_entity_departure_clears_source_without_rewriting_empty_map(self):
        r,t,o,a,c=self.fixture();key=r.primary_id('A');untouched=c['C']
        r.depart('A','B',0,dict(infantry=2,cavalry=0,artillery=0),True,key)
        r.project(t,a,c,o);self.assertEqual(a['A'],0);self.assertIs(c['C'],untouched)
    def test_deleted_empty_compatibility_view_is_repaired_locally(self):
        r,t,o,a,c=self.fixture();del c['C'];r.reconcile(t,o,c,[],0,a)
        self.assertEqual(c['C'],dict(infantry=0,cavalry=0,artillery=0))
    def test_nested_mutator_methods_are_journaled(self):
        changes=[];c=CompositionView({'A':{'infantry':2}},changes.append)
        c['A'].update(infantry=3);c['A'].setdefault('cavalry',0);c['A'].pop('cavalry');c['A'].clear()
        self.assertEqual(changes,['A']*4)
    def test_automatic_callback_delegates_and_rejects_stale_jobs(self):
        source=Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py'
        function=next(n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='_automatic_turn_callback')
        from types import SimpleNamespace
        calls=[];e=dict(_auto_turn_generation=3,_game_speed_name='Uncapped',game_over=False,phase='attack',request_end_turn=lambda **k:calls.append(k),
                        TURN_RESOLUTION_ACTIVE=False,PLAYER_COMMANDS=SimpleNamespace(draining=False),SIMULATION_CLOCK=SimpleNamespace(fraction=1.))
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),e)
        e['_automatic_turn_callback'](2);self.assertFalse(calls)
        e['_automatic_turn_callback'](3);self.assertEqual(calls,[dict(automatic=True,generation=3)])

if __name__=='__main__':unittest.main()
