"""Compile the 1400 land extension on the immutable ocean and island survey.
Rebuild from the installed chart, or pass --base with a pre-southern tree including the five island ferries.
The CSV anchors are representative places, not a reconstruction of political borders.
"""
from southern_geography import ROOT,FOLDER,partition,links,project,degrees,records
from pathlib import Path
from southern_paths import connect
from community_seats import apply_seats
from sparse_tracks import trim_frontier,trim_south
from bluewater_chart import digest,save,CAMPAIGN,REG
from frontier_land_trade import shortest,graph_for
import argparse, colorsys, collections, heapq, hashlib, json, math, random, struct, zlib
import shapely as g
import numpy as np
from bake_island_relief import load_sampler
from bake_island_hydro import water_mask
from scenery_cache_manifest import refresh,check

def load(p):return json.loads(p.read_bytes())
def tint(i):
    return '#%02x%02x%02x'%tuple(round(255*c) for c in colorsys.hls_to_rgb((i*.61803398875+.052)%1,.53 if i%2==0 else .44,.53))
def style(r,lat):
    base=r['style']
    if lat>60:return 'arctic'
    if lat>53:return 'taiga'
    return {'malay':'isles','pacific':'isles','himalaya':'amur','steppe':'steppe','papua':'hills',
        'australia':'steppe','bengal':'viet','java':'cham','indochina':'viet'}[base]
def continent(r):
    if r['tag'] in 'SINU SSEW SKOY SYUP SUGP SUNX SDEN'.split():return 'North America'
    return 'Oceania' if r['style'] in ('australia','pacific','papua') else 'Asia'

def realms(rows,capitals,cells,xy,neighbors):
    # Grow over land, taking the water gap into account only for unseeded islands.
    labels={v:k for k,v in capitals.items()}
    names={v:rows[k]['seat'] for k,v in capitals.items()}
    loc=list(cells)
    ix=g.STRtree(list(cells.values()))
    for place in records('places.csv'):
        if place['tag'] not in rows:continue
        pin=g.Point(project(place['lon'],place['lat']))
        k=loc[int(ix.nearest(pin))]
        if k not in names and cells[k].distance(pin)<5.:
            names[k]=place['name']
            labels[k]=place['tag']
    queue=[(0.,k,tag) for k,tag in labels.items()]
    heapq.heapify(queue)
    got={}
    while queue:
        cost,key,tag=heapq.heappop(queue)
        if key in got:continue
        got[key]=tag
        for n in neighbors[key]:
            if n not in got:heapq.heappush(queue,(cost+math.dist(xy[n],xy[key]),n,tag))
    pins=g.STRtree([g.Point(xy[i]) for i in labels])
    seeded=list(labels)
    for k in cells:
        if k not in got:got[k]=labels[seeded[int(pins.nearest(g.Point(xy[k])))]]
    return got,names

def districts(world,rows,caps,xy,owners,neighbors,ps):
    # Small connected, fixed-scope administrative groups, independent of later conquests.
    pending=set(owners)
    n=0
    while pending:
        a=min(pending)
        members=[a]
        pending.remove(a)
        for i in members:
            for j in sorted(neighbors[i]):
                if j in pending and owners[j]==owners[a] and len(members)<6:
                    pending.remove(j);members.append(j)
        n+=1
        area=f'AR-SOUTH-{n:04d}'
        tag=owners[a]
        reg=rows[tag]['region']
        shade=tint(n+30)
        seat=max(members,key=lambda p:ps[p]['urban'])
        title=ps[seat]['name']+' District'
        world['areas'][area]=dict(name=title,region=reg,provinces=members,color=shade)
        for k in members:
            ps[k].update(area=area,area_name=title,area_color=shade,region=reg,
                         region_color=world['countries'][tag]['color'],administrative_source_area=rows[tag]['name'])
        world['initial_visibility'].setdefault(reg,[reg])
        world['initial_known_water'].setdefault(reg,[])

