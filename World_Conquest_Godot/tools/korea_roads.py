"""Dry road mesh, tidal landings and passage lanes. All distances in map units."""
from collections import defaultdict
import base64, json, math
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
import shapely as g
from shapely.ops import substring,nearest_points
from prepare_japan_harbors import choose_site, port_bounds
from ryukyu_roads import _strip, _route, _bake_mesh, BASE
from ryukyu_ports import _sailing
from prepare_japan_fishing_routes import COUNT, track
from ryukyu_terrain import relief

NORTH = "JPN-000628"
SOUTH = "JPN-000627"

def heightfield(region):
    with np.load(region / 'heights.npz') as npz:
        return ndi.gaussian_filter(relief(dict(npz), np.arange(-800,501),np.arange(350,2001)),1.6)

def elevation(grid,points):
    x,y=np.rint(points).astype(int).T
    return grid[y-350,x+800]

def trail(start,end,area,grid,rivers):
    """Route over low saddles and along valleys. Check the smoothed ribbon,
    including both shoulders, against the two actual cadastral polygons.
    """
    district=area.buffer(-.26,quad_segs=3)
    g.prepare(district)
    lo,hi=np.minimum(start,end),np.maximum(start,end)
    step=1.35
    x,y=[np.arange(a-18,b+18,step) for a,b in zip(lo,hi)]
    pts=np.column_stack([v.ravel() for v in np.meshgrid(x,y)])
    mask=g.contains_xy(district,*pts.T)
    labels=np.full(len(mask),-1)
    labels[mask]=np.arange(mask.sum())
    labels=labels.reshape(len(y),len(x))
    pts=pts[mask]
    z=elevation(grid,pts)
    banks=g.contains_xy(rivers,*pts.T)
    rows,cols,costs=[],[],[]
    for dx,dy in [(1,0),(0,1),(1,1),(-1,1),(1,2),(-1,2),(2,1),(-2,1)]:
        a=labels[max(0,dy):len(y),max(0,dx):len(x)+min(dx,0)].ravel()
        b=labels[:len(y)-dy,max(0,-dx):len(x)-max(0,dx)].ravel()
        good=(a>=0)&(b>=0)
        a,b=a[good],b[good]
        dist=step*math.hypot(dx,dy)
        grade=np.abs(z[a]-z[b])/dist
        costs.append(dist*(1+.00022*(z[a]+z[b])+.0006*grade**1.61+1.6*(banks[a]|banks[b])))
        rows.append(a); cols.append(b)
    network=csr_matrix((np.concatenate(costs),(np.concatenate(rows),np.concatenate(cols))),shape=(len(z),len(z)))
    left,right=[np.argmin(np.sum((pts-p)**2,axis=1)) for p in (start,end)]
    score,prev=dijkstra(network,directed=False,indices=left,return_predecessors=True)
    if np.isfinite(score[right]):
        order=[right]
        while order[-1]!=left: order.append(prev[order[-1]])
        raw=np.vstack([start,pts[order[::-1]],end])
        for sigma in (2.35,1.35,.65):
            smooth=ndi.gaussian_filter1d(raw,sigma,axis=0,mode='nearest')
            # Keep each station snapped to the town centre.
            smooth[0],smooth[-1]=start,end
            route=g.LineString(smooth).simplify(.025)
            if route.is_simple and district.covers(route):return route
    guard=area.envelope.buffer(1).difference(district)
    g.prepare(guard)
    for gap,epsilon in [(.9,.38),(.48,.16),(.3,.03)]:
        candidates=g.get_coordinates(area.buffer(-gap,quad_segs=3).simplify(epsilon))
        try:return _route(start,end,candidates,guard,False)
        except ValueError:pass
    raise ValueError(f"No overland route {start} to {end}")

