"""Atlas accents, current-sight capital layering and persistent symbol contracts."""
import ast,copy,json,tempfile,unittest,hashlib
from pathlib import Path
from types import SimpleNamespace
from PIL import Image,ImageChops
from core.atlas_relief import build_relief,load_relief,AtlasBackground
from core.province_raster_tiles import build_local_tiles
from core.tactical_visuals import TacticalCanvasLayer
from core.map_labels import label_style
from core.fog_chunks import FogChunks
from test_province_refresh import FakeCanvas
ROOT=Path(__file__).resolve().parents[1]

class AtlasVisualTests(unittest.TestCase):
    def fixture(self):
        g={'A':[[(10,10),(70,10),(70,70),(10,70)]]};t={'A':(40,40,'land')}
        return g,t
    def test_offline_relief_is_deterministic_and_leaves_geometry_intact(self):
        g,t=self.fixture();before=copy.deepcopy(g)
        first=build_relief(g,t,{'A':('Mountains','Forest')},(90,90))
        second=build_relief(g,t,{'A':('Mountains','Forest')},(90,90))
        self.assertEqual(first.tobytes(),second.tobytes());self.assertEqual(g,before)
        self.assertIsNotNone(first.getbbox());self.assertEqual(first.getpixel((89,89))[3],0)
    def test_chunked_accents_equal_monolithic_reference(self):
        g,t=self.fixture();relief=build_relief(g,t,{'A':('Mountains','Forest')},(90,90))
        class SolidSource:
            size=(90,90);info={}
            def sample_chunk(self,zoom,box,logical):return Image.new('RGB',(box[2]-box[0],box[3]-box[1]),'#467b8a')
        source=AtlasBackground(SolidSource(),relief)
        for zoom in (1.5,2.75,3.,4.5):
            size=round(90*zoom);expected=source.sample_chunk(zoom,(0,0,size,size),(90,90));actual=Image.new('RGB',(size,size))
            for y in range(0,size,31):
                for x in range(0,size,37):
                    box=(x,y,min(size,x+37),min(size,y+31));actual.paste(source.sample_chunk(zoom,box,(90,90)),(x,y))
            self.assertIsNone(ImageChops.difference(expected,actual).getbbox(),zoom)
    def test_accented_fill_keeps_neutral_transparency(self):
        mask=Image.new('L',(20,20),255);accent=Image.new('RGBA',(30,30),(0,0,0,20))
        tile=build_local_tiles(mask,(0,0,20,20),3,'#ff0000',None,lambda im:im.copy(),relief=accent)
        self.assertLess(tile[1].getpixel((10,10))[0],255)
        empty=build_local_tiles(mask,(0,0,20,20),3,None,None,lambda im:im.copy(),relief=accent)
        self.assertIsNone(empty[1].getbbox())
    def test_modded_geography_disables_stale_accent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'map').write_text('map');(p/'geometry').write_text('geometry')
            Image.new('RGBA',(5,5)).save(p/'relief.png')
            record={key:hashlib.sha256((p/name).read_bytes()).hexdigest() for key,name in [('map_sha256','map'),('geometry_sha256','geometry'),('image_sha256','relief.png')]}
            (p/'manifest.json').write_text(json.dumps(record));self.assertIsNotNone(load_relief(p,p/'map',p/'geometry'))
            (p/'geometry').write_text('mod');self.assertIsNone(load_relief(p,p/'map',p/'geometry'))
    def test_capital_names_are_smaller_at_all_supported_zooms(self):
        for z in (1.5,3.,4.5):self.assertLess(label_style(z,'Standard')[0],max(9,min(12,round(8+z*.8))))
    def test_only_visible_capital_names_raise_above_overlays(self):
        tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_raise_visible_capital_names')
        raised=[];states={1:'normal',2:'hidden',3:''}
        canvas=SimpleNamespace(find_withtag=lambda tag:tuple(states),itemcget=lambda i,k:states[i],tag_raise=raised.append)
        env={'canvas':canvas};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<capital-layer>','exec'),env)
        env[fn.name]();self.assertEqual(raised,[1,3]);states[2]='normal';raised.clear();env[fn.name]();self.assertEqual(raised,[1,2,3])
    def test_fort_is_vector_castle_and_keeps_items_on_position_change(self):
        c=FakeCanvas();layer=TacticalCanvasLayer();layer.refresh(c,{'A'},set(),set(),lambda p:(10,10),1,(0,0))
        ids=layer.entries[('fort','A')]['ids'];self.assertEqual([c.type(i) for i in ids],['polygon','rectangle'])
        layer.refresh(c,{'A'},set(),set(),lambda p:(10,10),3,(50,-20));self.assertEqual(ids,layer.entries[('fort','A')]['ids'])
    def test_fog_is_neutral_tint_and_ti_stays_opaque(self):
        g={'A':[[(0,0),(20,0),(20,20),(0,20)]]};c=FakeCanvas();fog=FogChunks(size=16)
        fog.refresh(c,g,{'A'},set(),1,(0,0),photo_factory=lambda im:im.copy());self.assertEqual(fog.entries[(0,0)][2].getpixel((8,8)),(57,67,74,128))
        fog.refresh(c,g,set(),set(),1,(0,0),photo_factory=lambda im:im.copy());self.assertEqual(fog.entries[(0,0)][2].getpixel((8,8)),(8,15,24,255))

if __name__=='__main__':unittest.main()
