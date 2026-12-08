"""Independent pixels, geometry, mutation invalidation and bounded rendering work."""
import copy,json,random,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
from core.background_pyramid import build_pyramid,open_pyramid
from core.raster_chunks import BackgroundChunks
from core.geometry_display import BoundsIndex,polygon_alpha,GeometryBorderSource
from core.country_borders import CountryBorderLayer,joined_land_paths
from core.province_changes import ChangeTrackedDict,ProvinceChangeFeed
from core.province_raster_tiles import ProvinceTileCache,build_local_tiles
from core.simulation_services import calculate_ownership
from core.turns import profiled
from test_province_refresh import FakeCanvas

class PyramidTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.path=self.root/'master.png';self.folder=self.root/'tiles/master'
        self.image=Image.new('RGB',(108,72));self.image.putdata([((x*17+y*3)%256,(x+y*9)%256,(x*7+y*11)%256) for y in range(72) for x in range(108)])
        self.image.save(self.path);build_pyramid(self.path,self.folder,(24,16),tile_size=13)
    def test_all_thirteen_zooms_match_independent_full_master_resize(self):
        source=open_pyramid(self.path,(24,16),limit=2);chunks=BackgroundChunks(size=11,limit=2)
        for zoom in [1.5+i*.25 for i in range(13)]:
            expected=self.image.resize((round(24*zoom),round(16*zoom)),Image.Resampling.BILINEAR);actual=Image.new('RGB',expected.size)
            for origin,photo in chunks.prepare(source,zoom,(0,0,24,16),lambda im:im.copy(),logical_size=(24,16)):actual.paste(photo,origin)
            difference=ImageChops.difference(actual,expected)
            self.assertLessEqual(max(high for low,high in difference.getextrema()),2,(zoom,difference.getextrema()))
            self.assertLessEqual(len(source.cache),2);self.assertLessEqual(source.decoded_bytes,2*13*13*3)
    def test_modified_master_and_wrong_logical_size_reject_stale_tiles(self):
        self.assertIsNone(open_pyramid(self.path,(25,16)))
        self.path.write_bytes(self.path.read_bytes()+b'changed');self.assertIsNone(open_pyramid(self.path,(24,16)))
    def test_source_keeps_no_decoded_master_and_native_dimensions_survive(self):
        source=open_pyramid(self.path,(24,16));self.assertEqual(source.size,(108,72));self.assertEqual(source.decoded_bytes,0)
        source.sample_chunk(3,(0,0,20,20),(24,16));reads=source.tile_reads
        source.sample_chunk(3,(0,0,20,20),(24,16));self.assertEqual(source.tile_reads,reads)
        self.assertFalse(any(isinstance(value,Image.Image) for value in source.__dict__.values()))

