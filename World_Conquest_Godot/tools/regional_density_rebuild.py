"""Offline, repeatable Japan-branch density/seaway rebuild.

Run --apply only after saving the current setup. Uses current authored boundaries,
merges neighbours within one owner/Region, preserves anchors and population, and
publishes all geometry and ID references together. Never edits saved campaigns.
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
import re
import zlib
import os

import numpy as np
import shapely as g
from shapely.ops import nearest_points
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / 'data/scenarios/japan_1400/campaign_frontier.json'
REPORT = ROOT / 'reports/regional_density_v264'
ID = re.compile(r'JPN-\d{6}')
RATIOS = {'China': .50, 'Vietnam': .75, 'Korea': .75, 'Philippines': .90}


def read(path): return json.loads(path.read_bytes())
def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'))+'\n', encoding='utf-8')
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def parts(shape):
    if shape.geom_type=="Polygon":return [shape] if shape.area>.000001 else []
    return [p for child in getattr(shape,"geoms",[]) for p in parts(child)]
def polygonal(shape):return g.union_all(parts(shape))
def shape(rings): return g.union_all([g.Polygon(r) for r in rings if len(r) >= 3])
def rings(geometry): return [np.asarray(p.exterior.coords)[:-1].round(4).tolist() for p in parts(geometry)]

def physical_land_mask(cells):
    """Coastal water excludes cadastral seams and enclosed inland holes."""
    closed=g.union_all(list(cells.values())).buffer(.002).buffer(-.002)
    return g.union_all([g.Polygon(p.exterior) for p in parts(closed)])
def region(p):
    if p.get('region_pack') == 'ming': return 'China'
    if p.get('region_pack') == 'korea': return 'Korea'
    return {'vietnam':'Vietnam','philippines':'Philippines'}.get(p.get('frontier_chart'))
def people(p): return p.get('rural', 0) + p.get('urban', 0)


def aggregate(a, b):
    """Population-weighted identities; no inhabitants or buildings disappear."""
    weights = [max(1, people(p)) for p in (a, b)]
    for kind in ('cultures', 'religions'):
        profiles = [p.get('demographics', {}).get(kind, {}) for p in (a, b)]
        keys = set().union(*profiles)
        a.setdefault('demographics', {})[kind] = {
            k: sum(w*p.get(k, 0) for w, p in zip(weights, profiles))/sum(weights) for k in sorted(keys)}
    for field in ('rural', 'urban', 'population'):
        if field in a or field in b: a[field] = a.get(field, 0)+b.get(field, 0)
    for field in ('development', 'island_survey', 'buildings'):
        for key, value in b.get(field, {}).items():
            if not isinstance(value, (int, float)): continue
            old = a.setdefault(field, {}).get(key, 0)
            a[field][key] = max(old, value) if field == 'buildings' and key in ('Fort', 'Harbor') else old+value
    for field in ('cores', 'claims'):
        for key, value in b.get(field, {}).items(): a.setdefault(field, {}).setdefault(key, value)


def merge_group(ids, target, cells, provinces, anchors, remap):
    active = set(ids)
    neighbors = {i:set() for i in ids}
    tree = g.STRtree([cells[i] for i in ids])
    for u, i in enumerate(ids):
        for v in tree.query(cells[i], predicate='intersects'):
            j = ids[int(v)]
            if i != j and cells[i].boundary.intersection(cells[j].boundary).length > .1:
                neighbors[i].add(j)
    heap, versions = [], collections.Counter()
    def offer(i, j):
        if i not in active or j not in active or i >= j: return
        a, b = provinces[i], provinces[j]
        if a['owner'] != b['owner'] or a.get('region') != b.get('region'): return
        if a.get('impassable',False) != b.get('impassable',False): return
        if i in anchors and j in anchors: return
        shared = cells[i].boundary.intersection(cells[j].boundary).length
        if shared <= .1: return
        # Prefer smaller, compact neighbours, avoiding long thin annexations.
        cost = (cells[i].area+cells[j].area)**1.5 / shared
        heapq.heappush(heap,(cost,i,j,versions[i],versions[j]))
    for i in ids:
        for j in neighbors[i]: offer(i,j)
    while len(active) > target and heap:
        _, i, j, vi, vj = heapq.heappop(heap)
        if i not in active or j not in active or (vi,vj)!=(versions[i],versions[j]): continue
        merged = g.union(cells[i],cells[j],grid_size=.0001)
        # Never introduce an enclosed hole or combine disconnected mainland pieces.
        if any(p.interiors for p in parts(merged)) or len(parts(merged)) > max(len(parts(cells[i])),len(parts(cells[j]))): continue
        if j in anchors: i,j=j,i
        aggregate(provinces[i],provinces[j]);cells[i]=merged
        remap[j]=i;active.remove(j);versions[i]+=1
        joined=(neighbors[i]|neighbors[j])-{i,j}
        for k in joined:
            neighbors[k].discard(j);neighbors[k].add(i)
        neighbors[i]=joined
        for k in joined: offer(*sorted((i,k)))
        if len(active)%250==0: print('remaining',len(active),flush=True)
    if len(active) != target: raise ValueError(f'Cannot safely reach {target}; {len(active)} left')
    return sorted(active)


def translate(value, mapping):
    if isinstance(value, str): return ID.sub(lambda m:mapping.get(m[0],m[0]),value).replace('.svg','.png')
    if isinstance(value, list):
        rows=[translate(v,mapping) for v in value]
        return rows  # Positional binary lookup tables must retain duplicate slots.
    if isinstance(value, dict):
        result={}
        for k,v in value.items():
            key=translate(k,mapping);item=translate(v,mapping)
            if key not in result or key==k: result[key]=item
        return result
    return value


def figure(name, ids, cells, provinces, phase):
    selected=[cells[i] for i in ids]
    box=g.union_all(selected).bounds;x0,y0,x1,y1=box
    scale=min(1000/(x1-x0),780/(y1-y0))
    im=Image.new('RGB',(1040,830),'#173745');draw=ImageDraw.Draw(im)
    for i in ids:
        p=provinces[i];raw=hashlib.sha256(p['owner'].encode()).digest()
        color=tuple(85+b%100 for b in raw[:3])
        for ring in rings(cells[i]):
            xy=[(20+(x-x0)*scale,30+(y-y0)*scale) for x,y in ring]
            draw.polygon(xy,fill=color);draw.line(xy+[xy[0]],fill='#273733',width=1)
    draw.text((12,8),f'{name}: {len(ids)} land provinces - {phase} (offline geometry view)',fill='white')
    im.save(REPORT/f'{name.lower()}_{phase}.png')


def seaways(cells, provinces, frame, coastal_width=65):
    """Shared coastal strip, island connectors, one Arctic cell and outer ocean."""
    land=polygonal(g.set_precision(g.union_all(list(cells.values())),.0001))
    print("Coastal land union ready",flush=True)
    bounds=g.box(frame[0],frame[1],frame[0]+frame[2],frame[1]+frame[3])
    water=g.difference(bounds,land,grid_size=.0001)
    arctic=g.intersection(water,g.box(frame[0],frame[1],frame[0]+frame[2],(45.8-66.5)/.00670833),grid_size=.0001)
    band=g.difference(g.intersection(land.buffer(coastal_width,quad_segs=3),bounds),land,grid_size=.0001)
    band=polygonal(g.difference(polygonal(band),polygonal(arctic),grid_size=.0001))
    islands=parts(band)
    print("Detached coastal strips",len(islands),flush=True)
    # Connect detached coastal strips by a narrow nearest-shore network.
    # These are map/exploration links; water remains forbidden to land armies.
    if len(islands)>1:
        centers=np.array([[p.representative_point().x,p.representative_point().y] for p in islands])
        distance=np.linalg.norm(centers[:,None]-centers[None,:],axis=2)
        visited={0};best=distance[0].copy();parent=np.zeros(len(islands),dtype=int);pairs=[]
        while len(visited)<len(islands):
            best[list(visited)]=np.inf;j=int(best.argmin());pairs.append((int(parent[j]),j));visited.add(j)
            closer=distance[j]<best;parent[closer]=j;best=np.minimum(best,distance[j])
        strips=[]
        for i,j in pairs:
            a,b=nearest_points(islands[i],islands[j])
            strips.append(g.LineString([a,b]).buffer(8,quad_segs=3))
        band=g.intersection(g.union_all([band,*strips]),water,grid_size=.0001)
        band=polygonal(g.difference(polygonal(band),polygonal(arctic),grid_size=.0001))
    seeds=[]
    for p in parts(land):
        line=p.exterior
        interval=180 if p.bounds[1]<-1200 else 95
        for d in np.linspace(0,line.length,max(1,int(math.ceil(line.length/interval))),endpoint=False):
            q=line.interpolate(d);seeds.append((q.x,q.y))
    print("Island connectors ready",flush=True)
    seeds=np.unique(np.round(seeds,4),axis=0)
    vor=g.get_parts(g.voronoi_polygons(g.MultiPoint(seeds),extend_to=bounds,ordered=True))
    cut=g.intersection(vor,band,grid_size=.0001)
    sea=[p for cell in cut for p in parts(cell)]
    print("Coastal pieces",len(sea),flush=True)
    # Merge tiny fragments by their longest shared water edge, preserving land.
    while True:
        tiny=[i for i,p in enumerate(sea) if p.area<40]
        if not tiny:break
        tree=g.STRtree(sea);changed=False
        for i in tiny:
            candidates=[int(j) for j in tree.query(sea[i],predicate='intersects') if j!=i]
            if not candidates:continue
            j=max(candidates,key=lambda j:sea[i].boundary.intersection(sea[j].boundary).length)
            if sea[i].boundary.intersection(sea[j].boundary).length<=.001:continue
            sea[j]=g.union(sea[j],sea[i],grid_size=.0001);sea.pop(i);changed=True;break
        if not changed:break
    sea=[p for p in sea if p.area>=40]
    outer=g.difference(water,g.union_all([arctic,*sea]),grid_size=.0001)
    rows=[('Arctic Sea',arctic),('Outer Ocean',outer)]+[(f'Coastal waters {i+1}',p) for i,p in enumerate(sea)]
    start=max(int(i.split('-')[1]) for i in provinces)+1
    result={}
    for n,(name,p) in enumerate(rows):
        if p.is_empty:continue
        ident=f'JPN-{start+n:06d}';point=p.representative_point();ocean=name=='Outer Ocean'
        result[ident]=p
        provinces[ident]={'id':ident,'name':name,'owner':'Neutral','controller':'Neutral','x':round(point.x,4),'y':round(point.y,4),'water':True,'terrain':'Ocean' if ocean else 'Sea Zone','vegetation':'None','region_pack':'seaways','region':'Arctic' if n==0 else 'Coastal seas','habitable':False,'impassable':True,'neighbors':[],'travel_neighbors':[],'development':{},'buildings':{},'cores':{},'claims':{},'rural':0,'urban':0}
    return result,land


def boundaries(cells):
    """Node all shared boundaries, including interfaces between regional packs."""
    ids=list(cells);shapes=[cells[i] for i in ids]
    network=g.union_all([p.boundary for p in shapes],grid_size=.0001)
    segments=[]
    for line in g.get_parts(network):
        if line.geom_type!='LineString':continue
        xy=np.asarray(line.coords)
        segments.extend((a,b) for a,b in zip(xy,xy[1:]) if np.linalg.norm(b-a)>.00001)
    tree=g.STRtree(shapes)
    rows=[];links=collections.defaultdict(set)
    for begin in range(0,len(segments),10000):
        batch=np.asarray(segments[begin:begin+10000]);center=batch.mean(axis=1)
        tangent=batch[:,1]-batch[:,0];length=np.linalg.norm(tangent,axis=1)
        normal=np.c_[-tangent[:,1],tangent[:,0]]/length[:,None]
        near=collections.defaultdict(set)
        for sign in [-1,1]:
            # Noding snaps coordinates to .0001. Probes must clear that lattice
            # error; smaller offsets can land on the wrong side of a shared edge.
            points=g.points(center+normal*sign*np.minimum(.005,length*.1)[:,None])
            found=tree.query(points,predicate='within')
            side=collections.defaultdict(list)
            for i,j in zip(*found):side[int(i)].append(int(j))
            for i,options in side.items():
                j=max(options,key=lambda j:shapes[j].boundary.distance(points[i])) if len(options)>1 else options[0]
                near[i].add(ids[j])
        for i,(u,v) in enumerate(batch):
            owners=sorted(near[i])
            if not owners:continue
            a=owners[0];b=owners[1] if len(owners)>1 else ''
            rows.append([*map(float,u),*map(float,v),a,b])
            if b:links[a].add(b);links[b].add(a)
        if begin%50000==0:print('global borders',begin,'/',len(segments),flush=True)
    return rows,links


def apply():
    world=read(CAMPAIGN)
    if int(world.get('province_setup_revision',0))>=264:raise ValueError('Already rebuilt; restore the saved setup before rebaking')
    REPORT.mkdir(parents=True,exist_ok=True);(REPORT/'.gdignore').write_text('')
    original=copy.deepcopy(world);provinces=world['provinces']
    basepath=ROOT/'data/scenarios/japan_1400/polygons.json';base=read(basepath)
    modules={m['id']:read(ROOT/m['geometry'].removeprefix('res://')) for m in world['region_modules']}
    source={**base['polygons']}
    for mod in modules.values():source.update(mod['polygons'])
    cells={i:shape(source[i]) for i,p in provinces.items() if not p['water']}
    originals=dict(cells);anchors={c.get('capital') for c in world['countries'].values()}|{m['province'] for m in world['market_centres'].values()}
    remap={};counts={}
    checkpoint=Path(os.environ.get('WC_REBUILD_CHECKPOINT',str(ROOT/'.cache/regional_density_v264.json.z')))
    checkpoint.parent.mkdir(parents=True,exist_ok=True)
    cached=json.loads(zlib.decompress(checkpoint.read_bytes())) if checkpoint.exists() else {}
    if cached.get('input_sha')==digest(CAMPAIGN):
        world=cached['world'];provinces=world['provinces'];remap=cached['remap'];counts=cached['counts'];watermap=cached['watermap']
        cells={i:g.from_wkb(bytes.fromhex(v)) for i,v in cached['cells'].items()}
        marine={i:g.from_wkb(bytes.fromhex(v)) for i,v in cached['marine'].items()}
        print('Resumed validated input checkpoint',flush=True)
    else:
        for name,ratio in RATIOS.items():
            ids=sorted(i for i,p in provinces.items() if not p['water'] and region(p)==name)
            figure(name,ids,cells,provinces,'before')
            target=round(len(ids)*ratio);print(name,len(ids),'->',target,flush=True)
            alive=merge_group(ids,target,cells,provinces,anchors,remap)
            counts[name]={'before':len(ids),'after':len(alive)}
            figure(name,alive,cells,provinces,'after')
        for old in list(remap):
            value=remap[old]
            while value in remap:value=remap[value]
            remap[old]=value
        for old in remap:cells.pop(old);provinces.pop(old)
        world=translate(world,remap);provinces=world['provinces']
        old_seas={i:source[i] for i,p in provinces.items() if p['water']}
        for i in old_seas:provinces.pop(i)
        print('Creating coastal seas',flush=True)
        marine,land=seaways(cells,provinces,world['world_rect'])
        # Retired water references choose the nearest actual new water polygon.
        tree=g.STRtree(list(marine.values()));marine_ids=list(marine)
        watermap={i:marine_ids[int(tree.nearest(shape(rings).representative_point()))] for i,rings in old_seas.items()}
        world=translate(world,watermap);provinces=world['provinces']
        checkpoint.write_bytes(zlib.compress(json.dumps({'input_sha':digest(CAMPAIGN),'world':world,'remap':remap,'counts':counts,'watermap':watermap,'cells':{i:p.wkb_hex for i,p in cells.items()},'marine':{i:p.wkb_hex for i,p in marine.items()}}).encode(),6))
    cells={i:polygonal(g.set_precision(p,.0001)) for i,p in cells.items()}
    marine={i:polygonal(g.set_precision(p,.0001)) for i,p in marine.items()}
    unknown=read(ROOT/'data/regions/frontier/unknown_lands.json')
    obstacles=polygonal(g.union_all(g.polygons(np.asarray(unknown['triangles']).reshape(-1,3,2))))
    marine={i:polygonal(g.difference(p,obstacles,grid_size=.0001)) for i,p in marine.items()}
    print('Clipped seas to actual coastline, excluding uncharted land',flush=True)
    # Drop isolated precision scraps into ocean; retain real island rings.
    ocean=next(i for i in marine if provinces[i]['terrain']=='Ocean')
    tiny={i for i,p in marine.items() if i!=ocean and p.area<40}
    if tiny:
        marine[ocean]=polygonal(g.union_all([marine[ocean],*[marine[i] for i in tiny]],grid_size=.0001))
        for i in tiny:marine.pop(i);provinces.pop(i)
        world=translate(world,{i:ocean for i in tiny});provinces=world['provinces']
        watermap={i:(ocean if value in tiny else value) for i,value in watermap.items()}
        print('Absorbed coastal precision fragments',len(tiny),flush=True)
    for i,p in marine.items():
        point=p.representative_point();provinces[i]["x"]=round(point.x,4);provinces[i]["y"]=round(point.y,4);provinces[i]["latitude"]=round(45.8-point.y*.00670833,6)
    all_cells={**cells,**marine}
    edges,links=boundaries(all_cells)
    all_map={**remap,**watermap}
    for i,p in provinces.items():
        # Movement remains land-only and follows authored roads/ferries.
        p['neighbors']=sorted(links[i]|{n for n in p.get('neighbors',[]) if n in provinces and n!=i and not p['water'] and not provinces[n]['water']})
        p['travel_neighbors']=[] if p['water'] else sorted({n for n in p.get('travel_neighbors',p['neighbors']) if n in provinces and n!=i and not provinces[n]['water']})
        if p['water']:continue
        if not cells[i].covers(g.Point(p['x'],p['y'])):
            point=cells[i].representative_point();p['x'],p['y']=round(point.x,4),round(point.y,4)
        adjacent=[n for n in links[i] if provinces[n]['water']]
        if adjacent:p['sea_id']=min(adjacent,key=lambda n:all_cells[n].distance(g.Point(p['x'],p['y'])))
        else:p.pop('sea_id',None)
        p['latitude']=round(45.8-p['y']*.00670833,6)
    print('Publishing coherent geometry',flush=True)
    # Single global edge table resolves cross-pack boundaries after every ID is loaded.
    for key,mod in modules.items():
        mod=translate(mod,all_map)
        ids=sorted(i for i,p in provinces.items() if p.get('region_pack')==key and not p['water'])
        mod['polygons']={i:rings(cells[i]) for i in ids}
        mod['triangles']={i:g.get_coordinates(g.constrained_delaunay_triangles(cells[i])).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist() for i in ids}
        mod['render_edges']=[];mod.pop('sea_cutouts',None)
        for field in ('ferries',):mod[field]=[v for v in mod.get(field,[]) if len(set(v))==2]
        path=ROOT/f'data/regions/{key}/geometry.json';save(path,mod)
        entry=next(m for m in world['region_modules'] if m['id']==key);entry['sha256']=digest(path)
    sea_module={'schema':1,'id':'seaways','polygons':{i:rings(p) for i,p in marine.items()},'triangles':{i:g.get_coordinates(g.constrained_delaunay_triangles(p)).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist() for i,p in marine.items()},'render_edges':edges}
    marinepath=ROOT/'data/regions/seaways/geometry.json';save(marinepath,sea_module)
    world['region_modules'].append({'id':'seaways','label':'Coastal seas','geometry':'res://data/regions/seaways/geometry.json','sha256':digest(marinepath)})
    baseids=[i for i,p in provinces.items() if not p.get('region_pack')]
    base_new={'width':base['width'],'height':base['height'],'polygons':{i:rings(cells[i]) for i in baseids}}
    newbase=ROOT/'data/scenarios/japan_1400/polygons_current.json';save(newbase,base_new)
    world['render_edges']=[];world['province_setup_revision']=264
    world['terra_incognita']=True
    for key in ('borders_binary','geometry_binary'):world.pop(key,None)
    # Coast visibility is local, never the old single ocean linked to all land.
    known=collections.defaultdict(set)
    for i,p in provinces.items():
        if not p['water']:
            known[p.get('region','')].update(n for n in links[i] if provinces[n]['water'] and provinces[n]['terrain']!='Ocean')
    world['initial_known_water']={k:sorted(v) for k,v in known.items()}
    for entry in world.get('areas',{}).values():entry['provinces']=[]
    for i,p in provinces.items():
        if p.get('area') in world.get('areas',{}):world['areas'][p['area']]['provinces'].append(i)
    world['areas']={k:v for k,v in world.get('areas',{}).items() if v['provinces']}
    save(CAMPAIGN,world)
    indexpath=ROOT/'data/scenarios/index.json';index=read(indexpath)
    entry=next(v for v in index['scenarios'] if v['id']=='japan_1400');entry.update(polygons='res://data/scenarios/japan_1400/polygons_current.json',geometry_sha256=digest(newbase),locations=len(provinces),name=f'East Asia 1400 - {len(cells):,} land provinces');save(indexpath,index)
    # Supporting regional tables also hold province IDs (roads, village sites,
    # events, ports). Remap them, excluding geometry just published and captures.
    for path in (ROOT/'data/regions').rglob('*.json'):
        if path.name=='geometry.json':continue
        data=read(path);translated=translate(data,all_map)
        if translated!=data:save(path,translated)
    with (REPORT/'province_id_map.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['retired_id','surviving_id']);writer.writerows(sorted(all_map.items()))
    from remap_fleet_zones import rebind
    fleet=rebind(ROOT/'data/regions/frontier/merchant_fleet.bin',marine,all_map,{m['id']:m['sha256'] for m in world['region_modules']})
    before_population=sum(people(p) for p in original['provinces'].values())
    after_population=sum(people(p) for p in provinces.values())
    assert before_population==after_population,(before_population,after_population)
    for tag in original['countries']:
        assert sum(people(p) for p in original['provinces'].values() if p['owner']==tag)==sum(people(p) for p in provinces.values() if p['owner']==tag),tag
    audit={'revision':264,'counts':counts,'locations':len(provinces),'land':len(cells),'sea':len(marine),'retired_ids':len(all_map),'population_before':before_population,'population_after':after_population,'shared_border_segments':len(edges),'shipping':fleet,'new_campaign_required':True,'backup':'C:/Riski/backups/province_setup_before_v264'}
    save(REPORT/'summary.json',audit)
    from finalize_density_references import finalize
    finalize(ROOT,world,original,all_map,marine)
    # Finish visual ownership/sight bindings against the FINAL published cells.
    # Keep this separate from population/economy and from the legacy survey compiler.
    from rebuild_visual_scenery import build as finish_scenery
    from datetime import datetime
    scenery_snapshot=Path(os.environ.get('WC_REBUILD_VISUAL_SNAPSHOT',
        str(ROOT.parent.parent/'backups'/('scenery_'+datetime.now().strftime('%Y%m%d_%H%M%S')))))
    finish_scenery(ROOT,apply=True,snapshot=scenery_snapshot,rebind_sites=True)

    print(read(REPORT/'summary.json'),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    if not args.apply:parser.error('Explicit --apply required; save the province setup first.')
    apply()
