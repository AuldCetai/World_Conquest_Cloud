"""Focused independent geometry/integration checks, not the historical suite."""
import json,sys,py_compile,unittest,hashlib,base64,zlib,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.southward_v216 import STAGE,dump
from tools.us_states_v186 import geometry,U,parts
from core.map_data import read_map_records
from shapely.geometry import Point
from PIL import Image,ImageDraw

def main():
    report=json.loads((STAGE/'report.json').read_text(encoding='utf-8-sig'));base=ROOT
    if hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest()!=report['source_sha256']:
        # Also rerunnable after integration: restore only these baseline inputs
        # into a protected, archive-excluded fixture, never over the live game.
        base=ROOT/'validation_current/southward_v216_before_candidate'
        files=['maps/world_1400/province_polygons.json','maps/world_1400/wc_world_map.txt','data/countries/wc_country_tags_1400.json']+['data/scenarios/'+f for f in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')]
        baseline=json.loads((ROOT/'BASELINE_V215.json').read_text(encoding='utf-8-sig'))
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v215.zip') as archive:
            for name in files:
                data=archive.read('World_Conquest_v215/'+name);assert hashlib.sha256(data).hexdigest()==baseline['sha256'][name]
                target=base/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    before=json.loads((base/'maps/world_1400/province_polygons.json').read_text(encoding='utf-8-sig'));after=json.loads((STAGE/'maps/world_1400/province_polygons.json').read_text(encoding='utf-8-sig'))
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
        def test_coastal_edges_receive_actual_curvature(self):
            from shapely.geometry import box,LineString
            from shapely.ops import linemerge
            from tools.southern_prototype_v185 import organic_cells
            from tools.geographic_borders_v166 import parts_lines
            import statistics
            deviations=[]
            for bounded in (False,True):
                _,cells,_=organic_cells(box(0,0,100,24),6,minimum_area=12,roughness=1,bounded_edges=bounded,seed=55);local=[]
                for i,a in enumerate(cells):
                    for b in cells[i+1:]:
                        lines=parts_lines(a.boundary.intersection(b.boundary))
                        if len(lines)>1:lines=parts_lines(linemerge(lines))
                        for line in lines:
                            if line.length>15:local.append(line.hausdorff_distance(LineString([line.coords[0],line.coords[-1]])))
                deviations.append(statistics.median(local))
                self.assertLess(U(cells).symmetric_difference(box(0,0,100,24)).area,1e-6)
            self.assertGreater(deviations[1],.7);self.assertGreater(deviations[1],deviations[0]*3)
        def test_existing_default_authoring_style_unchanged(self):
            from shapely.geometry import box
            from tools.southern_prototype_v185 import organic_cells
            # Golden output captured from the unchanged v215 authoring helper,
            # with this release's GEOS/Shapely environment. Opt-in style only.
            _,cells,_=organic_cells(box(0,0,50,40),7,minimum_area=5,seed=55)
            self.assertEqual(hashlib.sha256(b''.join(g.wkb for g in cells)).hexdigest(),'89a0a3d378414d16b84488579c25933fc0befdc62768917dbe4e8953da7ebb95')
        def test_regional_limits_and_standard_ids(self):
            self.assertEqual(set(newrows)-set(oldrows),added);self.assertTrue(added);self.assertFalse(set(oldrows)-set(newrows));self.assertTrue(all(__import__('re').fullmatch(r'WLD-\d{6}',p) for p in newrows));self.assertEqual(sorted(added),[f'WLD-{i:06d}' for i in range(3636,3636+len(added))]);self.assertEqual(len(new)-len(old),len(added))
            for k,n in report['budgets']['before'].items():self.assertLessEqual(report['budgets']['after'][k],__import__('math').floor(n*1.15),k)
        def test_coverage_and_no_overlap(self):
            self.assertLess(metrics['coverage_error'],1e-6);self.assertLess(abs(metrics['overlap_area']),1e-6)
        def test_valid_polygons_and_interior_locations(self):
            for p,g in new.items():
                self.assertTrue(g.is_valid,p);self.assertGreaterEqual(g.area,7.99 if p in added and json.loads(newrows[p][12]).get('impassable') else min(10,old[p].area*.4) if p in old else 11.99,p);self.assertTrue(g.covers(Point(*newrows[p][2:4])),p)
        def test_no_new_disconnected_fragments(self):
            # Tiny inherited shoreline islets may be attached to a mainland ID;
            # no newly introduced substantial detached component is permitted.
            for p,g in new.items():
                for piece in sorted(parts(g),key=lambda a:-a.area)[1:]:
                    if piece.area<1e-8 or json.loads(newrows[p][12]).get('impassable'):continue
                    front=U(list(old.values()))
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
            for p in selected:
                self.assertEqual(oldrows[p][4],newrows[p][4],p)
                self.assertEqual(json.loads(oldrows[p][10])['tag'],json.loads(newrows[p][10])['tag'],p)
            metrics['owner_area_changes']={}
            for tag in {r[4] for r in oldrows.values()}:
                a=U([g for p,g in old.items() if oldrows[p][4]==tag]);b=U([g for p,g in new.items() if newrows[p][4]==tag]);loss=sum(a.intersection(g).area for p,g in new.items() if p in added and json.loads(newrows[p][12]).get('impassable'))
                delta=abs(a.area-b.area);
                if delta>1e-8:metrics['owner_area_changes'][tag]=delta
                self.assertLessEqual(delta,loss+max(8,a.area*.05),tag)
        def test_links_symmetric_and_no_isolation(self):
            for p,r in newrows.items():
                neighbors=r[5].split(';') if r[5] else []
                for q in neighbors:self.assertIn(p,newrows[q][5].split(';'),(p,q))
                if p in changed and not json.loads(r[12]).get('impassable'):self.assertTrue(neighbors,p)
            def components(rs):
                todo={p for p,r in rs.items() if r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable')};out=[]
                while todo:
                    root=min(todo);seen={root};queue=[root];todo.remove(root)
                    while queue:
                        for q in set(rs[queue.pop()][5].split(';'))&todo:seen.add(q);queue.append(q);todo.remove(q)
                    out.append(seen)
                return out
            after_components=components(newrows);membership={p:i for i,g in enumerate(after_components) for p in g}
            for group in components(oldrows):
                surviving=[p for p in group if p in membership]
                self.assertLessEqual(len({membership[p] for p in surviving}),1,('New land graph split',surviving[:8]))
            for p in report['new_ids']:
                if json.loads(newrows[p][12]).get('impassable'):self.assertFalse(newrows[p][5],p);self.assertEqual(newrows[p][4],'Neutral')
        def test_curved_regional_rebuild(self):
            self.assertTrue(all(q['amplitude'] is None or q['amplitude']>0 for q in report['partition_modes']))
        def test_connection_metadata_resolves_existing_edges(self):
            metadata=json.loads((STAGE/'data/content/wc_connection_types.json').read_text(encoding='utf-8-sig'))
            for key in metadata:
                if key.startswith('WLD-'):
                    p,q=key.split('|');self.assertIn(q,newrows[p][5].split(';'),key)
        def test_catalogs_and_local_area_preservation(self):
            from core.intelligence import RegionCatalog
            from core.areas import AreaCatalog
            regions=json.loads((STAGE/'data/scenarios/regions.json').read_text(encoding='utf-8-sig'))
            areas=json.loads((STAGE/'data/scenarios/areas.json').read_text(encoding='utf-8-sig'));names=json.loads((STAGE/'data/scenarios/province_names.json').read_text(encoding='utf-8-sig'));profiles=json.loads((STAGE/'data/scenarios/historical_demographics_1400.json').read_text(encoding='utf-8-sig'))
            ts={p:(r[2],r[3],r[1]) for p,r in newrows.items()};rc=RegionCatalog(regions['maps']['world_1400'],ts);AreaCatalog(areas['maps']['world_1400'],rc,ts)
            for p in added:self.assertTrue(names['maps']['world_1400'][p]);self.assertIn(p,profiles['maps']['world_1400'])
            for filename in ('regions.json','areas.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
                a=json.loads((base/'data/scenarios'/filename).read_text(encoding='utf-8-sig'));b=json.loads((STAGE/'data/scenarios'/filename).read_text(encoding='utf-8-sig'))
                for m in ('japan_1400','north_america'):self.assertEqual(a['maps'][m],b['maps'][m])
            original_areas=json.loads((base/'data/scenarios/areas.json').read_text(encoding='utf-8-sig'))['maps']['world_1400']['areas']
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
            countries=json.loads((base/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8-sig'))['countries']
            for c in countries:
                p=c.get('capital_provinces',{}).get('world_1400')
                if p in changed:self.assertEqual(newrows[p][4],c['tag']);self.assertTrue(new[p].covers(Point(*newrows[p][2:4])))
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    # Same coast/envelope and scale in each paired regional preview.
    colors={tag:tuple(70+b%130 for b in hashlib.sha256(tag.encode()).digest()[:3]) for tag in {r[4] for r in oldrows.values()}}
    for region in report['budgets']['before']:
        after_ids=[p for p in changed if report['states'][p]==region]
        # Source donor membership is recorded independently from the new cells.
        before_ids=report['region_source_ids'][region]
        envelope=U([old[p] for p in before_ids]);bounds=envelope.bounds;scale=min(8,1100/max(bounds[2]-bounds[0],bounds[3]-bounds[1]));w=int((bounds[2]-bounds[0])*scale)+50;h=int((bounds[3]-bounds[1])*scale)+60
        image=Image.new('RGB',(w*2,h),'#142b3a');draw=ImageDraw.Draw(image)
        for panel,(ids,shapes,rs,title) in enumerate(((before_ids,old,oldrows,'v215 before'),(after_ids,new,newrows,'v216 rebuilt'))):
            draw.text((panel*w+15,8),region+' - '+title,fill='white')
            for p in ids:
                for part in parts(shapes[p]):
                    xy=[(panel*w+25+(x-bounds[0])*scale,35+(y-bounds[1])*scale) for x,y in part.exterior.coords]
                    draw.polygon(xy,fill='#29333a' if json.loads(rs[p][12]).get('impassable') else colors[rs[p][4]],outline='#18262b',width=2)
                    for hole in part.interiors:draw.polygon([(panel*w+25+(x-bounds[0])*scale,35+(y-bounds[1])*scale) for x,y in hole.coords],fill='#29333a')
        image.save(ROOT/f'validation_current/southward_v216_{region.lower()}_before_after.png')
    compiled=['tools/southward_v216.py','tools/validate_southward_v216.py','tools/southern_prototype_v185.py','tools/package_v216.py','world_conquest_v065_game.py','tests/native_areas_markets.py','tests/native_southward_v216.py','tests/native_pixels_v216.py']
    for f in compiled:py_compile.compile(str(ROOT/f),doraise=True)
    dump(ROOT/'validation_current/focused_tests_v216.json',dict(passed=result.wasSuccessful(),tests_run=result.testsRun,compilation=True,metrics=metrics,failures=[(str(t),e) for t,e in result.failures],errors=[(str(t),e) for t,e in result.errors],historical_suite_run=False))
    print(json.dumps({k:v for k,v in metrics.items() if k not in ('partition_modes','owner_area_changes')}),flush=True)
    if not result.wasSuccessful():raise SystemExit(1)

if __name__=='__main__':main()
