"""Camera retention, role reconciliation, cache reuse and stale idle work."""
import ast
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from core.camera_frame import CameraFrame, CanvasReconciler, IdlePrefetch, ProvinceRetention, camera_only_change, contains
from core.fog_chunks import FogChunks
from renderer_fixture import renderer_fixture
from test_province_refresh import FakeCanvas

ROOT=Path(__file__).resolve().parents[1]

class Canvas(FakeCanvas):
    def addtag_withtag(self,tag,target):
        for item in self.targets(target):self.items[item]["options"]["tags"]=(*self.gettags(item),tag)
    def dtag(self,target,tag):
        for item in self.targets(target):self.items[item]["options"]["tags"]=tuple(t for t in self.gettags(item) if t!=tag)
    def find_all(self):return tuple(self.items)
    def itemconfigure(self,target,**options):
        for item in self.targets(target):super().itemconfigure(item,**options)
    def winfo_width(self):return 80
    def winfo_height(self):return 60

class CameraTests(unittest.TestCase):
    def test_retained_roles_receive_no_replay_or_global_transforms(self):
        c=Canvas();keep=c.create_image(20,20,image='kept',tags=('province_raster','A'))
        replay=c.create_text(5,5,text='edge',tags=('label','B'));c.calls.clear()
        with CanvasReconciler(c,{keep}) as transaction:
            c.delete('all');c.create_text(7,8,text='changed',tags=('label','B'))
            c.scale('all',0,0,3,3);c.move('all',10,20)
            self.assertNotIn('_camera_replay',c.gettags(keep))
            self.assertIn('_camera_replay',c.gettags(replay))
        self.assertEqual(c.coords(keep),(20,20));self.assertEqual(c.items[keep]['options']['image'],'kept')
        self.assertNotIn(('configure',keep),c.calls)
        self.assertIn(('scale','_camera_replay'),c.calls)
        self.assertIn(('move','_camera_replay'),c.calls)
        self.assertFalse(any('_camera_replay' in c.gettags(i) for i in c.find_all()))
    def test_guard_retains_bounds_and_rebases_after_exit_or_resize(self):
        frame=CameraFrame(padding=256,safety=48)
        first=frame.select('camera',(0,0,400,200),2)
        self.assertEqual(first,(-128,-128,528,328))
        self.assertIs(frame.select('camera',(64,0,464,200),2),first)
        self.assertNotEqual(frame.select('camera',(110,0,510,200),2),first)
        self.assertNotEqual(frame.select('resized',(0,0,800,200),2),first)

    def test_only_camera_fields_can_be_ignored(self):
        before=tuple(range(12));after=list(before);after[3:6]=[91,92,93]
        self.assertTrue(camera_only_change(before,tuple(after)))
        for index in (0,1,2,6,7,11):
            changed=list(after);changed[index]=-1
            self.assertFalse(camera_only_change(before,tuple(changed)))
        self.assertFalse(camera_only_change(None,tuple(after)))

    def test_reconcile_reuses_roles_prunes_departed_and_preserves_method_bindings(self):
        c=Canvas();a=c.create_image(0,0,image='old',tags=('province_raster','A'))
        gone=c.create_text(0,0,text='gone',tags=('label','B'))
        with CanvasReconciler(c) as transaction:
            c.delete('all')
            self.assertEqual(c.items[gone]['options']['state'],'hidden')
            self.assertEqual(c.create_image(5,7,image='new',tags=('province_raster','A')),a)
            new=c.create_text(3,4,text='new',tags=('label','C'))
        self.assertEqual((transaction.reused,transaction.created,transaction.removed),(1,1,1))
        self.assertEqual(dict(transaction.replay_by_kind),dict(image=1,text=1))
        self.assertGreaterEqual(transaction.replay_ms,0)
        self.assertEqual(c.items[a]['coords'],(5,7));self.assertEqual(c.items[a]['options']['image'],'new')
        self.assertNotIn(gone,c.items);self.assertIn(new,c.items)
        self.assertNotIn('delete',c.__dict__);c.delete('all');self.assertFalse(c.items)

    def test_failed_reconcile_clears_unpublished_frame_and_restores_methods(self):
        c=Canvas();c.create_text(0,0,tags=('label',))
        with self.assertRaisesRegex(RuntimeError,'injected'):
            with CanvasReconciler(c):
                c.delete('all');raise RuntimeError('injected')
        self.assertFalse(c.items);self.assertNotIn('create_text',c.__dict__)


    def test_metadata_reapplied_after_rebuild_without_physical_clear(self):
        from types import SimpleNamespace as NS
        c=Canvas();marker=c.create_polygon(0,0,1,1,tags=('territory','B'))
        env=dict(canvas=c,INTELLIGENCE=NS(initialized=True,visible=set(),known={'B'}),
            PROVINCE_CANVAS_ITEMS=NS(items={'B':{'marker':[marker]}}),
            _MAP_RENDER_STATS={'full_redraws':1,'canvas_clear_all_calls':1})
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_refresh_exploration_metadata')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<visibility>','exec'),env)
        env['_refresh_exploration_metadata']();self.assertEqual(c.items[marker]['options']['state'],'hidden')
        c.itemconfigure(marker,state='normal');env['_MAP_RENDER_STATS']['full_redraws']+=1
        env['_refresh_exploration_metadata']();self.assertEqual(c.items[marker]['options']['state'],'hidden')

    def test_fog_prefetch_never_changes_canvas_frame_or_visibility(self):
        geometry={'A':[[[0,0],[40,0],[40,12],[0,12]]]}
        f=FogChunks(size=16,limit=3);c=Canvas()
        f.refresh(c,geometry,set(),set(),1,(0,0),(0,0,16,16),lambda im:im.copy())
        frame=f.frame;context=f.context;ids=c.find_all();entries=f.entries.copy();calls=list(c.calls)
        self.assertTrue(f.prefetch_chunk(set(),set(),1,(1,0),lambda im:im.copy()))
        self.assertEqual((f.frame,f.context,f.entries),(frame,context,entries))
        self.assertEqual(c.find_all(),ids);self.assertEqual(c.calls,calls)
        self.assertLessEqual(len(f.cache),3)

    def test_border_chunk_sampling_matches_independent_full_resize(self):
        from core.raster_chunks import BackgroundChunks
        from PIL import ImageChops,ImageDraw
        source=Image.new('RGBA',(93,61));draw=ImageDraw.Draw(source)
        draw.line((0,0,92,60),fill='#657b7d',width=1)
        draw.line((20,0,20,60),fill='#657b7d',width=1)
        for zoom in (1.5,2.25,3.,4.5):
            cache=BackgroundChunks(size=32,limit=24)
            expected=source.resize((round(source.width*zoom),round(source.height*zoom)),Image.Resampling.BILINEAR)
            actual=Image.new('RGBA',expected.size)
            for origin,photo in cache.prepare(source,zoom,(0,0,93,61),lambda im:im.copy()):actual.paste(photo,origin)
            a=Image.new('RGBA',expected.size,'#324356');b=a.copy()
            a.alpha_composite(actual);b.alpha_composite(expected)
            self.assertLessEqual(max(hi for lo,hi in ImageChops.difference(a,b).getextrema()),2)

    def test_any_missing_border_chunk_invalidates_persistent_frame(self):
        c=Canvas();env,tmp=renderer_fixture(c);self.addCleanup(tmp.cleanup)
        first=c.create_image(0,0);last=c.create_image(30,0)
        env['RASTER_MAP_LAYER_PHOTO']=dict(border_item=last,border_items=(first,last),background_item=None)
        self.assertTrue(env['_map_persistent_layers_valid']())
        c.delete(first);self.assertFalse(env['_map_persistent_layers_valid']())

    def test_fog_prefetch_skips_large_uncached_masks(self):
        f=FogChunks(size=16);f.geometry={};f.index_cache={3:{(0,0):('A',)}}
        f.source_masks={'A':(Image.new('1',(400,400)),(0,0,400,400))}
        self.assertFalse(f.prefetch_chunk(set(),set(),3,(0,0),lambda im:self.fail('unexpected upload')))

