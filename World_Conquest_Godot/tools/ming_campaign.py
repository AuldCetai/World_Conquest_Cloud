"""Compile an additive early Ming campaign. Existing campaign.json remains loadable."""
import collections, csv, hashlib, heapq, math, sys, zlib
import numpy as np
import shapely as g
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, minimum_spanning_tree, dijkstra
from scipy.ndimage import map_coordinates, gaussian_filter
from ming_survey import OUT, HERE, REALMS, read, save, land_shape, unproject, dem, COUNT, Path

BASE=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
DEST=HERE/'data/scenarios/japan_1400'
DEST.mkdir(parents=True,exist_ok=True)
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def pairs(values):return [list(map(float,xy)) for xy in values]
def pid(i):return 'JPN-%06d'%(int(i)+992)
def patchwork(points,land):
    # A single warped mesh gives both neighbours identical curved edges.
    cells=g.get_parts(g.voronoi_polygons(g.MultiPoint(points),ordered=True,extend_to=land))
    cells=g.intersection(cells,g.box(*land.buffer(30).bounds))
    cells=g.segmentize(cells,5.)
    def warp(ps):
        x,y=np.round(ps,6).T
        return np.c_[x+2.55*np.sin(.107*y+.015*x)+.80*np.sin(.231*y-.074*x)+1.88*np.cos(.081*x+.08*y),
                     y+2.22*np.sin(.099*x-.037*y)+.72*np.cos(.179*x+.114*y)-1.65*np.cos(.058*x-.067*y)]
    cells=g.set_precision(g.transform(cells,warp),.0001)
    land=g.set_precision(land,.0001)
    g.prepare(land)
    mask=~g.contains(land,cells)
    cells[mask]=g.intersection(cells[mask],land)
    assert g.contains_xy(cells,*points.T).all()
    # Very small outlying rocks follow the nearest coastal district.
    for i,c in enumerate(cells):
        if c.geom_type!='Polygon':
            cells[i]=g.union_all([p for p in g.get_parts(c) if p.geom_type=='Polygon' and p.area>.00001])
    assert np.all(g.is_valid(cells))
    print('districts',len(points),'area',round(g.area(cells).sum(),2),'min',g.area(cells).min(),flush=True)
    assert abs(g.area(cells).sum()-land.area)<.5
    # Vectorized, topology-preserving simplification only along shared borders.
    cells=g.coverage_simplify(cells,.56,simplify_boundary=False)
    assert g.is_valid(cells).all()
    return cells

def geometry(cells, pid=pid):
    module={'schema':1,'id':'ming','polygons':{},'triangles':{},'render_edges':[],'ferries':[],
        'march_routes':{},'road_paths':{},'towns':{},'fort_sites':{},'harbors':[]}
    edges={}; shared=collections.defaultdict(list)
    triangles=g.constrained_delaunay_triangles(cells)
    assert np.abs(g.area(triangles)-g.area(cells)).max()<.01
    for i,c in enumerate(cells):
        name=pid(i)
        rings=[]
        for p in g.get_parts(c):
            assert not len(p.interiors)
            ring=[(round(x,4),round(y,4)) for x,y in list(p.exterior.coords)[:-1]]
            rings.append(ring)
            for a,b in zip(ring,ring[1:]+ring[:1]):
                if a==b:continue
                edge=(a,b) if a<b else (b,a)
                if edge in edges:
                    j=edges.pop(edge)
                    if i==j:continue
                    shared[(j,i)].append(edge)
                    module['render_edges'].append([*a,*b,pid(j),name])
                else:edges[edge]=i
        module['polygons'][name]=rings
        module['triangles'][name]=g.get_coordinates(triangles[i]).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist()
    coast=collections.defaultdict(list)
    for (a,b),i in edges.items():
        module['render_edges'].append([*a,*b,pid(i),'JPN-000695'])
        coast[i].append((a,b))
    print('boundaries',len(shared),len(edges),len(module['render_edges']),flush=True)
    return module,shared,coast

