"""Frontier works, temple compounds and regional monuments for the Ming module.
The passes predate a continuous masonry wall. Strips are intentionally discontinuous.
Game coordinates are schematic, including road junctions and local rampart runs.
"""
import math
import numpy as np
import shapely as g
from ming_survey import OUT,read,save,project,land_shape
from scipy.interpolate import CubicSpline

SECTORS=[
    ('Jiayu Pass',3,(98.22,39.80),[(98.46,39.49),(98.31,39.62),(98.25,39.79),(98.37,39.94),(98.66,39.99),(98.89,39.92)]),
    ('Hexi Watch',1,(100.35,39.12),[(99.72,39.51),(100.13,39.47),(100.47,39.27),(100.84,39.1),(101.09,39.)]),
    ('Liangzhou Watch',1,(102.55,38.04),[(102.03,38.55),(102.29,38.34),(102.6,38.05),(102.88,37.88)]),
    ('Helan Pass',2,(106.05,38.84),[(105.66,38.11),(105.92,38.58),(106.06,38.88),(106.19,39.22)]),
    ('Yulin Watch',1,(109.72,38.30),[(109.06,37.97),(109.36,38.08),(109.72,38.33),(110.,38.49),(110.47,38.88)]),
    ('Pianguan Pass',2,(111.52,39.44),[(111.25,39.38),(111.54,39.45),(111.85,39.69),(112.13,39.86),(112.33,40.04)]),
    ('Yanmen Pass',3,(112.80,39.18),[(112.01,39.20),(112.28,39.16),(112.60,39.28),(112.8,39.18),(113.08,39.19),(113.26,39.30),(113.55,39.34)]),
    ('Datong Watch',2,(113.24,40.36),[(112.47,40.14),(112.81,40.24),(113.24,40.37),(113.69,40.38),(113.97,40.55)]),
    ('Zijing Pass',2,(115.18,39.43),[(114.6,39.26),(114.88,39.34),(115.17,39.43),(115.32,39.76),(115.56,39.87)]),
    ('Juyong Pass',3,(116.07,40.29),[(115.56,40.12),(115.76,40.25),(116.04,40.31),(116.22,40.43),(116.56,40.44),(116.80,40.63)]),
    ('Gubei Pass',3,(117.26,40.69),[(116.95,40.64),(117.25,40.69),(117.46,40.62),(117.62,40.43),(117.73,40.25),(118.01,40.2)]),
    ('Xifeng Pass',2,(118.31,40.45),[(118.03,40.24),(118.31,40.45),(118.61,40.40),(118.89,40.27)]),
    ('Shanhai Pass',3,(119.73,40.01),[(119.09,40.17),(119.36,40.26),(119.58,40.23),(119.71,40.04),(119.78,39.98)]),
    ('Liaoxi Watch',1,(120.77,40.96),[(120.48,40.81),(120.68,40.94),(120.94,40.99),(121.13,41.23)])]

def coordinates(geometry):
    return np.round(g.get_coordinates(geometry),4).tolist()

# Atlas slots 0..15 civic precincts, 16..29 monumental complexes, 30..35 frontier.
SPECIAL={
'Nanjing':(16,'Ming Imperial Palace'),'Beiping':(17,'Palace of the Prince of Yan'),
"Xi'an":(18,'Drum Tower'),'Kaifeng':(19,'Iron Pagoda'),'Dali':(20,'Three Pagodas of Chongsheng'),
'Quanzhou':(21,'Kaiyuan Temple'),'Hangzhou':(22,'Six Harmonies Pagoda'),'Guanxian':(23,'Dujiangyan water office'),
'Suzhou':(24,'Jiangnan scholar garden'),'Luoyang':(25,'White Horse Temple'),'Datong':(26,'Huayan Temple'),
'Fengyang':(27,'Imperial ancestral precinct'),'Jingdezhen':(28,'Imperial porcelain kilns'),
'Wuchang':(29,'Yellow Crane Tower'),'Chengdu':(25,'Wuhou Shrine'),'Fuzhou':(21,'Temple precinct'),
'Kunming':(20,'Mountain stupas'),'Guangzhou':(22,'Flower Pagoda'),'Shenyang':(17,'Liaodong garrison courtyard'),
'Yangzhou':(24,'Canal garden'),'Ningbo':(19,'Port pagoda'),'Taiyuan':(26,'Jinci shrine'),
'Changsha':(25,'Yuelu Academy'),'Nanchang':(29,'Pavilion of Prince Teng'),'Jinan':(24,'Spring garden'),
'Ganzhou':(17,'Hexi garrison courtyard'),'Chongqing':(23,'River guild'),
'Xiangyang':(18,'Drum tower'),'Liaoyang':(19,'White Pagoda'),'Jiaxing':(24,'Lake garden'),
'Jiujiang':(23,'Yangtze guild'),'Nanning':(17,'Southern command'),'Qiongzhou':(24,'Island courtyard')}
LOCAL=['Ancestral hall','Confucian school','Courier station','Bell pavilion','Tea garden','Hill monastery',
    'Silk workshops','Timber guild','Clan compound','Salt warehouses','Rice granaries','Incense shrine',
    'Bamboo pavilion','Canal market','Kiln yard','Frontier horse market']

