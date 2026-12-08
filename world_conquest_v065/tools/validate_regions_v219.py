"""Focused independent geometry/integration tests for the three rebuilt regions."""
import base64,hashlib,json,math,py_compile,re,sys,unittest,zipfile,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v219 import STAGE,MAP,dump
from tools.us_states_v186 import geometry,U,parts
from shapely.geometry import Point,box

def rows(path):
    return {r[0]:r for line in path.read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}

def main():
    report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'));base=ROOT
    if hashlib.sha256((base/f'maps/{MAP}/province_polygons.json').read_bytes()).hexdigest()!=report['source_sha256']:
        base=ROOT/f'validation_current/{MAP}_v219_before_candidate'
        names=[f'maps/{MAP}/province_polygons.json',f'maps/{MAP}/wc_world_map.txt','data/countries/wc_country_tags_1400.json']+['data/scenarios/'+f for f in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json')]
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v218.zip') as archive:
            for name in names:
                target=base/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read('World_Conquest_v218/'+name))
    assert hashlib.sha256((base/f'maps/{MAP}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256']
    before=json.loads((base/f'maps/{MAP}/province_polygons.json').read_text(encoding='utf-8'));after=json.loads((STAGE/f'maps/{MAP}/province_polygons.json').read_text(encoding='utf-8'))
    oldrows,newrows=rows(base/f'maps/{MAP}/wc_world_map.txt'),rows(STAGE/f'maps/{MAP}/wc_world_map.txt')
    selected=set(report['original_ids']);changed=set(report['changed_ids']);old={p:geometry(before['polygons'][p]) for p in selected};new={p:geometry(after['polygons'][p]) for p in changed}
    mask=U(list(old.values()));merged=U(list(new.values()))
    metrics=dict(coverage_error=mask.symmetric_difference(merged).area,overlap_area=sum(g.area for g in new.values())-merged.area,land_after=sum(r[1] not in ('Sea Zone','Ocean') for r in newrows.values()),total=len(newrows),changed=len(changed),budgets=report['budgets'])
    class Checks(unittest.TestCase):
        def test_counts_standardized_ids_and_regional_limits(self):
            self.assertEqual(set(oldrows),set(newrows));self.assertFalse(report['new_ids']);self.assertFalse(report['removed_ids'])
            self.assertTrue(all(re.fullmatch(r'(WLD|JPN)-\d{6}',p) for p in newrows));self.assertEqual(len(newrows),len(oldrows))
            for k,n in report['budgets']['before'].items():
                self.assertEqual(report['budgets']['after'][k],n);self.assertLessEqual(report['budgets']['after'][k],math.floor(n*1.15))
        def test_exact_land_coverage_and_no_overlap(self):
            self.assertLess(metrics['coverage_error'],1e-6);self.assertLess(abs(metrics['overlap_area']),1e-6)
        def test_valid_polygons_interior_anchors_no_new_microprovinces(self):
            for p,g in new.items():
                self.assertTrue(g.is_valid,p);self.assertTrue(g.contains(Point(*map(float,newrows[p][2:4]))),p)
                self.assertGreaterEqual(g.area,min(10,old[p].area*.4),p)
        def test_no_new_detached_land_components(self):
            inherited=parts(mask)+[piece for g in old.values() for piece in parts(g)]
            for p,g in new.items():
                for piece in sorted(parts(g),key=lambda a:-a.area)[1:]:
                    if piece.area>1e-8:
                        # Area difference is a lower bound on symmetric difference.
                        candidates=[s for s in inherited if abs(s.area-piece.area)<1e-5]
                        self.assertTrue(candidates,p)
                        self.assertLess(min(s.symmetric_difference(piece).area for s in candidates),1e-5,p)
        def test_ids_stay_on_their_original_landmass(self):
            for key,ids in report['allocation_source_ids'].items():
                self.assertEqual(set(ids),{p for p,label in report['allocation_states'].items() if label==key},key)
                # Check the actual geographic envelope independently of the
                # stored assignment labels, allowing bounded front edits.
                domain=U([old[p] for p in ids]);buffers={}
                edits=report['geographic_province_fits']+report['national_fronts']['geographic_fits']+report['national_fronts']['cartographic_fits']
                for p in ids:
                    # Japanese map units differ from World. Derive the permitted
                    # local displacement from the actual bounded guide passes.
                    bound=3.01+sum(e.get('max_shift',e.get('amplitude',0)) for e in edits if p in e['provinces'])
                    if bound not in buffers:buffers[bound]=domain.buffer(bound)
                    self.assertLess(new[p].difference(buffers[bound]).area,1e-6,p)
        def test_ownership_controller_and_capital_preservation(self):
            for p in selected:
                self.assertEqual(newrows[p][4],oldrows[p][4],p);self.assertEqual(json.loads(newrows[p][10])['tag'],json.loads(oldrows[p][10])['tag'],p)
            countries=json.loads((base/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'))['countries']
            for country in countries:
                p=country.get('capital_provinces',{}).get(MAP)
                if p in changed:self.assertTrue(new[p].contains(Point(*map(float,oldrows[p][2:4]))),p)
        def test_unrelated_geometry_and_data_and_protected_terrain(self):
            for p in set(oldrows)-selected:
                self.assertEqual(before['polygons'][p],after['polygons'][p],p)
                self.assertEqual(oldrows[p][:5]+oldrows[p][6:],newrows[p][:5]+newrows[p][6:],p)
                if '--geometry-only' not in sys.argv and p in before['land_raster_cache']['polygons']:
                    self.assertEqual(before['land_raster_cache']['polygons'][p],after['land_raster_cache']['polygons'][p],p)
            self.assertEqual(before['water_raster_cache'],after['water_raster_cache'])
            for ids in report['protected'].values():
                for p in ids:
                    self.assertNotIn(p,changed);self.assertEqual(oldrows[p][:5]+oldrows[p][6:],newrows[p][:5]+newrows[p][6:],p)
                    self.assertEqual(before['polygons'][p],after['polygons'][p],p)
        def test_links_symmetric_and_no_new_land_graph_splits(self):
            for route in report.get('retained_source_routes',[]):
                a,b=route['provinces'];self.assertIn(b,oldrows[a][5].split(';'));self.assertIn(b,newrows[a][5].split(';'))
            for p,r in newrows.items():
                for q in filter(None,r[5].split(';')):self.assertIn(p,newrows[q][5].split(';'),(p,q))
                if p in changed:self.assertTrue(r[5],p)
                if json.loads(r[12]).get('impassable'):self.assertFalse(r[5],p)
            def components(rs):
                todo={p for p,r in rs.items() if r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable')};groups=[]
                while todo:
                    seen={min(todo)};todo-=seen;stack=list(seen)
                    while stack:
                        for p in set(filter(None,rs[stack.pop()][5].split(';')))&todo:seen.add(p);todo.remove(p);stack.append(p)
                    groups.append(seen)
                return groups
            membership={p:i for i,g in enumerate(components(newrows)) for p in g}
            for group in components(oldrows):self.assertEqual(len({membership[p] for p in group}),1)
        def test_internal_guides_and_national_fronts_are_applied(self):
            self.assertTrue(report['geographic_province_fits']);fronts=report['national_fronts']
            self.assertTrue(fronts['geographic_fits'] or fronts['cartographic_fits'])
            for edit in fronts['geographic_fits']+fronts['cartographic_fits']:
                a,b=edit['provinces'];self.assertNotEqual(newrows[a][4],newrows[b][4])
        def test_catalogue_coverage_and_unaffected_areas(self):
            from core.intelligence import RegionCatalog
            from core.areas import AreaCatalog
            catalogues={f:json.loads((STAGE/'data/scenarios'/f).read_text(encoding='utf-8')) for f in ('regions.json','areas.json','province_names.json','historical_demographics_1400.json','historical_markets.json')}
            territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in newrows.items()};regions=RegionCatalog(catalogues['regions.json']['maps'][MAP],territories)
            AreaCatalog(catalogues['areas.json']['maps'][MAP],regions,territories)
            for f,after_catalogue in catalogues.items():
                original=json.loads((base/'data/scenarios'/f).read_text(encoding='utf-8'))
                for m in set(('world_1400','japan_1400','north_america'))-{MAP}:self.assertEqual(original['maps'][m],after_catalogue['maps'][m],(f,m))
            oldareas=json.loads((base/'data/scenarios/areas.json').read_text(encoding='utf-8'))['maps'][MAP]['areas']
            for key,area in oldareas.items():
                if not changed.intersection(area['provinces']):self.assertEqual(area,catalogues['areas.json']['maps'][MAP]['areas'][key],key)
            for p in changed:
                self.assertTrue(catalogues['province_names.json']['maps'][MAP][p]);self.assertIn(p,catalogues['historical_demographics_1400.json']['maps'][MAP])
            hubs=catalogues['historical_markets.json']['maps'][MAP]
            self.assertEqual(len(hubs),len({h['province'] for h in hubs}))
            for h in hubs:self.assertIn(h['province'],newrows);self.assertFalse(json.loads(newrows[h['province']][12]).get('impassable'))
        def test_special_connections_have_valid_endpoints(self):
            metadata=json.loads((STAGE/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
            for edge in metadata:
                if edge.startswith(next(iter(newrows)).split('-')[0]+'-'):
                    p,q=edge.split('|');self.assertIn(q,newrows[p][5].split(';'),edge)
        @unittest.skipIf('--geometry-only' in sys.argv,'Offline bake still running')
        def test_retained_caches_and_border_indices(self):
            self.assertTrue(report.get('borders'));self.assertTrue(report.get('fill_components'))
            from renderer_next.source import land_fill_cache,water_fill_cache
            self.assertTrue(land_fill_cache(after,newrows));self.assertTrue(water_fill_cache(after,newrows))
            self.assertEqual(after['render_borders']['ids_sha256'],hashlib.sha256('\n'.join(sorted(newrows)).encode()).hexdigest())
            import numpy as np
            b=np.frombuffer(zlib.decompress(base64.b64decode(after['render_borders']['data'])),dtype='<f4').reshape(-1,6)
            self.assertTrue(np.isfinite(b).all());self.assertTrue((b[:,4]>=0).all());self.assertTrue((b[:,4:6]<len(newrows)).all())
            for component in report['fill_components']:self.assertLess(component['coverage_error'],1e-6)
            for p in report['unchanged_fill_ids_retained']:self.assertEqual(before['land_raster_cache']['polygons'][p],after['land_raster_cache']['polygons'][p],p)
    result=unittest.TextTestRunner(verbosity=2,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    previews(report,before,after,oldrows)
    for name in ('tools/regional_rebuild_v219.py','tools/regional_mesh_bake.py','tools/regional_fragments.py','tools/national_fronts.py','tools/install_regions_v219.py','tools/package_v219.py','tools/validate_regions_v219.py','tools/us_states_v186.py','tests/native_pixels_v219.py','tests/native_regions_v219.py','tests/native_areas_markets.py','world_conquest_v065_game.py'):py_compile.compile(str(ROOT/name),doraise=True)
    dump(ROOT/f'validation_current/focused_tests_v219_{MAP}.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,skipped=len(result.skipped),failures=len(result.failures),errors=len(result.errors),compilation=True,metrics=metrics))
    if not result.wasSuccessful():sys.exit(1)

def previews(report,before,after,rs):
    from PIL import Image,ImageDraw
    views={k:sorted(set(v)|set(report['protected'].get(k,[]))) for k,v in report['region_source_ids'].items()}
    if 'Russia' in views:
        russian=views['Russia']
        for label,lo,hi in (('Western Russia',500,2200),('Siberia',2200,2850),('Russian Far East',2850,3001),('Dateline Russia',-1,500)):
            ids=[p for p in russian if lo<=float(rs[p][2])<hi]
            if ids:views[label]=ids
    for label,ids in views.items():
        domain=U([geometry(before['polygons'][p]) for p in ids]);x0,y0,x1,y1=domain.bounds;scale=min(8,1400/max(x1-x0,y1-y0));w=int((x1-x0)*scale)+40;h=int((y1-y0)*scale)+50
        panels=[]
        for title,payload in (('v218',before),('v219',after)):
            panel=Image.new('RGB',(w,h),'#142b3a');draw=ImageDraw.Draw(panel)
            # Show surrounding land so a regional selection edge cannot be
            # mistaken for a newly cut coastline or a national boundary.
            for p,rings in payload['polygons'].items():
                if p in ids or rs[p][1] in ('Sea Zone','Ocean'):continue
                points=[xy for ring in rings for xy in ring]
                if max(x for x,y in points)<x0 or min(x for x,y in points)>x1 or max(y for x,y in points)<y0 or min(y for x,y in points)>y1:continue
                color=tuple((65+c%130)//2 for c in hashlib.sha256(rs[p][4].encode()).digest()[:3])
                for ring in rings:draw.polygon([(20+(x-x0)*scale,35+(y-y0)*scale) for x,y in ring],fill=color)
            for p in ids:
                color=tuple(65+c%130 for c in hashlib.sha256(rs[p][4].encode()).digest()[:3])
                for part in parts(geometry(payload['polygons'][p])):
                    draw.polygon([(20+(x-x0)*scale,35+(y-y0)*scale) for x,y in part.exterior.coords],fill=color,outline='#14252e')
                    for hole in part.interiors:draw.polygon([(20+(x-x0)*scale,35+(y-y0)*scale) for x,y in hole.coords],fill='#142b3a')
            draw.text((10,8),label+' '+title+' | surrounding land darker',fill='white');panels.append(panel)
        image=Image.new('RGB',(w*2,h));image.paste(panels[0]);image.paste(panels[1],(w,0));image.save(ROOT/f"validation_current/{MAP}_v219_{label.lower().replace(' ','_')}_before_after.png")
if __name__=='__main__':main()