def connections(points,shared,mod,realms):
    adj=[{} for _ in points]
    for (i,j),edges in shared.items():
        if sum(math.dist(a,b) for a,b in edges)<1.4:continue
        adj[i][j]=adj[j][i]=math.dist(points[i],points[j])
    def graph():
        e=[(i,j,length) for i,n in enumerate(adj) for j,length in n.items()]
        a,b,v=zip(*e)
        return csr_matrix((v,(a,b)),shape=(len(points),)*2)
    n,components=connected_components(graph())
    largest=np.argmax(np.bincount(components))
    main=np.where(components==largest)[0]; tree=cKDTree(points[main])
    for island in range(n):
        if island==largest:continue
        ids=np.where(components==island)[0]
        distances,idx=tree.query(points[ids]); k=np.argmin(distances)
        i,j=int(ids[k]),int(main[idx[k]])
        adj[i][j]=adj[j][i]=float(distances[k])
        mod['ferries'].append([pid(i),pid(j)])
    paths=graph()
    assert connected_components(paths)[0]==1
    # Grow connected commands from the historical seats, discouraging crossings
    # of the regional survey boundaries. No isolated one-county warlord enclaves.
    labels=realms.copy();dist=np.full(len(points),1.e10)
    frontier=[]
    for i,(tag,*_) in enumerate(REALMS):
        dist[i]=0;heapq.heappush(frontier,(0,i,tag))
    while frontier:
        d,i,tag=heapq.heappop(frontier)
        if d!=dist[i]:continue
        for j,cost in adj[i].items():
            step=cost*(1 if realms[j]==tag else 12)
            if d+step < dist[j]:
                labels[j]=tag;dist[j]=d+step
                heapq.heappush(frontier,(dist[j],j,tag))
    print('commands',collections.Counter(labels),'ferries',mod['ferries'],flush=True)
    return adj,paths,labels

def sea_cutout(mod,land):
    # Clip only the Bohai / Yellow Sea extension of the Ryukyu survey.
    path=BASE/'data/regions'
    korea=read(path/'korea/geometry.json')
    seaids=[k for k in korea['sea_cutouts']['parts'] if k=='JPN-000695']
    cut=korea['sea_cutouts']
    raw=zlib.decompress((path/'korea/sea_cutouts.bin').read_bytes())
    pieces={};buf=bytearray()
    for zone in seaids:
        low,high=cut['parts'][zone]
        triangles=np.frombuffer(raw[low:high],dtype='<f4').reshape(-1,3,2)
        mesh=g.polygons(triangles.astype(float))
        area=g.difference(g.union_all(mesh),land)
        tri=g.constrained_delaunay_triangles(area)
        assert abs(area.area-tri.area)<.5
        a=len(buf)
        buf.extend(g.get_coordinates(tri).reshape(-1,4,2)[:,:3].astype('<f4').tobytes())
        pieces[zone]=[a,len(buf)]
    out=OUT/'sea_cutouts.bin'
    out.write_bytes(zlib.compress(buf,9))
    mod['sea_cutouts']=dict(path='res://data/regions/ming/sea_cutouts.bin',size=len(buf),sha256=digest(out),parts=pieces)

def network(points,adj,paths,mod,shared,labels):
    tree=minimum_spanning_tree(paths).tocoo()
    selected={tuple(sorted((int(i),int(j)))) for i,j in zip(tree.row,tree.col)}
    # Retain short alternatives and a path to the command seat for each county.
    for i,ns in enumerate(adj):
        for j in sorted(ns,key=ns.get)[:2]:
            selected.add(tuple(sorted((i,j))))
    for idx,(tag,*_) in enumerate(REALMS):
        mask=np.array([owner==tag for owner in labels])
        subset=paths.multiply(mask[:,None]).multiply(mask[None,:]).tocsr()
        subset.eliminate_zeros()
        _,prev=dijkstra(subset,indices=idx,return_predecessors=True)
        for i in np.where(mask)[0]:
            j=int(prev[i])
            if j>=0:selected.add(tuple(sorted((int(i),j))))
    # Fill in bypasses so no geographic neighbour requires more than one detour.
    roads=[set() for _ in points]
    for i,j in selected: roads[i].add(j);roads[j].add(i)
    for i,ns in enumerate(adj):
        for j in ns:
            if j<i or j in roads[i] or (roads[i]&roads[j]):continue
            roads[i].add(j);roads[j].add(i);selected.add((i,j))
    print('road links',len(selected),flush=True)
    for i,j in sorted(selected):
        a,b=points[i],points[j]
        mid=(a+b)*.5
        if (i,j) in shared:
            v,w=min(shared[i,j],key=lambda e:(e[0][0]-mid[0])**2+(e[0][1]-mid[1])**2)
            mid=(np.array(v)+w)*.5
        normal=np.array([a[1]-b[1],b[0]-a[0]])/math.dist(a,b)
        bend=math.sin(i*31+j*19)*1.5
        path=np.array([a,.52*a+.48*mid+bend*normal,mid,.52*b+.48*mid-bend*normal,b])
        mod['march_routes'][pid(i)+'|'+pid(j)]=path.round(4).tolist()
    return roads

