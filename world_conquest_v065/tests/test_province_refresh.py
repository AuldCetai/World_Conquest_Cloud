import unittest
from dataclasses import replace
from unittest.mock import patch
from core.province_refresh import apply_and_acknowledge, plan_updates
from test_province_visual_state import sample
from renderer_fixture import renderer_fixture


class FakeCanvas:
    def __init__(self):
        self.items = {}
        self.sequence = 0
        self.calls = []
        self.fail_role = None
    def targets(self, target):
        return [target] if target in self.items else [i for i, data in self.items.items()
            if target == 'all' or target in data['options'].get('tags', ())]
    def create(self, kind, coords, options):
        self.sequence += 1
        self.items[self.sequence] = dict(kind=kind, coords=coords, options=options)
        self.calls.append(('create', kind, self.sequence))
        return self.sequence
    def create_image(self, *coords, **options): return self.create('image', coords, options)
    def create_polygon(self, *coords, **options): return self.create('polygon', coords, options)
    def create_oval(self, *coords, **options): return self.create('oval', coords, options)
    def create_line(self, *coords, **options): return self.create('line', coords, options)
    def create_text(self, *coords, **options): return self.create('text', coords, options)
    def create_rectangle(self, *coords, **options): return self.create('rectangle', coords, options)
    def delete(self, target):
        self.calls.append(('delete', target))
        for item in self.targets(target): self.items.pop(item, None)
    def type(self, item): return self.items.get(item, {}).get('kind', '')
    def find_withtag(self, tag): return tuple(self.targets(tag))
    def coords(self, item, *coords):
        if coords: self.items[item]['coords'] = coords
        return self.items[item]['coords']
    def bbox(self,*targets):
        numbers=[]
        def flatten(value):
            if isinstance(value,(int,float)):numbers.append(value)
            elif isinstance(value,(tuple,list)):
                for item in value:flatten(item)
        for target in targets:
            for item in self.targets(target):flatten(self.items[item]['coords'])
        if len(numbers)<2:return None
        return min(numbers[0::2]),min(numbers[1::2]),max(numbers[0::2]),max(numbers[1::2])
    def gettags(self,item):return self.items[item]['options'].get('tags',())
    def find_overlapping(self,x1,y1,x2,y2):
        result=[]
        for item in self.items:
            box=self.bbox(item)
            if box and not(box[2]<x1 or box[0]>x2 or box[3]<y1 or box[1]>y2):result.append(item)
        return tuple(result)
    def itemconfigure(self, item, **options):
        if self.fail_role and self.fail_role in self.items[item]['options'].get('tags', ()):
            raise RuntimeError('injected failure')
        self.items[item]['options'].update(options)
        self.calls.append(('configure', item))
    def tag_raise(self, tag): pass
    def tag_lower(self, tag, below=None): self.calls.append(('lower',tag,below))
    def scale(self, *args): self.calls.append(('scale', args[0]))
    def move(self, *args): self.calls.append(('move', args[0]))


