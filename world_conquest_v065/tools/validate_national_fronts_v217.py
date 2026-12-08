"""Focused geometry and shared-front regressions for v217 only."""
import json,sys,unittest,py_compile,hashlib,base64,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.national_fronts_v217 import STAGE
from tools.us_states_v186 import geometry,U,parts
from tools.southward_v216 import dump
from shapely.geometry import Point,box
from types import SimpleNamespace

def main():
    report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
    if '--geometry-only' not in sys.argv:
        assert report.get('borders') and report.get('fill_components'),'Wait for the complete offline bake'
    base=ROOT;source=base/'maps/world_1400/province_polygons.json'
    if hashlib.sha256(source.read_bytes()).hexdigest()!=report['source_sha256']:
        import zipfile
        base=ROOT/'validation_current/national_fronts_v217_before_candidate'
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v216.zip') as archive:
            for name in ('province_polygons.json','wc_world_map.txt'):
                target=base/'maps/world_1400'/name;target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(archive.read('World_Conquest_v216/maps/world_1400/'+name))
        source=base/'maps/world_1400/province_polygons.json'
    assert hashlib.sha256(source.read_bytes()).hexdigest()==report['source_sha256']
    old=json.loads(source.read_text(encoding='utf-8'));new=json.loads((STAGE/'maps/world_1400/province_polygons.json').read_text(encoding='utf-8'))
    from core.map_editor_document import MapDocument
    d=MapDocument(STAGE/'maps/world_1400/wc_world_map.txt');changed=set(report['changed_ids'])
    a={p:geometry(old['polygons'][p]) for p in changed};b={p:geometry(new['polygons'][p]) for p in changed}
    merged=U(list(b.values()));coverage=U(list(a.values())).symmetric_difference(merged).area
    class Checks(unittest.TestCase):
        def test_authoring_defaults_include_national_borders(self):
            import inspect
            from tools.us_states_v186 import author
            self.assertTrue(inspect.signature(author).parameters['national_borders'].default)
        def test_cross_owner_rebuild_and_regional_opposite_side(self):
            from tools.national_fronts import rebuild
            from tools.us_states_v186 import encode_compact
            rows={p:[p,'Europe',str(x),'10',tag,q,'none','Plains','None','{}','{}','{}','{}'] for p,x,tag,q in [('WLD-000001',5,'AAA','WLD-000002'),('WLD-000002',15,'BBB','WLD-000001')]}
            doc=SimpleNamespace(rows=rows,geometry={'polygons':{p:encode_compact(box(i*10,0,(i+1)*10,20)) for i,p in enumerate(rows)}})
            result=rebuild(doc,{'WLD-000001'},geographic=False)
            self.assertEqual(set(result['changed_ids']),set(rows));self.assertEqual(len(result['cartographic_fits']),1)
            self.assertLess(U([geometry(g) for g in doc.geometry['polygons'].values()]).symmetric_difference(box(0,0,20,20)).area,1e-8)
        def test_same_owner_and_impassable_guards(self):
            from tools.national_fronts import rebuild
            from tools.us_states_v186 import encode_compact
            rows={p:[p,'Europe',str(x),'10','AAA',q,'none','Plains','None','{}','{}','{}','{}'] for p,x,q in [('WLD-000001',5,'WLD-000002'),('WLD-000002',15,'WLD-000001')]}
            doc=SimpleNamespace(rows=rows,geometry={'polygons':{p:encode_compact(box(i*10,0,(i+1)*10,20)) for i,p in enumerate(rows)}})
            self.assertFalse(rebuild(doc,geographic=False)['changed_ids'])
            rows['WLD-000002'][4]='BBB';rows['WLD-000002'][12]='{"impassable":true}'
            self.assertFalse(rebuild(doc,geographic=False)['changed_ids'])
        def test_inherited_islands_do_not_exempt_mainland_fronts(self):
            from tools.national_fronts import rebuild
            from tools.us_states_v186 import encode_compact
            rows={p:[p,'Europe',str(x),'10',tag,q,'none','Plains','None','{}','{}','{}','{}'] for p,x,tag,q in [('WLD-000001',5,'AAA','WLD-000002'),('WLD-000002',15,'BBB','WLD-000001')]}
            island=box(-5,-5,-4,-4)
            doc=SimpleNamespace(rows=rows,geometry={'polygons':{'WLD-000001':encode_compact(box(0,0,10,20).union(island)),'WLD-000002':encode_compact(box(10,0,20,20))}})
            self.assertEqual(len(rebuild(doc,geographic=False)['changed_ids']),2)
            self.assertLess(geometry(doc.geometry['polygons']['WLD-000001']).intersection(island).symmetric_difference(island).area,1e-8)
        def test_world_coverage_and_no_overlap(self):
            self.assertLess(coverage,1e-6)
            self.assertLess(abs(sum(g.area for g in b.values())-merged.area),1e-6)
        def test_no_new_microprovinces_or_detached_parts(self):
            for p,g in b.items():
                self.assertTrue(g.is_valid,p);self.assertGreaterEqual(g.area,a[p].area*.6,p)
                self.assertLessEqual(len(parts(g)),len(parts(a[p])),p)
        def test_anchors_and_capitals(self):
            for p,g in b.items():self.assertTrue(g.contains(Point(*map(float,d.rows[p][2:4]))),p)
            for c in d.countries['countries']:
                p=c.get('capital_provinces',{}).get('world_1400')
                # Dormant/core-only tags also carry revival-capital references.
                # Their baseline province need not currently belong to that tag.
                if p in changed and d.rows[p][4]==c['tag']:
                    self.assertTrue(b[p].contains(Point(*map(float,d.rows[p][2:4]))),p)
        def test_rows_ids_adjacencies_water_and_unaffected_geometry_unchanged(self):
            self.assertEqual((STAGE/'maps/world_1400/wc_world_map.txt').read_bytes(),(base/'maps/world_1400/wc_world_map.txt').read_bytes())
            self.assertEqual(set(old['polygons']),set(new['polygons']))
            for p in old['polygons']:
                if p not in changed:self.assertEqual(old['polygons'][p],new['polygons'][p],p)
            self.assertEqual(old['water_raster_cache'],new['water_raster_cache'])
            if '--geometry-only' not in sys.argv:
                for p,rings in old['land_raster_cache']['polygons'].items():
                    if p not in changed:self.assertEqual(rings,new['land_raster_cache']['polygons'][p],p)
        def test_existing_physical_land_contacts_survive(self):
            neighbors={q for p in changed for q in filter(None,d.rows[p][5].split(';')) if d.rows[q][1] not in ('Sea Zone','Ocean')}
            before={p:a.get(p) or geometry(old['polygons'][p]) for p in changed|neighbors}
            after={p:b.get(p) or before[p] for p in changed|neighbors}
            for p in changed:
                for q in filter(None,d.rows[p][5].split(';')):
                    if q not in before:continue
                    if before[p].boundary.intersection(before[q].boundary.buffer(1e-7)).length>.01:
                        self.assertGreater(after[p].boundary.intersection(after[q].boundary.buffer(1e-7)).length,.001,(p,q))
        @unittest.skipIf('--geometry-only' in sys.argv,'Offline mesh bake still running')
        def test_land_support_and_cache_digests(self):
            cache=new['land_raster_cache'];land={p:new['polygons'][p] for p in cache['polygons']}
            self.assertEqual(cache['source_sha256'],hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest())
            self.assertEqual(new['render_borders']['ids_sha256'],hashlib.sha256('\n'.join(sorted(d.rows)).encode()).hexdigest())
            self.assertEqual(len(zlib.decompress(base64.b64decode(new['render_borders']['data']))),new['render_borders']['count']*24)
            for p in changed:
                self.assertLess(b[p].difference(geometry(cache['polygons'][p])).area,1e-5,p)
        def test_actual_national_lines_changed_in_prior_regions(self):
            self.assertGreater(len(report['geographic_fits'])+len(report['cartographic_fits']),50)
            self.assertGreater(len(changed),100)
            self.assertTrue(all(d.rows[f['provinces'][0]][4]!=d.rows[f['provinces'][1]][4] for f in report['geographic_fits']+report['cartographic_fits']))
    result=unittest.TextTestRunner(verbosity=2,stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    # Identical framing/colours; thicker national outlines, finer internal ones.
    from PIL import Image,ImageDraw
    from tools.geographic_names_v212 import project
    for label,extent in [('europe',(4,44,28,55)),('anatolia',(26,35,46,43)),('arabia',(35,13,57,31)),('horn',(34,-1,50,17))]:
        west,south,east,north=extent;x0,y0=project('world_1400',west,north);x1,y1=project('world_1400',east,south)
        scale=min(1000/(x1-x0),800/(y1-y0));w=int((x1-x0)*scale)+30;h=int((y1-y0)*scale)+40
        image=Image.new('RGB',(w*2,h),'#142b3a');draw=ImageDraw.Draw(image)
        for panel,payload in enumerate((old,new)):
            draw.text((panel*w+10,8),label+(' v216' if panel==0 else ' v217'),fill='white')
            local={}
            for p,r in d.rows.items():
                if r[1] in ('Sea Zone','Ocean'):continue
                rings=payload['polygons'][p]
                if not any(any(x0<=x<=x1 and y0<=y<=y1 for x,y in ring) for ring in rings):continue
                g=geometry(rings);local[p]=g
                color=tuple(65+c%130 for c in hashlib.sha256(r[4].encode()).digest()[:3])
                for part in parts(g):draw.polygon([(panel*w+15+(x-x0)*scale,30+(y-y0)*scale) for x,y in part.exterior.coords],fill=color,outline='#50606a',width=1)
            from tools.geographic_borders_v166 import parts_lines
            for p,g in local.items():
                for q in filter(None,d.rows[p][5].split(';')):
                    if q>p and q in local and d.rows[p][4]!=d.rows[q][4]:
                        for line in parts_lines(g.boundary.intersection(local[q].boundary)):
                            draw.line([(panel*w+15+(x-x0)*scale,30+(y-y0)*scale) for x,y in line.coords],fill='#101b23',width=3)
        image.save(ROOT/f'validation_current/national_fronts_v217_{label}_before_after.png')
    for name in ('tools/national_fronts.py','tools/national_fronts_v217.py','tools/validate_national_fronts_v217.py','tools/us_states_v186.py','tools/package_v217.py','tests/native_pixels_v217.py','tests/native_national_fronts_v217.py','tests/native_areas_markets.py','world_conquest_v065_game.py'):py_compile.compile(str(ROOT/name),doraise=True)
    out=dict(passed=result.wasSuccessful(),compilation=True,tests=result.testsRun,skipped=len(result.skipped),failures=len(result.failures),errors=len(result.errors),coverage_error=coverage,changed=len(changed),geographic=len(report['geographic_fits']),cartographic=len(report['cartographic_fits']))
    dump(ROOT/'validation_current/focused_tests_v217.json',out);print(out)
    if not result.wasSuccessful():sys.exit(1)
if __name__=='__main__':main()
