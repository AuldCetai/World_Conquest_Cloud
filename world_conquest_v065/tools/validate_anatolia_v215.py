"""Focused independent geometry/integration checks, not the historical suite."""
import json,sys,py_compile,unittest,hashlib,base64,zlib,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.anatolia_v215 import STAGE,dump
from tools.us_states_v186 import geometry,U,parts
from core.map_data import read_map_records
from shapely.geometry import Point
from PIL import Image,ImageDraw

def main():
    report=json.loads((STAGE/'report.json').read_text());base=ROOT
    if hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest()!=report['source_sha256']:
        # Also rerunnable after integration: restore only these baseline inputs
        # into a protected, archive-excluded fixture, never over the live game.
        base=ROOT/'validation_current/anatolia_v215_before_candidate'
        files=['maps/world_1400/province_polygons.json','maps/world_1400/wc_world_map.txt','data/countries/wc_country_tags_1400.json']+['data/scenarios/'+f for f in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')]
        baseline=json.loads((ROOT/'BASELINE_V214.json').read_text())
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v214.zip') as archive:
            for name in files:
                data=archive.read('World_Conquest_v214/'+name);assert hashlib.sha256(data).hexdigest()==baseline['sha256'][name]
                target=base/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    before=json.loads((base/'maps/world_1400/province_polygons.json').read_text());after=json.loads((STAGE/'maps/world_1400/province_polygons.json').read_text())
    def rows(root):
        path=root/'maps/world_1400/wc_world_map.txt';read_map_records(path)
        result={}
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if '|' in line and not line.startswith((';','#')):
                r=[v.strip() for v in line.split('|')];r[2:4]=map(float,r[2:4]);result[r[0]]=r
        return result
    oldrows,newrows=rows(base),rows(STAGE);selected=set(report['original_ids']);changed=set(report['changed_ids']);added=set(report['new_ids'])
    old={p:geometry(before['polygons'][p]) for p in selected};new={p:geometry(after['polygons'][p]) for p in changed};mask=U(list(old.values()));merged=U(list(new.values()))
    metrics=dict(land_before=sum(r[1] not in ('Sea Zone','Ocean') for r in oldrows.values()),land_after=sum(r[1] not in ('Sea Zone','Ocean') for r in newrows.values()),region_before=len(old),region_after=len(new),coverage_error=mask.symmetric_difference(merged).area,overlap_area=sum(g.area for g in new.values())-merged.area,minimum_area=min(g.area for g in new.values()),partition_modes=report['partition_modes'])
    class Checks(unittest.TestCase):
        def test_existing_default_authoring_style_unchanged(self):
            from shapely.geometry import box
            from tools.southern_prototype_v185 import organic_cells
            # Golden output captured from the unchanged v214 authoring helper,
            # with this release's GEOS/Shapely environment. Opt-in style only.
            _,cells,_=organic_cells(box(0,0,50,40),7,minimum_area=5,seed=55)
            self.assertEqual(hashlib.sha256(b''.join(g.wkb for g in cells)).hexdigest(),'89a0a3d378414d16b84488579c25933fc0befdc62768917dbe4e8953da7ebb95')
        def test_exact_six_and_stable_ids(self):
            self.assertEqual(set(newrows)-set(oldrows),added);self.assertEqual(len(added),6);self.assertFalse(set(oldrows)-set(newrows));self.assertEqual(len(new)-len(old),6)
        def test_coverage_and_no_overlap(self):
            self.assertLess(metrics['coverage_error'],1e-6);self.assertLess(abs(metrics['overlap_area']),1e-6)
        def test_valid_polygons_and_interior_locations(self):
            for p,g in new.items():
                self.assertTrue(g.is_valid,p);self.assertGreater(g.area,10,p);self.assertTrue(g.covers(Point(*newrows[p][2:4])),p)
        def test_no_new_disconnected_fragments(self):
            # Tiny inherited shoreline islets may be attached to a mainland ID;
            # no newly introduced substantial detached component is permitted.
            for p,g in new.items():
                for piece in sorted(parts(g),key=lambda a:-a.area)[1:]:
                    if piece.area<1e-8:continue
                    front=U([s for q,s in old.items() if oldrows[q][4]==newrows[p][4]])
                    inherited=min(parts(front),key=lambda s:s.symmetric_difference(piece).area)
                    self.assertLess(inherited.symmetric_difference(piece).area,1e-5,p)
        def test_coasts_water_and_outside_geometry_unchanged(self):
            for p,rings in before['polygons'].items():
                if p not in selected:self.assertEqual(rings,after['polygons'][p],p)
            self.assertEqual(before['water_raster_cache'],after['water_raster_cache'])
            for p,rings in before['land_raster_cache']['polygons'].items():
                if p not in selected:self.assertEqual(rings,after['land_raster_cache']['polygons'][p],p)
        def test_outside_province_data_unchanged(self):
            for p,r in oldrows.items():
                if p not in selected:self.assertEqual(r[:5]+r[6:],newrows[p][:5]+newrows[p][6:],p)
        def test_owner_controller_fronts(self):
            key_of=lambda r:(r[4],json.loads(r[10])['tag'])
            keys={key_of(oldrows[p]) for p in selected}
            for key in keys:
                a=U([g for p,g in old.items() if key_of(oldrows[p])==key]);b=U([g for p,g in new.items() if key_of(newrows[p])==key]);self.assertLess(a.symmetric_difference(b).area,1e-5,str(key))
        def test_links_symmetric_and_no_isolation(self):
            for p,r in newrows.items():
                neighbors=r[5].split(';') if r[5] else []
                for q in neighbors:self.assertIn(p,newrows[q][5].split(';'),(p,q))
                if p in changed:self.assertTrue(neighbors,p)
            seen={min(changed)};todo=list(seen)
            while todo:
                for p in set(newrows[todo.pop()][5].split(';'))&changed-seen:seen.add(p);todo.append(p)
            self.assertEqual(seen,changed,'Anatolian mainland land graph must stay connected')
        def test_curved_regional_rebuild(self):
            self.assertTrue(all(q['amplitude'] is None or q['amplitude']>0 for q in report['partition_modes']))
        def test_catalogs_and_local_area_preservation(self):
            from core.intelligence import RegionCatalog
            from core.areas import AreaCatalog
            regions=json.loads((STAGE/'data/scenarios/regions.json').read_text())
            areas=json.loads((STAGE/'data/scenarios/areas.json').read_text());names=json.loads((STAGE/'data/scenarios/province_names.json').read_text());profiles=json.loads((STAGE/'data/scenarios/historical_demographics_1400.json').read_text())
            ts={p:(r[2],r[3],r[1]) for p,r in newrows.items()};rc=RegionCatalog(regions['maps']['world_1400'],ts);AreaCatalog(areas['maps']['world_1400'],rc,ts)
            for p in added:self.assertTrue(names['maps']['world_1400'][p]);self.assertIn(p,profiles['maps']['world_1400'])
            for filename in ('regions.json','areas.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
                a=json.loads((base/'data/scenarios'/filename).read_text());b=json.loads((STAGE/'data/scenarios'/filename).read_text())
                for m in ('japan_1400','north_america'):self.assertEqual(a['maps'][m],b['maps'][m])
            original_areas=json.loads((base/'data/scenarios/areas.json').read_text())['maps']['world_1400']['areas']
            for key,a in original_areas.items():
                if not selected.intersection(a['provinces']):self.assertEqual(a,areas['maps']['world_1400']['areas'][key],key)
        def test_cache_source_and_border_indices(self):
            from renderer_next.source import land_fill_cache,water_fill_cache
            self.assertTrue(land_fill_cache(after,newrows));self.assertTrue(water_fill_cache(after,newrows))
            self.assertEqual(after['render_borders']['ids_sha256'],hashlib.sha256('\n'.join(sorted(newrows)).encode()).hexdigest())
            import numpy as np
            b=np.frombuffer(zlib.decompress(base64.b64decode(after['render_borders']['data'])),dtype='<f4').reshape(-1,6)
            self.assertTrue(np.isfinite(b).all());self.assertTrue((b[:,4]>=0).all());self.assertTrue((b[:,4:6]<len(newrows)).all())
        def test_capitals_remain_owned_and_located(self):
            countries=json.loads((base/'data/countries/wc_country_tags_1400.json').read_text())['countries']
            for c in countries:
                p=c.get('capital_provinces',{}).get('world_1400')
                if p in changed:self.assertEqual(newrows[p][4],c['tag']);self.assertTrue(new[p].covers(Point(*newrows[p][2:4])))
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    # High-resolution before/after authoring preview; same unchanged envelope.
    bounds=mask.bounds;scale=8;w=int((bounds[2]-bounds[0])*scale)+50;h=int((bounds[3]-bounds[1])*scale)+60
    colors={tag:tuple(70+b%130 for b in hashlib.sha256(tag.encode()).digest()[:3]) for tag in {r[4] for r in oldrows.values()}}
    image=Image.new('RGB',(w*2,h),'#142b3a')
    for panel,(shapes,rs,title) in enumerate(((old,oldrows,'v214 â€” before (44)'),(new,newrows,'v215 â€” rebuilt (50)'))):
        draw=ImageDraw.Draw(image);draw.text((panel*w+15,8),title,fill='white')
        for p,g in shapes.items():
            for part in parts(g):draw.polygon([(panel*w+25+(x-bounds[0])*scale,35+(y-bounds[1])*scale) for x,y in part.exterior.coords],fill=colors[rs[p][4]],outline='#18262b',width=2)
    image.save(ROOT/'validation_current/anatolia_v215_before_after.png')
    compiled=['tools/anatolia_v215.py','tools/validate_anatolia_v215.py','tools/southern_prototype_v185.py','tools/package_v215.py','world_conquest_v065_game.py','tests/native_areas_markets.py','tests/native_anatolia_v215.py','tests/native_pixels_v215.py']
    for f in compiled:py_compile.compile(str(ROOT/f),doraise=True)
    dump(ROOT/'validation_current/focused_tests_v215.json',dict(passed=result.wasSuccessful(),tests_run=result.testsRun,compilation=True,metrics=metrics,failures=[(str(t),e) for t,e in result.failures],errors=[(str(t),e) for t,e in result.errors],historical_suite_run=False))
    print(json.dumps(metrics),flush=True)
    if not result.wasSuccessful():raise SystemExit(1)

if __name__=='__main__':main()