def partition(line,a,b,districts,strips):
    hits=g.get_coordinates(line.intersection(districts[a].boundary))
    cuts=sorted(set(line.project(g.Point(p)) for p in hits))
    if not cuts:raise ValueError(f'No shared line between {a} and {b}')
    samples=list(line.coords)[:1]; pieces=[]
    for lo,hi in zip([0.,*cuts],[*cuts,line.length]):
        if hi-lo<1e-6:continue
        pid=a if districts[a].covers(line.interpolate(.5*(lo+hi))) else b
        part=substring(line,lo,hi)
        if not districts[pid].buffer(.00001).covers(part):raise ValueError(pid)
        first=len(samples)-1
        samples.extend(list(part.coords)[1:])
        pieces.append((pid,first,len(samples)))
    strip=_strip(samples)
    for pid,i,j in pieces:strips[pid].append(strip[i:j])
    return [v[:2] for v in strip]

def ports(provinces,districts,land,frontier,water):
    docks=[];occupied=[];empty=g.STRtree([])
    dry_edge=land.boundary.difference(frontier.buffer(3.))
    for pid,d in districts.items():
        p=provinces[pid]
        shore=g.line_merge(d.boundary.intersection(dry_edge))
        # A tiny estuary tip is not a seagoing harbor.
        if shore.length<5.:continue
        start=g.Point(p['x'],p['y'])
        try:
            h=choose_site(pid,start,d,shore,land,water,empty,g.GeometryCollection(),occupied,verge=.226)
        except ValueError:
            try:h=choose_site(pid,start,d,shore,land,empty,empty,g.GeometryCollection(),occupied,verge=.226)
            except ValueError:
                print("No navigable landing",pid,p["name"],round(shore.length,2))
                continue
        sea,yard=port_bounds(h)
        assert land.disjoint(sea) and d.covers(yard) and d.covers(g.LineString(h['connector'])),pid
        h.update(public_road=True,spans=[])
        assert d.covers(g.LineString(h['connector']).buffer(.21))
        docks.append(h)
    return docks

def _inlet_loop(h,slot,grounds,coast,quays,routes):
    """Find the nearest room for a compact fishing loop beyond a narrow inlet."""
    origin=g.Point(h['point'])
    # One reserve disk covers the whole loop, including the return stroke.
    # Active craft never sail from the quay to their spawning point.
    water=grounds.intersection(origin.buffer(125,quad_segs=12))
    nearby=[r for r in routes if r.distance(origin)<133.]
    if nearby:
        water=water.difference(g.union_all(g.buffer(nearby,6.65,quad_segs=6)))
    if water.is_empty: return None
    center=nearest_points(origin,water)[1]
    bearing=math.atan2(center.y-origin.y,center.x-origin.x)
    anchor=complex(center.x,center.y)-2.5*complex(math.cos(bearing),math.sin(bearing))
    points,length=track(anchor,bearing,5.,3.15,-1 if slot==1 else 1,.09)
    ring=g.LinearRing(points)
    # Validate the exported float32 polyline, including the closing edge.
    if (len(coast.query(ring,predicate='dwithin',distance=4.2)) or
        len(quays.query(ring,predicate='dwithin',distance=2.1)) or
        any(r.distance(ring)<3.65 for r in nearby)):
        raise ValueError(f"Unsafe compact fishing track at {h['province']}")
    routes.append(ring)
    pace=np.array([round(3600/(21+3*slot)),min(19.,COUNT*3.1/length)],dtype='<f4')
    return [round(anchor.real,5),round(anchor.imag,5),round(bearing%math.tau,7)],points.tobytes()+pace.tobytes()