def prepare(world):
    rows={r['tag']:r for r in records('communities.csv')}
    cells,xy,caps,coasts=partition(rows.values())
    assert len(caps)==len(rows)
    neighbors=links(cells)
    ps=world['provinces']
    people=world['countries']
    owners,names=realms(rows,caps,cells,xy,neighbors)
    rng=random.Random(140061)
    new=list(cells)
    field=load_sampler()
    shore,height,forest,valid=field(*np.array(list(xy.values())).T)
    wet=water_mask()
    built=set(names.values())
    for i,(tag,r) in enumerate(rows.items()):
        lon,lat=degrees(xy[caps[tag]])
        cap=caps[tag]
        assert tag not in people
        people[tag]=dict(tag=tag,name=r['name'],short_name=r['name'].replace(' Communities','').replace(' Chiefdoms',''),
           starting_ruler=r['ruler'],dynasty=r['seat'],primary_culture=r['culture'],primary_religion=r['religion'],
           capital_name=r['seat'],capital=cap,capital_province=cap,capital_provinces={'japan_1400':cap},
           capital_coordinates=[round(lat,5),round(lon,5)],continent=continent(r),color=tint(i),scenario_only=['japan_1400'],
           historical_context=r['context'],playable=True,nomadic=bool(r['style']=='steppe' and lat<54),
           flag_texture='res://Assets/flags/countries/'+tag+'.png',region_pack='southern',local_style=style(r,lat),
           southern_style=r['style'],settlement_kind=r['kind'])
        world['country_order'].append(tag)
    occupied=collections.defaultdict(list)
    for k in names:occupied[owners[k]].append(k)
    for i,k in enumerate(new):
        pt=xy[k];lon,lat=degrees(pt);tag=owners[k];r=rows[tag]
        capital=caps[tag]==k
        coast=coasts[k]
        island=cells[k]
        local=r['style']
        warm=abs(lat)<25
        dry=bool(local=='australia' and 116<lon<145 and -34<lat<-16 and not coast)
        upland=bool(27<lat<37 and lon<103)
        h=height[i] if valid[i]>.14 else rng.uniform(.11,.49)
        if upland:h+=.28
        terrain='Desert' if dry else 'Mountains' if h>.54 else 'Highlands' if h>.44 else 'Hills' if h>.30 else 'Plains'
        veg='Grassland' if dry or lat>63 or h>.62 or forest[i]<.42 and not warm else ('Jungle' if warm else 'Forest')
        if k not in names:
            ref=min(occupied[tag],key=lambda j:math.dist(pt,xy[j]))
            a,b=pt-xy[ref]
            heading=['East','Southeast','South','Southwest','West','Northwest','North','Northeast'][round(math.atan2(b,a)*4/math.pi)%8]
            suffix=('Shore','Inlet','Coast','Bay','Cape','Headland') if coast else (
                ('Dunes','Basin','Sands','Springs','Drylands') if dry else
                ('Range','Heights','Ridge','Pass','Hills','Foothills') if h>.3 else
                ('Vale','Grove','Plain','Fields','Lowlands','Valley','Woods'))
            title=names[ref]
            options=[heading+' '+title,title+' '+suffix[i%len(suffix)],heading+' '+title+' '+suffix[i%len(suffix)]]
            options+=[heading+' '+title+' '+name for name in suffix]
            name=next((v for v in options if v not in built),None)
            if name is None:
                # A locality is named for geographic direction and relative distance.
                name=("Upper " if h>.45 else "Outer ")+heading+" "+title+" "+suffix[i%len(suffix)]
            while name in built:name='Far '+name
            names[k]=name;built.add(name)
        community=r['kind']=='community'
        density=(.11 if local=='australia' or lat>55 or dry else .36 if local in ['steppe','pacific','papua','himalaya'] else .91 if community else 1.65)
        if local in ['java','bengal'] and h<.4:density*=1.8
        pop=max(70,round((rng.uniform(2500,7800)*density*(1.9 if capital else 1.0)*min(1.3,math.sqrt(island.area/1300)))/10)*10)
        urban=int(pop*(.31 if capital else .11 if not community else .034))
        if h>.4: goods=['wood','iron','copper','gems','wood','food','silver']
        elif dry or lat>50:goods=['livestock','wood','wool','salt','food','iron']
        elif warm:goods=['food','fruit','wood','spices','incense','dyes','cotton','food','wood']
        else:goods=['food','wood','fruit','livestock','clay','iron','salt','food']
        resource=rng.choice(goods)
        if tag in ('STID','STER','SBAN') and capital:resource='spices'
        if local=='australia' and resource in ('wool','livestock','iron','cotton'):resource=rng.choice(['food','wood','salt','clay'])
        # Local resources use the common goods catalogue. Precious deposits are sparse.
        if resource in ('gems','silver') and i%7:resource='wood' if warm else 'food'
        if local in ('australia','pacific','papua') and resource in ('iron','wool','incense','cotton','silver','gems','copper'):
            resource=('food','wood','salt','fruit','clay')[i%5]
        dev=int(capital)+int(pop>=5000)+int(pop>=10000)
        arable=2 if dry else 6 if h>.4 else 13
        buildings={'Farm':max(0,min(arable,pop//1400,(pop-urban)//1000)),'Smithy':max(0,min(6,pop//4000))}
        if capital and not community:buildings['Fort']=1
        ps[k]=dict(id=k,name=names[k],x=round(pt[0],5),y=round(pt[1],5),latitude=round(lat,6),continent=continent(r),
            region_pack='southern',local_style=style(r,lat),southern_style=local,
            owner=tag,controller=tag,water=False,impassable=False,habitable=True,neighbors=neighbors[k][:],travel_neighbors=[],
            terrain=terrain,vegetation=veg,resource=resource,properties={},claims={},cores={tag:dict(since_day=1,expires_day=None)},
            development=dict(Agriculture=int(not dry and h<.55 and pop>600),Commerce=dev,Infrastructure=int(capital)+int(pop>6000)),
            buildings={a:b for a,b in buildings.items() if b},urban=urban,rural=pop-urban,
            demographics=dict(cultures={r['culture']:100.},religions={r['religion']:100.},rule='Japan',
                social_profile=dict(elite_share=.009 if community else .015,nomad_share=.42 if people[tag]['nomadic'] else 0.)),
            island_survey=dict(arable=arable,quarries=8 if h>.4 else 3))
    districts(world,rows,caps,xy,owners,neighbors,ps)
    return cells,xy,caps,neighbors

def town_art(world,cells,xy,module):
    ps=world['provinces']
    harbors={h['province']:h for h in module['harbors']}
    waters={k:g.from_wkb(w) for k,w in json.loads(zlib.decompress((ROOT/REG/'seaways/water_geometry.json.z').read_bytes())).items()}
    tree=g.STRtree(list(waters.values()))
    waterids=list(waters)
    rng=random.Random(41343)
    mask=water_mask()
    for k,cell in cells.items():
        p=ps[k];pt=xy[k];cap=world['countries'][p['owner']]['capital']==k
        if k in harbors:
            bank=g.Point(harbors[k]['point'])
            water=waterids[int(tree.nearest(bank))]
            p['sea_id']=water
            if water not in p['neighbors']:p['neighbors'].append(water)
            if k not in ps[water]['neighbors']:ps[water]['neighbors'].append(k)
            prior=world['initial_known_water'][p['region']]
            if water not in prior:prior.append(water)
            if cap or p['urban']>1700 or rng.random()<.30:p['buildings']['Harbor']=1
        site=[p['x'],p['y']]
        radius=min(13.,max(.5,cell.boundary.distance(g.Point(pt))*.86))
        roads=[g.LineString(np.array(line)[:,:2]) for line in module['road_paths'].get(k,[]) if len(line)>1]
        grove=[]
        for j in range(13):
            a=rng.uniform(-math.pi,math.pi)
            o=pt+np.array([math.cos(a),math.sin(a)])*rng.uniform(8.7,21.)
            point=g.Point(o)
            if not cell.contains(point) or mask.contains(point) or any(t.distance(point)<1.9 for t in roads):continue
            if p['terrain']!='Desert':grove.append(o.round(4).tolist())
            if len(grove)>=5:break
        module['towns'][k]=dict(site=site+site+[round(radius,3)],style=p['local_style'],seed=rng.randint(0,2000000000),
           port=k in harbors,capital=cap,scale=1.09 if cap else .78,grove=grove,camp=False)
    print('Towns',len(cells),'ports',len(harbors),'in operation',sum('Harbor' in ps[i]['buildings'] for i in cells),flush=True)

def offshore_seats(world,module):
    # Tiny detached islands can share a cell with a distant piece of land.
    # Their seat, not the nearest satellite, determines the local polity.
    ps=world['provinces']
    old_regions={k:p['region'] for k,p in ps.items() if p.get('region_pack')=='southern'}
    anchors={
        12986: ('Kinmen', 'JM15','Fujian',118.42,24.47),
        14779: ('Attu', 'SUNX','Aleutian Islands',172.95,52.88),
        14780: ('Agattu', 'SUNX','Aleutian Islands',173.66,52.44),
        14921: ('Kiska', 'SUNX','Aleutian Islands',177.61,52.07),
        14931: ('Natewa Bay', 'SFIV','Fiji',179.64,-16.37),
        14776: ('Auckland Islands', 'Neutral','Southern Ocean',166.1,-50.8),
        14777: ('Macquarie Island', 'Neutral','Southern Ocean',158.9,-54.5),
        14915: ('Campbell Island', 'Neutral','Southern Ocean',169.2,-52.5),
        14939: ('Rēkohu', 'Neutral','Chatham Islands',183.5,-44.0),
        15088: ('Kiritimati', 'Neutral','Line Islands',202.6,1.8),
        14778: ('Medny', 'Neutral','Commander Islands',167.71,54.73),
        15099: ('Bering Island', 'Neutral','Commander Islands',166.56,54.82),
    }
    for i,(name,owner,region,lon,lat) in anchors.items():
        key=f'JPN-{i:06d}'
        p=ps[key]
        if math.dist((p['x'],p['y']),project(lon,lat))>18:raise ValueError('Check offshore seat '+name)
        area=world['areas'][p['area']]
        assert area['provinces']==[key] and world['countries'][p['owner']]['capital']!=key
        area.update(name=name+' District',region=region)
        p.update(name=name,owner=owner,controller=owner,region=region,area_name=area['name'])
        world['initial_visibility'].setdefault(region,[region])
        known=world['initial_known_water'].setdefault(region,[])
        if p.get('sea_id') and p['sea_id'] not in known:known.append(p['sea_id'])
        if owner=='Neutral':
            p.update(urban=0,rural=0,buildings={},cores={},region_color='#737d73',
                     administrative_source_area=region,resource='food',
                     development=dict(Agriculture=0,Commerce=0,Infrastructure=0))
            p['demographics'].update(cultures={},religions={})
        else:
            c=world['countries'][owner]
            p.update(cores={owner:dict(since_day=1,expires_day=None)},region_color=c['color'],
                     administrative_source_area=c['name'],continent=c['continent'])
            p['demographics'].update(cultures={c['primary_culture']:100.},religions={c['primary_religion']:100.})
            p['southern_style']=c.get('southern_style','indochina')
            p['local_style']=c.get('local_style','viet')
            module['towns'][key]['style']=p['local_style']
    # Unsettled waypoints keep a navigable sea approach and empty building lots.
    for region in set(old_regions.values()):
        former={ps[k]['sea_id'] for k,r in old_regions.items() if r==region and ps[k].get('sea_id')}
        current={ps[k]['sea_id'] for k in old_regions if ps[k]['region']==region and ps[k].get('sea_id')}
        world['initial_known_water'][region]=[i for i in world['initial_known_water'][region] if i not in former-current]

def markets(world,caps,cells):
    ps=world['provinces'];hubs=world['market_centres']
    trade=world['regional_trade_roads']
    new={}
    graph=graph_for(ps)
    for k in list(graph):
        if not ps[k].get('habitable',True) or ps[k].get('impassable'):
            for j in graph.pop(k):graph[j].pop(k,None)
    # A regional seat serves several neighbouring communities. Shipping
    # spans earn no paving bonus; weigh the dry halves on their home roads.
    chosen="SBEN STIB SAVA SAYU SMEL SMIN SMAJ SBRU STER SKUK SARR SEOR SNOO STAM SFIJ SHWA SALY SYUP SNAN".split()
    for tag in chosen:
        k=caps[tag];key='hub_'+tag.lower()
        p=ps[k];new[key]=k
        hubs[key]=dict(id=key,name=p['name'],province=k,coordinates=degrees((p['x'],p['y'])).round(6).tolist(),placement='regional market',offset_map_units=0.)
        trade['market_centres'][key]=k
    queue=[(0.,k,key) for key,k in new.items()];heapq.heapify(queue)
    done=set()
    while queue:
        cost,a,key=heapq.heappop(queue)
        if a in done:continue
        done.add(a)
        if a in cells:ps[a]['market']=key
        for b,w in graph[a].items():
            if b not in done:heapq.heappush(queue,(cost+w,b,key))
    assert all(ps[k].get('market') for k in cells)
    # New roads also shorten some older inland routes. Rebuild the same
    # ledger entries and retain their original ordering for equal-length ties.
    from frontier_land_trade import route_order
    keys=set(trade['routes'])
    keys.update('|'.join(sorted((a,b))) for a in new for b in hubs if a!=b)
    prior={}
    for token in sorted(keys):
        key,dest=route_order(token,ps,{name:hub['province'] for name,hub in hubs.items()})
        k=hubs[key]['province']
        if key not in prior:prior[key]=shortest(graph,k)
        prev=prior[key]
        hub=hubs[dest]
        nxt=hub['province']
        legs=collections.defaultdict(float)
        sea=0.
        while nxt!=k:
            x=prev[nxt]
            distance=graph[nxt][x]
            if x in ps[nxt].get('ferry_neighbors',{}):sea+=distance
            else:
                legs[x]+=distance*.5;legs[nxt]+=distance*.5
            nxt=x
        trade['routes'][token]=dict(available=True,total_length=round(sum(legs.values())+sea,6),
            sea_leg={'length':round(sea,6)},province_lengths={i:round(v,6) for i,v in legs.items()})

def polygons(module,cells,neighbors):
    # Keep every joined vertex bit-identical to the artwork at GPU precision.
    edges=[]
    for key,cell in cells.items():
        module['polygons'][key]=[np.array(poly.exterior.coords)[:-1].round(5).tolist() for poly in g.get_parts(cell)]
        tri=g.constrained_delaunay_triangles(cell)
        if abs(tri.area-cell.area)>.05:raise ValueError(key)
        coords=g.get_coordinates(tri).reshape(-1,4,2)[:,:3].reshape(-1,2)
        module['triangles'][key]=coords.round(5).tolist()
        for other in neighbors[key]:
            if key>=other:continue
            edge=cell.intersection(cells[other])
            for line in g.get_parts(edge):
                if line.geom_type!='LineString':continue
                points=np.asarray(line.coords).round(5).tolist()
                edges.extend([*a,*b,key,other] for a,b in zip(points,points[1:]) if a!=b)
    module['render_edges']=edges

def publish(base,world,module):
    folder=REG/'southern'
    path=folder/'geometry.json'
    save(ROOT/path,module)
    world['southern_expansion_version']=1
    world['region_modules'].append(dict(id='southern',label='Southern seas and the outer rim',
        geometry='res://'+path.as_posix(),sha256=digest(ROOT/path)))
    original=digest(base/CAMPAIGN).encode()
    out=ROOT/CAMPAIGN
    out.write_bytes(json.dumps(world,ensure_ascii=True,separators=(',',':')).encode()+b'\r\n')
    index=Path('data/scenarios/index.json')
    data=load(base/index)
    scenario=next(r for r in data['scenarios'] if r['id']=='japan_1400')
    scenario.update(name='East Asia & Pacific 1400',locations=len(world['provinces']))
    save(ROOT/index,data)
    ports=out.parent/'coastal_ports.json'
    doc=load(ports)
    doc['coastal_provinces']=sorted(set(k for k in doc['coastal_provinces'] if k<'JPN-011000')|{p['province'] for p in module['harbors']})
    save(ports,doc)
    # Island approaches and country flags stay on their original source IDs.
    relative=REG/'visual_scenery.json'
    raw=(base/relative).read_bytes()
    assert raw.count(original)==1
    (ROOT/relative).write_bytes(raw.replace(original,digest(out).encode()))
    fleet=REG/'frontier/merchant_fleet.bin'
    data=(base/fleet).read_bytes()
    size=struct.unpack_from('<I',data,8)[0]
    meta=json.loads(data[12:12+size])
    meta['regions']['southern']=digest(ROOT/path)
    header=json.dumps(meta,separators=(',',':')).encode()
    (ROOT/fleet).write_bytes(data[:8]+struct.pack('<I',len(header))+header+data[12+size:])
    import frontier_land_trade
    frontier_land_trade.main()
    refresh(ROOT,('regional_scenery','merchant_shipping','overland_markets'))
    assert not check(ROOT),check(ROOT)
    print('Published',len(world['provinces']),len(world['countries']),len(world['market_centres']),len(module['render_edges']),flush=True)

def strip_generated(world):
    """Retain the six older modules, their corrected gateways and their IDs."""
    if 'southern_expansion_version' not in world:return
    if world.pop('southern_expansion_version')!=1:raise ValueError('Unsupported southern campaign')
    world['region_modules']=[m for m in world['region_modules'] if m['id']!='southern']
    ps=world['provinces']
    land={i for i,p in ps.items() if p.get('region_pack')=='southern'}
    tags={i for i,c in world['countries'].items() if c.get('region_pack')=='southern'}
    areas={ps[i]['area'] for i in land}
    regions={ps[i]['region'] for i in land}
    for i in land:del ps[i]
    for i in tags:del world['countries'][i]
    world['country_order']=[t for t in world['country_order'] if t not in tags]
    for i in areas:del world['areas'][i]
    for i in regions-{p.get('region') for p in ps.values()}:
        for field in ('initial_known_water','initial_visibility'):world[field].pop(i,None)
    for p in ps.values():
        for key in ('neighbors','travel_neighbors'):
            if key in p:p[key]=[i for i in p[key] if i not in land]
        if 'ferry_neighbors' in p:
            ferry=p['ferry_neighbors']
            had_new=any(i in land for i in ferry)
            for i in list(ferry):
                if i in land:del ferry[i]
            if had_new and not ferry:p.pop('ferry_neighbors')
    hubs=world['market_centres']
    trade=world['regional_trade_roads']
    new={k for k,v in hubs.items() if v['province'] in land}
    for k in new:
        del hubs[k]
        del trade['market_centres'][k]
    trade['routes']={k:v for k,v in trade['routes'].items() if new.isdisjoint(k.split('|'))}

def build(base):
    world=load(base/CAMPAIGN)
    strip_generated(world)
    assert len(world['provinces'])==8213 and 'JPN-000500' in world['provinces']
    cells,xy,caps,neighbors=prepare(world)
    module=dict(id='southern',schema=1,polygons={},triangles={},towns={},fort_sites={},harbors=[])
    polygons(module,cells,neighbors)
    print('Partitioned',len(module['render_edges']),flush=True)
    connect(world['provinces'],cells,module,world,root=ROOT)
    town_art(world,cells,xy,module)
    offshore_seats(world,module)
    apply_seats(world)
    module['frontier_tracks']=trim_frontier(world['provinces'],ROOT)
    trim_south(world['provinces'],module)
    markets(world,caps,cells)
    publish(base,world,module)
if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--base',default=ROOT,type=Path)
    build(args.parse_args().base)

