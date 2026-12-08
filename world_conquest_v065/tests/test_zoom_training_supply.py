"""Six-level cache coherence and daily military timing regression contracts."""
import json,unittest
from datetime import date
from PIL import Image,ImageChops
from core.military_logistics import UNITS,training_day,consume_food,monthly_maintenance,daily_food
from core.zoom_bitmaps import ZoomBitmaps,SCALES,build,encode
from core.campaign_attrition import CampaignAttrition
import test_campaign_combat as combat_tests
from army_ui_fixture import army_ui_fixture

class ZoomCacheTests(unittest.TestCase):
    def spec(self):return dict(mask=Image.new('L',(8,8),255),bounds=(0,0,8,8),colors=('#f00',None),rings=None,relief=None)
    def test_all_six_levels_warm_without_tk_and_match_uncached_pixels(self):
        cache=ZoomBitmaps();spec=self.spec();cache.register('map','A',1,spec)
        while cache.warm_one():pass
        self.assertEqual(len(cache.entries),6)
        for zoom in SCALES:
            actual=cache.pixels('map','A',1,zoom,spec);expected=build(spec,zoom)
            self.assertEqual(actual[0],expected[0]);self.assertEqual(actual[1].tobytes(),expected[1].tobytes())
        self.assertEqual(cache.hits,6)
    def test_owner_change_invalidates_every_zoom_and_rejects_late_worker(self):
        cache=ZoomBitmaps();spec=self.spec();cache.register('map','A',1,spec)
        while cache.warm_one():pass
        stale=encode(build(spec,3));new=dict(spec,colors=('#00f',None));cache.register('map','A',2,new)
        self.assertFalse(cache.entries);self.assertEqual(len(cache.pending),6)
        self.assertFalse(cache.publish(('map','A',3,1),stale))
        while cache.warm_one():pass
        self.assertTrue(all(key[3]==2 for key in cache.entries))
    def test_context_and_memory_budget_are_enforced(self):
        cache=ZoomBitmaps(limit=100);spec=self.spec();cache.register('map','A',1,spec)
        while cache.warm_one():pass
        self.assertLessEqual(cache.bytes,100)
        cache.register('other','A',1,spec);self.assertFalse(cache.valid(('map','A',3,1)))
    def test_dirty_province_keeps_other_province_caches_and_prunes_ti(self):
        cache=ZoomBitmaps();spec=self.spec()
        cache.register('map','A',1,spec);cache.register('map','B',1,spec)
        while cache.warm_one():pass
        cache.register('map','A',2,dict(spec,colors=('#00f',None)))
        self.assertEqual(len([key for key in cache.entries if key[1]=='B']),6)
        cache.prune({'A'});self.assertFalse(any(key[1]=='B' for key in cache.entries))
    def test_fog_preload_is_cpu_only_and_reuses_exact_pixels(self):
        from core.fog_chunks import FogChunks
        from test_province_refresh import FakeCanvas
        geometry={'A':[[(0,0),(32,0),(32,32),(0,32)]]};warm=FogChunks(size=16)
        warm.warm_scale(geometry,{'A'},set(),3)
        self.assertFalse(warm.entries);self.assertEqual(warm.uploads,0)
        warm.refresh(FakeCanvas(),geometry,{'A'},set(),3,(0,0),photo_factory=lambda image:image.copy())
        cold=FogChunks(size=16);cold.refresh(FakeCanvas(),geometry,{'A'},set(),3,(0,0),photo_factory=lambda image:image.copy())
        self.assertGreater(warm.bitmap_hits,0)
        for key in cold.entries:self.assertEqual(cold.entries[key][2].tobytes(),warm.entries[key][2].tobytes())
    def test_repeated_registration_does_not_queue_unchanged_work(self):
        cache=ZoomBitmaps();spec=self.spec();cache.register('map','A',1,spec)
        while cache.warm_one():pass
        cache.register('map','A',1,spec);self.assertFalse(cache.pending)

class MilitaryTimingTests(unittest.TestCase):
    def test_each_unit_duration_and_same_day_idempotency(self):
        for unit,days in [('infantry',10),('cavalry',60),('artillery',120)]:
            self.assertEqual(UNITS[unit]['training_days'],days);order={'queued_turn':1}
            self.assertFalse(training_day(order,1,days))
            for turn in range(2,days+1):self.assertFalse(training_day(order,turn,days))
            restored=json.loads(json.dumps(order));self.assertTrue(training_day(restored,days+1,days))
            self.assertFalse(training_day(restored,days+1,days))
    def test_daily_fractional_food_is_conserved_without_free_rounding(self):
        stock={'food':10};carry=0.
        for _ in range(10):carry,_=consume_food(stock,.3,carry)
        self.assertEqual(stock['food'],7);self.assertAlmostEqual(carry,0.)
    def test_maintenance_and_food_scale_with_personnel_and_type(self):
        troops=[dict(unit='infantry',men=200),dict(unit='cavalry',men=200),dict(unit='artillery',men=200)]
        self.assertEqual(monthly_maintenance(troops),10);self.assertAlmostEqual(daily_food(troops),.6)
    def test_home_armies_ignore_starvation_overstacking_and_winter_but_eat(self):
        env,tmp,_=army_ui_fixture();self.addCleanup(tmp.cleanup);state=env['_movement_state']();engine=CampaignAttrition()
        before=state.registry.to_payload();stock={'1':{'food':1}}
        for day in range(1,5):self.assertEqual(engine.apply(state,day,date(1401,1,day),{1:None},stock,lambda p:0,lambda p:{'movement_cost':3}),{})
        self.assertEqual(state.registry.to_payload(),before);self.assertEqual(stock['1']['food'],0)
        restored=CampaignAttrition.from_payload(engine.to_payload(),state.territories,state.registry)
        self.assertEqual(restored.food_carries,engine.food_carries)

class OccupationTimingTests(unittest.TestCase):
    fixture=combat_tests.CampaignCombatTests.fixture
    dispatch=combat_tests.CampaignCombatTests.dispatch
    day=combat_tests.CampaignCombatTests.day
    def test_unfortified_occupation_requires_three_daily_dusks_and_persists(self):
        _,state,key,_=self.fixture(3,0);self.dispatch(state,key)
        self.day(state,11);self.assertEqual(state.controllers['B'],2)
        self.day(state,11);self.assertEqual(state.campaign.sieges['B']['elapsed_days'],1)
        self.day(state,12);self.assertEqual(state.controllers['B'],2)
        state.campaign=type(state.campaign).from_payload(state.campaign.to_payload(),state.registry,state.territories)
        self.day(state,13);self.assertEqual(state.controllers['B'],1);self.assertEqual(state.owners['B'],2)