def fishing(docks,coast,provinces):
    # Keep fishing loops off the opposite shore and the docks, including
    # islands belonging to another province or the original Tsushima sheet.
    region=BASE.parents[1]/'regions/korea'
    unknown=json.loads((region/'unknown_lands.json').read_bytes())['rings']
    zone=g.box(-959,1,2999,2399)
    land=list(g.get_parts(coast))+[g.Polygon(ring) for ring in unknown]
    # Limit the work in repeated nearest-shore queries along the large
    # peninsulas. The pieces share their edges, including any seam islands.
    mainland=g.union_all(land).intersection(g.box(-960,320,560,2020))
    cells=[g.box(x,y,x+96,y+96) for x in range(-960,560,96) for y in range(320,2020,96)]
    coast=g.STRtree(list(g.get_parts(g.intersection(mainland,cells))))
    obstacles=[port_bounds(h)[0] for h in docks]
    obstacles.extend(g.Point(p['x'],p['y']).buffer(5.5) for p in provinces.values() if not p.get('water'))
    # Existing Japanese boats use the same 96 vertices plus one timing pair.
    old=np.frombuffer((BASE/'fishing_routes.bin').read_bytes()[40:],'<f4').reshape(-1,COUNT+1,2)
    obstacles.extend(g.LinearRing(row[:COUNT]).buffer(1.6) for row in old
                     if row[0,0]<600 and row[0,1]<2070)
    quays=g.STRtree(obstacles)
    grounds=zone.buffer(-3).difference(mainland.buffer(7.2))
    grounds=grounds.difference(g.union_all(g.buffer(obstacles,5.1)))
    sites={h['province']:[] for h in docks}
    tracks=defaultdict(bytearray)
    routes=[]
    for slot in range(3):
        for h in docks:
            pid=h['province']
            route=_sailing(h,slot,zone,coast,quays,routes)
            if not route: route=_inlet_loop(h,slot,grounds,coast,quays,routes)
            if not route: continue
            spot,packet=route
            sites[pid].append([*spot,provinces[pid]['sea_id']])
            tracks[pid].extend(packet)
    assert all(r.is_simple for r in routes)
    if missing:=[p for p,rows in sites.items() if not rows]:
        raise ValueError(f"Missing Korean fishing routes: {missing}")
    return dict(fishing_sites=sites,fishing_tracks={p:base64.b64encode(t).decode() for p,t in tracks.items()})

def dock_route(h):
    axis=np.array([-math.sin(h['angle']),math.cos(h['angle'])])
    buoy=np.asarray(h['point'])+axis*h['scale']*3.8
    return [*h['connector'],h['point'],np.round(buoy,6).tolist()]

def sea_passages(harbors,pairs,land):
    docks={h['province']:dock_route(h) for h in harbors}
    tsushima=next(h for h in json.loads((BASE/'harbors.json').read_bytes())['harbors'] if h['province']==NORTH)
    original=json.loads((BASE/'roads.json').read_bytes())['edges']
    ramp=next(e['points'] for e in original if e['from']==NORTH and e['to']=='port:'+NORTH)
    assert ramp[-1]==tsushima['connector'][0]
    docks[NORTH]=ramp[:-1]+dock_route(tsushima)
    # North and south Tsushima were previously separated by a sea zone.
    # Reuse the Sasebo landing and never teleport an army between the ports.
    pier=next(e['points'] for e in original if e['from']==SOUTH and e['to']=='landing:'+SOUTH)
    outer=nearest_points(g.Point(pier[-1]),land.buffer(.96).boundary)[1]
    docks[SOUTH]=pier+[list(outer.coords[0])]
    guard=land.buffer(.19,quad_segs=3)
    g.prepare(guard)
    candidates=g.get_coordinates(land.buffer(.92,quad_segs=3).simplify(.5))
    result={}
    for a,b in pairs:
        left,right=docks[a],docks[b]
        start,end=np.asarray(left[-1]),np.asarray(right[-1])
        voyage=_route(start,end,candidates,guard,True)
        path=left+np.round(voyage.coords,6).tolist()[1:-1]+right[::-1]
        if not g.LineString(path).is_simple:raise ValueError(f"Loop in crossing {a} to {b}")
        result[a+'|'+b]=path
    return result

def bridges(strips,channels):
    result=[]
    for pid,pieces in strips.items():
        for i,strip in enumerate(pieces):
            line=g.LineString([v[:2] for v in strip])
            for river,wet in channels:
                if not wet.intersects(line):continue
                for span in g.get_parts(line.intersection(wet)):
                    if span.length<.025:continue
                    a,b=sorted(line.project(g.Point(span.coords[i])) for i in [0,-1])
                    deck=substring(line,max(0,a-.39),min(line.length,b+.39))
                    x,y=deck.coords[0];u,v=deck.coords[-1]
                    center=list(line.interpolate((a+b)*.5).coords[0])
                    result.append(dict(province=pid,point=center,angle=math.atan2(v-y,u-x),
                        deck_paths=[np.round(deck.coords,6).tolist()],width_map_units=.54,footprint_padding=.18,
                        bank_span=b-a,deck_length=deck.length,road_ids=[pid+':'+str(i)],river_ids=[river],
                        crossings=[center],authored_development=0,lane_kind='intercity',id=f'kr_bridge:{len(result):04}'))
    return result