class GeometryTests(unittest.TestCase):
    def test_spatial_queries_equal_independent_linear_scan(self):
        rng=random.Random(118);bounds={str(i):(x:=rng.uniform(-100,100),y:=rng.uniform(-100,100),x+rng.uniform(0,30),y+rng.uniform(0,30)) for i in range(300)}
        index=BoundsIndex(bounds,cell=13)
        for _ in range(100):
            x,y=rng.uniform(-100,100),rng.uniform(-100,100);view=(x,y,x+25,y+30)
            expected={p for p,(a,b,c,d) in bounds.items() if a<=view[2] and c>=x and b<=view[3] and d>=y}
            self.assertEqual(index.query(view),expected)
    def test_fractional_coast_uses_exact_geometry_instead_of_base_pixel_blocks(self):
        rings=[[(2.4,0),(5.4,0),(5.4,8),(2.4,8)]];mask=polygon_alpha(rings,(0,0,8,8),4.5)
        self.assertGreater(mask.getpixel((12,18)),250);self.assertLess(mask.getpixel((8,18)),5)
        # Old base mask floors2.4 to2, leaking owner colour into this sea pixel.
        old=Image.new('1',(8,8));ImageDraw.Draw(old).polygon(rings[0],fill=1)
        self.assertTrue(old.resize((36,36),Image.Resampling.NEAREST).getpixel((9,18)))
        self.assertLess(mask.getpixel((9,18)),20)
    def test_subpixel_island_survives_and_source_mask_is_immutable(self):
        rings=[[(4.2,1),(4.8,1),(4.8,7),(4.2,7)]];original=Image.new('1',(8,8));before=original.tobytes()
        tile=build_local_tiles(original,(0,0,8,8),4.5,'red',None,lambda im:im.copy(),rings=rings)
        self.assertGreater(tile[1].getpixel((20,15))[3],230);self.assertEqual(original.tobytes(),before)
    def test_antialiased_border_chunks_match_independent_full_canvas(self):
        rings={'A':[[[2.4,1.3],[14.2,2],[17.1,18.3],[4,19]]],'Sea':[[[20,0],[28,0],[28,20],[20,20]]]};t={'A':(0,0,'Europe'),'Sea':(0,0,'Sea Zone')}
        source=GeometryBorderSource(rings,t,(30,22))
        for zoom in (1.5,2.25,3,4.5):
            size=(round(30*zoom),round(22*zoom));large=Image.new('RGBA',(size[0]*2,size[1]*2));draw=ImageDraw.Draw(large)
            pts=[(x*zoom*2,y*zoom*2) for x,y in rings['A'][0]];draw.line(pts+[pts[0]],fill='#657b7d',width=max(1,round(zoom)),joint='curve')
            expected=large.resize(size,Image.Resampling.LANCZOS);actual=Image.new('RGBA',size)
            for origin,image in BackgroundChunks(size=17,limit=2).prepare(source,zoom,(0,0,30,22),lambda im:im.copy()):actual.paste(image,origin)
            self.assertLessEqual(ImageChops.difference(actual.getchannel('A'),expected.getchannel('A')).getextrema()[1],2)
            for background in ('black','white'):
                a=Image.new('RGBA',size,background);e=a.copy();a.alpha_composite(actual);e.alpha_composite(expected)
                self.assertLessEqual(max(high for low,high in ImageChops.difference(a.convert('RGB'),e.convert('RGB')).getextrema()),2)
    def test_disabled_geographic_border_is_fully_transparent(self):
        self.assertIsNone(GeometryBorderSource({}, {},(10,10)).sample_chunk(3,(0,0,30,30),(10,10)).getbbox())

class BorderPathTests(unittest.TestCase):
    def test_chains_keep_every_original_edge_and_stop_at_junctions(self):
        edges={tuple(sorted((a,b))):(1,2) for a,b in [((0,0),(1,0)),((1,0),(2,0)),((2,0),(3,0)),((2,0),(2,1))]}
        paths=joined_land_paths(edges);actual={tuple(sorted((a,b))) for path in paths for a,b in zip(path,path[1:])}
        self.assertEqual(actual,set(edges));self.assertEqual(len(paths),3)
    def test_closed_cycle_retains_all_edges(self):
        points=((0,0),(1,0),(1,1),(0,1));edges={tuple(sorted((a,b))):(1,2) for a,b in zip(points,points[1:]+points[:1])}
        paths=joined_land_paths(edges);self.assertEqual(len(paths),1);path=next(iter(paths));self.assertEqual(path[0],path[-1]);self.assertEqual(len(path),5)
    def test_national_path_joins_across_province_pairs(self):
        geometry={p:[[(x,y),(x+10,y),(x+10,y+10),(x,y+10)]] for p,x,y in [('A',0,0),('B',10,0),('C',0,10),('D',10,10)]}
        t={p:(0,0,'Europe') for p in geometry};owners=dict(A=1,B=2,C=1,D=2);layer=CountryBorderLayer();c=FakeCanvas()
        layer.refresh(c,geometry,t,owners,1,(0,0));self.assertEqual(len(layer.items),1);path=next(iter(layer.items));self.assertEqual(len(path),3)
        old=next(iter(layer.items.values()));layer.refresh(c,geometry,t,owners,1,(0,0),dirty=set());self.assertEqual(next(iter(layer.items.values())),old)
        owners['C']=2;layer.refresh(c,geometry,t,owners,1,(0,0),dirty={'C'});self.assertEqual(len(layer.items),1)