def heritage(points,cells,mod,w,walls,roads,blocked):
    annex=np.array(read(OUT/'annexes.json'))
    extras=[*g.buffer(g.points(annex[:,:2]),annex[:,2]+.12,quad_segs=10)]
    extras.extend(g.buffer(g.points([r['point'] for r in mod['fort_sites'].values()]),
        [r['radius']*math.sqrt(2)+.32 for r in mod['fort_sites'].values()],quad_segs=12))
    extras.extend(g.LineString(span['path']).buffer(3.2) for span in walls)
    extras.extend(g.LineString(row['connector']).buffer(.8) for row in mod['harbors'] if len(row.get('connector',[]))>1)
    constraints=g.STRtree([*extras,*blocked.geometries])
    rng=np.random.default_rng(1400)
    records=[]
    for i,ident in enumerate(mod['towns']):
        p=w['provinces'][ident]
        district=p['name']; special=district in SPECIAL
        if not special and i%4!=0:continue
        climate=p['latitude']
        options=[0,1,2,3,8]
        if 'sea_id' in p:options+=[9,13,9,13]
        if climate<32:options+=[4,5,11,12,12,6]
        if p['terrain']=='Mountains':options+=[7,5,11,5,7]
        elif p['terrain']=='Plains':options+=[10,10,6,14]
        if climate>37:options+=[15,15,2,10,8,7]
        slot=int(rng.choice(options))
        slot,title=SPECIAL.get(district,(slot,LOCAL[slot]))
        # Full footprint on dry land. Give high-priority monumental precincts a
        # wider search, then reserve a strip for the path to the nearest street.
        n=144 if special else 48
        a=np.arange(n)*2.39996323+i
        start=mod['towns'][ident]['site'][2]
        r=np.linspace(start+2,29 if special else 17,n)
        loc=points[i]+np.c_[r*np.cos(a),r*np.sin(a)]
        q=g.points(loc)
        ok=g.contains(cells[i],q)
        if not ok.any():continue
        loc=loc[ok]; q=q[ok]
        to_edge=g.distance(cells[i].boundary,q)
        ix=constraints.nearest(q)
        available=np.minimum(to_edge,g.distance(constraints.geometries.take(ix),q))
        rid=roads.nearest(q)
        near=g.shortest_line(q,roads.geometries.take(rid))
        distance=g.length(near)
        available=np.minimum(available,distance-.12)
        cap=8.7 if i==0 else 6.1 if special else 3.2
        scores=np.minimum(available,cap)-np.abs(distance-cap)*.06
        for k in np.argsort(-scores):
            radius=min(available[k],cap)
            if radius<(2.1 if special else 1.65):break
            link=near[k]
            if len(constraints.query(link,predicate='intersects')):continue
            u,v=g.get_coordinates(link)
            angle=math.atan2(v[1]-u[1],v[0]-u[0])-math.pi*.5
            records.append(dict(at=loc[k].round(4).tolist(),angle=round(angle,4),radius=round(radius-.09,3),slot=slot,title=title,province=ident,road=v.round(4).tolist()))
            p['ming_landmark']=title
            break
    save(OUT/'precincts.json',dict(schema=1,sites=records))
    print('Civic precincts',len(records),'monuments',sum(r['slot']>=16 for r in records),'unplaced',sorted(set(SPECIAL)-{w['provinces'][r['province']]['name'] for r in records}),flush=True)