def build(region,provinces,shapes,data,frontier):
    districts={};towns={};strips=defaultdict(list)
    for pid,p in provinces.items():
        town=towns[pid]=np.array([p['x'],p['y']])
        districts[pid]=next(d for d in g.get_parts(shapes[pid]) if d.contains(g.Point(town)))
    land=g.union_all(list(shapes.values()))
    g.prepare(land)
    rivers=json.loads((region/'rivers.json').read_bytes())['rivers']
    channels=[(r['id'],g.LineString(r['points']).buffer(r['width_map_units']*.53,quad_segs=3)) for r in rivers]
    wet=g.union_all([c for _,c in channels])
    g.prepare(wet)
    docks=ports(provinces,districts,land,frontier,g.STRtree([c for _,c in channels]))
    print(len(docks),'fitted harbors',flush=True)
    for h in docks:
        pid=h['province']
        strips[pid].append(_strip(h['connector']))
        provinces[pid]['sea_id']='JPN-000637' if h['point'][0]>=0 else 'JPN-000695'
    overseas=[tuple(sorted(link)) for link in data['ferries']]
    crossings={tuple(sorted((p,q))) for p,row in provinces.items() for q in row['neighbors']
               if q in provinces and tuple(sorted((p,q))) not in overseas}
    from korea_network import check
    selected=set(check(region))
    if not selected <= crossings:raise ValueError("Non-geographic Korean road")
    links={pid:set() for pid in provinces}
    for a,b in selected:
        links[a].add(b)
        links[b].add(a)
    # Keep border adjacency intact for politics, visibility and sea access.
    # A march already under way in an old save needs a two-leg display path.
    data['retired_roads']={}
    for a,b in sorted(crossings-selected):
        via=links[a]&links[b]
        if not via:raise ValueError(f"No two-leg bypass: {a} to {b}")
        data['retired_roads'][a+'|'+b]=min(via)
    for a,b in overseas:
        if a in links:links[a].add(b)
        if b in links:links[b].add(a)
    for pid,row in provinces.items():row['travel_neighbors']=sorted(links[pid])
    grid=heightfield(region)
    paths={}
    for i,(a,b) in enumerate(sorted(selected)):
        area=districts[a].union(districts[b])
        if area.geom_type!='Polygon':raise ValueError('Island crossing: '+str((a,b)))
        line=trail(towns[a],towns[b],area,grid,wet)
        paths[a+'|'+b]=partition(line,a,b,districts,strips)
        if i%100==99: print(i+1,'dry connections',flush=True)
    # Retain every original settlement and the Tsushima road landing.
    all_land=strait_coast(land)
    paths.update(sea_passages(docks,overseas,all_land))
    print(len(paths),'march routes',flush=True)
    data.update(road_paths=dict(strips),march_routes=paths,harbors=docks,
                road_mesh=_bake_mesh(region,strips,districts),bridges=bridges(strips,channels))
    data.update(fishing(docks,all_land,provinces))
    print(len(data['bridges']),'bridge spans,',sum(map(len,data['fishing_sites'].values())),'boat tracks',flush=True)
    return grid,wet

def strait_coast(land):
    original=json.loads((BASE/'polygons.json').read_bytes())['polygons']
    japan=json.loads((BASE/'map.json').read_bytes())['provinces']
    local=[g.Polygon(r).buffer(0) for pid,rings in original.items() if not japan[pid]['water']
           and japan[pid]['x']<600 and japan[pid]['y']<2070 for r in rings if len(r)>2]
    return land.union(g.union_all(local).buffer(.005).buffer(-.005))
