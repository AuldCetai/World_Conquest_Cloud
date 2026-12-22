"""Offline v265 coastal consolidation. No land geometry or live-save migration.

Only contiguous cells within an approximate named marine basin are merged.
Survivor IDs, coast footprints, the Arctic polygon and sailing paths are retained.
"""
import argparse
import collections
import copy
import csv
import hashlib
import heapq
import json
import math
from pathlib import Path
import shutil
import zlib

import numpy as np
import shapely as g

from regional_density_rebuild import ROOT,read,save,digest,translate,rings
from remap_fleet_zones import rebind

CAMPAIGN=ROOT/'data/scenarios/japan_1400/campaign_frontier.json'
RULES=ROOT/'data/content/sea_localization.json'
REPORT=ROOT/'reports/seazones_v265'


def unproject(point):
    return np.asarray(point)/[3000/17.8,-2400/16.1]+[128.5,45.8]


def basin(point,rules):
    ll=g.Point(unproject(point))
    return next((row['name'] for row in rules['basins'] if g.Polygon(row['polygon']).covers(ll)),rules['fallback'])


def components(ids,links,labels):
    seen=set();groups=[]
    for i in sorted(ids):
        if i in seen:continue
        group=set();todo=[i]
        while todo:
            u=todo.pop()
            if u in seen:continue
            seen.add(u);group.add(u)
            todo.extend(v for v in links[u] if v not in seen and labels[v]==labels[u])
        groups.append(group)
    return groups


def merge_group(ids,target,shapes,links):
    alive=set(ids);members={i:{i} for i in ids};revision=collections.Counter();queue=[]
    def push(a,b):
        a,b=sorted((a,b))
        if a==b or a not in alive or b not in alive:return
        shared=shapes[a].boundary.intersection(shapes[b].boundary).length
        if shared<=.0001:return
        score=(shapes[a].area+shapes[b].area)/(shared+1)
        score*=1+.2*max(len(members[a]),len(members[b]))/(len(ids)/target)
        heapq.heappush(queue,(score,a,b,revision[a],revision[b]))
    for a in sorted(alive):
        for b in sorted(links[a]&alive):
            if a<b:push(a,b)
    while len(alive)>target:
        if not queue:raise ValueError(f'Cannot merge connected sea component to {target}')
        _,a,b,ra,rb=heapq.heappop(queue)
        if a not in alive or b not in alive or revision[a]!=ra or revision[b]!=rb:continue
        combined=g.union(shapes[a],shapes[b])
        if len(g.get_parts(combined))>len(g.get_parts(shapes[a]))+len(g.get_parts(shapes[b]))-1:continue
        assert combined.is_valid
        neighbors=(links[a]|links[b])-{a,b}
        shapes[a]=combined;shapes.pop(b);alive.remove(b)
        members[a]|=members.pop(b);revision[a]+=1
        links[a]=neighbors;links.pop(b)
        for n in neighbors:
            links[n].discard(b);links[n].discard(a);links[n].add(a)
            if n in alive:push(a,n)
    return members


def consolidate(water,provinces,rules):
    ordinary={i:s for i,s in water.items() if provinces[i]['terrain']=='Sea Zone' and provinces[i]['name']!='Arctic Sea'}
    target=round(len(ordinary)*.10)
    ids=list(ordinary);tree=g.STRtree(list(ordinary.values()));links=collections.defaultdict(set)
    for j,p in enumerate(ordinary.values()):
        for k in tree.query(p,predicate='dwithin',distance=.0002):
            k=int(k)
            if j<k and p.boundary.intersection(ordinary[ids[k]].boundary).length>.0001:
                links[ids[j]].add(ids[k]);links[ids[k]].add(ids[j])
    labels={i:basin([s.representative_point().x,s.representative_point().y],rules) for i,s in ordinary.items()}
    groups=components(ids,links,labels)
    if len(groups)>target:raise ValueError(f'{len(groups)} basin components exceed requested {target} sea cells')
    quotas=[1]*len(groups)
    while sum(quotas)<target:
        j=max((j for j,group in enumerate(groups) if quotas[j]<len(group)),key=lambda j:(len(groups[j])/quotas[j],-j))
        quotas[j]+=1
    result=dict(water);members={};names={}
    for group,quota in zip(groups,quotas):
        merged=merge_group(group,quota,result,links)
        members.update(merged)
        for i in merged:names[i]=labels[i]
    assert len(members)==target
    mapping={old:i for i,olds in members.items() for old in olds if old!=i}
    return result,members,mapping,names