def shoreline(points,mod):
    water=read(OUT/'water.json')
    lakes=g.union_all([g.Polygon(r['rings'][0],r['rings'][1:]) for r in water['lakes']])
    land=g.difference(land_shape(),lakes)
    g.prepare(land)
    rivers=g.union_all([g.LineString(r['points']).buffer(r['width']*.52) for r in water['rivers']])
    # Cap buildings at the safe radius of each surveyed site.
    sites=g.points(points)
    clearance=np.minimum(g.distance(sites,land.boundary),g.distance(sites,rivers))
    for i,r in enumerate(clearance):
        site=mod['towns'][pid(i)]['site']
        site[2]=min(site[2],round(max(1.6,float(r)-.2),2))
    routes=mod['march_routes']
    lines=np.array([g.LineString(r) for r in routes.values()])
    ids=np.where(~g.contains(land,lines))[0]
    keys=list(routes)
    # Only the small minority of shoreline routes need a local cost surface.
    new=[]
    for i in ids:
        key=keys[i]
        a,b=key.split('|')
        if a<'JPN-000992' or [a,b] in mod['ferries'] or [b,a] in mod['ferries']:continue
        route=routes[key]
        start,end=np.array(route[0]),np.array(route[-1])
        if g.contains(land,g.LineString([start,end])):
            routes[key]=np.linspace(start,end,5).round(4).tolist()
            continue
        def around(pad,step):
            lo=np.minimum(start,end)-pad
            hi=np.maximum(start,end)+pad
            xx,yy=np.meshgrid(np.arange(lo[0],hi[0],step),np.arange(lo[1],hi[1],step))
            mask=g.contains_xy(land,xx,yy)
            xy=np.c_[xx.ravel(),yy.ravel()]
            targets=cKDTree(xy).query([start,end])[1]
            xy[targets]=[start,end]
            grid=np.arange(len(xy)).reshape(mask.shape)
            mask.ravel()[targets]=True
            pairs=[]
            for di,dj in [(1,0),(0,1),(1,1),(1,-1)]:
                src=grid[:len(grid)-di,max(0,-dj):grid.shape[1]-max(0,dj)]
                dst=grid[di:,max(0,dj):grid.shape[1]-max(0,-dj)]
                valid=mask.ravel()[src]&mask.ravel()[dst]
                pairs.append(np.column_stack((src[valid],dst[valid])))
            sa,sb=np.vstack(pairs).T
            shore=~g.contains_xy(land,*((xy[sa]+xy[sb])*.5).T)
            sa,sb=sa[~shore],sb[~shore]
            lengths=np.linalg.norm(xy[sa]-xy[sb],axis=1)
            graph=csr_matrix((lengths,(sa,sb)),shape=(len(xy),)*2)
            dist,prev=dijkstra(graph,directed=False,indices=targets[0],return_predecessors=True)
            j=targets[1]
            if dist[j]>math.dist(start,end)*2.65:return None
            inds=[j]
            while j!=targets[0]:
                j=prev[j];inds.append(j)
            line=g.LineString(xy[inds[::-1]])
            for tol in (1.3,.55,.18,.01):
                coords=g.simplify(line,tol).coords
                path=np.array(coords)
                # Round the small bends without losing endpoint alignment.
                smooth=np.vstack([start,np.stack([.75*path[:-1]+.25*path[1:],.25*path[:-1]+.75*path[1:]],axis=1).reshape(-1,2),end])
                for candidate in (smooth,path):
                    if g.contains(land,g.LineString(candidate.round(4))):return candidate.round(4).tolist()
        detour=around(14,1.0) or around(38,.6)
        if detour:
            routes[key]=detour
        else:
            new.append([a,b])
    mod['ferries'].extend(new)
    print('shoreline links',len(ids),'short crossings',len(new),flush=True)

