"""Focused checks of the published coastal network and shared inland borders."""
import collections, hashlib, json, unittest, zlib
from pathlib import Path
import shapely as g
from regional_density_rebuild import ROOT, read, shape

class CoastalRestoration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json');cls.ps=cls.w['provinces']
        cls.geo=read(ROOT/'data/regions/seaways/geometry.json')
        cls.water={i:g.from_wkb(bytes.fromhex(value)) for i,value in json.loads(zlib.decompress((ROOT/'data/regions/seaways/water_geometry.json.z').read_bytes())).items()}
        source=read(ROOT/'data/scenarios/japan_1400/polygons_current.json')['polygons']
        for m in cls.w['region_modules']:
            if m['id']!='seaways':source.update(read(ROOT/m['geometry'].removeprefix('res://'))['polygons'])
        cls.land={i:shape(source[i]) for i,p in cls.ps.items() if not p.get('water')}
    def test_land_unchanged(self):
        guards=json.loads(zlib.decompress((ROOT/'reports/seaways_v273/land_guards.json.z').read_bytes()))
        self.assertEqual(len(self.land),7889);self.assertEqual(set(self.land),set(guards))
        for i in self.land:
            stable={k:v for k,v in self.ps[i].items() if k not in ('neighbors','sea_id')}
            self.assertEqual(hashlib.sha256(json.dumps(stable,sort_keys=True).encode()).hexdigest(),guards[i],i)
        keys=read(ROOT/"data/content/country_governance.json")["mandate"]["great_wall_key_provinces"]
        self.assertEqual(set(keys),{v["pid"] for v in read(ROOT/"data/regions/ming/frontier.json")["gates"].values()})
        self.assertTrue(set(keys)<=set(self.land))
    def test_no_water_overlaps(self):
        ids=list(self.water);shapes=list(self.water.values());tree=g.STRtree(shapes)
        land_tree=g.STRtree(list(self.land.values()));lands=list(self.land.values())
        for i,s in enumerate(shapes):
            self.assertTrue(s.is_valid,ids[i])
            for j in tree.query(s,predicate='intersects'):
                if int(j)>i:self.assertLess(s.intersection(shapes[int(j)]).area,1e-7,(ids[i],ids[int(j)]))
            for j in land_tree.query(s,predicate='intersects'):
                # Original land coordinates have more precision than the .0001
                # shared-edge lattice; subpixel coverage is tested separately.
                self.assertLess(s.intersection(lands[int(j)]).area,.02,ids[i])
        self.assertEqual(self.w['coastal_seaways']['width'],65*1.2)
    def test_links_visibility_and_names(self):
        self.assertEqual(sum(p.get('name')=='Arctic Sea' for p in self.ps.values()),1)
        self.assertEqual(sum(p.get('terrain')=='Ocean' for p in self.ps.values()),1)
        names=[]
        for i,p in self.ps.items():
            self.assertRegex(i,r'^JPN-\d{6}$')
            for n in p['neighbors']:
                self.assertIn(n,self.ps);self.assertIn(i,self.ps[n]['neighbors'])
            if i in self.water:
                self.assertFalse(p['travel_neighbors']);names.append(p['name']);self.assertTrue(p['name'].isascii())
            else:
                for n in p.get('travel_neighbors',[]):self.assertNotIn(n,self.water)
        self.assertEqual(len(names),len(set(names)))
        # All playable coast/island sea cells form an exploration network.
        coast={i for i in self.water if self.ps[i]['terrain']!='Ocean'}
        todo=[next(iter(coast))];seen=set()
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i);todo.extend(n for n in self.ps[i]['neighbors'] if n in coast and n not in seen)
        self.assertEqual(seen,coast)
        for known in self.w['initial_known_water'].values():self.assertTrue(set(known)<=set(self.water))
    def test_ocean_does_not_enter_inland_seams(self):
        for i in ['JPN-000440','JPN-000283']:
            self.assertFalse(any(n in self.water for n in self.ps[i]['neighbors']),i)
        ports=set(read(ROOT/'data/scenarios/japan_1400/coastal_ports.json')['coastal_provinces'])
        for i,p in self.ps.items():
            if i in self.water or not p.get('habitable',False) or p.get('impassable',False):continue
            if any(n in self.water for n in p['neighbors']):self.assertIn(i,ports,i)
    def test_cross_generation_national_borders(self):
        self.assertTrue(self.w['authoritative_region_borders'])
        interfaces=collections.Counter();national=0
        for row in self.geo['render_edges']:
            a,b=row[4:]
            if a not in self.land or b not in self.land:continue
            pa,pb=self.ps[a],self.ps[b]
            if pa['owner']!=pb['owner']:
                national+=1
                if pa.get('region_pack','')!=pb.get('region_pack',''):
                    interfaces[tuple(sorted([pa.get('region_pack','Japan'),pb.get('region_pack','Japan')]))]+=1
        self.assertGreater(national,1000);self.assertTrue(interfaces)
        for module in self.w['region_modules']:
            data=read(ROOT/module['geometry'].removeprefix('res://'))
            self.assertEqual(hashlib.sha256((ROOT/module['geometry'].removeprefix('res://')).read_bytes()).hexdigest(),module['sha256'])
            if module['id']!='seaways':self.assertFalse(data['render_edges'])
        print('Cross-pack national segments:',dict(interfaces))
    def test_independent_shared_edge_coverage(self):
        # Derive expected interfaces directly from polygons, independently of
        # their authored neighbour tables and the baked edge-owner annotations.
        ids=list(self.land);shapes=[g.set_precision(self.land[i],.0001) for i in ids]
        tree=g.STRtree(shapes);rendered=collections.defaultdict(list)
        for row in self.geo['render_edges']:
            if row[4] in self.land and row[5] in self.land:
                rendered[tuple(sorted(row[4:]))].append(g.LineString([row[:2],row[2:4]]))
        checked=0
        for j,s in enumerate(shapes):
            for k in tree.query(s,predicate='intersects'):
                k=int(k)
                if k<=j:continue
                a,b=ids[j],ids[k];pa,pb=self.ps[a],self.ps[b]
                if pa['owner']==pb['owner'] or pa.get('region_pack')==pb.get('region_pack'):continue
                expected=s.boundary.intersection(shapes[k].boundary)
                if expected.length<=.001:continue
                lines=rendered.get(tuple(sorted([a,b])),[])
                self.assertTrue(lines,(a,b,expected.length))
                missing=expected.difference(g.union_all(lines).buffer(.0003)).length
                self.assertLess(missing,.001,(a,b,missing));checked+=1
        self.assertGreater(checked,20)
        print('Independently covered national interfaces:',checked)

if __name__=='__main__':unittest.main(verbosity=2)
