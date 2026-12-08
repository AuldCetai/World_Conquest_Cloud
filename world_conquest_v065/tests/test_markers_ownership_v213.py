"""Only army/route visuals and the seven explicit European ownership edits."""
import hashlib,json,sys,unittest,zipfile
from pathlib import Path
from dataclasses import replace
import numpy as np
import moderngl
from renderer_next.contracts import Overlay,Camera
from renderer_next.overlays import OverlayLayer,size,MOVEMENT_LINE_WIDTH
from renderer_next.route_paths import smooth_path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))

class MarkerTests(unittest.TestCase):
    def test_sizes_and_hit_bounds(self):
        for kind,text,asset,before in [('army','6,4k','',(35.75,10.5)),('army','','',(22,12)),('flag','','UNKN',(18,9)),('selection','6,4k','stationary',(39.75,15)),('selection','','moving',(26,15))]:
            item=Overlay('x',kind,'P',(50,50),text=text,asset=asset)
            self.assertEqual(size(item,None),tuple(v*.8 for v in before))
        self.assertAlmostEqual(size(Overlay('r','route','P',(0,0)),None)[1],5.5*1.2)
    def test_terminal_arrow_tangent_retention_and_hidden_continuation(self):
        ctx=moderngl.create_standalone_context(require=330);frame=ctx.simple_framebuffer((400,300),components=4);frame.use();ctx.viewport=(0,0,400,300);layer=OverlayLayer(ctx)
        try:
            route=Overlay('r','route','P',(10,10),end=(100,70),points=((10,10),(70,20),(100,70)),color=(1,0,0,1),layer=25)
            layer.sync((route,),{});batch=layer.batches[(25,True)];rows=np.frombuffer(batch.buffer.read(size=batch.count*17*4),dtype='f4').reshape((-1,17))
            arrows=rows[rows[:,-1]==2];self.assertEqual(len(arrows),1);path=smooth_path(route.points)
            np.testing.assert_allclose(arrows[0,:4],(*path[-2],*path[-1]),rtol=1e-5)
            self.assertEqual(batch.count,len(path));self.assertTrue(np.allclose(rows[rows[:,-1]==1,5],6.6))
            uploads=(layer.buffer_uploads,layer.atlas_uploads)
            def pixels(camera):frame.clear();layer.draw(camera,(400,300));ctx.finish();return frame.read()
            camera=Camera(3.);original=pixels(camera);self.assertTrue(any(original));pixels(camera.moved(-10,20));pixels(Camera(12.));self.assertEqual(original,pixels(camera));self.assertEqual(uploads,(layer.buffer_uploads,layer.atlas_uploads))
            layer.sync((replace(route,asset='continuation'),),{});rows=np.frombuffer(batch.buffer.read(size=batch.count*17*4),dtype='f4').reshape((-1,17));self.assertFalse(any(rows[:,-1]==2))
            army=Overlay('army','army','P',(30,30),asset='UNKN',text='6,4k',army_ids=('A',),layer=40)
            layer.sync((army,),{});x,y=camera.project(army.point);half=size(army,None)[0]*3**.5/2
            self.assertEqual(layer.hit_armies((x+half-.1,y),camera),('A',));self.assertFalse(layer.hit_armies((x+half+.1,y),camera))
        finally:layer.close();frame.release();ctx.release()
    def test_only_one_arrow_on_single_leg_and_no_degenerate_head(self):
        ctx=moderngl.create_standalone_context(require=330);layer=OverlayLayer(ctx)
        try:
            for points,expected in [(((1,1),(20,20)),1),(((1,1),(1,1)),0)]:
                route=Overlay('r','route','P',points[0],points=points,layer=25)
                layer.sync((route,),{});batch=layer.batches[(25,True)];data=np.frombuffer(batch.buffer.read(size=batch.count*17*4),dtype='f4').reshape((-1,17));self.assertEqual(sum(data[:,-1]==2),expected)
        finally:layer.close();ctx.release()
    def test_adapter_marks_ti_truncated_route_without_moving_the_plaque(self):
        from test_renderer_visibility import game_fixture
        from renderer_next.adapter import game_snapshot
        _,g,own,_=game_fixture()
        order=dict(army_id=own.army_id,owner=0,source='A',target='B',waypoints=['Sea'],status='moving')
        g['pending_movement_orders']=[order];g['_visible_movement_orders']=lambda:[order]
        s=game_snapshot(g,'g',1);route=next(o for o in s.overlays if o.kind=='route')
        self.assertEqual(route.asset,'continuation');self.assertEqual(len(route.points),2)
        self.assertEqual(next(o for o in s.overlays if o.id=='army:'+own.army_id).point,tuple(g['TERRITORIES']['A'][:2]))
        order['waypoints']=[]
        self.assertEqual(next(o for o in game_snapshot(g,'g',2).overlays if o.kind=='route').asset,'')

class OwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from core.map_editor_document import MapDocument
        cls.document=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');cls.report=json.loads((ROOT/'data/scenarios/neutral_ownership_1400_v213.json').read_text(encoding='utf-8'))
        cls.new={r['record']['tag']:r['record'] for r in cls.report['new_tags']}
    def test_untouched_row_bytes_and_all_existing_country_records(self):
        selected={e['province'] for e in self.report['entries']};self.assertEqual(len(selected),7)
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v212.zip') as z:
            old=z.read('World_Conquest_v212/maps/world_1400/wc_world_map.txt')
            countries=json.loads(z.read('World_Conquest_v212/data/countries/wc_country_tags_1400.json'))
        def unselected(raw):return b''.join(l for l in raw.splitlines(keepends=True) if l.split(b'|',1)[0].strip().decode('utf-8') not in selected)
        self.assertEqual(unselected(old),unselected(self.document.path.read_bytes()))
        self.assertEqual([c for c in self.document.countries['countries'] if c['tag'] not in self.new],countries['countries'])
    def test_only_neutral_habitable_owner_controller_core_fields_changed(self):
        self.document.validate()
        for e in self.report['entries']:
            before=e['before_row'];after=self.document.full_row(e['province'])
            self.assertEqual(before[4],'Neutral');self.assertEqual(after[4],e['tag']);self.assertEqual(json.loads(after[10]),dict(tag=e['tag'],since_day=1));self.assertIn(e['tag'],json.loads(after[9]))
            self.assertNotIn(before[1],('Sea Zone','Ocean'));self.assertFalse(any(json.loads(before[12]).get(k) for k in ('impassable','uninhabited')))
            for i in set(range(13))-{4,9,10}:self.assertEqual(before[i],after[i])
            for tag,value in json.loads(before[9]).items():self.assertEqual(value,json.loads(after[9])[tag])
            self.assertIn(e['source'],self.report['sources'])
    def test_new_countries_capitals_flags_and_scenario_scope(self):
        from core.country_data import load_country_definitions,countries_for_scenario
        from PIL import Image
        _,records=load_country_definitions(ROOT/'data/countries/wc_country_tags_1400.json')
        _,japan=load_country_definitions(ROOT/'data/countries/wc_japan_clans_1400.json')
        flags=json.loads((ROOT/'data/content/wc_flag_assets.json').read_text(encoding='utf-8'))['countries'];refs=json.loads((ROOT/'data/countries/capital_reference_1400.json').read_text(encoding='utf-8'))['countries']
        self.assertEqual(set(self.new),{'ALBA','CROA','AQUI','CAMM','LIVO'})
        for tag,c in self.new.items():
            p=c['capital_provinces']['world_1400'];self.assertEqual(self.document.rows[p][4],tag);self.assertTrue(c['historical_sources']);self.assertTrue(c['historical_context']);self.assertIn(tag,refs)
            path=ROOT/'assets/flags/countries'/flags[tag]['file'];self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),flags[tag]['sha256'])
            with Image.open(path) as im:self.assertEqual(im.size,(384,256))
        for m in ('north_america','japan_1400'):
            tags={c['tag'] for c in countries_for_scenario(records,japan,ROOT/'maps'/m/'wc_world_map.txt')};self.assertFalse(tags&self.new.keys())
if __name__=='__main__':unittest.main()