def exchange(w,points,mod):
    # Connect to the pre-existing network by its northern market. Account for
    # every traversed province once, dividing each road at its midpoint.
    markets=w['market_centres']
    trade=w['regional_trade_roads']
    old=set(markets)
    hubs={0:'nanjing',1:'beiping',4:'xian',8:'wuchang',9:'chengdu',13:'guangzhou',15:'fuzhou'}
    for idx,key in hubs.items():
        markets[key]=dict(id=key,name=REALMS[idx][2],province=pid(idx),coordinates=unproject(points[idx]).round(6).tolist(),placement='command market',offset_map_units=0.0)
        trade['market_centres'][key]=pid(idx)
    graph=collections.defaultdict(dict)
    for k,path in mod['march_routes'].items():
        a,b=k.split('|'); graph[a][b]=graph[b][a]=sum(map(math.dist,path,path[1:]))
    for a,p in w['provinces'].items():
        if p.get('region_pack')!='korea':continue
        for b in p.get('travel_neighbors',[]):
            q=w['provinces'][b]
            if q.get('region_pack')=='korea':graph[a][b]=graph[b][a]=math.hypot(p['x']-q['x'],p['y']-q['y'])
    best={}
    def pair(a,b):return '|'.join(sorted((a,b)))
    for idx,key in hubs.items():
        queue=[(0,pid(idx))];dist={pid(idx):0};prev={}
        while queue:
            d,u=heapq.heappop(queue)
            if d!=dist[u]:continue
            if u not in best or d<best[u][0]:best[u]=(d,key)
            for v,length in graph[u].items():
                if d+length<dist.get(v,math.inf):
                    heapq.heappush(queue,(d+length,v));dist[v]=d+length;prev[v]=u
        for other,m in markets.items():
            if key==other or pair(key,other) in trade['routes']:continue
            foreign=other in old and other!='kaesong'
            dest=markets['kaesong']['province'] if foreign else m['province']
            legs=collections.defaultdict(float);sea=0
            if foreign:
                link=trade['routes'][pair('kaesong',other)]
                for p,l in link['province_lengths'].items():legs[p]+=l
                sea=link.get('sea_leg',{}).get('length',0)
            while dest!=pid(idx):
                nxt=prev[dest]
                length=graph[dest][nxt]*.5
                legs[dest]+=length;legs[nxt]+=length;dest=nxt
            trade['routes'][pair(key,other)]=dict(available=True,total_length=round(sum(legs.values()),6),
                sea_leg=dict(length=sea),province_lengths={p:round(l,6) for p,l in legs.items()})
    for i in range(len(points)):w['provinces'][pid(i)]['market']=best[pid(i)][1]

