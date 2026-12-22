"""Focused continuity, reference and preservation checks for sea-only merging."""
import csv
import hashlib
import json
from pathlib import Path
import struct
import unittest
import zlib

import numpy as np
import shapely as g

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'reports/seazones_v265'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


class SeaMerge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world=read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json');cls.ps=cls.world['provinces']
        cls.audit=read(REPORT/'summary.json');cls.before=read(REPORT/'input_checks.json')
        cls.geo=read(ROOT/'data/regions/seaways/geometry.json')
        cls.water={i:g.from_wkb(bytes.fromhex(value)) for i,value in json.loads(zlib.decompress((ROOT/'data/regions/seaways/water_geometry.json.z').read_bytes())).items()}

    def test_target_count_ids_and_geographic_names(self):
        self.assertEqual(self.world['province_setup_revision'],265)
        self.assertEqual(self.audit['ordinary_after'],round(self.audit['ordinary_before']*.1))
        self.assertEqual(len(self.water),155);self.assertEqual(len(self.ps),5308)
        names=[]
        for i,s in self.water.items():
            self.assertRegex(i,r'^JPN-\d{6}$');self.assertEqual(self.ps[i]['id'],i)
            self.assertTrue(s.is_valid and not s.is_empty)
            self.assertLessEqual(s.distance(g.Point(self.ps[i]['x'],self.ps[i]['y'])),.0001,i)
            self.assertTrue(self.ps[i]['name'].isascii());self.assertNotIn('Coastal waters',self.ps[i]['name'])
            names.append(self.ps[i]['name'])
        self.assertEqual(len(set(names)),len(names))

    def test_arctic_and_physical_water_footprint_are_unchanged(self):
        arctic=self.audit['arctic_id']
        self.assertEqual(hashlib.sha256(self.water[arctic].wkb).hexdigest(),self.before['arctic_wkb_sha256'])
        self.assertEqual({k:v for k,v in self.ps[arctic].items() if k!='neighbors'},self.before['arctic_record'])
        old=g.from_wkb(zlib.decompress((REPORT/'before_water_footprint.wkb.z').read_bytes()))
        current=g.union_all(list(self.water.values()))
        self.assertLess(g.symmetric_difference(old,current).area,.001)
        self.assertLess(abs(sum(s.area for s in self.water.values())-current.area),.01)

    def test_land_records_geometry_and_coastal_links_are_preserved(self):
        guards=json.loads(zlib.decompress((REPORT/'land_guards.json.z').read_bytes()))
        self.assertEqual(set(guards),{i for i,p in self.ps.items() if not p['water']})
        for i,guard in guards.items():
            p=self.ps[i];stable={k:v for k,v in p.items() if k not in ('neighbors','sea_id')}
            self.assertEqual(hashlib.sha256(json.dumps(stable,sort_keys=True).encode()).hexdigest(),guard['sha256'],i)
            self.assertEqual(p['neighbors'],guard['neighbors'],i);self.assertEqual(p.get('sea_id'),guard['sea_id'],i)
        for pack in self.world['region_modules']:
            path=ROOT/pack['geometry'].removeprefix('res://')
            self.assertEqual(sha(path),pack['sha256'])
            if pack['id']!='seaways':self.assertEqual(hashlib.sha256(json.dumps(read(path),sort_keys=True).encode()).hexdigest(),self.before['expected_land_pack_semantics'][pack['id']])
        self.assertEqual(sha(ROOT/'data/scenarios/japan_1400/polygons_current.json'),self.before['base_polygons_sha256'])

    def test_no_retired_references_or_disconnected_exploration_network(self):
        with (REPORT/'retired_seazones.csv').open(encoding='utf-8-sig',newline='') as stream:retired={row['retired_id'] for row in csv.DictReader(stream)}
        self.assertEqual(len(retired),1378);self.assertFalse(retired&self.ps.keys())
        for i,p in self.ps.items():
            self.assertEqual(len(p['neighbors']),len(set(p['neighbors'])))
            for other in p['neighbors']:
                self.assertIn(other,self.ps);self.assertNotEqual(i,other);self.assertIn(i,self.ps[other]['neighbors'])
            if p['water']:self.assertEqual(p['travel_neighbors'],[])
        seen=set();todo=[next(iter(self.water))]
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i);todo.extend(n for n in self.ps[i]['neighbors'] if n in self.water and n not in seen)
        self.assertEqual(seen,set(self.water))
        for known in self.world['initial_known_water'].values():self.assertTrue(set(known)<=self.water.keys())
        for edge in self.geo['render_edges']:
            self.assertIn(edge[4],self.ps)
            if edge[5]:self.assertIn(edge[5],self.ps);self.assertNotEqual(edge[4],edge[5])

    def test_water_meshes_and_sailing_references_match_current_setup(self):
        self.assertEqual(set(self.geo['polygons']),set(self.water));self.assertEqual(set(self.geo['triangles']),set(self.water))
        for i,triangles in self.geo['triangles'].items():
            t=np.asarray(triangles).reshape(-1,3,2)
            a=t[:,1]-t[:,0];b=t[:,2]-t[:,0]
            area=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]).sum()*.5
            self.assertLess(abs(area-self.water[i].area),.01,i)
        raw=(ROOT/'data/regions/frontier/merchant_fleet.bin').read_bytes();size=struct.unpack_from('<I',raw,8)[0]
        info=json.loads(raw[12:12+size]);payload=raw[12+size:]
        self.assertEqual(hashlib.sha256(payload).hexdigest(),info['sha256']);self.assertEqual(len(info['routes']),75)
        self.assertTrue(set(info['seas'])-{''}<=self.water.keys())
        self.assertEqual(info['regions'],{m['id']:m['sha256'] for m in self.world['region_modules']})


if __name__=='__main__':unittest.main()