def survey(points,cells,mod,w):
    provinces=w['provinces']
    ids=np.array(list(mod['towns']))
    assert all(provinces[pid]['x']==x for pid,x in zip(ids,points[:,0]))
    tree=g.STRtree(cells)
    water=read(OUT/'water.json')
    wet=[g.Polygon(row['rings'][0],row['rings'][1:]) for row in water['lakes']]
    wet+=[g.LineString(row['points']).buffer(row['width']*.60+.55,quad_segs=3) for row in water['rivers']]
    wet=g.union_all(wet)
    towns=g.buffer(g.points(points),[r['site'][2]+1 for r in mod['towns'].values()],quad_segs=5)
    forts=g.buffer(g.points([r['point'] for r in mod['fort_sites'].values()]),[r['radius']+.45 for r in mod['fort_sites'].values()],quad_segs=4)
    quays=g.buffer(g.points([r['point'] for r in mod['harbors']]),6.7,quad_segs=5)
    blocked=g.STRtree([*towns,*forts,*quays,*g.get_parts(wet)])
    roads=g.STRtree([g.LineString(path) for path in mod['march_routes'].values()]+[g.LineString(r['path']) for r in mod['fort_sites'].values() if len(r.get('path',[]))>1])
    borders=g.STRtree([c.boundary for c in cells])
    dry=land_shape().buffer(-2)
    walls=[]; gates={}; watches=[]; crossings=read(OUT/'crossings.json')
    for pair,kind in crossings.items():
        a,b=pair.split('|')
        for u,v in [(a,b),(b,a)]:
            if provinces[u].get('region_pack')=='ming' and v in provinces[u]['travel_neighbors']:
                provinces[u].setdefault('ming_crossings',{})[v]=kind
    def mark(i,name,grade,gate=False):
        p=provinces[ids[i]]
        if p.get('ming_wall',{}).get('gate'):return
        p['ming_wall']=dict(name=name,gate=gate,strength=grade)
        p['buildings']['Fort']=1
    for j,(name,grade,gate,line) in enumerate(SECTORS):
        pts=project(line)
        arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
        curve=CubicSpline(arc,pts)
        t=np.linspace(0,arc[-1],1+int(arc[-1]/2))
        normal=curve(t,1)[:,::-1]*[1,-1]
        sway=4.8*np.sin(t*.105+j)+2.35*np.sin(t*.204-j)+.55*np.sin(t*.418)
        base=g.LineString(curve(t)+normal*sway[:,None])
        mask=blocked.query(base,predicate='dwithin',distance=1.5)
        clear=base.intersection(dry).difference(g.union_all(blocked.geometries.take(mask)).buffer(1.43))
        candidates=[]
        for edge in g.get_parts(clear):
            if edge.geom_type!='LineString' or edge.length<7: continue
            hits=roads.query(edge,predicate='intersects')
            junctions=[point for point in g.get_parts(g.intersection(roads.geometries.take(hits),edge)) if point.geom_type=='Point']
            # Prefer a real road passing under the archway for every gate.
            passage=[edge.project(p) for p in junctions if p.distance(edge.boundary)>3.4]
            for i in tree.query(edge,predicate='intersects'):
                if edge.intersection(cells[i]).length>1.:mark(i,name,grade)
            span=dict(name=name,grade=grade,earth=j<6,path=coordinates(edge),towers=[])
            walls.append(span)
            frontier=np.arange(4,edge.length-2,11.8)
            occupied=[]
            for d in passage+list(frontier):
                if any(abs(d-x)<6 for x in occupied):continue
                center=edge.interpolate(d)
                if d not in passage and len(roads.query(center,predicate='dwithin',distance=2.1)): continue
                tangent=g.get_coordinates(edge.interpolate(d+1))-g.get_coordinates(edge.interpolate(d-1))
                angle=math.atan2(tangent[0,1],tangent[0,0])
                i=int(tree.query(center,predicate='within')[0])
                tower=dict(pid=str(ids[i]),at=[round(center.x,4),round(center.y,4)],angle=round(angle,4),kind=1 if d in passage else 0)
                mark(i,name,grade)
                span['towers'].append(tower)
                occupied.append(d)
                candidates.append((center.distance(g.Point(project(gate)))+(0 if d in passage else 60),tower,i))
        assert candidates,name
        _,main,i=min(candidates,key=lambda x:x[0])
        main['kind']=2
        gates[name]=main
        mark(i,name,grade,True)
    save(OUT/'frontier.json',dict(schema=1,walls=walls,gates=gates))
    print('Frontier',len(walls),'ramparts',sum(len(row['towers']) for row in walls),'towers',sum('ming_wall' in p for p in provinces.values()),'districts',flush=True)
    heritage(points,cells,mod,w,walls,roads,blocked)
