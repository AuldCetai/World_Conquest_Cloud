"""Reclassify shared edges with lattice-safe side probes; no land edits."""
import collections, json, zlib
import numpy as np
import shapely as g
from regional_density_rebuild import ROOT,read,save,digest,boundaries,physical_land_mask
from test_seaways_v273 import CoastalRestoration
from remap_fleet_zones import rebind
def main():
    CoastalRestoration.setUpClass();data=CoastalRestoration
    w=data.w;ps=w['provinces'];geo=data.geo
    # Sea must follow the physical exterior, never cadastral seams or inland
    # holes. This matches the established physical-coast/Harbor survey.
    solid=physical_land_mask(data.land)
    data.water={i:g.difference(g.set_precision(s,0),solid) for i,s in data.water.items()}
    assert all(not s.is_empty and s.is_valid for s in data.water.values())
    from regional_density_rebuild import rings
    geo['polygons']={i:rings(s) for i,s in data.water.items()}
    geo['triangles']={i:g.get_coordinates(g.constrained_delaunay_triangles(s)).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist() for i,s in data.water.items()}
    waterpath=ROOT/'data/regions/seaways/water_geometry.json.z'
    waterpath.write_bytes(zlib.compress(json.dumps({i:s.wkb_hex for i,s in data.water.items()}).encode(),6))
    geo['water_geometry']['sha256']=digest(waterpath)
    edges,links=boundaries({**{i:g.set_precision(s,.0001) for i,s in data.land.items()},**data.water})
    geo['render_edges']=edges
    known=collections.defaultdict(set)
    for i,p in ps.items():
        authored={n for n in p['neighbors'] if n in data.land} if i in data.land else set()
        p['neighbors']=sorted(links[i]|authored)
        if i in data.land:
            waters=[n for n in links[i] if n in data.water]
            if waters:p['sea_id']=min(waters,key=lambda n:data.water[n].distance(g.Point(p['x'],p['y'])))
            else:p.pop('sea_id',None)
            known[p.get('region','')].update(n for n in waters if ps[n]['terrain']!='Ocean')
    for i,p in ps.items():
        for n in p['neighbors']:
            if i not in ps[n]['neighbors']:ps[n]['neighbors'].append(i);ps[n]['neighbors'].sort()
    w['initial_known_water']={k:sorted(v) for k,v in known.items()}
    save(ROOT/'data/regions/seaways/geometry.json',geo)
    for spec in w['region_modules']:spec['sha256']=digest(ROOT/spec['geometry'].removeprefix('res://'))
    rebind(ROOT/'data/regions/frontier/merchant_fleet.bin',data.water,{}, {m['id']:m['sha256'] for m in w['region_modules']})
    save(ROOT/'data/scenarios/japan_1400/campaign_frontier.json',w)
    report=read(ROOT/'reports/seaways_v273/summary.json');report['edges']=len(edges);report['side_probe']=.005;report['physical_coast_excludes_inland_seams']=True;save(ROOT/'reports/seaways_v273/summary.json',report)
if __name__=='__main__':main()
