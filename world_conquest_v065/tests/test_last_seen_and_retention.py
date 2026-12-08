"""Last-seen map ownership and persistent explored borders/locations."""
import ast,json,tempfile,unittest
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace as NS
from core.intelligence import Intelligence
from core.camera_frame import ProvinceRetention,dirty_location_provinces
from core.country_borders import CountryBorderLayer
from core.raster_chunks import BackgroundChunks
from core.geometry_display import GeometryBorderSource
from core.province_raster_tiles import draw_tiles
from core.province_canvas_items import ProvinceCanvasItems
from test_camera_frame import Canvas
from test_province_visual_state import sample
ROOT=Path(__file__).resolve().parents[1]
class OwnershipMemoryTests(unittest.TestCase):
 def fixture(self):
  state=Intelligence();state.known=set('AB');state.visible={'A'};state.initialized=True;owners={'A':1,'B':2,'TI':3};controllers=dict(owners);state.observe_ownership(owners,controllers);return state,owners,controllers
 def test_hidden_owner_and_controller_stay_last_seen_until_revealed(self):
  state,owners,controllers=self.fixture();owners['B']=3;controllers['B']=4
  self.assertEqual(state.observe_ownership(owners,controllers),set());self.assertEqual(state.displayed_owner('B',owners),2);self.assertEqual(state.displayed_controller('B',controllers,owners),2)
  state.visible.add('B');self.assertEqual(state.observe_ownership(owners,controllers),{'B'});self.assertEqual(state.displayed_owner('B',owners),3);self.assertEqual(state.seen_controllers['B'],4);self.assertNotIn('TI',state.seen_owners)
 def test_visible_change_and_loss_of_sight_preserve_latest_observation(self):
  s,o,c=self.fixture();o['A']=4;c['A']=3;s.observe_ownership(o,c);s.visible.clear();o['A']=2;c['A']=2;s.observe_ownership(o,c);self.assertEqual((s.seen_owners['A'],s.seen_controllers['A']),(4,3))
 def test_save_reload_does_not_reveal_hidden_changes(self):
  s,o,c=self.fixture();o['B']=4;payload=json.loads(json.dumps(s.to_payload()));restored=Intelligence.from_payload(payload,{'A':None,'B':None},owner_count=5);restored.observe_ownership(o,c);self.assertEqual(restored.seen_owners['B'],2)
 def test_malformed_or_out_of_range_observations_rejected(self):
  s,_,_=self.fixture()
  for values in ({'TI':1},{'A':True},{'A':-1},{'A':5},[]):
   p=s.to_payload();p['seen_owners']=values
   with self.assertRaises(ValueError):Intelligence.from_payload(p,{'A':None,'B':None},owner_count=5)
 def test_real_map_color_uses_observed_owner_but_model_keeps_truth(self):
  s,o,c=self.fixture();o['B']=3;c['B']=3
  tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'));names={'map_observed_owner','map_observed_controller','_province_raster_colors'}
  env=dict(INTELLIGENCE=s,territory_owner=o,territory_controller=c,PLAYER_NAMES=['Neutral','One','Two','Three'],COLORS=['#000000','#111111','#222222','#333333'],_boost_hex_saturation=lambda color,factor:color,territory_map_color=lambda p,m:'#ffffff',TERRITORIES={p:(0,0,'Africa') for p in o})
  exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'<actual observed colors>','exec'),env)
  self.assertEqual(env['_province_raster_colors']('B','Political'),('#222222',None));self.assertEqual(o['B'],3);s.visible.add('B');s.observe_ownership(o,c);self.assertEqual(env['_province_raster_colors']('B','Political'),('#333333',None))
class RetainedMapTests(unittest.TestCase):
 def test_app_country_border_adapter_never_double_translates_camera_items(self):
  from renderer_fixture import renderer_fixture
  canvas=Canvas();env,tmp=renderer_fixture(canvas);self.addCleanup(tmp.cleanup)
  with __import__('unittest.mock',fromlist=['patch']).patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()):env['_draw_map_impl']()
  calls=[];env['COUNTRY_BORDER_LAYER']=NS(refresh=lambda *a,**kw:calls.append(kw));env['_CAMERA_SCENE']=None
  env['_refresh_country_borders']();self.assertTrue(calls[-1]['translated']);self.assertIsNone(calls[-1]['view'])
 def test_offscreen_location_ids_and_borders_bypass_replay(self):
  canvas=Canvas();fill=canvas.create_image(0,0,tags=('province_raster',));marker=canvas.create_polygon(0,0,2,0,1,2,tags=('territory',));border=canvas.create_image(0,0,tags=('province_raster_borders',));national=canvas.create_line(0,0,10,10,tags=('country_border',));cap=canvas.create_text(0,0,tags=('capital_province_A',))
  scene=ProvinceRetention(canvas,{'A':{'fill':[fill],'marker':[marker]}},{'A':((0,0),'fill','occ')},['A'],lambda p:(-100,-100),(0,0,10,10),(50,50,60,60),tile_bounds={'A':(-100,-100,-50,-50)},retain_all_fills=True,retain_locations=True)
  self.assertTrue({fill,marker,border,national,cap}<=scene.ids);self.assertEqual(scene.locations,{'A'});self.assertFalse(scene.provinces)
  registry=ProvinceCanvasItems();draw_tiles(canvas,registry,scene.tiles,[((0,0),'border')],retained=scene);self.assertEqual(set(canvas.find_all()),scene.ids)
 def test_army_dirt_retains_location_but_label_or_color_changes_do_not(self):
  before=sample();after=replace(before,army_anchor=(20,30),army_count=9)
  self.assertEqual(dirty_location_provinces({'A'},{'A':before},{'A':after}),set())
  for changed in (replace(before,label='new'),replace(before,marker_color='#fff')):self.assertEqual(dirty_location_provinces({'A'},{'A':before},{'A':changed}),{'A'})
 def test_national_border_pan_preserves_ids_and_known_filter(self):
  c=Canvas();g={'A':[[[0,0],[10,0],[10,10],[0,10]]],'B':[[[10,0],[20,0],[20,10],[10,10]]]};t={p:(0,0,'Land') for p in g};layer=CountryBorderLayer();owners={'A':1,'B':2}
  layer.refresh(c,g,t,owners,1,(0,0),explored={'A','B'});ids=tuple(c.find_all());layer.refresh(c,g,t,owners,1,(20,30),explored={'A','B'});self.assertEqual(tuple(c.find_all()),ids)
  self.assertTrue(all(('move',item) in c.calls for item in ids));self.assertEqual(layer.pan,(20,30))
  layer.refresh(c,g,t,owners,1,(20,30),explored={'A'});self.assertFalse(c.find_all())
 def test_border_uploads_remain_active_beyond_inactive_cache_budget(self):
  geometry={p:[[[x,0],[x+10,0],[x+10,10],[x,10]]] for p,x in [('A',0),('B',40)]};source=GeometryBorderSource(geometry,{p:(0,0,'Land') for p in geometry},(100,40));chunks=BackgroundChunks(size=16,limit=1,role='border',upload_size=16)
  frame=chunks.prepare(source,1,(0,0,100,40),lambda image:image.copy(),keys={(0,0),(2,0)});uploads=chunks.uploads
  again=chunks.prepare(source,1,(0,0,100,40),lambda image:self.fail('unchanged border uploaded'),keys={(0,0),(2,0)})
  self.assertEqual(chunks.uploads,uploads);self.assertEqual(len(frame),len(again));self.assertTrue(all(a[1] is b[1] for a,b in zip(frame,again)))
