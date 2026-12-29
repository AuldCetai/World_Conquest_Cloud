"""Compile additive campaign districts. Run after frontier_survey.py.
Coordinates remain continuous across the date line, including Chukotka.
District IDs below 6063 belong to the unchanged four earlier campaigns.
"""
import math,collections,heapq,sys,itertools
from copy import deepcopy
import numpy as np
import shapely as g
from scipy.spatial import cKDTree,Delaunay
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import minimum_spanning_tree
from PIL import Image
from frontier_survey import (Path,feature,read,save,project,unproject,polygons,digest,triangles,
                             ROOT,HERE,OUT,DEST,FRAME,GROUPS,NAMES)
from ming_campaign import geometry
from frontier_seals import create
from prepare_japan_harbors import choose_site,port_bounds
from ming_sites import _fit

def pid(i):return 'JPN-%06d'%(int(i)+6063)
def pair(a,b):return '|'.join(sorted((a,b)))
def vec(p):return np.array([p['x'],p['y']],float)
def district_sites(key,land,lakes,rng):
    book=read(OUT/(key+'.json'))
    realms=book['realms']
    anchors=[[a['lon'],a['lat'],a['capital'],a['tag'],a['culture'],a['faith'],a['style'],a['short']] for a in realms]+book['sites']
    north=key=='north'
    coords=[];rows=[]
    # Move offshore anchors inland and keep important towns on the correct
    # island. A smaller inradius keeps the narrowest island seats available.
    usable=land.difference(lakes)
    g.prepare(usable)
    banks=usable.boundary
    for i,rec in enumerate(anchors):
        seed=project(rec[:2])
        for r in (0,5,11,22,44,90,160):
            q=seed+rng.normal(0,r/2,(300 if r else 1,2))
            q=q[g.contains_xy(usable,*q.T)]
            if coords and len(q): q=q[cKDTree(coords).query(q)[0]>12]
            if not len(q):continue
            local=banks.intersection(g.box(*(seed-2*r-20),*(seed+2*r+20)))
            clearance=g.distance(g.points(q),local) if not local.is_empty else np.full(len(q),40.)
            loss=np.linalg.norm(q-seed,axis=1)+3*np.maximum(0,(8 if i<len(realms) else 5)-clearance)
            if loss.min()>r+4 and r<44: continue
            best=q[loss.argmin()]
            break
        else: raise ValueError(rec)
        coords.append(best)
        rows.append(dict(name=rec[2],tag=rec[3],culture=rec[4],faith=rec[5],style=rec[6],area=rec[7],key=key,capital=i<len(realms),anchor=True))
    count=len(rows)
    tree=cKDTree(coords)
    # Smaller districts on farmland, at river mouths and in broken
    # archipelagos. Keep broad grazing ranges and seasonal hunting grounds.
    x0,y0,x1,y1=land.bounds
    q=rng.uniform([x0,y0],[x1,y1],(26000,2))
    q=q[g.contains_xy(usable,*q.T)]
    q=q[g.distance(g.points(q),banks)>6]
    for part in sorted(polygons(usable),key=lambda p:-p.area):
        if part.area < (21000 if north else 170) or any(part.contains(g.Point(c)) for c in coords):continue
        center=g.maximum_inscribed_circle(part,tolerance=1)
        if center.length>3: q=np.vstack((np.asarray(center.coords[0]),q))
    base=len(coords); extra=tree; counter=collections.Counter()
    for pt in q:
        d,j=tree.query(pt);j=int(j)
        lon,lat=unproject(pt)
        spacing=(245 if lat>67 else 201 if lat>56 else 149 if lat>50 else 118) if north else (26 if key=='taiwan' else 34 if key=='philippines' else 36)
        if d<spacing or extra.query(pt)[0]<spacing or min((math.dist(pt,prev) for prev in coords[base:]),default=1e6)<spacing: continue
        row=rows[j].copy()
        if north and (lat>73 or d>410):
            row['tag']='Neutral'
            if lat>69:row['style']='arctic'
        dx,dy=pt-coords[j]
        direction=['East','Southeast','South','Southwest','West','Northwest','North','Northeast'][round(math.atan2(dy,dx)*4/math.pi)%8]
        name=direction+' '+row['name']
        if counter[name]:
            name+=' '+('Uplands','Reach','Heights','Marches','Hinterland','Outskirts','Range','Basin')[counter[name]-1]
        counter[direction+' '+row['name']]+=1
        row.update(name=name,capital=False,anchor=False)
        coords.append(pt);rows.append(row)
        if len(coords)%40==0:
            extra=cKDTree(coords)
            # Original anchors alone determine local affiliations.
            base=len(coords)
    print(key,len(rows),'of which named sites',count,flush=True)
    return np.round(coords,4),rows,realms

