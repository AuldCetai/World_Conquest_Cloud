"""Offline coastal restoration; never touches land geometry or merges land IDs.

Reuses the coastal/island-connector rules and 10% consolidation of v264/v265.
Only --apply publishes, after a reversible snapshot and geometry validation.
"""
import argparse, collections, copy, hashlib, json, shutil, zlib
from pathlib import Path
import numpy as np
import shapely as g
from regional_density_rebuild import ROOT, read, save, digest, shape, rings, polygonal, seaways, boundaries, translate, physical_land_mask
from merge_coastal_seazones import consolidate, localize, basin
from remap_fleet_zones import rebind

REPORT=ROOT/'reports/seaways_v273'
CAMPAIGN=ROOT/'data/scenarios/japan_1400/campaign_frontier.json'
ARCHIVE=Path('C:/Riski/backups/before_v272_map_restore')

def stable(p):
    return {k:v for k,v in p.items() if k not in ('neighbors','sea_id')}

def run(apply=False, resume=False):
    world=read(CAMPAIGN)
    if world.get('province_setup_revision')!=272:raise ValueError('Requires the restored v272 campaign')
    if not apply:
        print('Plan: preserve all land; 78-unit coast band (65 x 1.20), island connectors, consolidated local seas, single Arctic. Use --apply.');return
    backup=Path('C:/Riski/backups/before_v273_seaways')
    if backup.exists() and not resume:raise ValueError('Backup exists; inspect before rerunning publication')
    paths=[CAMPAIGN,ROOT/'data/scenarios/index.json',*(ROOT/'data/regions').rglob('*.json'),ROOT/'data/regions/frontier/merchant_fleet.bin']
    for path in ([] if resume else paths):
        dest=backup/path.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
    REPORT.mkdir(parents=True,exist_ok=True);(REPORT/'.gdignore').touch()
    if resume:world=read(backup/CAMPAIGN.relative_to(ROOT))
    original=copy.deepcopy(world);ps=world['provinces'];base=read(ROOT/'data/scenarios/japan_1400/polygons.json')
    modules={m['id']:read((backup if resume else ROOT)/m['geometry'].removeprefix('res://')) for m in world['region_modules']}
    source=dict(base['polygons'])
    for module in modules.values():source.update(module['polygons'])
    oldwater={i:shape(source[i]) for i,p in ps.items() if p.get('water')}
    cells={i:polygonal(g.set_precision(shape(source[i]),.0001)) for i,p in ps.items() if not p.get('water')}
    guards={i:hashlib.sha256(json.dumps(stable(ps[i]),sort_keys=True).encode()).hexdigest() for i in cells}
    (REPORT/'land_guards.json.z').write_bytes(zlib.compress(json.dumps(guards).encode(),6))
    for i in oldwater:ps.pop(i)
    rules=read(ARCHIVE/'data/content/sea_localization.json')
    if resume:
        marine={i:g.from_wkb(bytes.fromhex(value)) for i,value in json.loads(zlib.decompress((ROOT/'data/regions/seaways/water_geometry.json.z').read_bytes())).items()}
        land=polygonal(g.union_all(list(cells.values()),grid_size=.0001))
        for i,s in marine.items():
            q=s.representative_point();arctic=s.bounds[3]<=(45.8-66.5)/.00670833+.01
            ocean=s.area==max(p.area for p in marine.values())
            ps[i]={'id':i,'name':'Outer Ocean' if ocean else 'Arctic Sea' if arctic else 'Coastal waters','owner':'Neutral','controller':'Neutral','x':q.x,'y':q.y,'water':True,'terrain':'Ocean' if ocean else 'Sea Zone','vegetation':'None','region_pack':'seaways','region':'Arctic' if arctic else 'Coastal seas','habitable':False,'impassable':True,'neighbors':[],'travel_neighbors':[],'development':{},'buildings':{},'cores':{},'claims':{},'rural':0,'urban':0}
    else:marine,land=seaways(cells,ps,world['world_rect'],coastal_width=78)
    unknown=read(ROOT/'data/regions/frontier/unknown_lands.json')
    obstacles=polygonal(g.union_all(g.polygons(np.asarray(unknown['triangles']).reshape(-1,3,2))))
    marine={i:polygonal(g.difference(p,obstacles,grid_size=.0001)) for i,p in marine.items()}
    # Consolidation consumes one connected component at a time; don't resurrect
    # microscopic scraps after clipping physical, non-playable island coastlines.
    ocean=next(i for i in marine if ps[i]['terrain']=='Ocean')
    for i in list(marine):
        if i!=ocean and marine[i].area<40:
            marine[ocean]=polygonal(g.union(marine[ocean],marine.pop(i),grid_size=.0001));ps.pop(i)
    print('Consolidating coastal cells',len(marine)-2,flush=True)
    if resume:
        members={i:{i} for i in marine if ps[i]['name'] not in ('Arctic Sea','Outer Ocean')};merged={}
        basins={i:basin([s.representative_point().x,s.representative_point().y],rules) for i,s in marine.items() if i in members}
    else:marine,members,merged,basins=consolidate(marine,ps,rules)
    names=localize(marine,members,basins,rules)
    for i in merged:ps.pop(i)
    for i,name in names.items():ps[i].update(name=name,sea_basin=basins[i])
    ps[ocean]['name']=rules['outer_ocean_name']
    # Overlay rounding can create subpixel slivers against the old land coast.
    # Remove them at full precision before baking triangles and shared edges.
    exact_land=physical_land_mask({i:shape(source[i]) for i in cells})
    occupied=g.GeometryCollection()
    for i in sorted(marine, key=lambda i:(i==ocean,i)):
        marine[i]=polygonal(g.difference(g.difference(g.set_precision(marine[i],0),exact_land),occupied))
        occupied=g.union(occupied,marine[i])
    ids=list(marine);tree=g.STRtree(list(marine.values()))
    mapping={i:ids[int(tree.nearest(s.representative_point()))] for i,s in oldwater.items()}
    # Translate only retired water references. Restored land IDs are immutable.
    world=translate(world,mapping);ps=world['provinces']
    for i,p in marine.items():
        q=p.representative_point();ps[i].update(x=round(q.x,4),y=round(q.y,4),latitude=round(45.8-q.y*.00670833,6))
    # Exact polygon interiors, not just bounding boxes, must be disjoint.
    overlap=0.;ids=list(marine);shapes=list(marine.values());tree=g.STRtree(shapes)
    for j,s in enumerate(shapes):
        assert s.is_valid and s.intersection(land).area<.01
        for k in tree.query(s,predicate='intersects'):
            if int(k)>j:overlap+=s.intersection(shapes[int(k)]).area
    assert overlap<.01,overlap
    edges,links=boundaries({**cells,**marine})
    known=collections.defaultdict(set)
    for i,p in ps.items():
        old=original['provinces'].get(i,{})
        landlinks={n for n in old.get('neighbors',[]) if n in cells and n!=i} if i in cells else set()
        p['neighbors']=sorted(links[i]|landlinks)
        if i in marine:p['travel_neighbors']=[];continue
        adjacent=[n for n in links[i] if n in marine]
        if adjacent:p['sea_id']=min(adjacent,key=lambda n:marine[n].distance(g.Point(p['x'],p['y'])))
        else:p.pop('sea_id',None)
        known[p.get('region','')].update(n for n in adjacent if n!=ocean)
        assert hashlib.sha256(json.dumps(stable(p),sort_keys=True).encode()).hexdigest()==guards[i],i
    # Guarantee symmetric exploration links while preserving authored land ferries.
    for i,p in ps.items():
        for n in p['neighbors']:
            if i not in ps[n]['neighbors']:ps[n]['neighbors'].append(i);ps[n]['neighbors'].sort()
    baseout=ROOT/'data/scenarios/japan_1400/polygons_current.json'
    save(baseout,{**base,'polygons':{i:v for i,v in base['polygons'].items() if i in cells}})
    for key,module in modules.items():
        module=translate(module,mapping)
        module['polygons']={i:v for i,v in module['polygons'].items() if i in cells}
        module['triangles']={i:v for i,v in module.get('triangles',{}).items() if i in cells}
        module['render_edges']=[];module.pop('sea_cutouts',None)
        save(ROOT/f'data/regions/{key}/geometry.json',module)
    # Single globally noded table fixes cross-generation inland ownership seams.
    sea_dir=ROOT/'data/regions/seaways';sea_dir.mkdir(exist_ok=True)
    packed=sea_dir/'water_geometry.json.z';packed.write_bytes(zlib.compress(json.dumps({i:s.wkb_hex for i,s in marine.items()}).encode(),6))
    geo={'schema':1,'id':'seaways','polygons':{i:rings(s) for i,s in marine.items()},
         'triangles':{i:g.get_coordinates(g.constrained_delaunay_triangles(s)).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist() for i,s in marine.items()},
         'render_edges':edges,'water_geometry':{'path':'res://data/regions/seaways/water_geometry.json.z','sha256':digest(packed)}}
    save(sea_dir/'geometry.json',geo)
    world['region_modules'].append({'id':'seaways','label':'Coastal seas','geometry':'res://data/regions/seaways/geometry.json'})
    world['render_edges']=[];world['authoritative_region_borders']=True
    world['initial_known_water']={k:sorted(v) for k,v in known.items()}
    world['province_setup_revision']=273
    world['coastal_seaways']={'width':78,'previous_width':65,'connector_half_width':8,'land_army_transit':False}
    world.pop('borders_binary',None);world.pop('geometry_binary',None)
    for path in (ROOT/'data/regions').rglob('*.json'):
        if path.name=='geometry.json':continue
        content=read(path);updated=translate(content,mapping)
        if updated!=content:save(path,updated)
    for spec in world['region_modules']:spec['sha256']=digest(ROOT/spec['geometry'].removeprefix('res://'))
    shipping=rebind(ROOT/'data/regions/frontier/merchant_fleet.bin',marine,mapping,{m['id']:m['sha256'] for m in world['region_modules']})
    template=next(p for p in original['provinces'].values() if p.get('water'))
    for p in ps.values():
        if p.get('water'):
            for field,value in template.items():p.setdefault(field,copy.deepcopy(value))
            for field in template['development']:p['development'].setdefault(field,0)
    save(CAMPAIGN,world)
    indexpath=ROOT/'data/scenarios/index.json';index=read(indexpath)
    entry=next(e for e in index['scenarios'] if e['id']=='japan_1400');entry.update(polygons='res://data/scenarios/japan_1400/polygons_current.json',geometry_sha256=digest(baseout),locations=len(ps))
    save(indexpath,index);save(ROOT/'data/content/sea_localization.json',rules)
    save(REPORT/'summary.json',{'land':len(cells),'water':len(marine),'locations':len(ps),'coastal_width':78,'overlap_area':overlap,'edges':len(edges),'shipping':shipping,'new_campaign_required':True})
    print('Published',len(cells),'land and',len(marine),'water',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');parser.add_argument('--resume',action='store_true');args=parser.parse_args();run(args.apply,args.resume)