def localize(water,members,basins,rules):
    candidates={};duplicates=collections.defaultdict(list)
    for i in members:
        p=water[i].centroid;lon,lat=unproject([p.x,p.y]);places=rules['coastal_places']
        anchor=min(places,key=lambda a:((lon-a[0])*math.cos(math.radians(lat)))**2+(lat-a[1])**2)
        place=anchor[2]
        if not any(term in place for term in ('Bay','Gulf','Estuary','Archipelago')):place+=' Coast'
        name=basins[i]+' - '+place
        candidates[i]=(name,lon-anchor[0],lat-anchor[1])
        duplicates[name].append(i)
    names={}
    directions=['Eastern','Northeastern','Northern','Northwestern','Western','Southwestern','Southern','Southeastern']
    for name,ids in duplicates.items():
        if len(ids)==1:names[ids[0]]=name;continue
        directional=collections.defaultdict(list)
        for i in ids:
            _,dx,dy=candidates[i];direction=directions[round(math.atan2(dy,dx)/(math.pi/4))%8]
            directional[direction].append(i)
        for direction,group in directional.items():
            group.sort(key=lambda i:candidates[i][1]**2+candidates[i][2]**2)
            if len(group)>3:raise ValueError('Add a local coastal place to disambiguate '+name)
            qualifiers=[''] if len(group)==1 else ['Inner ','Outer '] if len(group)==2 else ['Inner ','Middle ','Outer ']
            for i,qualifier in zip(group,qualifiers):names[i]=name+' - '+qualifier+direction+' Waters'
    assert len(set(names.values()))==len(names)
    return names


def snapshot(folder):
    paths=[ROOT/'data/scenarios/index.json',*(ROOT/'data/scenarios/japan_1400').rglob('*.json'),*(ROOT/'data/regions').rglob('*.json'),ROOT/'data/regions/seaways/water_geometry.json.z',ROOT/'data/regions/frontier/merchant_fleet.bin']
    for p in paths:
        q=folder/p.relative_to(ROOT);q.parent.mkdir(parents=True,exist_ok=True)
        if q.exists():
            if q.read_bytes()!=p.read_bytes():raise ValueError('Snapshot does not match current input: '+str(q))
        else:shutil.copy2(p,q)
    save(folder/'manifest.json',{str(p.relative_to(ROOT)):digest(p) for p in paths})


