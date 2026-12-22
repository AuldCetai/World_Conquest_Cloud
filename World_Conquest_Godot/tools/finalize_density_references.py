"""Preserve merged road/service references and exact water geometry for audits."""
import collections
import json
import zlib
from pathlib import Path
import numpy as np
import shapely as g


def finalize(root, world, original, mapping, marine):
    from regional_density_rebuild import save, digest
    ps=world['provinces']
    template=next(p for p in original['provinces'].values() if p['water'])
    for p in ps.values():
        if p['water']:
            for field,value in template.items():p.setdefault(field,value)
            for field,value in template['development'].items():p['development'].setdefault(field,value)
    ids=list(marine);tree=g.STRtree(list(marine.values()))
    for j,p in enumerate(marine.values()):
        for k in tree.query(p,predicate='dwithin',distance=.0002):
            if j!=k and ids[int(k)] not in ps[ids[j]]['neighbors']:ps[ids[j]]['neighbors'].append(ids[int(k)])

    groups=collections.defaultdict(list)
    for old,p in original['provinces'].items():
        new=mapping.get(old,old)
        if new not in ps or p['water']:continue
        groups[new].append(p)
        for field in ('neighbors','travel_neighbors'):
            links=set(ps[new].get(field,[]))
            for other in p.get(field,p.get('neighbors',[])):
                target=mapping.get(other,other)
                if target!=new and target in ps and not ps[target]['water']:links.add(target)
            ps[new][field]=sorted(links)
        for field in ('ferry_neighbors','ming_crossings'):
            for other,value in p.get(field,{}).items():
                target=mapping.get(other,other)
                if target!=new and target in ps:ps[new].setdefault(field,{})[target]=value
    for new,members in groups.items():
        total=sum(p.get('urban',0)+p.get('rural',0) for p in members)
        if total:
            profile=ps[new].setdefault('demographics',{}).setdefault('social_profile',{})
            keys=set().union(*(p.get('demographics',{}).get('social_profile',{}) for p in members))
            for key in keys:
                profile[key]=sum((p.get('urban',0)+p.get('rural',0))*p.get('demographics',{}).get('social_profile',{}).get(key,0) for p in members)/total
    # Province-length terms are additive when two route legs now share a province.
    for key,route in original.get('regional_trade_roads',{}).get('routes',{}).items():
        lengths=collections.defaultdict(float)
        for old,value in route.get('province_lengths',{}).items():
            new=mapping.get(old,old)
            if new in ps:lengths[new]+=value
        world['regional_trade_roads']['routes'][key]['province_lengths']=dict(lengths)
    # Symmetric sight/adjacency, but keep impassable land disconnected.
    for i,p in ps.items():
        if not p['water'] and p.get('impassable',False):
            p['neighbors']=[];p['travel_neighbors']=[]
    for i,p in ps.items():
        for field in ('neighbors','travel_neighbors'):
            p[field]=sorted(n for n in set(p.get(field,[])) if n!=i and n in ps and (ps[n]['water'] or not ps[n].get('impassable',False)))
        for n in p['neighbors']:
            if i not in ps[n]['neighbors']:ps[n]['neighbors'].append(i)
    for entry in world.get('areas',{}).values():entry['provinces']=[]
    for i,p in ps.items():
        if p.get('area') in world.get('areas',{}):world['areas'][p['area']]['provinces'].append(i)
    world['areas']={k:v for k,v in world.get('areas',{}).items() if v['provinces']}
    # Lossless holes are needed by offline navigation/continuity checks. Runtime
    # uses pretriangulated water meshes and land-first picking as before.
    path=root/'data/regions/seaways/water_geometry.json.z'
    path.write_bytes(zlib.compress(json.dumps({i:p.wkb_hex for i,p in marine.items()}).encode(),6))
    geo_path=root/'data/regions/seaways/geometry.json'
    geometry=json.loads(geo_path.read_bytes())
    geometry['water_geometry']={'path':'res://data/regions/seaways/water_geometry.json.z','sha256':digest(path)}
    save(geo_path,geometry)
    next(m for m in world['region_modules'] if m['id']=='seaways')['sha256']=digest(geo_path)
    # Re-cut ship sight cells only: retain sailing paths, clocks and ship art.
    from remap_fleet_zones import rebind
    shipping=rebind(root/'data/regions/frontier/merchant_fleet.bin',marine,mapping,{m['id']:m['sha256'] for m in world['region_modules']})
    save(root/'data/scenarios/japan_1400/campaign_frontier.json',world)
    report=root/'reports/regional_density_v264/summary.json'
    audit=json.loads(report.read_bytes()) if report.exists() else {}
    audit['shipping']=shipping
    audit['population_by_owner_before']={tag:sum(p.get('urban',0)+p.get('rural',0) for p in original['provinces'].values() if p['owner']==tag) for tag in original['countries']}
    audit['population_by_owner_after']={tag:sum(p.get('urban',0)+p.get('rural',0) for p in ps.values() if p['owner']==tag) for tag in world['countries']}
    assert audit['population_by_owner_before']==audit['population_by_owner_after']
    save(report,audit)


if __name__=='__main__':
    import argparse
    from regional_density_rebuild import ROOT,read
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--checkpoint',type=Path,default=ROOT/'.cache/regional_density_v264.json.z')
    args=parser.parse_args()
    state=json.loads(zlib.decompress(args.checkpoint.read_bytes()))
    current=read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json')
    water=json.loads(zlib.decompress((ROOT/'data/regions/seaways/water_geometry.json.z').read_bytes()))
    marine={i:g.from_wkb(bytes.fromhex(value)) for i,value in water.items()}
    original=read(args.snapshot/'data/scenarios/japan_1400/campaign_frontier.json')
    finalize(ROOT,current,original,{**state['remap'],**state['watermap']},marine)
    print('PASS finalized population, roads, Areas and sailing sight references')