class Scheduler:
    def __init__(self):self.callbacks={};self.next=0
    def after(self,delay,callback):
        self.next+=1;self.callbacks[self.next]=callback;return self.next
    def after_idle(self,callback):return self.after(0,callback)
    def after_cancel(self,key):self.callbacks.pop(key,None)
    def run_one(self):
        key=next(iter(self.callbacks));self.callbacks.pop(key)()

class PrefetchTests(unittest.TestCase):
    def test_one_job_per_callback_four_job_limit_and_cancelled_generation(self):
        root=Scheduler();p=IdlePrefetch(root);calls=[]
        p.schedule([lambda i=i:calls.append(i) for i in range(9)])
        root.run_one();self.assertEqual(calls,[0])
        stale=next(iter(root.callbacks.values()))
        p.schedule([lambda:calls.append('new')]);stale()
        self.assertEqual(calls,[0]);root.run_one();self.assertEqual(calls,[0,'new'])
        p.schedule([lambda i=i:calls.append(i) for i in range(9)])
        while root.callbacks:root.run_one()
        self.assertEqual(calls[-4:],[0,1,2,3])

    def test_prefetch_error_does_not_stop_the_next_job(self):
        root=Scheduler();errors=[];calls=[];p=IdlePrefetch(root,errors.append)
        def fail():raise RuntimeError('cache failure')
        p.schedule([fail,lambda:calls.append('ok')]);root.run_one();root.run_one()
        self.assertEqual(calls,['ok']);self.assertEqual(len(errors),1)
