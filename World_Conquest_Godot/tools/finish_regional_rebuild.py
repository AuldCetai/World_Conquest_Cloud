"""Finish a staged regional rebuild with current visual/cache/selector builders."""
import argparse
import copy
import json
from pathlib import Path
import hashlib

from regional_rebuild import ROOT, CAMPAIGN, read, save, sha, refresh_trade_routes


def finish(root, tag, snapshot):
    root = Path(root).resolve()
    if root == ROOT.resolve():raise ValueError('Finish in a staged project root')
    world = read(root/CAMPAIGN)
    updated_trade_routes=refresh_trade_routes(world)
    path = root/'data/regions/frontier/geometry.json'
    module = read(path)
    from rebuild_visual_scenery import site_bindings, build
    bindings = site_bindings(module, world['provinces'])
    for key in ['towns', 'fort_sites', 'harbors', 'road_paths']:
        module[key] = bindings[key]
    created = []
    for pid, p in world['provinces'].items():
        if p.get('owner')!=tag or p.get('water') or p.get('impassable') or pid in module['towns']:continue
        x, y = p['x'], p['y']
        module['towns'][pid] = {'site':[x,y,x,y,8.5], 'style':p.get('local_style','steppe'),
                                'seed':int(hashlib.sha256(pid.encode()).hexdigest()[:8],16),
                                'port':False,'capital':False,'scale':.75,'grove':[],'camp':True}
        created.append(pid)
    save(path,module)
    for pack in world['region_modules']:
        pack['sha256'] = sha(root/pack['geometry'].removeprefix('res://'))
    save(root/CAMPAIGN,world)
    print('Stage settlement bindings complete',flush=True)
    from prepare_fishery_sites import main as fishery_sites
    fishing=fishery_sites(root)
    import frontier_bridges
    old = frontier_bridges.DISTRICTS
    frontier_bridges.DISTRICTS = root/'data/regions/frontier'
    try:
        bridges=frontier_bridges.bake(module,read(root/'data/regions/frontier/water.json'),world['provinces'])
        save(root/'data/regions/frontier/bridges.json',bridges)
    finally:frontier_bridges.DISTRICTS=old
    print('Stage bridges complete',len(bridges['bridges']),flush=True)
    import frontier_life_sites
    (root/'map').mkdir(exist_ok=True)
    frontier_life_sites.bake(root,root/'map/frontier_life_sites.bin')
    print('Stage motion/service props complete',flush=True)
    from remap_fleet_zones import rebind
    from regional_rebuild import polygon
    water_geo=read(root/'data/regions/seaways/geometry.json')
    fleet=rebind(root/'data/regions/frontier/merchant_fleet.bin',
                 {i:polygon(r) for i,r in water_geo['polygons'].items()}, {},
                 {p['id']:p['sha256'] for p in world['region_modules']})
    print('Stage shipping visibility complete',flush=True)
    scenery=build(root=root,apply=True,snapshot=snapshot,rebind_sites=True)
    from scenery_cache_manifest import check
    ready=check(root)
    if ready:raise ValueError(ready)
    print('Stage scenery/cache validation complete',flush=True)
    import prepare_campaign_previews as previews
    old = previews.ROOT
    previews.ROOT=root
    try:
        entry=next(p for p in read(root/'data/scenarios/index.json')['scenarios'] if p['id']=='japan_1400')
        previews.prepare(entry)
    finally:previews.ROOT=old
    print('Stage selector atlas complete',flush=True)
    return {'fishing':fishing,'scenery':scenery,'shipping':fleet,'bridges':len(bridges['bridges']),'updated_trade_routes':updated_trade_routes,
            'generated_missing_settlements':created,'cache_ready':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--tag',required=True)
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    report=finish(args.root,args.tag,args.snapshot)
    save(args.report,report)
    print(json.dumps(report,indent=2))
