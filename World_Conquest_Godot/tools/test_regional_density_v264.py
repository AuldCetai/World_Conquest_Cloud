"""Focused data/continuity checks for the current Japan-branch rebuild."""
import collections
import hashlib
import json
from pathlib import Path
import re
import unittest
import zlib
import numpy as np
import shapely as g

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_bytes())


class RebuiltMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world=read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json')
        cls.ps=cls.world['provinces']
        cls.audit=read(ROOT/'reports/regional_density_v264/summary.json')
        cls.modules=[read(ROOT/m['geometry'].removeprefix('res://')) for m in cls.world['region_modules']]
        raw=json.loads(zlib.decompress((ROOT/'data/regions/seaways/water_geometry.json.z').read_bytes()))
        cls.water={i:g.from_wkb(bytes.fromhex(value)) for i,value in raw.items()}

    def test_exact_regional_counts_and_standard_ids(self):
        from regional_density_rebuild import region,RATIOS
        for name,ratio in RATIOS.items():
            count=sum(region(p)==name and not p['water'] for p in self.ps.values())
            self.assertEqual(count,round(self.audit['counts'][name]['before']*ratio))
        self.assertTrue(all(re.fullmatch(r'JPN-\d{6}',i) and p['id']==i for i,p in self.ps.items()))

    def test_population_and_owner_totals_preserved(self):
        self.assertEqual(self.audit['population_before'],self.audit['population_after'])
        self.assertEqual(self.audit['population_by_owner_before'],self.audit['population_by_owner_after'])
        self.assertEqual(sum(p.get('rural',0)+p.get('urban',0) for p in self.ps.values()),self.audit['population_before'])
        for tag,c in self.world['countries'].items():
            if c.get('capital'):
                self.assertIn(c['capital'],self.ps)
                self.assertEqual(self.ps[c['capital']]['owner'],tag)

    def test_connections_areas_and_markets_have_no_retired_ids(self):
        for i,p in self.ps.items():
            for other in p['neighbors']:
                self.assertIn(other,self.ps);self.assertNotEqual(other,i)
                self.assertIn(i,self.ps[other]['neighbors'])
            for other in p.get('travel_neighbors',[]):
                self.assertFalse(p['water'] or self.ps[other]['water'])
            if not p['water'] and p.get('area') in self.world['areas']:
                self.assertIn(i,self.world['areas'][p['area']]['provinces'])
        for market in self.world['market_centres'].values():self.assertIn(market['province'],self.ps)

    def test_all_geometry_ids_checksums_and_centres(self):
        geometry={}
        entry=next(e for e in read(ROOT/'data/scenarios/index.json')['scenarios'] if e['id']=='japan_1400')
        self.assertEqual(entry['geometry_sha256'],hashlib.sha256((ROOT/entry['polygons'].removeprefix('res://')).read_bytes()).hexdigest())
        geometry.update(read(ROOT/entry['polygons'].removeprefix('res://'))['polygons'])
        for spec,module in zip(self.world['region_modules'],self.modules):
            self.assertEqual(hashlib.sha256((ROOT/spec['geometry'].removeprefix('res://')).read_bytes()).hexdigest(),spec['sha256'])
            self.assertFalse(geometry.keys()&module['polygons'].keys());geometry.update(module['polygons'])
            for row in module['render_edges']:
                self.assertIn(row[4],self.ps)
                if row[5]:self.assertIn(row[5],self.ps)
        self.assertEqual(set(geometry),set(self.ps))
        for i,rings in geometry.items():
            if self.ps[i]['water']:continue
            cell=g.union_all([g.Polygon(r) for r in rings])
            self.assertTrue(cell.is_valid,i)
            self.assertTrue(cell.covers(g.Point(self.ps[i]['x'],self.ps[i]['y'])),i)

    def test_coastal_seas_no_microfragments_and_one_arctic(self):
        self.assertEqual(sum(p['name']=='Arctic Sea' for p in self.ps.values()),1)
        self.assertEqual(set(self.water),{i for i,p in self.ps.items() if p['water']})
        self.assertTrue(all(p.is_valid and p.area>=40 for p in self.water.values()))
        # Every water polygon is part of the same map/exploration network.
        seen=set();todo=[next(iter(self.water))]
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i);todo.extend(n for n in self.ps[i]['neighbors'] if n in self.water and n not in seen)
        self.assertEqual(seen,set(self.water))

    def test_binary_road_lookup_slots_remain_valid(self):
        for module in self.modules:
            plan=module.get('road_mesh',{})
            if not plan:continue
            self.assertTrue(all(i in self.ps for i in plan['ids']))
            raw=(ROOT/plan['path'].removeprefix('res://')).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),plan['sha256'])
            for name,section in plan.items():
                if not isinstance(section,list) or len(section)!=3 or not all(isinstance(v,(int,float)) for v in section):continue
                records=np.frombuffer(raw,dtype='<f4',count=int(section[1])*6,offset=int(section[0])).reshape(-1,6)
                if len(records):self.assertLess(int(records[:,4].max()),len(plan['ids']))

    def test_exact_water_partition_does_not_overlap_land_or_itself(self):
        water=g.union_all(list(self.water.values()))
        self.assertLess(abs(sum(p.area for p in self.water.values())-water.area), .01)
        entry=next(e for e in read(ROOT/'data/scenarios/index.json')['scenarios'] if e['id']=='japan_1400')
        polygons=dict(read(ROOT/entry['polygons'].removeprefix('res://'))['polygons'])
        for module in self.modules:polygons.update(module['polygons'])
        land=g.union_all([g.Polygon(ring) for i,rings in polygons.items()
                          if not self.ps[i]['water'] for ring in rings])
        # Published picking rings fill a few pre-existing hairline holes while
        # WKB retains them. Allow only sub-grid-width slivers: at 12x this
        # 0.0004-unit width is <0.005 pixels, not a province-sized overlap.
        overlap=g.intersection(water,land)
        self.assertLess(overlap.area, .5)
        self.assertLess(overlap.buffer(-.0002).area, .000001)

    def test_svg_replacement_and_live_asset_paths(self):
        self.assertEqual(list((ROOT/'Assets').rglob('*.svg')),[])
        for path in (ROOT/'ui').glob('*.gd'):
            self.assertNotIn('.svg',path.read_text(encoding='utf-8'),str(path))
        index=read(ROOT/'Assets/flags/vector/index.json')
        for entry in index['flags'].values():self.assertTrue((ROOT/entry['vector']).is_file())


if __name__=='__main__':unittest.main()
