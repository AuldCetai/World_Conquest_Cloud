"""Whole-map coverage and independent multi-nation title regressions."""
import unittest
from PIL import Image,ImageChops
from core.fog_chunks import FogChunks
from core.location_titles import LocationTitles
from test_province_refresh import FakeCanvas

class FullMapFogTests(unittest.TestCase):
    def test_full_extent_retains_evicted_photos_and_ids_on_pan(self):
        geometry={'land':[[(0,0),(128,0),(128,64),(0,64)]]}
        layer=FogChunks(size=16,limit=2);canvas=FakeCanvas()
        layer.refresh(canvas,geometry,{'land'},set(),1,(0,0),photo_factory=lambda im:im.copy())
        self.assertGreater(len(layer.entries),layer.limit)
        self.assertIn((7,3),layer.entries)
        self.assertEqual(layer.entries[(7,3)][2].getpixel((8,8)),(57,67,74,128))
        ids={k:v[1] for k,v in layer.entries.items()};uploads=layer.uploads
        self.assertGreater(layer.solid_hits,0)
        layer.refresh(canvas,geometry,{'land'},set(),1,(300,-100),photo_factory=lambda im:im.copy())
        self.assertEqual(layer.uploads,uploads)
        self.assertEqual(ids,{k:v[1] for k,v in layer.entries.items()})
        self.assertGreater(layer.entry_hits,0);self.assertLessEqual(len(layer.cache),2)
        layer.refresh(canvas,geometry,{'land'},{'land'},1,(300,-100),photo_factory=lambda im:im.copy())
        self.assertFalse(layer.entries)

    def test_main_requests_whole_map_and_zoom_invalidates(self):
        import ast
        from pathlib import Path
        tree=ast.parse((Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8'))
        refresh=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_refresh_intelligence_masks')
        calls=[n for n in ast.walk(refresh) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='refresh']
        self.assertTrue(any(any(k.arg=='view' and isinstance(k.value,ast.Constant) and k.value.value is None for k in c.keywords) for c in calls))
        geometry={'land':[[(0,0),(64,0),(64,32),(0,32)]]}
        layer=FogChunks(size=16,limit=2);canvas=FakeCanvas()
        for zoom in (1.5,3,4.5):
            layer.refresh(canvas,geometry,set(),set(),zoom,(0,0),photo_factory=lambda im:im.copy())
            self.assertIn((int(60*zoom)//16,int(20*zoom)//16),layer.entries)
            self.assertTrue(all(v[0][1]==zoom for v in layer.entries.values()))

    def test_canvas_reset_keeps_last_frame_photos_beyond_lru(self):
        geometry={'land':[[(0,0),(128,0),(128,64),(0,64)]]}
        layer=FogChunks(size=16,limit=2);canvas=FakeCanvas()
        layer.refresh(canvas,geometry,{'land'},set(),1,(0,0),photo_factory=lambda im:im.copy())
        photos={key:value[2] for key,value in layer.entries.items()};uploads=layer.uploads
        canvas.delete('all');layer.reset()
        self.assertFalse(layer.entries)
        layer.refresh(canvas,geometry,{'land'},set(),1,(0,0),photo_factory=lambda im:im.copy())
        self.assertEqual(layer.uploads,uploads)
        self.assertEqual(photos,{key:value[2] for key,value in layer.entries.items()})
        layer.refresh(canvas,geometry,{'land'},{'land'},1,(0,0),photo_factory=lambda im:im.copy())
        self.assertFalse(layer.retained_photos)

    def test_empty_geometry_gaps_do_not_upload(self):
        geometry={'triangle':[[(0,0),(64,0),(0,64)]]}
        layer=FogChunks(size=16);canvas=FakeCanvas()
        layer.refresh(canvas,geometry,set(),set(),1,(0,0),view=(48,48,64,64),photo_factory=lambda im:im.copy())
        self.assertEqual(layer.uploads,0);self.assertFalse(layer.entries)

    def test_shared_tiles_match_independent_full_mask(self):
        from core.geometry_display import polygon_alpha
        geometry={'land':[[(0,0),(128,0),(128,64),(0,64)]]}
        for zoom in (1.5,3,4.5):
            layer=FogChunks(size=16);canvas=FakeCanvas()
            layer.refresh(canvas,geometry,{'land'},set(),zoom,(0,0),photo_factory=lambda im:im.copy())
            actual=Image.new('RGBA',(round(128*zoom),round(64*zoom)))
            for (x,y),(_,_,im) in layer.entries.items():actual.alpha_composite(im,(x*16,y*16))
            alpha=polygon_alpha(geometry['land'],(0,0,130,66),zoom).point(lambda a:a*128//255)
            expected=Image.new('RGBA',alpha.size,'#39434a');expected.putalpha(alpha)
            bg=Image.new('RGBA',actual.size,'white')
            self.assertIsNone(ImageChops.difference(Image.alpha_composite(bg,actual).convert('RGB'),Image.alpha_composite(bg,expected.crop((0,0,*actual.size))).convert('RGB')).getbbox())

class MultipleTitleTests(unittest.TestCase):
    def test_add_expiry_occupation_and_roundtrip_preserve_other_nations(self):
        records={'p':dict(cores={},claims={},controller=dict(tag='TAG0',since_day=1))}
        titles=LocationTitles(records,{'p':'TAG0'},{'p':'TAG0'})
        for role in ('cores','claims'):
            titles.add('p',role,'TAG0',1)
            titles.add('p',role,'TAG1',2,10)
            self.assertEqual(set(titles.active('p',role,3)),{'TAG0','TAG1'})
            self.assertEqual(set(titles.active('p',role,10)),{'TAG0'})
        titles.observe('p','TAG0','TAG1',3)
        copy=LocationTitles.from_payload(titles.to_payload(),{'p'},{'TAG0','TAG1'})
        self.assertEqual(copy.to_payload(),titles.to_payload())
        self.assertEqual(records['p']['cores'],{})
        before=titles.to_payload()
        with self.assertRaises(ValueError):titles.add('p','cores','bad',1)
        self.assertEqual(before,titles.to_payload())
