"""Only restored-Australia data, water topology, visibility and background checks."""
import hashlib,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from core.map_data import read_map_records,read_location_properties
from core.location_titles import read_location_titles
from renderer_next.source import load_map,initial_observation,definitions
from renderer_next.background import Background

class AustraliaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tools.australia_testing import geometry_tools
        Polygon,_,union=geometry_tools();cls.Polygon=Polygon;cls.union=staticmethod(union)
        path=ROOT/'maps/world_1400/wc_world_map.txt'
        cls.rows={r[0]:r for r in read_map_records(path)[2]}
        cls.polygons=json.loads(path.with_name('province_polygons.json').read_text())['polygons']
        # The legacy continent label also covers five existing NZ/Pacific
        # locations. Scope restoration checks to the eight explicit additions.
        cls.au={p for p in cls.rows if p.startswith('Australia ')}
        cls.seas={p for p in cls.rows if p.startswith('Coastal Sea Australia ')}

    def shape(self,p):return self.union([self.Polygon(r).buffer(0) for r in self.polygons[p] if len(r)>=3])

    def test_eight_large_neutral_provinces_and_exact_land_total(self):
        self.assertEqual(len(self.au),8);self.assertIn('Australia Tasmania',self.au)
        self.assertEqual(sum(r[1] not in ('Sea Zone','Ocean') for r in self.rows.values()),definitions()['world_1400']['land_province_count'])
        self.assertEqual(len(self.rows),definitions()['world_1400']['province_count'])
        titles=read_location_titles(ROOT/'maps/world_1400/wc_world_map.txt')
        properties=read_location_properties(ROOT/'maps/world_1400/wc_world_map.txt')
        profiles=json.loads((ROOT/'data/scenarios/historical_demographics_1400.json').read_text())['maps']['world_1400']
        for p in self.au:
            self.assertEqual(self.rows[p][4],'Neutral');self.assertEqual(titles[p]['cores'],{});self.assertEqual(titles[p]['claims'],{})
            self.assertFalse(properties[p].get('uninhabited',False))
            self.assertEqual(profiles[p]['cultures'],{'Aboriginal Australian':100})
        # The seven mainland districts are physically connected; no sea crossing
        # is invented to Tasmania or another continent.
        seen={next(p for p in self.au if p!='Australia Tasmania')};front=list(seen)
        while front:
            for q in set(self.rows[front.pop()][5])&self.au-seen:seen.add(q);front.append(q)
        self.assertEqual(seen,self.au-{'Australia Tasmania'})

    def test_coastal_water_does_not_overlap_land_and_reaches_ocean(self):
        self.assertGreater(len(self.seas),0)
        land=self.union([self.shape(p) for p in self.au]);coast=self.union([self.shape(p) for p in self.seas])
        self.assertLess(land.intersection(coast).area,1e-7)
        for p in self.seas:
            shape=self.shape(p);self.assertEqual(shape.geom_type,'Polygon',p)
            seen={p};front=[p];ocean=False
            while front and not ocean:
                for q in self.rows[front.pop()][5]:
                    if self.rows[q][1]=='Ocean':ocean=True;break
                    if q not in seen and self.rows[q][1]=='Sea Zone':seen.add(q);front.append(q)
            self.assertTrue(ocean,p)
        # Existing oceans were clipped too; land must not sit over old water.
        for p,r in self.rows.items():
            if r[1] in ('Ocean','Sea Zone'):
                shape=self.shape(p)
                if shape.intersects(land):self.assertLess(shape.intersection(land).area,1e-7,p)

    def test_restored_geometry_is_initially_ti_and_uses_separate_baked_background(self):
        geometry,scene,path=load_map('world_1400');observed=initial_observation(geometry,scene,'SWED')
        for p in self.au|self.seas:self.assertEqual(observed.visibility[p],0,p)
        self.assertEqual(path.name,'world_1400_testing_background.png')
        restored=Background(path,geometry.size)
        original=Background(ROOT/'assets/backgrounds/world_1401_1350_background.png',geometry.size)
        self.assertEqual(restored.manifest['source_background_sha256'],hashlib.sha256(original.source.read_bytes()).hexdigest(),
                         'Source world background changed: rebuild the testing-world background too')
        from tools.australia_testing import supplement
        self.assertEqual(restored.manifest['australia_coastline_sha256'],supplement()['coastline_sha256'])
        p=self.rows['Australia Central Interior'];x,y=p[2]*4.5,p[3]*4.5
        key=('4.5',int(x)//512,int(y)//512);point=(int(x)%512,int(y)%512)
        self.assertNotEqual(restored.image(key).getpixel(point),original.image(key).getpixel(point))
        source_land={r[0] for r in read_map_records(ROOT/'maps/world_1401_1350/wc_world_map.txt')[2] if r[1] not in ('Sea Zone','Ocean')}
        self.assertFalse(self.au&source_land)

if __name__=='__main__':unittest.main()
