"""Focused independent geometry, reference and preservation checks for v221."""
import copy,hashlib,json,py_compile,re,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.cleanup_fronts_v221 import MAP,STAGE,load,dump,preserve_areas
from tools.us_states_v186 import geometry,parts,U
from shapely.geometry import Point
from core.map_editor_document import MapDocument

def main():
    report=load(STAGE/'report.json');before=load(ROOT/f'maps/{MAP}/province_polygons.json');after=load(STAGE/f'maps/{MAP}/province_polygons.json')
    d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');oldrows=copy.deepcopy(d.rows)
    d.rows={r[0]:r for line in (STAGE/f'maps/{MAP}/wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]};d.geometry=after
    aliases=report['merges']['aliases']
    # Older in-flight author processes used a global Area repartition. Restore
    # authored names/IDs and repair only the memberships actually merged.
    preserve_areas(d,aliases);dump(STAGE/'data/scenarios/areas.json',d.catalogs['areas.json'])
    d.catalogs={p.name:load(p) for p in (STAGE/'data/scenarios').glob('*.json')}
    changed=set(report['changed_ids']);removed=set(aliases);source_ids=set(report['premerge_changed_ids'])|removed|set(report['merges']['groups'])
    old={p:geometry(before['polygons'][p]) for p in source_ids};new={p:geometry(after['polygons'][p]) for p in changed};a=U(list(old.values()));b=U(list(new.values()));coverage=a.symmetric_difference(b).area;overlap=abs(sum(g.area for g in new.values())-b.area)
    class Checks(unittest.TestCase):
        def test_no_new_ids_standardized_survivors_and_counts(self):
            self.assertEqual(set(d.rows),set(oldrows)-removed);self.assertEqual(set(d.rows),set(after['polygons']));self.assertFalse(report['new_ids']);self.assertTrue(all(re.fullmatch(r'(WLD|JPN|NAM)-\d{6}',p) for p in d.rows))
        def test_land_support_and_no_overlap(self):
            self.assertLess(coverage,1e-6);self.assertLess(overlap,1e-6)
        def test_valid_shapes_anchors_and_owners(self):
            for p,g in new.items():
                self.assertTrue(g.is_valid,p);anchor=Point(*map(float,oldrows[p][2:4]))
                if geometry(before['polygons'][p]).contains(anchor):self.assertTrue(g.contains(anchor),p)
            for p,r in d.rows.items():self.assertEqual(r[4],oldrows[p][4],p);self.assertEqual(r[10],oldrows[p][10],p)
        def test_capitals_and_merge_titles_preserved(self):
            for c in d.countries['countries']:
                cap=c.get('capital_provinces',{}).get(MAP)
                if cap in oldrows:self.assertIn(cap,d.rows)
            for p,members in report['merges']['groups'].items():
                for field in (9,11):
                    expected={}
                    for q in sorted(set(members)-{p}):expected.update(json.loads(oldrows[q][field]))
                    expected.update(json.loads(oldrows[p][field]));self.assertEqual(json.loads(d.rows[p][field]),expected,p)
                self.assertEqual(len({oldrows[q][4] for q in members}),1)
        def test_water_and_unaffected_fills_unchanged(self):
            self.assertEqual(before['water_raster_cache'],after['water_raster_cache'])
            for p in set(d.rows)-changed:
                self.assertEqual(before['polygons'][p],after['polygons'][p],p)
                if p in before['land_raster_cache']['polygons']:self.assertEqual(before['land_raster_cache']['polygons'][p],after['land_raster_cache']['polygons'][p],p)
        def test_links_and_reference_validity(self):
            d.validate()
            for p,r in d.rows.items():
                for q in filter(None,r[5].split(';')):self.assertIn(q,d.rows);self.assertIn(p,d.rows[q][5].split(';'))
                if json.loads(r[12]).get('impassable'):self.assertFalse(r[5])
            from core.intelligence import RegionCatalog
            from core.areas import AreaCatalog
            from core.editor_memberships import validate_market_catalog
            territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in d.rows.items()};regions=RegionCatalog(d.catalogs['regions.json']['maps'][MAP],territories);AreaCatalog(d.catalogs['areas.json']['maps'][MAP],regions,territories);validate_market_catalog(d)
            for name in ('province_names.json','historical_demographics_1400.json'):self.assertFalse(removed&set(d.catalogs[name]['maps'][MAP]))
            for edge in load(STAGE/'data/content/wc_connection_types.json'):
                if edge.startswith(next(iter(d.rows)).split('-')[0]+'-'):
                    p,q=edge.split('|');self.assertIn(p,d.rows);self.assertIn(q,d.rows[p][5].split(';'))
        def test_old_graph_components_not_split(self):
            def components(rows):
                pending=set(rows);out=[]
                while pending:
                    seen={min(pending)};todo=list(seen);pending-=seen
                    while todo:
                        for p in set(filter(None,rows[todo.pop()][5].split(';')))&pending:seen.add(p);pending.remove(p);todo.append(p)
                    out.append(seen)
                return out
            membership={p:i for i,g in enumerate(components(d.rows)) for p in g}
            for group in components(oldrows):self.assertEqual(len({membership[aliases.get(p,p)] for p in group}),1)
        def test_national_edits_limited_to_requested_tags(self):
            for edit in report['national_fronts']['cartographic_fits']:
                p,q=edit['provinces'];self.assertNotEqual(oldrows[p][4],oldrows[q][4]);self.assertTrue({oldrows[p][4],oldrows[q][4]}&{'FRAN','BRET','BURG'})
            if MAP=='world_1400':self.assertTrue(report['national_fronts']['cartographic_fits'])
        def test_cache_and_globally_noded_border_ids(self):
            from renderer_next.source import land_fill_cache,water_fill_cache
            self.assertTrue(land_fill_cache(after,d.rows));self.assertTrue(water_fill_cache(after,d.rows));self.assertEqual(after['render_borders']['ids_sha256'],hashlib.sha256('\n'.join(sorted(d.rows)).encode()).hexdigest())
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    for name in ('tools/audit_cleanup_v221.py','tools/cleanup_fronts_v221.py','tools/validate_cleanup_v221.py','tools/regional_mesh_bake.py','tools/national_only_v220.py','tools/validate_national_v220.py','tests/native_pixels_v221.py','tests/native_cleanup_v221.py','tests/native_areas_markets.py','world_conquest_v065_game.py'):py_compile.compile(str(ROOT/name),doraise=True)
    dump(ROOT/f'validation_current/focused_tests_v221_{MAP}.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),compilation=True,coverage_error=coverage,overlap=overlap,removed=len(removed),changed=len(changed)))
    from tools.validate_national_v220 import previews
    rs={**oldrows,**d.rows};edits=report['national_fronts']['cartographic_fits'];extra=[]
    for e in report['fragment_transfers']:extra.append(dict(provinces=[e['from_province'],e['province']],transferred_area=e['area']))
    for p,members in report['merges']['groups'].items():extra.append(dict(provinces=members,transferred_area=sum(old[q].area for q in members if q!=p)))
    # Removed shapes become empty on the after side of diagnostic diagrams.
    preview_after=dict(after,polygons=dict(after['polygons'],**{p:[] for p in removed}))
    for label,local in (('national',edits),('cleanup',extra)):
        if local:previews(MAP,dict(national_fronts=dict(cartographic_fits=local)),before,preview_after,rs,scope=label,limit=3,release='v221',previous='v220',caption='national borders' if label=='national' else 'mainland cleanup / merges')
    if MAP=='world_1400':
        for tag in ('FRAN','BRET','BURG'):
            selected=[e for e in edits if any(oldrows[p][4]==tag for p in e['provinces'])]
            if selected:previews(MAP,dict(national_fronts=dict(cartographic_fits=selected)),before,preview_after,rs,scope=tag.lower(),limit=1,release='v221',previous='v220')
    if not result.wasSuccessful():sys.exit(1)
if __name__=='__main__':main()