def tessellate(points,land,north):
    # Displace both sides of each interior edge by the same smooth field.
    # Fixed town anchors keep coastal settlements inside the correct cell.
    v=g.get_parts(g.voronoi_polygons(g.MultiPoint(points),ordered=True,extend_to=land))
    v=g.segmentize(g.intersection(v,g.box(*land.buffer(30).bounds)),15 if north else 4)
    def warp(ps):
        size=3.65 if north else 1.0
        x,y=np.round(ps,6).T/size
        dx=2.3*np.sin(.107*y+.015*x)+.7*np.sin(.231*y-.074*x)+1.55*np.cos(.081*x+.08*y)
        dy=1.98*np.sin(.099*x-.037*y)+.59*np.cos(.179*x+.114*y)-1.5*np.cos(.058*x-.067*y)
        return ps+np.c_[dx,dy]*size
    v=g.set_precision(g.transform(v,warp),.0001)
    g.prepare(land)
    border=~g.contains(land,v)
    v[border]=g.intersection(v[border],land)
    for i,c in enumerate(v):
        if c.geom_type!='Polygon':v[i]=g.union_all(polygons(c,.00005))
    v=g.coverage_simplify(v,1.35 if north else .47,simplify_boundary=False)
    assert np.all(g.is_valid(v)) and abs(sum(g.area(v))-land.area)<3
    assert g.contains_xy(v,*points.T).all(),np.where(~g.contains_xy(v,*points.T))
    return v

def elevation(points,key,land):
    tex=np.asarray(Image.open((Path(__file__).resolve().parents[1]/'Assets/terrain/frontier_sources')/(key+'_relief.png')))
    xy=np.rint((points-np.array(land.bounds[:2])+18)/(4.5 if key=='north' else 1.5)).astype(int)
    return tex[xy[:,1],xy[:,0]][:,[0,2]].astype(float)

def build_cells():
    water=read(OUT/'water.json')
    lakes=g.union_all([g.make_valid(g.Polygon(lake['rings'][0],lake['rings'][1:])) for lake in water['lakes']])
    coords=[];rows=[];realms={};cells=[];regions=[]
    for i,key in enumerate(GROUPS):
        land=feature(key)
        p,entries,countries=district_sites(key,land,lakes,np.random.default_rng(1400+i))
        for entry,(h,r) in zip(entries,elevation(p,key,land)):
            entry.update(height=h,rough=r)
        for j,c in enumerate(countries):
            assert c['tag'] not in realms
            realms[c['tag']]=dict(c,index=len(rows)+j,region=NAMES[i])
        cells.extend(tessellate(p,land,not i))
        coords.extend(p);rows.extend(entries)
        regions.append(dict(id=key,label=NAMES[i],focus=list(land.bounds)))
    from frontier_border_polish import smooth
    return np.array(coords),rows,realms,smooth(cells,coords,feature('shore')),regions

