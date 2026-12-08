"""Independent checks of national-only changes, plus matching visual comparisons."""
import hashlib,json,py_compile,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.national_only_v220 import stage_for
from tools.us_states_v186 import geometry,parts,U
from shapely.geometry import Point
from tools.southward_v216 import dump

def main():
    m=sys.argv[sys.argv.index('--map')+1];stage=stage_for(m)
    source=json.loads((ROOT/f'maps/{m}/province_polygons.json').read_text(encoding='utf-8'));target=json.loads((stage/f'maps/{m}/province_polygons.json').read_text(encoding='utf-8'));report=json.loads((stage/'report.json').read_text())
    from core.map_editor_document import MapDocument
    rs=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt').rows
    changed=set(report['changed_ids']);old={p:geometry(source['polygons'][p]) for p in rs};new={p:geometry(target['polygons'][p]) if p in changed else old[p] for p in rs}
    internal=[];national=[]
    from shapely.strtree import STRtree
    land=[p for p,r in rs.items() if r[1] not in ('Sea Zone','Ocean')];tree=STRtree([old[p] for p in land]);seen=set()
    for p in changed:
        for i in tree.query(old[p]):
            q=land[int(i)];key=tuple(sorted((p,q)))
            if p==q or key in seen:continue
            seen.add(key)
            if old[p].boundary.intersection(old[q].boundary).length>1e-7:
                (internal if rs[p][4]==rs[q][4] else national).append((p,q))
    class Checks(unittest.TestCase):
        def test_rows_ids_owners_links_and_fields_unchanged(self):
            self.assertEqual((ROOT/f'maps/{m}/wc_world_map.txt').read_bytes(),(stage/f'maps/{m}/wc_world_map.txt').read_bytes());self.assertEqual(set(source['polygons']),set(target['polygons']))
        def test_all_internal_shared_borders_unchanged(self):
            for p,q in internal:
                a=old[p].boundary.intersection(old[q].boundary);b=new[p].boundary.intersection(new[q].boundary)
                # Source edges can be near-coincident rather than bit-identical.
                # Compare against BOTH individual boundaries: exact intersection
                # alone changes when GEOS resegments a collinear source edge.
                for g in (new[p],new[q]):self.assertLess(a.difference(g.boundary.buffer(1e-7)).length,1e-6,(p,q,'lost'))
                for g in (old[p],old[q]):self.assertLess(b.difference(g.boundary.buffer(1e-7)).length,1e-6,(p,q,'added'))
        def test_changed_union_has_no_gaps_or_overlap(self):
            a=U([old[p] for p in changed]);b=U([new[p] for p in changed]);self.assertLess(a.symmetric_difference(b).area,1e-6);self.assertLess(abs(sum(new[p].area for p in changed)-b.area),1e-6)
        def test_anchors_and_inherited_components(self):
            for p in changed:
                self.assertTrue(new[p].is_valid,p);self.assertTrue(new[p].contains(Point(*map(float,rs[p][2:4]))),p);self.assertLessEqual(len(parts(new[p])),len(parts(old[p])),p);self.assertGreaterEqual(new[p].area,old[p].area*.65,p)
        def test_only_national_pairs_edited(self):
            edits=report['national_fronts']['cartographic_fits'];self.assertTrue(edits)
            self.assertEqual(changed,{p for e in edits for p in e['provinces']})
            for e in edits:self.assertNotEqual(rs[e['provinces'][0]][4],rs[e['provinces'][1]][4])
        def test_water_and_unaffected_geometry_and_fills_unchanged(self):
            self.assertEqual(source['water_raster_cache'],target['water_raster_cache'])
            for p in set(rs)-changed:
                self.assertEqual(source['polygons'][p],target['polygons'][p],p)
                if p in source['land_raster_cache']['polygons']:self.assertEqual(source['land_raster_cache']['polygons'][p],target['land_raster_cache']['polygons'][p],p)
        def test_baked_cache_valid_and_components_preserve_coverage(self):
            from renderer_next.source import land_fill_cache,water_fill_cache
            self.assertTrue(land_fill_cache(target,rs));self.assertTrue(water_fill_cache(target,rs));self.assertTrue(report['borders'])
            for c in report['fill_components']:self.assertLess(c['coverage_error'],1e-6)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    for name in ('tools/national_only_v220.py','tools/validate_national_v220.py','tools/regional_mesh_bake.py','tests/native_pixels_v220.py','world_conquest_v065_game.py'):py_compile.compile(str(ROOT/name),doraise=True)
    dump(ROOT/f'validation_current/focused_tests_v220_{m}.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),compilation=True,internal_shared_borders_checked=len(internal),national_pairs_affected=len(national),changed=len(changed)))
    previews(m,report,source,target,rs)
    if not result.wasSuccessful():sys.exit(1)

def previews(m,report,before,after,rs,scope='front',limit=5,release='v220',previous='v219',caption='national borders only'):
    from PIL import Image,ImageDraw
    bounds={}
    for label,payload in ((previous,before),(release,after)):
        bounds[label]={}
        for p,rings in payload['polygons'].items():
            if not rings or rs[p][1] in ('Sea Zone','Ocean'):continue
            points=[xy for ring in rings for xy in ring]
            bounds[label][p]=(min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points))
    # Show the largest actual edits, rather than a whole-world view hiding them.
    edits=sorted(report['national_fronts']['cartographic_fits'],key=lambda e:-e['transferred_area'])
    chosen=[]
    for e in edits:
        domain=U([geometry(before['polygons'][p]) for p in e['provinces']]);centre=domain.centroid
        if any(centre.distance(c)<(20 if m=='world_1400' else 150) for c in chosen):continue
        chosen.append(centre);x0,y0,x1,y1=domain.bounds;pad=max(x1-x0,y1-y0)*.25;x0-=pad;y0-=pad;x1+=pad;y1+=pad;scale=min(20,700/max(x1-x0,y1-y0));w=int((x1-x0)*scale)+40;h=int((y1-y0)*scale)+50
        image=Image.new('RGB',(w*2,h),'#142b3a')
        for side,(title,payload) in enumerate(((previous,before),(release,after))):
            panel=Image.new('RGB',(w,h),'#142b3a');draw=ImageDraw.Draw(panel)
            for p,rings in payload['polygons'].items():
                if not rings or rs[p][1] in ('Sea Zone','Ocean'):continue
                bb=bounds[title][p]
                if bb[2]<x0 or bb[0]>x1 or bb[3]<y0 or bb[1]>y1:continue
                g=geometry(rings)
                colour=tuple(65+c%130 for c in hashlib.sha256(rs[p][4].encode()).digest()[:3])
                for piece in parts(g):
                    xy=lambda ring:[(20+(x-x0)*scale,35+(y-y0)*scale) for x,y in ring]
                    draw.polygon(xy(piece.exterior.coords),fill=colour,outline='#253744')
                    for hole in piece.interiors:draw.polygon(xy(hole.coords),fill='#142b3a')
            draw.rectangle((0,0,w,25),fill='#142b3a');draw.text((10,8),title+' '+caption,fill='white')
            p,q=e['provinces'][:2];draw.rectangle((0,h-22,w,h),fill='#142b3a');draw.text((10,h-15),rs[p][4]+' / '+rs[q][4],fill='white');image.paste(panel,(side*w,0))
        image.save(ROOT/f'validation_current/{m}_{release}_{scope}_{len(chosen):02}_before_after.png')
        if len(chosen)==limit:break
if __name__=='__main__':main()
