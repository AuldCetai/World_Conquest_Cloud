"""One castle approach per county and terrain-dependent mine concessions."""
import math
import numpy as np
import shapely as g
from shapely.ops import nearest_points
from korea_roads import elevation
from prepare_japan_harbors import port_bounds


def fit(pid,district,town,roads,grid,avoid,mine):
    # Prefer a defensible shoulder beside a trunk road. Downweight a long
    # access lane. Keep a second separate bench for extraction in the hills.
    angles=np.arange(128)*math.pi*(3-math.sqrt(5))
    center=np.array(town.coords[0])
    rays=np.column_stack([np.sin(angles),np.cos(angles)])
    pts=np.round(np.vstack([center+rays*r for r in (9.5,12,15,18,22,26,31,37,43,8,7.3,6,5.4)]),5)
    pts=pts[g.contains_xy(district,*pts.T)]
    points=g.points(pts)
    dst=g.distance(points,roads)
    free=g.distance(points,avoid) if not avoid.is_empty else np.full(len(pts),np.inf)
    bank=g.distance(points,district.boundary)
    height=elevation(grid,pts)
    ideal=3.15 if mine else 2.85
    clear=np.minimum.reduce([dst-.55,free-.5,bank-.48,np.full(len(pts),ideal)])
    dist=np.linalg.norm(pts-center,axis=1)
    for reserve,minimum in [(5.5,2.1),(5.5,1.52),(4.1,1.38),(3.1,1.1)]:
        size=np.minimum(clear,dist-reserve)
        valid=(size>=minimum)&(dst<16)
        score=height*(.021 if mine else .007)+size*7-np.abs(dst-size-2.85)-.22*dist
        order=np.argsort(-score,kind='stable')
        for i in order[valid[order]]:
            pos=pts[i];rad=round(float(size[i]),4)
            end=np.asarray(nearest_points(points[i],roads)[1].coords[0])
            delta=end-pos
            angle=math.atan2(-delta[0],delta[1])
            if mine:angle-=math.asin(.15*rad/dst[i])
            axis=np.array([math.cos(angle),math.sin(angle)])
            norm=np.array([-axis[1],axis[0]])
            gate=pos+rad*(.72*norm-.15*axis if mine else .79*norm)
            t=np.linspace(0,1,max(9,math.ceil(dst[i]/.45)))[:,None]
            lane=gate+t*(end-gate)+np.sin(math.pi*t)**2*.047*(dst[i]-rad*.72)*axis
            lane=np.round(lane,6)
            path=g.LineString(lane)
            if path.distance(avoid)<.21 or not district.covers(path.buffer(.175)):continue
            if g.LineString(lane[:-1]).intersects(roads) or path.distance(roads)>1e-5:continue
            if reserve<5.5:print('Compact site',pid,round(dist[i]-rad,2))
            if mine:
                return dict(center=pos.tolist(),angle=round(angle,6),radius=rad,
                    road=lane.tolist(),elevation=max(0,int(height[i])))
            return dict(point=pos.tolist(),angle=round(angle,6),radius=rad,path=lane.tolist())
    if not mine:raise ValueError('Missing castle at '+pid)

def build(provinces,shapes,data,grid,wet,plans):
    from prepare_japan_clearances import stages
    reserved=g.union_all([part for plan in plans.values() for part in stages(plan)])
    fort_sites={};mines={}
    ports={h['province']:port_bounds(h)[1].buffer(.7) for h in data['harbors']}
    for pid,p in provinces.items():
        town=g.Point(p['x'],p['y'])
        district=next(d for d in g.get_parts(shapes[pid]) if d.contains(town))
        local=g.MultiLineString([[v[:2] for v in strip] for strip in data['road_paths'][pid]])
        avoid=g.clip_by_rect(wet,*district.bounds)
        if not reserved.is_empty:
            plots=g.clip_by_rect(reserved,*district.buffer(2).bounds)
            if not plots.is_empty:avoid=avoid.union(plots.buffer(1.25))
        if pid in ports:avoid=avoid.union(ports[pid])
        fort=fort_sites[pid]=fit(pid,district,town,local,grid,avoid,False)
        if p['terrain']=='Plains' and p['resource'] not in ('iron','gold','silver','copper','clay'):continue
        avoid=g.union_all([avoid,g.Point(fort['point']).buffer(fort['radius']+.34),g.LineString(fort['path']).buffer(.23)])
        mine=fit(pid,district,town,local,grid,avoid,True)
        if mine:
            mines[pid]=mine
            p['island_survey']['quarries']={'Hills':5,'Mountains':8,'Plains':3}[p['terrain']]
            if p['resource'] in ('iron','copper','silver','gold'):p['buildings']['Mine']=1
    data.update(fort_sites=fort_sites,mines=mines)
    print(len(fort_sites),'fort plans',len(mines),'mine sites',flush=True)