def apply(folder):
    world=read(CAMPAIGN)
    if world.get('province_setup_revision')!=264:raise ValueError('This consolidation requires the saved v264 setup')
    snapshot(folder);original=copy.deepcopy(world);rules=read(RULES)
    waterpath=ROOT/'data/regions/seaways/water_geometry.json.z'
    oldwater={i:g.from_wkb(bytes.fromhex(value)) for i,value in json.loads(zlib.decompress(waterpath.read_bytes())).items()}
    print('Merging',len(oldwater)-2,'ordinary sea zones',flush=True)
    water,members,mapping,basins=consolidate(oldwater,world['provinces'],rules)
    names=localize(water,members,basins,rules)
    arctic=next(i for i,p in original['provinces'].items() if p['name']=='Arctic Sea')
    assert water[arctic].wkb==oldwater[arctic].wkb
    assert abs(sum(s.area for s in oldwater.values())-sum(s.area for s in water.values()))<.001
    REPORT.mkdir(parents=True,exist_ok=True);(REPORT/'.gdignore').touch()
    # Compact portable regression inputs, rather than bundling the full backup.
    guards={}
    for i,p in original['provinces'].items():
        if p['water']:continue
        stable={k:v for k,v in p.items() if k not in ('neighbors','sea_id')}
        guards[i]={'sha256':hashlib.sha256(json.dumps(stable,sort_keys=True).encode()).hexdigest(),'neighbors':sorted({mapping.get(n,n) for n in p['neighbors']}),'sea_id':mapping.get(p.get('sea_id'),p.get('sea_id'))}
    (REPORT/'land_guards.json.z').write_bytes(zlib.compress(json.dumps(guards).encode(),6))
    (REPORT/'before_water_footprint.wkb.z').write_bytes(zlib.compress(g.union_all(list(oldwater.values())).wkb,6))
    expected_geometry={m['id']:hashlib.sha256(json.dumps(translate(read(ROOT/m['geometry'].removeprefix('res://')),mapping),sort_keys=True).encode()).hexdigest() for m in original['region_modules'] if m['id']!='seaways'}
    save(REPORT/'input_checks.json',{'arctic_wkb_sha256':hashlib.sha256(oldwater[arctic].wkb).hexdigest(),'arctic_record':{k:v for k,v in original['provinces'][arctic].items() if k!='neighbors'},'expected_land_pack_semantics':expected_geometry,'base_polygons_sha256':digest(ROOT/'data/scenarios/japan_1400/polygons_current.json'),'fleet_sha256':digest(ROOT/'data/regions/frontier/merchant_fleet.bin')})
    world=translate(world,mapping);ps=world['provinces']
    for i in members:
        p=copy.deepcopy(original['provinces'][i]);point=water[i].representative_point()
        p.update(name=names[i],sea_basin=basins[i],x=round(point.x,4),y=round(point.y,4),latitude=round(float(unproject([point.x,point.y])[1]),6))
        ps[i]=p
    # The translated dictionary can collide on survivor keys: rebuild water links
    # from every input member, rather than retaining the last colliding record.
    for i,p in ps.items():
        source=members.get(i,{i})
        p['neighbors']=sorted({mapping.get(n,n) for old in source for n in original['provinces'][old]['neighbors'] if mapping.get(n,n)!=i})
        if p['water']:p['travel_neighbors']=[]
    ocean=next(i for i,p in ps.items() if p['terrain']=='Ocean');ps[ocean]['name']=rules['outer_ocean_name']
    for region,known in world['initial_known_water'].items():world['initial_known_water'][region]=sorted(set(known))
    world['province_setup_revision']=265
    # Regional art tables may refer to a retired water ID; positional arrays are
    # retained. Geometry/meshes outside seaways are not regenerated.
    for p in (ROOT/'data/regions').rglob('*.json'):
        if p==ROOT/'data/regions/seaways/geometry.json':continue
        data=read(p);updated=translate(data,mapping)
        if updated!=data:save(p,updated)
    geo_path=ROOT/'data/regions/seaways/geometry.json';geo=read(geo_path)
    edges=[]
    for row in geo['render_edges']:
        updated=row[:4]+[mapping.get(row[4],row[4]),mapping.get(row[5],row[5])]
        if updated[4]!=updated[5]:edges.append(updated)
    geo['polygons']={i:rings(s) for i,s in water.items()}
    for i in list(geo['triangles']):
        if i in mapping:geo['triangles'].pop(i)
    for i in members:
        geo['triangles'][i]=g.get_coordinates(g.constrained_delaunay_triangles(water[i])).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist()
    waterpath.write_bytes(zlib.compress(json.dumps({i:s.wkb_hex for i,s in water.items()}).encode(),6))
    geo['water_geometry']['sha256']=digest(waterpath);geo['render_edges']=edges;save(geo_path,geo)
    for spec in world['region_modules']:spec['sha256']=digest(ROOT/spec['geometry'].removeprefix('res://'))
    shipping=rebind(ROOT/'data/regions/frontier/merchant_fleet.bin',water,mapping,{m['id']:m['sha256'] for m in world['region_modules']})
    save(CAMPAIGN,world)
    indexpath=ROOT/'data/scenarios/index.json';index=read(indexpath)
    next(e for e in index['scenarios'] if e['id']=='japan_1400')['locations']=len(ps);save(indexpath,index)
    REPORT.mkdir(parents=True,exist_ok=True);(REPORT/'.gdignore').touch()
    with (REPORT/'retired_seazones.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f);writer.writerow(['retired_id','surviving_id','name'])
        writer.writerows((old,new,ps[new]['name']) for old,new in sorted(mapping.items()))
    save(REPORT/'summary.json',{'revision':265,'snapshot':str(folder),'ordinary_before':len(oldwater)-2,'ordinary_after':len(members),'water_before':len(oldwater),'water_after':len(water),'locations':len(ps),'land':sum(not p['water'] for p in ps.values()),'arctic_id':arctic,'arctic_geometry_unchanged':True,'basins':dict(collections.Counter(basins.values())),'shipping':shipping,'new_campaign_required':True})
    print(read(REPORT/'summary.json'),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');parser.add_argument('--snapshot',type=Path,required=True);args=parser.parse_args()
    if not args.apply:parser.error('Explicit --apply required; no live saves are migrated.')
    apply(args.snapshot.resolve())
