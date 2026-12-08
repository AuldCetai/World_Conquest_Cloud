"""No fill-cut highlights, revision invalidation and observational frame metrics."""
import ast,logging,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from core.province_canvas_items import ProvinceCanvasItems,inspection_outline_parts
from core.frame_timing import measure_frame
from core import image_uploads
from test_province_canvas_items import Canvas

ROOT=Path(__file__).resolve().parents[1]
OUTER=((0,0),(10,0),(10,10),(0,10))
ISLAND=((4.99,4.99),(5.01,4.99),(5.01,5.01),(4.99,5.01))
CUTS=((0,0,5,0,5,10,0,10),(5,0,10,0,10,10,5,10))

class WaterInspectionTests(unittest.TestCase):
    def fixture(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        folder=Path(temp.name);geometry=folder/'province_polygons.json';geometry.write_text('{}')
        key=(str(geometry.resolve()),geometry.stat().st_mtime_ns,geometry.stat().st_size)
        env=dict(inspected_territory='water',selected=None,TERRITORIES={'water':(5,5,'Sea Zone')},
                 PROVINCE_CANVAS_ITEMS=ProvinceCanvasItems(),canvas=Canvas(),MAP_FILE=folder/'map.txt',
                 MAP_ZOOM=2.5,MAP_PAN_X=-4,MAP_PAN_Y=7,logging=logging,
                 province_explored=lambda p:True,
                 PROVINCE_GEOMETRY_CACHE={key:({}, {'water':CUTS}, [], {}, [])},
                 PROVINCE_WATER_BOUNDARY_CACHE={key:{'water':(OUTER,ISLAND)}})
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='refresh_province_highlights')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<real highlight>','exec'),env)
        return env,geometry

    def test_true_outer_and_subpixel_island_rings_replace_fill_cuts(self):
        result=inspection_outline_parts('water',{'water':CUTS},{'water':(OUTER,ISLAND)})
        self.assertEqual(result,tuple(tuple(v for p in ring for v in p) for ring in (OUTER,ISLAND)))
        self.assertNotIn(CUTS[0],result);self.assertNotIn(CUTS[1],result)

    def test_land_fallback_and_explicit_empty_water_metadata(self):
        original={'land':CUTS}
        self.assertIs(inspection_outline_parts('land',original,{}),CUTS)
        self.assertEqual(inspection_outline_parts('land',original,{'land':[]}),())
        self.assertEqual(original,{'land':CUTS})

    def test_real_highlight_uses_boundaries_and_retains_ids_on_pan(self):
        env,_=self.fixture();env['refresh_province_highlights']()
        creates=[c for c in env['canvas'].calls if c[0]=='create']
        expected=[tuple(v*2.5+(-4 if i%2==0 else 7) for i,v in enumerate(tuple(v for p in ring for v in p))) for ring in (OUTER,ISLAND)]
        self.assertEqual([c[2] for c in creates],expected)
        ids=list(env['PROVINCE_CANVAS_ITEMS'].items['water']['inspection'])
        env['canvas'].calls.clear();env['MAP_PAN_X']+=10;env['refresh_province_highlights']()
        self.assertEqual(env['PROVINCE_CANVAS_ITEMS'].items['water']['inspection'],ids)
        self.assertFalse(any(c[0] in ('create','delete') for c in env['canvas'].calls))

    def test_unchanged_inspection_has_no_canvas_calls(self):
        env,_=self.fixture();env['refresh_province_highlights']();env['canvas'].calls.clear()
        env['refresh_province_highlights']();self.assertEqual(env['canvas'].calls,[])

    def test_unknown_water_and_new_file_revision_do_not_show_stale_outline(self):
        env,file=self.fixture();env['refresh_province_highlights']()
        env['province_explored']=lambda p:False;env['refresh_province_highlights']()
        self.assertNotIn('inspection',env['PROVINCE_CANVAS_ITEMS'].items['water'])
        env['province_explored']=lambda p:True;env['refresh_province_highlights']()
        file.write_text('{"changed":true}')
        env['refresh_province_highlights']()
        self.assertNotIn('inspection',env['PROVINCE_CANVAS_ITEMS'].items['water'])

    def test_frame_stages_preserve_order_and_measure_callback_work(self):
        now=[0.];calls=[]
        def stage(name,seconds):
            def callback():calls.append(name);now[0]+=seconds
            return callback
        result=measure_frame(stage('draw',.01),stage('idle',.02),stage('present',.03),lambda:now[0])
        self.assertEqual(calls,['draw','idle','present'])
        for key,value in [('draw_ms',10),('idle_ms',20),('present_ms',30),('total_ms',60)]:self.assertAlmostEqual(result[key],value)

    def test_frame_stage_exception_stops_without_extra_callbacks(self):
        calls=[]
        def fail():calls.append('idle');raise ValueError('injected')
        with self.assertRaisesRegex(ValueError,'injected'):
            measure_frame(lambda:calls.append('draw'),fail,lambda:calls.append('present'))
        self.assertEqual(calls,['draw','idle'])

    def test_optional_alpha_profile_counts_pixels_without_mutation(self):
        image=Image.new('RGBA',(4,1));image.putdata([(3,4,5,a) for a in (0,127,255,255)])
        original=image.tobytes();before=image_uploads.snapshot()
        with patch.object(image_uploads,'ALPHA_PROFILE',True):
            self.assertIs(image_uploads.upload_factory('alpha-test',lambda im:im)(image),image)
        delta=image_uploads.difference(before,image_uploads.snapshot())['alpha-test']
        self.assertEqual((delta['transparent_pixels'],delta['translucent_pixels'],delta['opaque_pixels']),(1,1,2))
        self.assertEqual(image.tobytes(),original)

    def test_normal_uploads_do_not_scan_pixels(self):
        image=Image.new('RGBA',(2,2))
        with patch.object(image_uploads,'ALPHA_PROFILE',False),patch.object(image,'getbands',side_effect=AssertionError('unexpected scan')):
            self.assertIs(image_uploads.upload_factory('no-alpha-test',lambda im:im)(image),image)

if __name__=='__main__':unittest.main()
