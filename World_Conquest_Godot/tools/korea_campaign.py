"""Compile the Joseon module without changing earlier province indices."""
from collections import defaultdict
import heapq, math, random, hashlib, zlib
import numpy as np
import shapely as g
import korea_roads, korea_sites
from prepare_region_campaign import ROOT, JAPAN, REGIONS, read, write, sha, xy, trade_connections

def census(r,pid,shape,cfg):
    name=r['name'];x,y=r['center']
    city=name in cfg['cities'];capital=name=='Kaesong';royal=capital or name=='Hanyang'
    terrain=r['terrain'];flat=terrain=='Plains';high=terrain=='Mountains'
    rng=random.Random('joseon/'+name)
    pop=int(min(26,max(4,math.sqrt(shape.area)*(.49 if flat else .23 if high else .34))))
    if royal or city:pop=max(16,pop)
    urban=(6800 if capital else 5100 if royal else 3200 if city else min(2400,500+100*(pop//2+rng.randrange(1,6))))
    resources=('food food food fruit silk clay livestock' if flat else
               'wood wood iron wood copper livestock' if high else 'wood wood fruit livestock silk iron clay')
    good=rng.choice(resources.split())
    if name in ['Jeju','Ulleungdo','Jindo']:good={'Jeju':'livestock','Ulleungdo':'wood','Jindo':'salt'}[name]
    elif name in ['Ganghwa','Seosan','Incheon','Muan','Ongjin','Gimje','Yonggang']:good='salt'
    elif name in ['Dancheon','Gapsan','Sangju','Hanyang','Gimhae']:good={'Dancheon':'silver','Gapsan':'copper','Sangju':'silk','Hanyang':'silk','Gimhae':'iron'}[name]
    buildings=dict(Farm=max(1,pop-2),Smithy=max(1,urban//320))
    if name in cfg['forts']:buildings['Fort']=1
    demos=dict(cultures={'Korean':100.},religions={'Confucianism':42. if city or royal else 22.,
        'Buddhism':42.,'Korean folk traditions':16. if city or royal else 36.},
        rule='Japan',social_profile={'elite_share':.015 if royal else .012,'nomad_share':0.})
    return dict(id=pid,name=name,x=x,y=y,latitude=round(45.8-y*16.1/2400,6),continent='Asia',owner='JJOS',controller='JJOS',
        neighbors=[],water=False,impassable=False,habitable=True,terrain=terrain,vegetation='Farmlands' if flat else 'Forest',
        resource=good,properties={},cores={'JJOS':{'since_day':1,'expires_day':None}},claims={},
        development={'Agriculture':int(flat)+int(royal),'Commerce':2 if royal else int(city),'Infrastructure':2 if royal else int(city)},
        buildings=buildings,urban=urban,rural=pop*1000,demographics=demos,area=r['area'],region='Korea',
        area_color='#'+hashlib.sha256(r['area'].encode()).hexdigest()[:6],region_color='#438eab',
        market='kaesong' if r['area'] in ('Hamgyeong','Pyeongan','Hwanghae','Gyeonggi','Gangwon') else cfg['market']['id'],
        region_pack='korea',island_survey={'arable':min(35,pop+(3 if high else 9 if flat else 6)),'quarries':0})

def northern_exchange(world,ids,data,shapes):
    # Kaesong exports along the actual trunk road. Measure each county's
    # fraction of the route, including any bends crossing back over a border.
    start,end=ids['Kaesong'],ids['Dongnae']
    graph=defaultdict(list)
    ferries={tuple(sorted(f)) for f in data['ferries']}
    for key,path in data['march_routes'].items():
        a,b=key.split('|')
        if (a,b) in ferries:continue
        line=g.LineString(path)
        graph[a].append((b,line));graph[b].append((a,line))
    queue=[(0.,start)]
    best={start:0.};prev={}
    while queue:
        distance,pid=heapq.heappop(queue)
        if pid==end:break
        if distance!=best[pid]:continue
        for other,line in graph[pid]:
            length=distance+line.length
            if length<best.get(other,float('inf')):
                best[other]=length;prev[other]=(pid,line)
                heapq.heappush(queue,(length,other))
    weights=defaultdict(float)
    pid=end
    while pid!=start:
        other,line=prev[pid]
        for k in [pid,other]:weights[k]+=shapes[k].intersection(line).length
        pid=other
    assert abs(sum(weights.values())-best[end])<.001
    ledger=world['regional_trade_roads']
    ledger['market_centres']['kaesong']=start
    for dest in world['market_centres']:
        lengths=weights.copy()
        if dest!='dongnae':
            onward=ledger['routes']['|'.join(sorted(('dongnae',dest)))]
            for k,v in onward['province_lengths'].items():lengths[k]+=v
        row=dict(available=True,total_length=round(sum(lengths.values()),7),
            province_lengths={k:round(v,7) for k,v in sorted(lengths.items())})
        if dest!='dongnae':row['sea_leg']=onward['sea_leg']
        ledger['routes']['|'.join(sorted(('kaesong',dest)))]=row
    world['market_centres']['kaesong']=dict(id='kaesong',name='Kaesong',province=start,
        coordinates=[126.555,37.982],placement='royal market',offset_map_units=0.)

def cart_traffic(region,data,provinces):
    # GPU motion follows equal-distance samples. Local carts fade at town
    # gates and do not appear on ferries or reveal a road through fog.
    rng=random.Random(1413)
    segments=[];refs=[]
    ferries={tuple(sorted(f)) for f in data['ferries']}
    for key,path in data['march_routes'].items():
        pair=key.split('|')
        if tuple(pair) in ferries:continue
        if rng.random()>.50 and all(provinces[p]['urban']<3000 for p in pair):continue
        route=g.LineString(path)
        if route.length<14:continue
        n=math.ceil(route.length/52)
        for i in range(n):
            stations=np.linspace((i+.03)/n,(i+.97)/n,96)
            samples=g.get_coordinates(g.line_interpolate_point(route,stations,normalized=True))
            segments.append(samples);refs.append(pair)
    path=region/'carts.bin'
    path.write_bytes(np.asarray(segments,dtype='<f4').tobytes())
    return dict(path='res://data/regions/korea/carts.bin',sha256=sha(path),provinces=refs)

def carve_seas(region,land):
    # The original ocean mesh predates the new land. Correct its triangles
    # only in campaigns using this module, so unexplored water never darkens
    # a visible Korean county when fog is enabled.
    binary=bytearray();parts={}
    for pid,path in [('JPN-000637',JAPAN/'polygons.json'),('JPN-000695',REGIONS/'ryukyu/geometry.json')]:
        rings=read(path)['polygons'][pid]
        start=len(binary)
        for ring in rings:
            if len(ring)<3:continue
            sea=g.Polygon(ring).difference(land)
            if sea.is_empty:continue
            triangles=g.constrained_delaunay_triangles(sea)
            assert abs(triangles.area-sea.area)<1e-4
            points=g.get_coordinates(triangles).reshape(-1,4,2)[:,:3]
            binary.extend(points.astype('<f4').tobytes())
        parts[pid]=[start,len(binary)]
    path=region/'sea_cutouts.bin'
    path.write_bytes(zlib.compress(binary,9))
    return dict(path='res://data/regions/korea/sea_cutouts.bin',size=len(binary),parts=parts,sha256=sha(path))

def prepare(region):
    cfg=read(region/'region.json')
    land=read(region/'coasts.json')
    ids={r['name']:'JPN-%06d'%(cfg['province_start']+i) for i,r in enumerate(land)}
    assert len(land)==len(ids) and ids['Kaesong']=='JPN-000697'
    provinces={};shapes={};borders=defaultdict(list)
    data={'id':'korea','schema':1,'polygons':{},'triangles':{},'render_edges':[],
          'ferries':[[ids.get(k,k) for k in pair] for pair in cfg['ferries']]}
    for r in land:
        pid=ids[r['name']]
        shape=shapes[pid]=g.union_all([g.Polygon(a) for a in r['rings']])
        assert shape.is_valid and shape.contains(g.Point(r['center'])),pid
        p=provinces[pid]=census(r,pid,shape,cfg)
        p['neighbors']=sorted(ids[n] for n in r['neighbors'])
        data['polygons'][pid]=r['rings']
        tri=g.get_parts(g.constrained_delaunay_triangles(shape))
        assert abs(sum(t.area for t in tri)-shape.area)<.01,pid
        data['triangles'][pid]=g.get_coordinates(tri).reshape(-1,4,2)[:,:3].reshape(-1,2).tolist()
        for ring in r['rings']:
            for a,b in zip(ring,ring[1:]+ring[:1]):
                if a!=b:borders[tuple(sorted((tuple(a),tuple(b))))].append(pid)
    frontier=g.LineString(read(region/'coast_input.json')['frontier'])
    for (a,b),ps in borders.items():
        assert len(ps)<=2
        # Both adjoining sea charts predate the peninsula. Keep their IDs,
        # clip by land at pick time and never turn the northern divide into a port.
        other=ps[1] if len(ps)==2 else ('JPN-000637' if a[0]+b[0]>=0 else 'JPN-000695')
        data['render_edges'].append([*a,*b,ps[0],other])
    grid,wet=korea_roads.build(region,provinces,shapes,data,frontier)
    for dock in data['harbors']:
        p=provinces[dock['province']]
        assert p['sea_id'] and dock['point']
        tier=cfg['ports'].get(p['name'],0)
        if not tier and int(p['id'][-3:])%3==0:tier=1
        if tier:p['buildings']['Harbor']=tier
    # Existing irrigation plans are permanent gameplay sites, including in saves.
    plans=read(region/'irrigation.json')['sites'] if (region/'irrigation.json').exists() else {}
    korea_sites.build(provinces,shapes,data,grid,wet,plans)
    write(region/'fort_sites.json',data['fort_sites'])
    return provinces,data

def add_region(world,region,survey=None,draft=False):
    cfg=read(region/'region.json')
    provinces,data=read(survey) if survey else prepare(region)
    if survey:
        expected={'|'.join(r) for r in read(region/'highways.json')['roads']}
        expected.update('|'.join(sorted(pair)) for pair in data['ferries'])
        if set(data['march_routes'])!=expected:raise ValueError("Stale road survey, rebuild without --reuse")
    ids={r['name']:pid for pid,r in provinces.items()}
    shapes={pid:g.union_all([g.Polygon(a) for a in r]) for pid,r in data['polygons'].items()}
    assert len(ids)==len(provinces) and min(provinces)>max(world['provinces'])
    assert 'JJOS' not in world['countries']
    world['countries'].update(read(region/'realms.json'))
    world['country_order'].append('JJOS')
    world['provinces'].update(provinces)
    def link(a,b):
        for i,j in [(a,b),(b,a)]:
            p=world['provinces'][i]
            if j not in p['neighbors']:p['neighbors'].append(j)
    for pid,p in provinces.items():
        if p.get('sea_id'):link(pid,p['sea_id'])
    for a,b in data['ferries']:
        link(a,b)
        length=round(g.LineString(data['march_routes']['|'.join(sorted((a,b)))]).length,5)
        for u,v in [(a,b),(b,a)]:world['provinces'][u].setdefault('ferry_neighbors',{})[v]=length
    for p in provinces.values():p['neighbors'].sort()
    world['initial_visibility']['Korea']=['Korea']
    world['initial_known_water']['Korea']=['JPN-000637','JPN-000695']
    land=g.union_all(list(shapes.values()))
    data['whale_pods']=cfg['whale_pods']
    for c,angle,rx,ry,*_ in data['whale_pods']:assert g.Point(c).distance(land)>max(rx,ry)+7,c
    data['bird_flights']=[]
    rng=random.Random(1400)
    for i,p in enumerate(provinces.values()):
        if i%7==0 or p['buildings'].get('Harbor',0)>1:
            data['bird_flights'].append([[p['x']+3,p['y']-5],round(rng.random()*6,3),4.3,11.8,
                rng.randint(4,8),rng.randrange(90),round(rng.uniform(1.35,2.1),3)])
    if not draft:
        import korea_irrigation
        data['irrigation']=korea_irrigation.build(region,provinces,shapes,data)
    from korea_architecture_sites import survey as plan_towns
    data['towns']=plan_towns(data,data['fort_sites'],provinces)
    if draft:
        data.update(read(region/'terrain_index.json'))
    else:
        import korea_terrain
        data.update(korea_terrain.build(region,provinces,shapes,data))
    data.pop('irrigation',None)
    market=cfg['market']
    world['market_centres'][market['id']]=dict(id=market['id'],name='Dongnae',province=ids[market['seat']],
        coordinates=market['coordinates'],placement='regional port',offset_map_units=0.)
    trade_connections(world,market,data['harbors'])
    northern_exchange(world,ids,data,shapes)
    data['sea_cutouts']=carve_seas(region,land)
    data['land_traffic']=cart_traffic(region,data,provinces)
    out=region/'geometry.json';write(out,data)
    world['region_modules'].append(dict(id='korea',label='Korea',focus=xy(land.bounds),
        geometry='res://'+out.relative_to(ROOT).as_posix(),sha256=sha(out)))
    print('Korea:',len(provinces),'counties,',len(data['harbors']),'docks,',len(data['ferries']),'crossings')

if __name__=='__main__':
    import argparse
    from pathlib import Path
    args=argparse.ArgumentParser()
    args.add_argument('--survey',type=Path)
    args.add_argument('--reuse',type=Path)
    args.add_argument('--draft',action='store_true')
    opt=args.parse_args()
    region=REGIONS/'korea'
    if opt.survey:write(opt.survey,prepare(region))
    else:
        world=read(JAPAN/'campaign_ryukyu.json')
        add_region(world,region,opt.reuse,opt.draft)
        total=sum(not p['water'] for p in world['provinces'].values())
        world['name']=read(REGIONS/'japan.json')['title']+f' ({total} land provinces)'
        write(JAPAN/'campaign.json',world)
        idx=ROOT/'data/scenarios/index.json';catalog=read(idx)
        jp=next(e for e in catalog['scenarios'] if e['id']=='japan_1400')
        jp.update(name=world['name'],locations=len(world['provinces']),ryukyu_map='res://data/scenarios/japan_1400/campaign_ryukyu.json')
        write(idx,catalog)