def assemble(points,rows,cells,mod,adj,paths,labels,roads,coast):
    from copy import deepcopy
    w=read(BASE/'data/scenarios/japan_1400/campaign.json')
    assert len(w['provinces'])==991 and len(points)==COUNT
    w['name']='East Asia 1400'
    w['world_rect']=[-5880,0,8880,4450]
    w['initial_visibility']['Ming China']=['Ming China']
    w['initial_known_water']['Ming China']=['JPN-000695']
    realm={r[0]:r for r in REALMS}
    for i,(tag,title,capital,lon,lat,color,ruler,dynasty,area) in enumerate(REALMS):
        assert tag not in w['countries']
        c=deepcopy(w['countries']['JJOS'])
        c.update(tag=tag,name=title if not i or title.endswith('Guard') else title+' Command',
            short_name='Ming' if not i else title,region_pack='ming',starting_ruler=ruler,dynasty=dynasty,
            capital_name=capital,capital=pid(i),capital_province=pid(i),capital_coordinates=[lat,lon],color=color,
            primary_culture='Han',flag_texture=f'res://Assets/flags/countries/{tag}.png',
            historical_context=('The Jianwen Emperor holds the Mandate of Heaven at Nanjing. Sixteen regional commands owe allegiance to the imperial court.'
                if i==0 else f'From {capital}, the {title} command governs {area} under the Ming emperor. Its garrisons and revenues sustain the court in Nanjing.'))
        c['capital_provinces']['japan_1400']=pid(i)
        w['countries'][tag]=c
        w['country_order'].append(tag)
    height=dem()
    samples=np.array([height(points+[x,y]) for x in (-12,0,12) for y in (-12,0,12)])
    slopes=np.ptp(samples,axis=0)
    heights=samples.mean(0)
    lng,lat=unproject(points).T
    rivers=g.union_all([g.LineString(r['points']) for r in read(OUT/'water.json')['rivers']])
    river=g.intersects(rivers,cells)
    frontier=g.union_all([g.make_valid(g.Polygon(r)) for r in read(OUT/'unknown_lands.json')['rings']])
    central=(lng>110)&(lat>26)&(lat<38)
    rng=np.random.default_rng(1400)
    mountains=(slopes>590)|(heights>2350)
    hills=~mountains&((slopes>135)|(heights>820))
    density=np.where(mountains,.32,np.where(hills,.67,1.26))*(1+central*.32+river*.28)*rng.uniform(.72,1.32,len(points))
    density[:len(REALMS)]*=3.2;density[0]=23
    pop=np.rint(density/density.sum()*600000).astype(int)*100
    ports=set()
    for i,edges in coast.items():
        # Never turn the inland fog-of-war frontier into waterfront.
        if lng[i]<107 or (lat[i]>39.9 and lng[i]>122):continue
        def mid(a,b):return ((a[0]+b[0])/2,(a[1]+b[1])/2)
        candidates=np.array([mid(a,b) for a,b in edges])
        if g.distance(frontier,g.points(candidates)).max()>4:ports.add(i)
    for i,r in enumerate(rows):
        tag=labels[i]; name=r['district']; x,y=points[i].tolist()
        seat=2 if i==0 else int(i<len(REALMS))
        grade=2 if mountains[i] else int(hills[i])
        terrain=['Plains','Hills','Mountains'][grade]
        arable=int(rng.integers(23,32) if not grade else rng.integers(12,21) if grade==1 else rng.integers(4,10))
        quarries=int(rng.integers(0,2)+grade*3)
        resource=str(rng.choice([['food','food','silk','fruit','clay','food','livestock'],
            ['wood','fruit','clay','iron','wood','livestock','silk'],['iron','wood','copper','livestock','silver','wood','iron']][grade]))
        if i in ports and i%3==0:resource='salt'
        if lng[i]<104 and lat[i]>36:resource='livestock'
        urban=round(pop[i]*(.34 if seat else .15 if river[i] else .1)/100)*100
        built={'Farm':min(arable,max(1,int(pop[i]/1300)),int((pop[i]-urban)//1000)),'Smithy':min(24,max(1,int(urban/340)))}
        if seat or (grade and i%23==1):built['Fort']=1
        if i in ports and (seat or i%4==0):built['Harbor']=1
        nbr=[pid(j) for j in sorted(adj[i])]
        p=dict(id=pid(i),name=name,x=x,y=y,latitude=round(float(lat[i]),6),continent='Asia',owner=tag,controller=tag,
            neighbors=nbr,travel_neighbors=[pid(j) for j in sorted(roads[i])],water=False,impassable=False,habitable=True,
            terrain=terrain,vegetation='Forest' if grade else 'Farmlands',resource=resource,properties={},
            cores={tag:dict(since_day=1,expires_day=None)},claims={},
            development=dict(Agriculture=int(not grade)+1,Commerce=1+int(river[i] or i in ports)+seat,Infrastructure=1+seat),
            buildings=built,urban=urban,rural=int(pop[i])-urban,
            demographics=dict(cultures={'Han':100.0},religions={'Confucianism':55.0,'Buddhism':30.0,'Taoism':15.0},rule='Japan',
                social_profile=dict(elite_share=.015,nomad_share=0.0)),
            area=realm[tag][-1],region='Ming China',area_color=realm[tag][5],region_color=REALMS[0][5],region_pack='ming',
            island_survey=dict(arable=arable,quarries=quarries))
        # Local climate and land use follow the same belts as the terrain
        # shader. Cold desert in the Hexi corridor has a continental winter.
        if x<-4100 and y<1320 and heights[i]<2240 and slopes[i]<410:
            p.update(terrain='Desert',vegetation='Sparse',climate='Continental',ming_biome='Hexi oasis' if seat or river[i] else 'Dune steppe')
            arable=min(arable,10 if seat or river[i] else 5)
            p['island_survey']['arable']=arable
            built['Farm']=min(built['Farm'],arable)
        elif -4100<x<-3260 and y<1270 and grade<2:
            p.update(vegetation='Shrubland',ming_biome='Dry scrub')
        elif grade and y>3100 and heights[i]<1300:
            p.update(vegetation='Jungle',ming_biome='Subtropical forest')
        elif grade and 2120<y<3100 and x>-4130 and 140<heights[i]<1450:
            p.update(ming_biome='Bamboo forest')
        elif grade and (y<1210 or heights[i]>1810):
            p.update(ming_biome='Mountain pine')
        if i in ports:
            p['sea_id']='JPN-000695';nbr.append(p['sea_id']); w['provinces'][p['sea_id']]['neighbors'].append(pid(i))
        w['provinces'][pid(i)]=p
        scale=7.5 if i==0 else 6.4 if seat else round(min(5.15,2.85+urban/1800),2)
        mod['towns'][pid(i)]=dict(site=[x,y,scale],seat=seat,terrain=terrain)
    shoreline(points,mod)
    for a,b in mod['ferries']:
        for u,v in [(a,b),(b,a)]:
            p,q=w['provinces'][u],w['provinces'][v]
            p.setdefault('ferry_neighbors',{})[v]=round(math.hypot(p['x']-q['x'],p['y']-q['y']),5)
    ford=pid(next(i for i,r in enumerate(rows) if r['district']=='Yalu-Ford'))
    uiju='JPN-000776'
    for u,v in ((ford,uiju),(uiju,ford)):
        p=w['provinces'][u]
        for key in ('neighbors','travel_neighbors'):p[key].append(v)
    a,b=[w['provinces'][u] for u in (uiju,ford)]
    mod['march_routes'][uiju+'|'+ford]=np.linspace([a['x'],a['y']],[b['x'],b['y']],5).round(4).tolist()
    exchange(w,points,mod)
    from ming_sites import add_sites
    add_sites(points,cells,mod,w)
    from ming_works import survey
    survey(points,cells,mod,w)
    land=land_shape()
    sea_cutout(mod,land)
    save(OUT/'geometry.json',mod)
    w['region_modules'].append(dict(id='ming',label='Ming China',focus=list(land.bounds),geometry='res://data/regions/ming/geometry.json',sha256=digest(OUT/'geometry.json')))
    save(DEST/'campaign_ming.json',w)
    print('Ming',len(points),'mountains',int(mountains.sum()),'hills',int(hills.sum()),'coastal',len(ports),'residents',pop.sum(),flush=True)
    print('locations',len(w['provinces']),'markets',len(w['market_centres']),'routes',len(w['regional_trade_roads']['routes']),flush=True)

if __name__=='__main__':
    rows=list(csv.DictReader((OUT/'districts.csv').open(encoding='utf8')))
    points=np.array([(float(r['x']),float(r['y'])) for r in rows])
    cells=patchwork(points,land_shape())
    mod,shared,coast=geometry(cells)
    adj,paths,labels=connections(points,shared,mod,[r['command'] for r in rows])
    roads=network(points,adj,paths,mod,shared,labels)
    assemble(points,rows,cells,mod,adj,paths,labels,roads,coast)