def network(points,rows,cells,shared,mod,land):
    # A local tree guarantees access, extra spokes supply an alternative
    # march wherever possible. Only real straits are flagged as ferries.
    links={};num=len(points)
    for i,j in shared:
        if sum(math.dist(a,b) for a,b in shared[i,j])>.4:links[i,j]=math.dist(points[i],points[j])
    candidates=dict(links)
    for tri in Delaunay(points).simplices:
        for i,j in itertools.combinations(sorted(map(int,tri)),2):
            if rows[i]['key']==rows[j]['key'] and (i,j) not in candidates:
                candidates[i,j]=math.dist(points[i],points[j])*4.8
    for country in sorted({r['tag'] for r in rows}-{'Neutral'}):
        islands=[i for i,r in enumerate(rows) if r['tag']==country and r['key']=='philippines']
        for i,j in itertools.combinations(islands,2):
            if math.dist(points[i],points[j])<145:
                candidates.setdefault((i,j),math.dist(points[i],points[j])*5)
    def tree(edges):
        if not edges:return set()
        matrix=csr_matrix((list(edges.values()),np.array(list(edges)).T),shape=(num,num))
        edges=minimum_spanning_tree(matrix).tocoo()
        return {tuple(sorted((int(i),int(j)))) for i,j in zip(edges.row,edges.col)}
    selected=tree(candidates)
    own={k:v for k,v in candidates.items() if rows[k[0]]['tag']==rows[k[1]]['tag']!='Neutral' and (k in links or v<680)}
    selected.update(tree(own))
    adj=[set() for _ in points]; travel=[set() for _ in points]
    for i,j in selected:
        travel[i].add(j);travel[j].add(i)
    for (i,j),d in sorted(links.items(),key=lambda x:x[1]):
        if not travel[i].intersection(travel[j]) or min(len(travel[i]),len(travel[j]))<2:
            selected.add((i,j))
            travel[i].add(j);travel[j].add(i)
    for i,j in set(links)|selected: adj[i].add(j);adj[j].add(i)
    g.prepare(land)
    streets=collections.defaultdict(list)
    for i,j in sorted(selected):
        a,b=points[i],points[j]
        center=(a+b)*.5
        route=None
        if (i,j) in shared:
            v,w=min(shared[i,j],key=lambda edge:math.dist(edge[0],center))
            m=(np.array(v)+w)*.5
            n=np.array([a[1]-b[1],b[0]-a[0]])/math.dist(a,b)
            t=np.linspace(0,1,13)[:,None]
            for bend in [min(5.,math.dist(a,b)*.05),0,None]:
                ctrl=m if bend is not None else center
                q=(1-t)*a+t*b+4*t*(1-t)*(ctrl-center)+(bend or 0)*np.sin(2*math.pi*t)*n
                if land.contains(g.LineString(q)):
                    route=q.round(4).tolist()
                    break
        u,v=pid(i),pid(j)
        if route is None:
            route=np.linspace(a,b,7).round(4).tolist()
            mod['ferries'].append([u,v])
        elif rows[i]['tag']!='Neutral' or rows[j]['tag']!='Neutral':
            streets[u].append(route[:7]);streets[v].append(route[6:][::-1])
        mod['march_routes'][pair(u,v)]=route
    mod['road_paths']=dict(streets)
    print('march links',len(selected),'ferries',len(mod['ferries']),flush=True)
    return adj,travel

if __name__=='__main__' and '--check' in sys.argv:
    points,rows,realms,cells,regions=build_cells()
    print(collections.Counter(r['tag'] for r in rows))
    mod,shared,coast=geometry(cells,pid)
    network(points,rows,cells,shared,mod,g.coverage_union_all(cells))


