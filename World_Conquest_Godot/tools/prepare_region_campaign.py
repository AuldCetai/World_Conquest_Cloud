"""Compile enabled Japan region packs on top of the untouched legacy campaign.
Run with Python 3.12, numpy, scipy, shapely >= 2.1, mapbox-earcut and Pillow.
Rebuild regional scenery and previews afterwards (see REGIONS.md).
The game only reads the results. Input ordering defines stable province IDs.
"""
from pathlib import Path
import math, json, hashlib, importlib, itertools
import shapely as geo
from collections import defaultdict
from copy import deepcopy

ROOT=Path(__file__).resolve().parents[1]
JAPAN=ROOT/'data/scenarios/japan_1400'
REGIONS=ROOT/'data/regions'
def read(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def write(p,v):
    p.write_bytes((json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def xy(v):return [round(float(z),4) for z in v]
def exterior(poly):return [xy(pair) for pair in list(poly.exterior.coords)[:-1]]
def trade_connections(world,market,docks):
    """Ship to the gateway. Reuse its priced routes for onward trade.
    Only the real harbor approaches and onward dry roads count as paved.
    Sea distance is a port-to-port estimate, never a new army shortcut.
    """
    hub=market['id']
    gateway=market['gateway']
    centres=world['market_centres']
    adapter=read(ROOT/'data/content/trade_road_routes.json')['maps']['japan_1400']
    extra=world.setdefault('regional_trade_roads', {'market_centres':{},'routes':{}})
    def berth(sites,key):
        return next(d for d in sites if d['province']==centres[key]['province'])
    origin=berth(docks,hub)
    landing=berth(read(JAPAN/'harbors.json')['harbors'],gateway)
    dry={d['province']:geo.LineString(d['connector']).length for d in (origin,landing)}
    sea=math.dist(origin['point'],landing['point'])
    extra['market_centres'][hub]=origin['province']
    for dest in centres:
        if dest==hub: continue
        weights=defaultdict(float,dry)
        distance=sea
        if dest!=gateway:
            path='|'.join(sorted((dest,gateway)))
            trunk=adapter['routes'].get(path,extra['routes'].get(path))
            if not trunk or not trunk['available']: continue
            distance+=trunk.get('sea_leg',{}).get('length',0.)
            for pid,length in trunk['province_lengths'].items():weights[pid]+=length
        extra['routes']['|'.join(sorted((hub,dest)))]=dict(available=True,
            total_length=round(sum(weights.values()),7),sea_leg={'length':round(distance,7)},
            province_lengths={k:round(v,7) for k,v in sorted(weights.items())})

def add_region(world,region):
    cfg=read(region/'region.json')
    slug=cfg['id']
    if slug!=region.name: raise ValueError(f'Unexpected module {slug}')
    region_title=cfg['title']
    country=read(region/'realms.json')
    old=world['provinces']
    land=read(region/'coasts.json')
    priority=cfg['seat_names']
    land.sort(key=lambda t:priority.index(t['name']) if t['name'] in priority else len(priority))
    names=[r['name'] for r in land]+[s[0] for s in cfg['seas']]
    ids={n:'JPN-%06d'%(cfg['province_start']+i) for i,n in enumerate(names)}
    if len(names)!=len(ids) or set(old).intersection(ids.values()) or set(world['countries']).intersection(country):
        raise ValueError(f"{slug} conflicts with an existing name, ID, or realm")
    assert min(ids.values())>max(old),'Only append new IDs so cached border indices remain stable'
    world['countries'].update(country)
    world['country_order'].extend(country)
    province={};shapes={};borders=defaultdict(list)
    zones={ids[label]:geo.box(*coords) for label,*coords in cfg['seas']}
    for r in land:
        name=r['name'];pid=ids[name]
        shapes[pid]=geo.union_all([geo.Polygon(ring) for ring in r['rings']])
        for ring in r['rings']:
            for a,b in zip(ring,ring[1:]+ring[:1]):
                if a!=b: borders[tuple(sorted([tuple(a),tuple(b)]))].append(pid)
    landmask=geo.union_all(list(shapes.values()))
    if not geo.union_all(list(zones.values())).covers(landmask):
        raise ValueError(f"{slug} has land outside its own sea chart")
    ports=cfg['ports']
    market=cfg['market']
    if market['id'] in world['market_centres']: raise ValueError('Duplicate market '+market['id'])
    world['market_centres'][market['id']]=dict(id=market['id'],name=market['id'].capitalize(),province=ids[market['seat']],
        coordinates=market['coordinates'],placement='regional port',offset_map_units=0.0)
    for name,*coords in cfg['seas']:
        pid=ids[name];cell=zones[pid]
        shapes[pid]=cell.difference(landmask)
        q=deepcopy(old['JPN-000150'])
        center=cell.centroid
        if not shapes[pid].contains(center):center=shapes[pid].representative_point()
        q.update(id=pid,name=name,x=center.x,y=center.y,neighbors=[],region_pack=slug)
        province[pid]=q
    for r in land:
        name=r['name'];pid=ids[name];owner=cfg['lords'][r['kingdom']]
        x,y=r['center'];geom=shapes[pid];assert geom.contains(geo.Point(x,y)),name
        zone=next(k for k,v in zones.items() if v.contains(geo.Point(x,y)))
        town=r['capital'];tier=ports.get(name,0)
        terrain=r['terrain'];high=terrain=='Mountains';flat=terrain=='Plains'
        rural=int(min(19,3+math.sqrt(geom.area)*(.38 if high else .68 if flat else .51)))
        if town:rural=max(12,rural)
        urban=3500 if name==market['seat'] else 2400 if town else min(1700,400+100*rural)
        goods=cfg['products'][name]
        native=r['kingdom']=='Tokara'
        demo=dict(cultures={'Japanese':100.} if native else {'Ryukyuan':100.},
            religions={'Buddhist-Shinto syncretism':100.} if native else {'Ryukyuan traditions':100.},
            rule='Japan',social_profile={'elite_share':.015,'nomad_share':0.})
        farm=max(1,rural-2); buildings={'Farm':farm,'Smithy':max(1,urban//300)}
        if tier: buildings['Harbor']=tier
        cap=min(35,rural+(2 if high else 6 if flat else 4))
        survey={'arable':cap,'quarries':0}
        province[pid]=dict(id=pid,x=x,y=y,latitude=round(45.8-y*16.1/2400,6),continent='Asia',owner=owner,controller=owner,
            neighbors=[],water=False,impassable=False,habitable=True,terrain=terrain,vegetation='Farmlands' if flat else 'Forest',
            resource=goods,properties={},cores={owner:{'since_day':1,'expires_day':None}},claims={},development={'Agriculture':0,'Commerce':0,'Infrastructure':0},
            buildings=buildings,urban=urban,rural=rural*1000,name=name,demographics=demo,area=r['area'],region=region_title,
            area_color='#'+hashlib.sha256(r['area'].encode()).hexdigest()[:6],region_color='#52a598',
            market='hakata' if native else market['id'],sea_id=zone,region_pack=slug,island_survey=survey)
    for tag,r in country.items():
        assert province[r['capital_province']]['owner']==tag and r['capital_name']==province[r['capital_province']]['name'],r
    for r in land: assert province[ids[r['name']]]['owner'] in world['countries'],r['name']
    def connect(a,b):
        for i,j in [(a,b),(b,a)]:
            p=(province if i in province else old)[i]
            if j not in p['neighbors']:p['neighbors'].append(j)
    for r in land:
        pid=ids[r['name']]
        for other in r['neighbors']:connect(pid,ids[other])
        for sea,cell in zones.items():
            if cell.intersects(shapes[pid]):connect(pid,sea)
    for a,b in itertools.combinations(zones,2):
        if zones[a].intersection(zones[b]).length>.01: connect(a,b)
    for label,targets in cfg['sea_gates'].items():
        for dest in targets:connect(ids[label],dest)
    linked={}; paths=[]
    for a,b in cfg['ferries']:
        left=ids.get(a,a);right=ids.get(b,b);connect(left,right)
        if left in old:linked[left]=old[left]
        if right in old:linked[right]=old[right]
        paths.append([left,right])
    for p in province.values():p['neighbors'].sort()
    world['initial_visibility'][region_title]=[region_title]
    world['initial_known_water'][region_title]=list(zones)
    data={'id':slug,'schema':1,'polygons':{},'triangles':{},'render_edges':[],'ferries':paths}
    for key in ('whale_pods','bird_flights'):
        data[key]=cfg.get(key,[])
    for centre,angle,rx,ry,phase,scale,calf in data['whale_pods']:
        if geo.Point(centre).distance(landmask) < max(rx,ry)+7:
            raise ValueError(f'{slug} whale pod too close to land at {centre}')
    for pid,shape in shapes.items():
        parts=[p for p in geo.get_parts(shape) if p.area>.00001]
        data['polygons'][pid]=[exterior(part) for part in parts]
        triangles=geo.get_parts(geo.constrained_delaunay_triangles(shape))
        data['triangles'][pid]=[point for tri in triangles for point in exterior(tri)]
        assert abs(sum(t.area for t in triangles)-shape.area)<.01,pid
    for (a,b),ps in borders.items():
        data['render_edges'].append([*a,*b,ps[0],ps[1] if len(ps)>1 else province[ps[0]]['sea_id']])
    for a,b in itertools.combinations(zones,2):
        shared=zones[a].intersection(zones[b])
        if shared.length>.01:
            for line in geo.get_parts(shared.difference(landmask)):
                if line.length>.01:data['render_edges'].append([*xy(line.coords[0]),*xy(line.coords[-1]),a,b])
    data.update(importlib.import_module(slug+'_ports').build(region,province))
    data.update(importlib.import_module(slug+'_roads').build(region,{**linked,**{i:v for i,v in province.items() if not v['water']}},data['harbors']))
    data.update(importlib.import_module(slug+'_terrain').build(region,province,shapes,data))
    trade_connections(world,market,data['harbors'])
    world['provinces'].update(province)
    for a,b in paths:
        length=round(geo.LineString(data['march_routes']['|'.join(sorted((a,b)))]).length,5)
        for u,v in [(a,b),(b,a)]:
            world['provinces'][u].setdefault('ferry_neighbors',{})[v]=length
    output=region/'geometry.json';write(output,data)
    world.setdefault('region_modules',[]).append(dict(id=slug,label=cfg.get('label',region_title),
        focus=xy(landmask.bounds),geometry='res://'+output.relative_to(ROOT).as_posix(),sha256=sha(output)))
    x,y,w,h=world.get('world_rect',[0,0,world['width'],world['height']])
    left,top,sx,sy=cfg['bounds']
    world['world_rect']=[min(left,x),min(top,y),max(left+sx,x+w)-min(left,x),max(top+sy,y+h)-min(top,y)]
    print(slug,len(land),'land',len(zones),'sea',len(country),'countries',len(ports),'built ports')
def compile_campaign():
    world=read(JAPAN/'map.json')
    entries=read(REGIONS/'japan.json')
    for slug in entries['enabled']:
        if not slug.isidentifier():raise ValueError(slug)
        if slug=='korea':
            import korea_campaign
            korea_campaign.add_region(world,REGIONS/slug)
        else:
            add_region(world,REGIONS/slug)
    count=sum(not p['water'] for p in world['provinces'].values())
    world['name']=entries['title']+f' ({count} land provinces)'
    output=JAPAN/'campaign.json'
    write(output,world)
    index=ROOT/'data/scenarios/index.json';catalog=read(index)
    entry=next(e for e in catalog['scenarios'] if e['id']=='japan_1400')
    if "korea" in entries["enabled"]:
        entry["ryukyu_map"]="res://data/scenarios/japan_1400/campaign_ryukyu.json"
    entry.update(name=world['name'],locations=len(world['provinces']),map='res://data/scenarios/japan_1400/campaign.json',
        legacy_map='res://data/scenarios/japan_1400/map.json',geometry_sha256=sha(JAPAN/'polygons.json'))
    write(index,catalog)
    print('Campaign',len(world['provinces']),sha(output))
if __name__=='__main__':
    compile_campaign()
