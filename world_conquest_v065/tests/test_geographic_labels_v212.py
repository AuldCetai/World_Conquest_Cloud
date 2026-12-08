"""Focused geographic naming, isolation, transport and native retained-text tests."""
import json,time,unittest,sys
from pathlib import Path
from dataclasses import replace
from concurrent.futures import Future
from renderer_next.contracts import Snapshot,Appearance,Province,MapGeometry,Camera
from renderer_next.geographic_labels import GeographicLayoutCache,fit
from renderer_next.stream import Encoder,Decoder
from renderer_next.source import save_snapshot,load_snapshot
from shapely.geometry import box,Polygon
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))

def fixture():
    ps=tuple(Province(p,'Europe',(((x,0),(x+100,0),(x+100,60),(x,60)),),(x+50,30)) for p,x in [('A',0),('B',100)])
    # Use the same public contract; no startup side effects.
    g=MapGeometry('test',(200,60),'geo',ps)
    s=Snapshot('geo',1,{p.id:Appearance('Neutral','Neutral',(.5,.5,.5,1),(.5,.5,.5,1)) for p in ps},visibility={'A':1,'B':0},geographic_labels={'area:x':('Danube',('A','B'))})
    return g,s
class Immediate:
    def submit(self,fn,*args):
        f=Future()
        try:f.set_result(fn(*args))
        except Exception as e:f.set_exception(e)
        return f

class GeographicTests(unittest.TestCase):
    def test_catalog_coverage_and_only_area_names_changed(self):
        from core.map_data import read_map_records
        import zipfile
        names=json.loads((ROOT/'data/scenarios/province_names.json').read_text(encoding='utf-8'))['maps']
        audit=json.loads((ROOT/'data/scenarios/geographic_names_sources.json').read_text(encoding='utf-8'))['maps']
        areas=json.loads((ROOT/'data/scenarios/areas.json').read_text(encoding='utf-8'))
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v211.zip') as z:old=json.loads(z.read('World_Conquest_v211/data/scenarios/areas.json'))
        for m in names:
            ids={r[0] for r in read_map_records(ROOT/'maps'/m/'wc_world_map.txt')[2]}
            self.assertEqual(set(names[m]),ids);self.assertEqual(set(audit[m]['provinces']),ids)
            self.assertTrue(all(v.strip() and len(v)<=80 for v in names[m].values()))
            for key,a in areas['maps'][m]['areas'].items():
                self.assertEqual(a['name'],audit[m]['areas'][key]['name'])
                self.assertEqual({k:v for k,v in a.items() if k!='name'},{k:v for k,v in old['maps'][m]['areas'][key].items() if k!='name'})
    def test_fog_ti_and_ownership_invalidation(self):
        g,s=fixture();c=GeographicLayoutCache(g,Immediate());c.sync(s);c.poll()
        self.assertEqual(c.desired['area:x'][1],('A',));self.assertTrue(c.labels['area:x'])
        old=c.labels;builds=c.builds
        c.sync(replace(s,revision=2,appearances={p:replace(a,owner='Changed') for p,a in s.appearances.items()}))
        self.assertEqual(c.builds,builds);self.assertEqual(c.labels,old)
        c.sync(replace(s,visibility={'A':1,'B':2}));c.poll();self.assertGreater(c.builds,builds)
        c.sync(replace(s,geographic_labels={}));self.assertFalse(c.labels)
        c.sync(s);c.poll();self.assertTrue(c.labels)
        c.close()
    def test_rename_stream_file_roundtrip_and_validation(self):
        import tempfile
        g,s=fixture();e=Encoder();d=Decoder(g)
        self.assertEqual(d.apply(e.encode(s)).geographic_labels,s.geographic_labels)
        update=replace(s,revision=2,geographic_labels={'province:A':('Vienna',('A',))})
        self.assertEqual(d.apply(e.encode(update)).geographic_labels,update.geographic_labels)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'scene.json';save_snapshot(path,g,update)
            self.assertEqual(load_snapshot(path,g).geographic_labels,update.geographic_labels)
        with self.assertRaises(ValueError):replace(s,geographic_labels={'bad':('Unknown',('missing',))})
    def test_curved_fit_inside_shape(self):
        from math import cos,sin
        from renderer_next.country_labels import advance
        shape=box(0,0,100,60).difference(box(0,0,30,25));labels=fit('p','Vienna',shape)
        self.assertTrue(labels)
        for label in labels:
            for ch,x,y,a in label.glyphs:
                w=(advance(ch)+.28)*label.font_size/2;h=.76*label.font_size
                q=Polygon([(label.anchor[0]+x+cos(a)*dx-sin(a)*dy,label.anchor[1]+y+sin(a)*dx+cos(a)*dy) for dx,dy in ((-w,-h),(w,-h),(w,h),(-w,h))]);self.assertTrue(shape.covers(q))
    def test_adapter_does_not_leak_unknown_geometry(self):
        from tests.test_renderer_visibility import game_fixture
        from renderer_next.adapter import game_snapshot
        _,g,_,_=game_fixture();g['map_mode_var'].get=lambda:'Provinces';g['territory_map_color']=lambda p,mode:'#667788'
        s=game_snapshot(g,'g',1)
        self.assertTrue(s.geographic_labels)
        self.assertTrue(all(s.visibility[p]>0 for _,ids in s.geographic_labels.values() for p in ids))
        self.assertFalse(s.options['country_labels'])
    def test_native_pixels_and_no_pan_uploads(self):
        import moderngl
        from renderer_next.country_label_layer import CountryLabelLayer
        ctx=moderngl.create_standalone_context(require=330);frame=ctx.simple_framebuffer((400,240),components=4);frame.use();ctx.viewport=(0,0,400,240)
        g,s=fixture();layer=CountryLabelLayer(ctx,g,lambda g:GeographicLayoutCache(g,Immediate()))
        try:
            layer.sync(s);layer.poll();self.assertGreater(layer.count,0)
            def draw(camera):frame.clear();layer.draw(camera,(400,240));ctx.finish();return frame.read()
            camera=Camera(3.);pixels=draw(camera);self.assertTrue(any(pixels))
            uploads=(layer.buffer_uploads,layer.atlas_uploads);draw(camera.moved(4,8));draw(Camera(6.))
            self.assertEqual(uploads,(layer.buffer_uploads,layer.atlas_uploads));self.assertEqual(pixels,draw(camera))
            layer.sync(replace(s,geographic_labels={}));self.assertEqual(layer.count,0)
        finally:layer.close();frame.release();ctx.release()
if __name__=='__main__':unittest.main()