def furnish(points,rows,cells,mod):
    # Survey the actual coast and the occupied component of each district.
    water=read(OUT/'water.json')
    lakes=g.union_all([g.make_valid(g.Polygon(q['rings'][0],q['rings'][1:])) for q in water['lakes']])
    objects=list(polygons(lakes))
    for river in water['rivers']:
        line=river['points']
        for k in range(0,len(line)-1,12):
            objects.append(g.LineString(line[k:k+13]).buffer(river['width']*.52+.12,quad_segs=3))
    wet=g.STRtree(objects)
    streets=g.STRtree([g.LineString(p) for routes in mod['road_paths'].values() for p in routes])
    land=g.coverage_union_all(cells)
    shore=feature('shore')
    g.prepare(land)
    edge=g.STRtree(g.get_parts(g.segmentize(shore,8.)))
    rng=np.random.default_rng(1400)
    occupied=[]
    for i,(center,row,cell) in enumerate(zip(points,rows,cells)):
        town=g.Point(center);u=pid(i)
        district=next(d for d in polygons(cell) if d.contains(town))
        wet_idx=wet.query(district,predicate='intersects')
        row['river']=bool(len(wet_idx))
        risk=min((town.distance(objects[k]) for k in wet_idx),default=100)
        clearance=max(.65,min(district.boundary.distance(town)-.22,risk-.22,14.))
        radius=min(8.8,.72*clearance)
        dock=None
        if row['style']!='steppe' and row['style']!='arctic':
            lines=edge.geometries[edge.query(district.buffer(1.2))]
            if len(lines):
                coast=g.line_merge(district.boundary.intersection(g.MultiLineString(lines.tolist()).buffer(1.1,quad_segs=2)))
                if coast.length>1.3:
                    trials=occupied.copy()
                    for _ in range(3):
                        try: berth=choose_site(u,town,district,coast,land,wet,streets,lakes,trials,verge=.1)
                        except ValueError:break
                        sea,yard=port_bounds(berth)
                        if not (land.disjoint(sea) and district.covers(yard) and district.covers(g.LineString(berth['connector']))):continue
                        if yard.distance(town)<radius: continue
                        dock=berth;occupied.append(trials[-1]);mod['harbors'].append(berth)
                        break
        row['port']=dock is not None
        if row['tag']!='Neutral' and u in mod['road_paths']:
            try:mod['fort_sites'][u]=_fit(u,town,district,radius,streets,wet,dock)
            except ValueError:pass
        # Reserve groves outside town lots, roads, water and fort footprints.
        offsets=rng.uniform(-1,1,(72,2))*min(65.,max(13.,district.area**.5)*.8)
        q=center+offsets
        ok=g.contains_xy(district,*q.T)&(np.linalg.norm(offsets,axis=1)>radius+2.6)
        q=q[ok]
        trees=[]
        for pt in q:
            p=g.Point(pt)
            if p.distance(district.boundary)<1.9:continue
            if len(wet.query(p,predicate='dwithin',distance=1.8)) or len(streets.query(p,predicate='dwithin',distance=1.5)):continue
            if u in mod['fort_sites'] and math.dist(pt,mod['fort_sites'][u]['point'])<5:continue
            if dock and math.dist(pt,dock['point'])<9:continue
            trees.append(pt.round(3).tolist())
            if len(trees)>=(3 if row['style'] in ('arctic','steppe') else 10):break
        x,y=center.tolist()
        mod['towns'][u]=dict(site=[x,y,x,y,round(clearance,2)],style=row['style'],seed=int(rng.integers(1,2**30)),
            port=row['port'],capital=row['capital'],scale=1.12 if row['capital'] else 1.,grove=trees,camp=row['anchor'])
    print('ports',len(mod['harbors']),'fort sites',len(mod['fort_sites']),flush=True)

