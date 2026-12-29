"""Focused geometry/art checks; optional staged publication audit via CLI."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unittest

import numpy as np
import shapely as g
from PIL import Image
import regional_rebuild as b


def components(ids, ps, field):
    left=set(ids); result=[]
    while left:
        group={min(left)};todo=list(group);left-=group
        for i in todo:
            for n in set(ps[i].get(field,ps[i].get('neighbors',[]))) & left:
                left.remove(n);group.add(n);todo.append(n)
        result.append(group)
    return result


def audit(before, after):
    old=b.read(before/b.CAMPAIGN);new=b.read(after/b.CAMPAIGN)
    op,np_=old['provinces'],new['provinces'];newids=set(np_)-set(op)
    assert set(op)<=set(np_) and len(newids)==16
    assert all(re.fullmatch(r'JPN-\d{6}',i) for i in newids)
    assert min(int(i[4:]) for i in newids)>max(int(i[4:]) for i in op if re.fullmatch(r'JPN-\d{6}',i))
    for i in newids:
        name=np_[i]['name'];assert name.isascii() and sum(p['name']==name for p in np_.values())==1,('new name',i)
    selected={i for i,p in np_.items() if p['owner']=='XURI' and not p.get('impassable') and not p.get('water')}
    assert len(selected)==68 and len(components(selected,np_,'travel_neighbors'))==1
    assert new['province_setup_revision']==291 and new['administrative_setup_revision']==291
    for i,p in op.items():
        assert p['owner']==np_[i]['owner'],('owner',i)
        if 'travel_neighbors' not in p and i not in selected:assert 'travel_neighbors' not in np_[i],('implicit adjacency',i)
    def totals(ps):
        result=Counter()
        for p in ps.values():
            for k in ['urban','rural']:result[p['owner'],k]+=p.get(k,0)
            if p['owner']=='XURI':
                for group in ['buildings','development','island_survey']:
                    for k,v in p.get(group,{}).items():
                        if isinstance(v,(int,float)):result[group,k]+=v
        return result
    assert totals(op)==totals(np_),('population/building/development/survey conservation',totals(op)-totals(np_))
    for key in ['countries','capitals','markets']:
        if key in old:assert old[key]==new[key],key
    def faults(ps,field):
        return {(i,j) for i,p in ps.items() for j in p.get(field,ps[i].get('neighbors',[]) if field=='travel_neighbors' else [])
                if j not in ps or i not in ps[j].get(field,ps[j].get('neighbors',[]) if field=='travel_neighbors' else [])}
    for field in ['neighbors','travel_neighbors','ferry_neighbors']:
        assert not faults(np_,field)-faults(op,field),(field,list(faults(np_,field)-faults(op,field))[:5])
    for i,p in np_.items():
        assert all(n in np_ for n in p.get('neighbors',[])),i
        if p.get('water'):assert p==op[i],('water data changed',i)
    oldcells={};newcells={};triangles={};edges=[];changed=[];work={}
    for pack in new['region_modules']:
        file=Path(pack['geometry'].removeprefix('res://'))
        assert b.sha(after/file)==pack['sha256'],('hash',file)
        a,c=b.read(before/file),b.read(after/file)
        oldcells.update(a['polygons']);newcells.update(c['polygons']);triangles.update(c.get('triangles',{}));edges+=c.get('render_edges',[])
        work[pack['id']]={'before_vertices':sum(len(r) for rings in a['polygons'].values() for r in rings),
                          'after_vertices':sum(len(r) for rings in c['polygons'].values() for r in rings),
                          'before_triangle_vertices':sum(map(len,a.get('triangles',{}).values())),
                          'after_triangle_vertices':sum(map(len,c.get('triangles',{}).values()))}
    for i,raw in newcells.items():
        if i not in oldcells or raw!=oldcells[i]:changed.append(i)
        if np_[i].get('water'):assert raw==oldcells[i],('water geometry changed',i)
    shapes={i:b.polygon(newcells[i]) for i in changed}
    for i,s in shapes.items():
        assert len(newcells[i])==1 and g.Polygon(newcells[i][0]).is_valid,('raw renderer ring',i)
        assert s.is_valid and s.geom_type=='Polygon' and not s.interiors,('shape',i)
        if i in selected:assert s.area>1500 and s.covers(g.Point(np_[i]['x'],np_[i]['y'])),('seat',i)
        vertices=triangles[i]
        mesh=g.union_all([g.Polygon(vertices[k:k+3]) for k in range(0,len(vertices),3)])
        assert mesh.symmetric_difference(s).area<.1,('triangle coverage',i)
    oldfoot=g.union_all([b.polygon(oldcells[i]) for i in changed if i in oldcells])
    newfoot=g.union_all(list(shapes.values()))
    assert oldfoot.symmetric_difference(newfoot).area<.1,('footprint',oldfoot.symmetric_difference(newfoot).area)
    assert abs(sum(s.area for s in shapes.values())-newfoot.area)<.1,'overlapping fills'
    ledger={tuple(sorted((e[4],e[5]))) for e in edges if e[4]!=e[5]}
    tree=g.STRtree(list(shapes.values()));ids=list(shapes)
    contacts=0
    for a,c in tree.query(list(shapes.values()),predicate='intersects').T:
        if a>=c:continue
        i,j=ids[a],ids[c]
        if shapes[i].boundary.intersection(shapes[j].boundary).length>.1:
            assert tuple(sorted((i,j))) in ledger,('missing shared/national border',i,j)
            contacts+=1
    regions={np_[i]['region'] for i in selected}
    areas=[(key,a) for key,a in new['areas'].items() if a['region'] in regions]
    for key,area in areas:
        ids=set(area['provinces']);assert 3<=len(ids)<=5
        assert {np_[i]['region'] for i in ids}=={area['region']}
        assert all(np_[i]['area']==key for i in ids)
        assert len(components(ids,np_,'neighbors'))==1
    return {'locations':len(np_),'land':sum(not p.get('water') for p in np_.values()),'water':sum(bool(p.get('water')) for p in np_.values()),
            'target_provinces':len(selected),'new_ids':sorted(newids),'population':sum(p.get('urban',0)+p.get('rural',0) for p in np_.values()),
            'target_population':sum(np_[i]['urban']+np_[i]['rural'] for i in selected),'changed_geometry':len(changed),
            'audited_shared_borders':contacts,'areas':len(areas),'workload':work}


class RebuildTests(unittest.TestCase):
    def test_integer_apportionment(self):
        self.assertEqual(b.apportion(17,[1,1,1]),[6,6,5]);self.assertEqual(sum(b.apportion(185630,[3,7,9])),185630)
    def test_partition_is_deterministic_complete_and_anchored(self):
        shape=g.box(0,0,500,500);a=b.tessellate(shape,8,[[70,70]],291);c=b.tessellate(shape,8,[[70,70]],291)
        self.assertEqual([x.wkb for x in a],[x.wkb for x in c]);self.assertTrue(a[0].covers(g.Point(70,70)))
        self.assertLess(g.union_all(a).symmetric_difference(shape).area,.1)
    def test_render_fill_rejects_holes(self):
        with self.assertRaises(ValueError):b.rings(g.box(0,0,30,30).difference(g.box(10,10,20,20)))
    def test_settlement_approach_stays_inside_concave_land(self):
        shape=g.Polygon([(0,0),(30,0),(30,30),(20,30),(20,10),(10,10),(10,30),(0,30)])
        path=b.inside_path(shape,[5,25],[25,25])
        self.assertTrue(shape.buffer(.02).covers(g.LineString(path)))
        self.assertEqual(path[0],[5,25]);self.assertEqual(path[-1],[25,25])
    def test_domestic_roads_do_not_depend_on_foreign_transit(self):
        cells={str(i):g.box(i*100,0,(i+1)*100,100) for i in range(3)}
        cells.update(F=g.box(0,100,300,200),G=g.box(0,-100,300,0))
        ps={i:{'id':i,'x':s.centroid.x,'y':s.centroid.y,'neighbors':[],'travel_neighbors':[]} for i,s in cells.items()}
        for i in range(3):ps[str(i)]['neighbors']=[str(j) for j in range(3) if abs(i-j)==1]
        routes={}
        for i in ['0','1','2']:
            for f in ['F','G']:routes[i+'|'+f]=[[ps[i]['x'],ps[i]['y']],[ps[f]['x'],ps[f]['y']]]
        module={'march_routes':routes,'ferries':[]}
        b.refresh_roads(module,cells,{'0','1','2'},ps)
        self.assertEqual(len(components({'0','1','2'},ps,'travel_neighbors')),1)
    def test_adjoining_bridge_decks_share_site(self):
        from frontier_bridges import shared_deck_groups
        groups=[[{'deck':g.box(0,0,4,4)}],[{'deck':g.box(3,0,7,4)}],[{'deck':g.box(100,0,104,4)}]]
        self.assertEqual(sorted(map(len,shared_deck_groups(groups))),[1,2])
    def test_artwork_region_coverage_and_dimensions(self):
        book=b.read(b.ROOT/'data/content/army_art.json')['northern']
        self.assertEqual(len(book['regions']),80);self.assertEqual(len(book['styles']),9)
        for path in book['sheets'].values():
            with Image.open(b.ROOT/path.removeprefix('res://')) as image:self.assertEqual(image.size,(1254,1254))
        self.assertTrue(set(book['regions'].values())<=set(book['styles']))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--before',type=Path);parser.add_argument('--after',type=Path);parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RebuildTests))
    if not result.wasSuccessful():raise SystemExit(1)
    if args.before and args.after:
        report=audit(args.before,args.after)
        if args.report:b.save(args.report,report)
        print(json.dumps(report,indent=2))