class CommitTests(unittest.TestCase):
    def test_all_supported_fields(self):
        baseline = sample()
        variants = dict(owner=2, controller=2, fill_color='#eee', occupation_color='#abc',
            owner_ring_color='#aaa', marker_color='#bbb', army_count=7, army_owner_color='#ddd', label='X')
        for field, value in variants.items():
            with self.subTest(field=field):
                self.assertIsNotNone(plan_updates({'A': baseline}, {'A': replace(baseline, **{field: value})}, {'A'}))

    def test_unsupported_fields_and_topology_fall_back(self):
        for field, value in dict(selected=True, inspected=True, capital_tags=('X',), mode='Other',
            border_enabled=False, present=False).items():
            with self.subTest(field=field):
                self.assertIsNone(plan_updates({'A': sample()}, {'A': replace(sample(), **{field: value})}, {'A'}))
        self.assertIsNone(plan_updates({'A': sample()}, {}, {'A'}))

    def test_failure_keeps_entire_batch_and_painted_baseline(self):
        dirty = {'A', 'B'}
        painted = {name: sample() for name in dirty}
        old = painted.copy()
        current = {name: sample(owner=2) for name in dirty}
        def fail(updates): raise RuntimeError('late overlay failure')
        with self.assertRaises(RuntimeError): apply_and_acknowledge(dirty, painted, current, fail)
        self.assertEqual(dirty, {'A', 'B'})
        self.assertEqual(painted, old)
        self.assertTrue(apply_and_acknowledge(dirty, painted, current, lambda updates: None))
        self.assertFalse(dirty)
        self.assertEqual(painted, current)

    def test_reverted_pending_state_is_acknowledged_without_updates(self):
        dirty = {'A'}
        apply_and_acknowledge(dirty, {'A': sample()}, {'A': sample()}, lambda updates: self.assertFalse(updates))
        self.assertFalse(dirty)


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.canvas = FakeCanvas()
        self.env, self.temporary = renderer_fixture(self.canvas)
        self.addCleanup(self.temporary.cleanup)
        self.photos = patch('PIL.ImageTk.PhotoImage', side_effect=lambda image: image.copy())
        self.photos.start()
        self.addCleanup(self.photos.stop)
        self.draw()
        self.canvas.calls.clear()
    def draw(self): self.env['_draw_map_impl']()

    def test_local_owner_and_controller_retain_base_canvas_ids(self):
        before = {name: {role: ids[:] for role, ids in roles.items()} for name, roles in self.env['PROVINCE_CANVAS_ITEMS'].items.items()}
        border = self.canvas.find_withtag('province_raster_borders')
        unrelated_photo = self.env['RASTER_MAP_LAYER_PHOTO']['tiles']['B']
        geometry=next(iter(self.env['PROVINCE_GEOMETRY_CACHE'].values()))
        self.env['MAP_ZOOM']=2
        self.env['_get_rasterized_province_layer']('Political',geometry[0],geometry[1],geometry[4],(0,0,120,90),1,True)
        self.env['MAP_ZOOM']=1
        self.env['territory_owner']['A'] = 2
        self.env['territory_controller']['A'] = 1
        self.draw()
        after = self.env['PROVINCE_CANVAS_ITEMS'].items
        for role in ('fill', 'occupation', 'marker', 'owner_ring'):
            self.assertEqual(before['A'][role], after['A'][role])
        self.assertEqual(before['B'], after['B'])
        self.assertEqual(border, self.canvas.find_withtag('province_raster_borders'))
        self.assertIs(unrelated_photo, self.env['RASTER_MAP_LAYER_PHOTO']['tiles']['B'])
        self.assertNotIn(('delete','all'), self.canvas.calls)
        self.assertFalse(self.env['_DIRTY_PROVINCES'])
        self.assertEqual(self.env['_MAP_RENDER_STATS']['partial_refreshes'], 1)
        width=self.env['RASTER_MAP_LAYER_PHOTO']['tiles']['A'][1].width
        self.env['MAP_ZOOM']=2
        future=self.env['_get_rasterized_province_layer']('Political',geometry[0],geometry[1],geometry[4],(0,0,120,90),1,True)
        self.assertEqual(future['tiles']['A'][1].width,width*2)
        self.env['MAP_ZOOM']=1

    def test_label_layout_change_repackages_text_and_preserves_army_state(self):
        self.env['MAP_ZOOM']=3
        self.draw()
        self.canvas.calls.clear()
        self.env['location_display_name'] = lambda name: 'Renamed' if name == 'A' else name
        self.env['armies']['A'] = 8
        self.draw()
        roles = self.env['PROVINCE_CANVAS_ITEMS'].items['A']
        self.assertEqual(self.canvas.items[roles['label'][0]]['options']['text'], 'Renamed')
        self.assertEqual(self.env['_MAP_PAINTED_PROVINCE_STATE']['A'].army_count, 1600)
        self.assertIn(('delete','all'), self.canvas.calls)  # Text changes can change neighbouring placements.

    def test_zero_army_removes_only_affected_role(self):
        old_other = self.env['PROVINCE_CANVAS_ITEMS'].items['B']['army'][:]
        self.env['armies']['A'] = 0
        self.draw()
        self.assertFalse(self.canvas.find_withtag('army_A'))
        self.assertEqual(old_other, self.env['PROVINCE_CANVAS_ITEMS'].items['B']['army'])

    def test_global_changes_force_full_redraw(self):
        mutations = [lambda: self.env.update(MAP_ZOOM=2),
                     lambda: self.env.update(MAP_PAN_X=7),
                     lambda: self.env['COLORS'].__setitem__(2, '#0000ff'),
                     lambda: self.env['map_borders_var'].__setattr__('value',False),
                     lambda: self.env.update(selected='B'),
                     lambda: self.env.update(inspected_territory='B'),
                     lambda: self.env['map_detail_var'].__setattr__('value','High')]
        from renderer_fixture import Value
        self.env['map_detail_var'] = Value('Standard')
        for mutate in mutations:
            self.canvas.calls.clear(); mutate(); self.draw()
            self.assertIn(('delete','all'), self.canvas.calls)

    def test_late_failure_is_pending_until_full_repair(self):
        self.env['armies']['A'] = 8
        painted = self.env['_MAP_PAINTED_PROVINCE_STATE'].copy()
        self.env['_incremental_map_signature']()
        original = self.env['_restore_map_overlay_order']
        def fail(): raise RuntimeError('late movement failure')
        self.env['_restore_map_overlay_order'] = fail
        with self.assertRaises(RuntimeError): self.env['_refresh_dirty_provinces']()
        self.assertIn('A',self.env['_DIRTY_PROVINCES'])
        self.assertEqual(painted,self.env['_MAP_PAINTED_PROVINCE_STATE'])
        self.env['_restore_map_overlay_order'] = original
        self.draw()
        self.assertFalse(self.env['_DIRTY_PROVINCES'])

    def test_missing_item_falls_back_and_repairs(self):
        item = self.env['PROVINCE_CANVAS_ITEMS'].items['A']['fill'][0]
        self.canvas.delete(item)
        self.env['territory_controller']['A'] = 2
        with self.assertLogs(level='ERROR'): self.draw()
        self.assertIn(('delete','all'), self.canvas.calls)
        self.assertFalse(self.env['_DIRTY_PROVINCES'])

    def test_noop_has_no_canvas_mutations(self):
        self.draw()
        self.assertEqual(self.canvas.calls, [])

    def test_movement_overlays_do_not_accumulate(self):
        self.env['at_war']=lambda a,b:a!=b
        self.env['pending_movement_orders'] = [dict(source='A',target='B',owner=1,amount=1,arrival_turn=1)]
        self.draw()  # movement topology changes globally invalidate
        for _ in range(3):
            self.env['armies']['B'] += 1
            self.draw()
            self.assertEqual(len(self.canvas.find_withtag('movement_arrow')),1)
        self.env['territory_owner']['B'] = 2
        self.draw()
        self.assertEqual(len(self.canvas.find_withtag('moving_army_flag')),1)
        self.env['territory_owner']['B'] = 1
        self.draw()
        self.assertFalse(self.canvas.find_withtag('battle_indicator'))

    def test_inspection_highlight_is_owned_once(self):
        ids = self.env['PROVINCE_CANVAS_ITEMS'].items['A']['inspection']
        self.assertEqual(tuple(ids), self.canvas.find_withtag('selected_province_highlight'))
        self.assertEqual(len(ids), 1)

    def test_failed_full_repair_keeps_dirty_and_disables_partial_path(self):
        self.env['territory_controller']['A'] = 2
        roles = self.env['PROVINCE_CANVAS_ITEMS'].items['A']
        self.canvas.delete(roles['fill'][0])
        self.env['ensure_economy_state'] = lambda: (_ for _ in ()).throw(RuntimeError('full repair failure'))
        with self.assertLogs(level='ERROR'):
            with self.assertRaises(RuntimeError): self.draw()
        self.assertIn('A', self.env['_DIRTY_PROVINCES'])
        self.assertIsNone(self.env['_MAP_GLOBAL_RENDER_KEY'])

    def test_geometry_revision_and_viewport_change_force_full(self):
        geometry = self.env['MAP_FILE'].parent/'province_polygons.json'
        geometry.write_text(geometry.read_text() + ' ')
        self.draw()
        self.assertIn(('delete','all'), self.canvas.calls)
        self.canvas.calls.clear()
        self.env['_map_visible_bounds'] = lambda: (0,0,240,180)
        self.draw()
        self.assertIn(('delete','all'), self.canvas.calls)

    def test_local_tiles_match_full_pipeline_after_rebuild(self):
        from PIL import ImageChops
        for owner,controller in ((2,1),(0,2),(2,0),(1,1)):
            self.env['territory_owner']['A'] = owner
            self.env['territory_controller']['A'] = controller
            self.draw()
            local = self.env['RASTER_MAP_LAYER_PHOTO']['tiles']['A']
            # Clear only the tile memoization to test independent image construction.
            self.env['PROVINCE_TILE_CACHE'].entries.clear()
            self.env['_MAP_GLOBAL_RENDER_KEY'] = None
            self.draw()
            rebuilt = self.env['RASTER_MAP_LAYER_PHOTO']['tiles']['A']
            for first,second in zip(local[1:],rebuilt[1:]):
                self.assertIsNone(ImageChops.difference(first,second).getbbox())

    def test_empty_occupation_photos_are_shared_but_ids_remain_independent(self):
        tiles = self.env['RASTER_MAP_LAYER_PHOTO']['tiles']
        self.assertIs(tiles['A'][2], tiles['B'][2])
        self.assertEqual(tiles['A'][2].size, (1,1))
        roles = self.env['PROVINCE_CANVAS_ITEMS'].items
        self.assertNotEqual(roles['A']['occupation'], roles['B']['occupation'])

    def test_background_preload_and_unchanged_full_draw_preserve_photos(self):
        from PIL import Image
        background = self.env['MAP_FILE'].parent/'background.png'
        Image.new('RGB',(20,20),'red').save(background)
        self.env['WORLD_BACKGROUND_FILE'] = background
        self.env['_MAP_BACKGROUND_REVISION'] = None
        photo = self.env['_get_background_photo'](1)
        self.draw()
        self.assertIs(photo[0][1],next(iter(self.env['WORLD_BACKGROUND_RESIZED_CACHE'].values()))[1])
        with patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy()) as factory:
            self.env['MAP_PAN_X'] = 7
            self.draw()
            self.assertEqual(factory.call_count,0)
        self.assertIs(photo[0][1],next(iter(self.env['WORLD_BACKGROUND_RESIZED_CACHE'].values()))[1])

    def test_changed_background_asset_invalidates_only_background_cache(self):
        from PIL import Image
        background = self.env['MAP_FILE'].parent/'background.png'
        Image.new('RGB',(20,20),'red').save(background)
        self.env['WORLD_BACKGROUND_FILE'] = background
        self.draw()
        old = self.env['WORLD_BACKGROUND_BASE']
        geometry = self.env['PROVINCE_GEOMETRY_CACHE']
        Image.new('RGB',(21,21),'blue').save(background)
        self.draw()
        self.assertIsNot(old,self.env['WORLD_BACKGROUND_BASE'])
        self.assertEqual(self.env['WORLD_BACKGROUND_BASE'].getpixel((0,0)),(0,0,255))
        self.assertIs(geometry,self.env['PROVINCE_GEOMETRY_CACHE'])

    def test_controller_and_label_changes_do_not_rebuild_independent_markers_or_movements(self):
        self.env['pending_movement_orders'] = [dict(source='A',target='B',owner=1,amount=1,arrival_turn=1)]
        self.draw()
        ids = self.env['PROVINCE_CANVAS_ITEMS'].items['A']['army'][:]
        arrow = self.canvas.find_withtag('movement_arrow')
        self.canvas.calls.clear()
        self.env['territory_controller']['A'] = 2
        self.draw()
        self.assertEqual(ids,self.env['PROVINCE_CANVAS_ITEMS'].items['A']['army'])
        self.assertEqual(arrow,self.canvas.find_withtag('movement_arrow'))
        self.assertEqual([c[0] for c in self.canvas.calls], ['configure','configure'])
        self.canvas.calls.clear()
        self.env['location_display_name'] = lambda name: 'Changed' if name == 'A' else name
        self.draw()
        self.assertFalse(self.canvas.find_withtag('province_label'))  # Overview suppresses settlement labels.
        self.assertEqual(arrow,self.canvas.find_withtag('movement_arrow'))

    def test_lost_global_layer_repairs_unchanged_canvas(self):
        for tag in ('province_raster_borders', 'all'):
            self.canvas.delete(tag)
            self.canvas.calls.clear()
            self.draw()
            self.assertIn(('delete','all'),self.canvas.calls)
            self.assertTrue(self.canvas.find_withtag('province_raster_borders'))

    def test_replacing_canvas_invalidates_identical_game_state(self):
        replacement = FakeCanvas()
        self.env['canvas'] = replacement
        self.draw()
        self.assertIn(('delete','all'),replacement.calls)
        self.assertTrue(replacement.find_withtag('province_raster_borders'))

    def test_changed_flag_asset_refreshes_only_its_photo_cache(self):
        from PIL import Image
        folder = self.env['FLAGS_DIR']
        folder.mkdir()
        for tag in ('ONE','TWO'):
            Image.new('RGB',(20,20),'red').save(folder/f'{tag}.png')
        self.env['COUNTRY_BY_INDEX'] = {1:dict(tag='ONE',name='One'),2:dict(tag='TWO',name='Two')}
        self.env['territory_owner']['B'] = 2
        self.draw()
        cache = self.env['NATIONAL_FLAG_PHOTO_CACHE']
        other = next(photo for key,photo in cache.items() if key[0].endswith('TWO.png'))
        Image.new('RGB',(21,21),'blue').save(folder/'ONE.png')
        self.canvas.calls.clear()
        self.draw()
        changed = [photo for key,photo in cache.items() if key[0].endswith('ONE.png')]
        self.assertEqual(len(changed),1)
        self.assertEqual(changed[0].getpixel((0,0)),(0,0,255,255))
        self.assertIs(other,next(photo for key,photo in cache.items() if key[0].endswith('TWO.png')))
        self.assertIn(('delete','all'),self.canvas.calls)

    def test_shared_border_composite_matches_independent_full_render(self):
        import json
        from PIL import Image, ImageChops
        geometry = self.env['MAP_FILE'].parent/'province_polygons.json'
        data = json.loads(geometry.read_text())
        data['polygons']['B'][0][0][0] = 50
        data['polygons']['B'][0][3][0] = 50
        geometry.write_text(json.dumps(data))
        def composite():
            zoom = self.env['MAP_ZOOM']
            result = Image.new('RGBA',(int(120*zoom),int(90*zoom)))
            layer = self.env['RASTER_MAP_LAYER_PHOTO']
            for origin,fill,occupation in layer['tiles'].values():
                result.alpha_composite(fill,origin)
                result.alpha_composite(occupation,origin)
            return Image.alpha_composite(result,layer['borders'])
        for border in (True,False):
            for zoom in (0.5,1,1.25,2):
                self.env['MAP_ZOOM'] = zoom
                self.env['map_borders_var'].value = border
                self.draw()
                border_id = self.canvas.find_withtag('province_raster_borders')
                for owner,controller in ((2,1),(0,2),(2,0),(1,1)):
                    self.env['territory_owner']['A'] = owner
                    self.env['territory_controller']['A'] = controller
                    self.draw()
                    self.assertEqual(border_id,self.canvas.find_withtag('province_raster_borders'))
                    partial = composite()
                    # Reset raster and tile caches so the reference cannot reuse
                    # local tile images or a previously patched full-world image.
                    self.env['PROVINCE_TILE_CACHE'].entries.clear()
                    self.env['RASTER_MAP_PACKAGE_CACHE'].clear()
                    self.env['RASTER_OCCUPATION_PACKAGE_CACHE'].clear()
                    self.env['_MAP_GLOBAL_RENDER_KEY'] = None
                    self.draw()
                    rebuilt = composite()
                    self.assertIsNone(ImageChops.difference(partial,rebuilt).getbbox(),(border,zoom,owner,controller))
                    border_id = self.canvas.find_withtag('province_raster_borders')

    def test_cold_context_rebuild_releases_old_display_photos(self):
        import weakref,gc
        layer = self.env['RASTER_MAP_LAYER_PHOTO']
        old_photo = weakref.ref(layer['tiles']['A'][1])
        self.env['MAP_ZOOM'] = 2
        self.draw()
        gc.collect()
        self.assertFalse(layer['tiles'])
        self.assertIsNone(old_photo())
