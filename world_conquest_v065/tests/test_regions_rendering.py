"""Independent region pixels plus local/global invalidation boundaries."""
import ast,unittest
from unittest.mock import patch
from PIL import Image,ImageChops
from renderer_fixture import renderer_fixture,SOURCE
from test_province_refresh import FakeCanvas
from core.intelligence import RegionCatalog

class RegionRenderingTests(unittest.TestCase):
    def setUp(self):
        self.canvas=FakeCanvas();self.e,tmp=renderer_fixture(self.canvas);self.addCleanup(tmp.cleanup)
        e=self.e;e['map_mode_var'].value='Regions'
        e['REGION_CATALOG']=RegionCatalog({'regions':{'west':dict(name='West',color='#123456',provinces=['A']),
            'east':dict(name='East',color='#abcdef',provinces=['B'])}},e['TERRITORIES'])
        node=next(n for n in ast.parse(SOURCE.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='territory_map_color')
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual region policy>','exec'),e)
        photos=patch('PIL.ImageTk.PhotoImage',side_effect=lambda image:image.copy());photos.start();self.addCleanup(photos.stop)
        self.draw()
    def draw(self):self.e['_draw_map_impl']()
    def pixels(self):
        image=Image.new('RGBA',(120,90))
        for origin,fill,occupation in self.e['RASTER_MAP_LAYER_PHOTO']['tiles'].values():
            image.alpha_composite(fill,origin);image.alpha_composite(occupation,origin)
        return image
    def test_region_fill_matches_independent_polygon_oracle(self):
        image=self.pixels();self.assertEqual(image.getpixel((30,30)),(18,52,86,255))
        self.assertEqual(image.getpixel((75,30)),(171,205,239,255))
        self.assertEqual(image.getpixel((0,0)),(0,0,0,0))
    def test_owner_occupation_change_keeps_region_pixels_and_ids_then_matches_full(self):
        e=self.e;before=self.pixels();ids=self.canvas.find_withtag('province_raster')
        e['territory_owner']['A']=2;e['territory_controller']['A']=1;self.draw()
        self.assertEqual(ids,self.canvas.find_withtag('province_raster'))
        partial=self.pixels();self.assertIsNone(ImageChops.difference(before,partial).getbbox())
        e['_MAP_GLOBAL_RENDER_KEY']=None;self.draw()
        self.assertIsNone(ImageChops.difference(partial,self.pixels()).getbbox())
    def test_color_and_assignment_changes_invalidate_globally(self):
        e=self.e;old=e['_MAP_GLOBAL_RENDER_KEY'];e['REGION_CATALOG'].regions['west']['color']='#ff0000'
        self.draw();self.assertNotEqual(e['_MAP_GLOBAL_RENDER_KEY'],old)
        self.assertEqual(self.pixels().getpixel((30,30)),(255,0,0,255))
        e['REGION_CATALOG'].assignment['A']='east';self.draw()
        self.assertEqual(self.pixels().getpixel((30,30)),(171,205,239,255))
    def test_missing_shared_border_forces_repair(self):
        self.canvas.delete(self.canvas.find_withtag('province_raster_borders')[0]);self.draw()
        self.assertTrue(self.canvas.find_withtag('province_raster_borders'))

if __name__=='__main__':unittest.main()