def domains(w,points,rows,realms,adj,travel,mod):
    rng=np.random.default_rng(1400)
    for name in NAMES:
        w['initial_visibility'][name]=[name]
        w['initial_known_water'][name]=['JPN-000695']
    for tag,a in realms.items():
        u=pid(a['index'])
        c=deepcopy(w['countries']['JJOS'])
        assert tag not in w['countries']
        context={'XNYU':'The Northern Yuan regroups on the Mongolian steppe. The Orkhon camp links pasture routes between the Oirats and the Ming frontier.',
                 'XOIR':'The western Mongol pastures extend from the Altai to the lake country. The assembly can send caravans east or contest the Orkhon.',
                 'VDAI':'The Trần court sits at Tây Đô in the opening months of 1400. The rice lands of the Red River, upland routes and the southern frontier sustain the court.',
                 'VCHA':'The Cham court at Vijaya trades through the central coast and guards the passes to the highlands.',
                 'PTON':'Tondo trades along the Pasig and the sheltered waters of Manila Bay. The northbound passages lead toward the Ryukyu Islands.'}
        desc=f"{a['capital']} is the campaign seat of {a['name']}. " + {
            'steppe':'Follow seasonal pastures and caravan routes across the grasslands.',
            'arctic':'Coastal hunting grounds link scattered winter camps in the far northeast.',
            'taiga':'Travel follows forest rivers, portages and seasonal camps.',
            'formosa':'Local kin groups tend their gardens, hunt in the forest and exchange goods along the island trails.',
            'amur':'River settlements and fisheries connect the interior to the coast.',
            'viet':'Canals and lowland farms support settlements along the delta.',
            'cham':'Mountain passes link the coastal trading towns.',
            'hills':'Upland villages control access to passes and cultivated valleys.',
            'isles':'Waterways link local communities to the markets of the archipelago.'}[a['style']]
        c.update(tag=tag,name=a['name'],short_name=a['short'],region_pack='frontier',local_style=a['style'],
            starting_ruler=a['leader'],dynasty={'XNYU':'Borjigin','VDAI':'Trần'}.get(tag,a['short']),
            primary_culture=a['culture'],primary_religion=a['faith'],capital_name=a['capital'],capital=u,capital_province=u,
            capital_coordinates=[a['lat'],a['lon']],color=a['color'],nomadic=a['style']=='steppe',
            flag_texture='res://Assets/flags/countries/'+tag+'.png',historical_context=context.get(tag,desc))
        c['capital_provinces']['japan_1400']=u
        w['countries'][tag]=c
        w['country_order'].append(tag)
        if a['style']=='formosa':
            from taiwan_seals import create as draw
        else:draw=create
        draw(a,HERE/'Assets/flags/countries'/(tag+'.png'))
    for i,(r,xy) in enumerate(zip(rows,points)):
        x,y=xy.tolist();lon,lat=unproject(xy)
        tag=r['tag'];u=pid(i);style=r['style'];seat=r['capital'];river=r['river'];port=r['port']
        group=GROUPS.index(r['key']);region=NAMES[group]
        cold=lat>65 or style=='arctic'
        desert=style=='steppe' and 39<lat<45.6 and lon<113 and not river
        h=r['height'];rough=r['rough']
        grade=2 if rough>152 or (h>175 and rough>90) else int(rough>68 or h>142)
        terrain='Desert' if desert else ['Plains','Hills','Mountains'][grade]
        vegetation='Sparse' if cold or desert else 'Grassland' if style=='steppe' else ('Jungle' if group else 'Forest') if grade or style in ('taiga','amur','isles','formosa') else 'Farmlands'
        base={'isles':3300,'viet':13900,'hills':3000,'cham':6900,'arctic':510,'taiga':720,'steppe':3300,'amur':2250,'formosa':1950}[style]
        if tag=='Neutral':base=340 if r['anchor'] else 105
        pop=max(60,round(base*rng.uniform(.72,1.3)*(1.33 if river or port else 1)*(.46 if grade==2 else .8 if grade else 1)*(2.6 if seat else 1)*(.55 if desert else 1)/10)*10)
        if seat:pop=max(4200,pop)
        urban=int(round(pop*(.29 if seat else .14 if port else .035 if group==0 else .09)/10))*10
        arable=int(rng.integers(17,29)) if not grade else int(rng.integers(9,17) if grade==1 else rng.integers(3,9))
        if cold or desert:arable=min(3,arable)
        quarries=int(rng.integers(1,4)+grade*3)
        pool={'isles':'spices fruit wood food food cotton dyes gold','viet':'food food food silk clay fruit cotton','hills':'incense wood wood copper iron gold','cham':'incense spices food fruit wood salt','steppe':'livestock wool livestock wool salt iron','taiga':'wood wood livestock iron copper food','arctic':'livestock food food wood','amur':'wood food iron livestock wood','formosa':'wood wood food fruit dyes livestock clay cotton'}[style].split()
        good=str(rng.choice(pool))
        if grade==2 and i%3==0:good='copper' if i%2 else 'iron'
        if port and i%5==1:good='salt'
        if desert:good='salt' if i%4==0 else 'livestock'
        built={}
        if tag!='Neutral':
            built={'Farm':min(arable,(pop-urban)//1000),'Smithy':min(18,urban//340)}
            built={k:v for k,v in built.items() if v}
            if seat and u in mod['fort_sites']:built['Fort']=1
            if port and (seat or i%(3 if group else 6)==0):built['Harbor']=1
        color=w['countries'][tag]['color']
        nbr=[pid(j) for j in sorted(adj[i])]
        p=dict(id=u,name=r['name'],x=x,y=y,latitude=round(float(lat),6),continent='Asia',owner=tag,controller=tag,
            water=False,impassable=False,habitable=True,neighbors=nbr,travel_neighbors=[pid(j) for j in sorted(travel[i])],
            terrain=terrain,vegetation=vegetation,resource=good,properties={},claims={},
            cores={} if tag=='Neutral' else {tag:dict(since_day=1,expires_day=None)},
            development=dict(Agriculture=1+int(not grade and group>0),Commerce=1+int(river or port)+int(seat),Infrastructure=1+int(seat)),
            buildings=built,urban=urban,rural=pop-urban,
            demographics=dict(cultures={r['culture']:100.},religions={r['faith']:100.},rule='Japan',
                social_profile=dict(elite_share=.012,nomad_share=.65 if style=='steppe' else .18 if cold else 0.)),
            area=r['area'],region=region,area_color=color,region_color=['#8c9f96','#c0874a','#83a757','#348a83'][group],
            region_pack='frontier',local_style=style,frontier_chart=r['key'],island_survey=dict(arable=arable,quarries=quarries))
        if group==0:p['climate']='Continental'
        if port:
            p['sea_id']='JPN-000695';nbr.append(p['sea_id']);w['provinces'][p['sea_id']]['neighbors'].append(u)
        w['provinces'][u]=p


def register_ribbons(mod):
    # The road renderer expects miter vectors and cumulative texture length.
    # Split the same centreline on the province seam to avoid cracks in bends.
    lakes=g.union_all([g.make_valid(g.Polygon(q['rings'][0],q['rings'][1:])) for q in read(OUT/'water.json')['lakes']])
    g.prepare(lakes)
    blocked=set()
    for key,path in mod['march_routes'].items():
        line=g.LineString(path)
        if not g.intersects(lakes,line) or line.intersection(lakes).length<.5:continue
        u,v=key.split('|')
        if [u,v] not in mod['ferries']:mod['ferries'].append([u,v])
        for a,b in [(path[0],path[len(path)//2]),(path[-1],path[len(path)//2])]:blocked.add((*a,*b))
    for u,routes in mod['road_paths'].items():
        strips=[]
        for path in routes:
            if (*path[0],*path[-1]) in blocked:continue
            q=np.array(path)
            segments=np.diff(q,axis=0)
            lengths=np.linalg.norm(segments,axis=1)
            assert lengths.min()>.0001
            dirs=segments/lengths[:,None]
            normals=np.c_[-dirs[:,1],dirs[:,0]]
            left=np.vstack((normals[0],normals))
            right=np.vstack((normals,normals[-1]))
            vectors=(left+right)/(1+(left*right).sum(1)).clip(.65)[:,None]
            strips.append(np.c_[q,vectors,np.r_[0,np.cumsum(lengths)]].round(5).tolist())
        mod['road_paths'][u]=strips

def join_chart(w,mod,rows):
    provinces=w['provinces']
    # Cross-chart connections are reciprocal, even for the old districts.
    # Marching over a strait uses the same timed crossing as in Ryukyu.
    def gateway(old,new,location,sea=False):
        target=project(location)
        earlier=[k for k,p in provinces.items() if p.get('frontier_chart',p.get('region_pack','japan'))==old and not p['water'] and p.get('habitable',False)]
        later=[pid(i) for i,r in enumerate(rows) if r['key']==new]
        a=sorted(earlier,key=lambda k:math.dist(vec(provinces[k]),target))[:12]
        b=sorted(later,key=lambda k:math.dist(vec(provinces[k]),target))[:8]
        def score(t):
            p,q=[vec(provinces[k]) for k in t]
            return math.dist(p,q)+.41*(math.dist(p,target)+math.dist(q,target))
        u,v=min(itertools.product(a,b),key=score)
        for k,j in [(u,v),(v,u)]:
            # A missing explicit transport table means all current land neighbors.
            # Do not replace these inherited roads with a single new gateway.
            for field in ('neighbors', 'travel_neighbors'):
                if field in provinces[k] and j not in provinces[k][field]:
                    provinces[k][field].append(j)
        u,v=sorted((u,v))
        if pair(u,v) in mod['march_routes']:return
        path=np.linspace(vec(provinces[u]),vec(provinces[v]),9).round(4).tolist()
        mod['march_routes'][pair(u,v)]=path
        if sea:mod['ferries'].append([u,v])
        else:
            mod['road_paths'].setdefault(v,[]).append(path[::-1])
        print('passage',provinces[u]['name'],provinces[v]['name'],round(math.dist(path[0],path[-1])))
    for lon,lat in [(98.6,40),(102.8,38.5),(106.8,40.5),(111.6,40.4),(114.9,41.4),(118.4,41.9),(121.5,41.7),(124.1,42.7)]:
        gateway('ming','north',(lon,lat))
    for lon,lat in [(103.9,22.7),(106.7,22.1),(107.9,21.6)]:gateway('ming','vietnam',(lon,lat))
    gateway('korea','north',(129.8,42.5))
    gateway('korea','north',(126.8,41.8))
    gateway('japan','north',(142.1,45.8),True)
    gateway('ryukyu','philippines',(122.2,22),True)
    gateway('vietnam','philippines',(113.4,12.2),True)
    gateway('taiwan','philippines',(121.5,21.5),True)
    gateway('ryukyu','taiwan',(122.6,24.5),True)
    gateway('ming','taiwan',(119.45,23.5),True)
    register_ribbons(mod)
    for u,v in mod['ferries']:
        for a,b in [(u,v),(v,u)]:
            p,q=provinces[a],provinces[b]
            p.setdefault('ferry_neighbors',{})[b]=round(math.dist(vec(p),vec(q)),5)

def markets(w,realms,rows,mod):
    markets=w['market_centres']
    trade=w['regional_trade_roads']
    hubs={}
    for c in realms.values():
        key=c['hub']
        if key in hubs and c['tag'] not in ('PSUL','PSUG','XSUN'):continue
        hubs[key]=pid(c['index'])
    provinces=w['provinces']
    hubs['thanglong']=pid(next(i for i,row in enumerate(rows) if row['name']=='Thăng Long'))
    for key,u in hubs.items():
        p=provinces[u]
        markets[key]=dict(id=key,name=p['name'],province=u,coordinates=unproject(vec(p)).round(6).tolist(),placement='regional market',offset_map_units=0.)
        trade['market_centres'][key]=u
    graph=collections.defaultdict(dict)
    for u,p in provinces.items():
        if p['water']: continue
        for v in p.get('travel_neighbors',p['neighbors']):
            if v not in provinces or provinces[v]['water']:continue
            length=math.dist(vec(p),vec(provinces[v]))
            graph[u][v]=graph[v][u]=length
    best={}
    for key,start in hubs.items():
        queue=[(0,start)]
        dist={start:0};prev={}
        while queue:
            cost,u=heapq.heappop(queue)
            if dist[u]!=cost: continue
            if u not in best or cost<best[u][0]:best[u]=(cost,key)
            for v,length in graph[u].items():
                if cost+length<dist.get(v,math.inf):
                    dist[v]=cost+length;prev[v]=u;heapq.heappush(queue,(dist[v],v))
        for other,m in markets.items():
            name=pair(key,other)
            if key==other or name in trade['routes']:continue
            dest=m['province']
            legs=collections.defaultdict(float);sea=0.
            while dest!=start:
                j=prev[dest]
                length=graph[dest][j]
                if j in provinces[dest].get('ferry_neighbors',{}):sea+=length
                else:
                    legs[dest]+=length*.5;legs[j]+=length*.5
                dest=j
            trade['routes'][name]=dict(available=True,total_length=round(sum(legs.values())+sea,6),
                sea_leg=dict(length=round(sea,6)),province_lengths={k:round(v,6) for k,v in legs.items()})
    for i,r in enumerate(rows):
        u=pid(i)
        provinces[u]['market']=best[u][1]
    print('markets',len(markets),'regional routes',len(trade['routes']),flush=True)

def edge_mask(cells):
    # Re-cut the silhouette after the last shared land/sea fillet. Use
    # a fixed survey as input, so repeated bakes never erode the chart.
    uncharted=g.set_precision(feature('uncharted'),.0001)
    shade=uncharted.difference(g.set_precision(g.coverage_union_all(cells),.0001))
    rings=[np.array(r.coords).round(4).tolist() for p in polygons(shade) for r in [p.exterior,*p.interiors]]
    save(OUT/'unknown_lands.json',dict(schema=1,bounds=FRAME,rings=rings,triangles=triangles(shade)))

def assemble(points,rows,realms,cells,regions,mod,adj,travel):
    edge_mask(cells)
    w=read(DEST/'campaign_ming.json')
    assert len(w['provinces'])==6062
    w['world_rect']=FRAME
    # Cuyo is closer to Panay but also retains a Palawan sailing corridor.
    # The inland spine of the Olyutorsky range joins the two Koryak groups.
    lookup={r['name']:i for i,r in enumerate(rows)}
    a=lookup['Southwest Olyutorsky Ridge']
    if rows[a]['tag']=='Neutral':
        rows[a]['tag']='XKOR'
        mod['towns'][pid(a)]['camp']=True
    a=lookup['Cuyo']
    b=min((i for i,r in enumerate(rows) if r['tag']=='PPAL' and i!=a),key=lambda j:math.dist(points[a],points[j]))
    if b not in travel[a]:
        mod['ferries'].append(sorted((pid(a),pid(b))))
        mod['march_routes'][pair(pid(a),pid(b))]=np.linspace(points[min(a,b)],points[max(a,b)],15).round(4).tolist()
        for i,j in [(a,b),(b,a)]:
            adj[i].add(j)
            travel[i].add(j)
    domains(w,points,rows,realms,adj,travel,mod)
    join_chart(w,mod,rows)
    markets(w,realms,rows,mod)
    file=OUT/'geometry.json'
    save(file,mod)
    w['region_modules'].append(dict(id='frontier',label='Frontier',charts=regions,
        geometry='res://data/regions/frontier/geometry.json',sha256=digest(file)))
    from frontier_demographics import apply as apply_demographics, RULES as DEMOGRAPHIC_RULES
    apply_demographics(w, read(DEMOGRAPHIC_RULES))
    save(DEST/'campaign_frontier.json',w)
    index=read(DEST.parent/'index.json')
    entry=next(e for e in index['scenarios'] if e['id']=='japan_1400')
    count=sum(1 for p in w['provinces'].values() if not p['water'])
    entry.update(name=f'East Asia 1400 · {count:,} land provinces',locations=len(w['provinces']),
        ming_map='res://data/scenarios/japan_1400/campaign_ming.json',map='res://data/scenarios/japan_1400/campaign_frontier.json')
    save(DEST.parent/'index.json',index)
    print('total',len(w['provinces']),'land',count)

if __name__=='__main__' and '--check' not in sys.argv:
    if read(DEST/'campaign_frontier.json').get('province_setup_revision',0)>=264:
        raise SystemExit('Current provinces are rebuilt. Restore a saved pre-rebuild setup before rerunning this legacy survey compiler; see REGIONAL_REBUILD_PIPELINE.txt.')
    points,rows,realms,cells,regions=build_cells()
    mod,shared,coast=geometry(cells,pid)
    mod['id']='frontier'
    adj,travel=network(points,rows,cells,shared,mod,g.coverage_union_all(cells))
    furnish(points,rows,cells,mod)
    assemble(points,rows,realms,cells,regions,mod,adj,travel)

