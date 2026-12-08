"""Focused step1-8 foundation checks. GUI/performance acceptance is separate."""
import json,tempfile,unittest
from dataclasses import replace
from pathlib import Path
from PIL import Image
import numpy as np
from renderer_next.contracts import Appearance,Camera,MapGeometry,Province,Snapshot,SCALES
from renderer_next.geometry import prepare
from renderer_next.gl_backend import Palette
from renderer_next.source import save_snapshot,load_snapshot

def fixture():
    a=Province('A','Land',(((0,0),(10,0),(10,10),(0,10)),),(5,5))
    b=Province('B','Land',(((10,0),(20,0),(20,10),(10,10)),),(15,5))
    sea=Province('Sea','Sea Zone',(((0,10),(20,10),(20,20),(0,20)),),(10,15))
    geometry=MapGeometry('test',(20,20),'r1',(a,b,sea))
    red=Appearance('RED','RED',(1,0,0,.6),(1,0,0,.6))
    blue=Appearance('BLUE','BLUE',(0,0,1,.6),(0,0,1,.6))
    return geometry,Snapshot('r1',0,{'A':red,'B':blue,'Sea':red})

class RendererNextTests(unittest.TestCase):
    def test_camera_roundtrip_all_scales_and_zoom_anchor(self):
        for scale in SCALES:
            camera=Camera(scale,(17.3,-19.7));point=(21.5,70.25)
            self.assertTrue(np.allclose(camera.unproject(camera.project(point)),point))
            anchor=(311.,270.);other=camera.zoomed(4.5,anchor)
            self.assertTrue(np.allclose(camera.unproject(anchor),other.unproject(anchor)))
        with self.assertRaises(ValueError):Camera(1.)

    def test_center_and_reset_do_not_change_geometry(self):
        camera=Camera().centered((100,200),(800,600))
        self.assertEqual(camera.project((100,200)),(400,300))
        self.assertEqual(camera.moved(64,24).pan,(camera.pan[0]+64,camera.pan[1]+24))

    def test_snapshot_is_immutable_and_updates_are_explicit(self):
        g,s=fixture();values=dict(s.appearances);original=Snapshot('r1',0,values)
        values.clear();self.assertEqual(len(original.appearances),3)
        with self.assertRaises(TypeError):original.appearances['A']=s.appearances['B']
        updated=s.updated({'A':s.appearances['B']})
        self.assertEqual(updated.revision,1);self.assertEqual(s.appearances['A'].owner,'RED')
        with self.assertRaises(ValueError):s.updated({'invalid':s.appearances['A']})

    def test_source_coordinates_are_defensively_frozen(self):
        rings=[[[0,0],[10,0],[0,10]]]
        p=Province('A','Land',rings,[3,3]);rings[0][0][0]=100
        self.assertEqual(p.rings[0][0],(0,0))
        with self.assertRaises(ValueError):replace(p,center=(float('nan'),0))

    def test_snapshot_roundtrip_and_geometry_mismatch(self):
        g,s=fixture()
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'snapshot.json';save_snapshot(path,g,s)
            self.assertEqual(load_snapshot(path,g),s)
            with self.assertRaises(ValueError):load_snapshot(path,replace(g,revision='changed'))
            data=json.loads(path.read_text());del data['appearances']['A'];path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):load_snapshot(path,g)

    def test_nonfinite_and_out_of_range_colors_rejected(self):
        for color in ((1,0,0,2),(float('nan'),0,0,1)):
            with self.assertRaises(ValueError):Appearance('A','A',color,(0,0,0,1))

    def test_triangulation_preserves_area_and_source(self):
        g,s=fixture();prepared=prepare(g)
        points=prepared.vertices[:,:2].reshape((-1,3,2)).astype('f8')
        u=points[:,1]-points[:,0];v=points[:,2]-points[:,0]
        area=np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0]).sum()/2
        self.assertAlmostEqual(area,200.)
        self.assertEqual(prepared.stats['land'],2);self.assertEqual(prepared.stats['provinces'],3)
        self.assertEqual(g.provinces[0].rings[0][1],(10,0))
        with self.assertRaises(ValueError):prepared.vertices[0,0]=999
        with self.assertRaises(TypeError):prepared.cells[(0,0)]=()

    def test_shared_border_is_owned_once_and_water_has_no_outer_edges(self):
        g,s=fixture();prepared=prepare(g)
        shared=prepared.borders[prepared.borders[:,5]>=0]
        self.assertEqual(len(shared),1)
        self.assertEqual(set(shared[0,4:]),{0,1})
        self.assertTrue(np.all(prepared.borders[:,4]<2))
        self.assertTrue(np.all(prepared.borders[:,5]<2))

    def test_spatial_index_returns_water_without_rendering_it_as_land(self):
        g,s=fixture();prepared=prepare(g)
        self.assertEqual(prepared.query((1,11,9,19)),(2,))
        self.assertTrue(np.all(prepared.vertices[:,2]<2))

    def test_concave_and_disconnected_parts_preserve_area(self):
        rings=(((0,0),(4,0),(4,1),(1,1),(1,4),(0,4)),((8,8),(9,8),(9,9),(8,9)))
        g=MapGeometry('test',(10,10),'r',(Province('A','Land',rings,(.5,.5)),))
        triangles=prepare(g).vertices[:,:2].reshape((-1,3,2)).astype('f8')
        u=triangles[:,1]-triangles[:,0];v=triangles[:,2]-triangles[:,0]
        self.assertAlmostEqual(np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0]).sum()/2,8)

    def test_palette_update_changes_only_target_and_keeps_geometry(self):
        g,s=fixture();prepared=prepare(g);vertices=prepared.vertices.copy()
        palette=Palette(g,s);before=palette.data.copy()
        occupied=replace(s.appearances['A'],controller='BLUE',controller_color=(0,0,1,.6))
        self.assertEqual(palette.update({'A':occupied}),(0,))
        self.assertTrue(np.array_equal(before[:,1:],palette.data[:,1:]))
        self.assertNotEqual(palette.data[2,0,0],palette.data[2,0,1])
        self.assertTrue(np.array_equal(vertices,prepared.vertices))
        with self.assertRaises(ValueError):Palette(g,replace(s,geometry_revision='wrong'))

    def test_cpu_reference_draws_without_starting_game(self):
        from renderer_next.cpu_backend import CPUReference
        class EmptyBackground:
            def tiles(self,*args):return ()
        g,s=fixture();renderer=CPUReference(prepare(g),s,EmptyBackground())
        image=renderer.image(Camera(3.),(64,64))
        self.assertIsInstance(image,Image.Image);self.assertEqual(image.size,(64,64))
        self.assertGreater(image.getpixel((15,15))[0],image.getpixel((15,15))[2])

    def test_background_lod_bounds_and_bounded_decode_cache(self):
        from hashlib import sha256
        from renderer_next.background import Background
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'map.png';Image.new('RGB',(8,8)).save(source)
            folder=source.parent/'tiles'/'map';folder.mkdir(parents=True)
            levels={'1.5':{'size':[12,12]},'3':{'size':[24,24]},'4.5':{'size':[36,36]}}
            (folder/'manifest.json').write_text(json.dumps(dict(logical_size=[8,8],tile_size=8,
                source_sha256=sha256(source.read_bytes()).hexdigest(),levels=levels)))
            (folder/'3').mkdir()
            for x in (0,1):Image.new('RGBA',(8,8),(x*255,0,0,255)).save(folder/'3'/f'{x}_0.png')
            bg=Background(source,(8,8),limit=1)
            tiles=list(bg.tiles(Camera(2.5),(10,10)))
            self.assertEqual({key[0] for key,rect in tiles},{'3'})
            self.assertTrue(all(0<=rect[0]<rect[2]<=8 for key,rect in tiles))
            self.assertIs(bg.image(('3',0,0)),bg.image(('3',0,0)))
            self.assertEqual(bg.reads,1)
            bg.image(('3',1,0));self.assertEqual(len(bg.cache),1)
            self.assertEqual(bg.decoded_bytes,8*8*4)
            bg.image(('3',0,0));self.assertEqual(bg.reads,3)
            source.write_bytes(b'changed')
            with self.assertRaises(ValueError):Background(source,(8,8))

    def test_camera_rejects_malformed_pan_and_freezes_input(self):
        pan=[2.,3.];camera=Camera(pan=pan);pan[0]=99
        self.assertEqual(camera.pan,(2.,3.))
        with self.assertRaises(ValueError):Camera(pan=(0.,))

    def test_capital_uses_scenario_catalog_not_generic_or_first_tag(self):
        from renderer_next.source import capital_province
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);folder=root/'data/countries';folder.mkdir(parents=True)
            data={'countries':[{'tag':'OTHER','capital_provinces':{'world_1401_1350':'wrong'}},
                               {'tag':'TARGET','capital_province':'old map',
                                'capital_provinces':{'world_1401_1350':'right'}}]}
            (folder/'wc_country_tags_1400.json').write_text(json.dumps(data))
            self.assertEqual(capital_province('world_1401_1350','TARGET',root),'right')
            with self.assertRaises(ValueError):capital_province('world_1401_1350','absent',root)