class BudgetAndOwnershipTests(unittest.TestCase):
    def test_neutral_images_share_one_transparent_pixel_without_large_allocations(self):
        empty=Image.new('RGBA',(1,1));calls=[]
        tile=build_local_tiles(None,(0,0,3000,1600),4.5,None,None,lambda im:calls.append(im),empty,rings=[])
        self.assertIs(tile[1],empty);self.assertIs(tile[2],empty);self.assertFalse(calls)
    def test_photo_and_mask_budgets_evict_cache_but_not_returned_frame(self):
        cache=ProvinceTileCache();cache.budget={**cache.budget,'province_photo_limit':2,'province_mask_mib':1};frame=[]
        for i in range(8):frame.append(cache.get('one',str(i),i,lambda:((0,0),Image.new('RGBA',(20,20),'red'),Image.new('RGBA',(1,1)))))
        self.assertEqual(len(cache.entries),2);self.assertEqual(cache.photo_bytes,2*(20*20+1)*4)
        self.assertEqual(frame[0][1].getpixel((0,0)),(255,0,0,255))
        rings=[[(0,0),(300,0),(300,300),(0,300)]]
        for zoom in (1.5,2,3,4.5):cache.display_mask(rings,(0,0,300,300),zoom)
        self.assertTrue(cache.mask_bytes<=1024*1024 or len(cache.mask_cache)==1)
    def test_tracked_owner_and_topology_mutations_invalidate_group_cache(self):
        f=ProvinceChangeFeed();provinces=ChangeTrackedDict(dict(A=0,B=0,C=0),f,'TERRITORIES');owners=ChangeTrackedDict(dict(A=1,B=2,C=1),f,'territory_owner')
        self.assertEqual(owners.grouped_by_owner(provinces),calculate_ownership(provinces,owners));builds=owners.group_builds
        for _ in range(100):owners.grouped_by_owner(provinces)
        self.assertEqual(owners.group_builds,builds)
        owners.update(A=2);self.assertEqual(owners.grouped_by_owner(provinces),calculate_ownership(provinces,owners))
        owners|={'B':1};owners.pop('C');owners.setdefault('C',2)
        self.assertEqual(owners.grouped_by_owner(provinces),calculate_ownership(provinces,owners))
        provinces.pop('A');provinces['D']=0;owners['D']=2
        self.assertEqual(owners.grouped_by_owner(provinces),calculate_ownership(provinces,owners))
    def test_plain_topology_never_reuses_untracked_membership(self):
        f=ProvinceChangeFeed();owners=ChangeTrackedDict(dict(A=1,B=2),f,'owners');provinces={'A':0}
        self.assertEqual(owners.grouped_by_owner(provinces),{1:('A',)})
        provinces.pop('A');provinces['B']=0;self.assertEqual(owners.grouped_by_owner(provinces),{2:('B',)})
    def test_profiling_preserves_return_values_arguments_and_exceptions(self):
        calls=[];ops={'profile':{},'work':lambda owner:calls.append(owner) or 42}
        self.assertEqual(profiled(ops,'work',3),42);self.assertEqual(calls,[3]);self.assertEqual(ops['profile']['work:3']['calls'],1)
        def fail():raise RuntimeError('expected')
        ops['fail']=fail
        with self.assertRaises(RuntimeError):profiled(ops,'fail')
        self.assertEqual(ops['profile']['fail']['calls'],1)


class CacheAccountingTests(unittest.TestCase):
    def test_byte_masks_are_counted_as_bytes_instead_of_bits(self):
        from core.fog_chunks import FogChunks
        chunks=FogChunks();chunks.scaled_masks={1:Image.new('L',(100,100)),2:Image.new('1',(100,100))};chunks._trim()
        self.assertEqual(chunks.mask_bytes,100*100+13*100)
    def test_failed_tile_rebuild_preserves_previously_cached_image(self):
        cache=ProvinceTileCache();old=cache.get('map','A',1,lambda:((0,0),Image.new('RGBA',(3,3)),Image.new('RGBA',(1,1))))
        def fail():raise RuntimeError('expected')
        with self.assertRaises(RuntimeError):cache.get('map','A',2,fail)
        self.assertEqual(cache.entries['A'],(1,old))


class GuardBudgetTests(unittest.TestCase):
    def test_wide_guard_reduces_crossings_for_continuous_pan_sequence(self):
        from core.camera_frame import CameraFrame
        counts={}
        for padding in (96,160,256):
            frame=CameraFrame(padding=padding,safety=24)
            previous=frame.select('same scene',(0,0,1000/3,600/3),3);crossings=0
            for dx in (64,128,192,256,320,384,0):
                view=(dx/3,0,(dx+1000)/3,600/3)
                current=frame.select('same scene',view,3)
                crossings+=current is not previous;previous=current
            counts[padding]=crossings
        self.assertEqual(counts,{96:4,160:3,256:2})
