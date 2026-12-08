"""Offline water-only connector tree. No virtual ocean jumps or land carving."""
import heapq,json,math
from tools.australia_testing import geometry_tools,parts
P,box,U=geometry_tools()
from shapely.geometry import LineString,Point
from shapely.ops import nearest_points
from shapely.strtree import STRtree


def components(links,names):
    todo=set(names);result=[]
    while todo:
        q=[todo.pop()];group=set(q)
        while q:
            for n in links[q.pop()]:
                if n in todo:todo.remove(n);group.add(n);q.append(n)
        result.append(group)
    return sorted(result,key=lambda c:sorted(c))


def route_water(a,b,water,mask,step):
    """Prefer straight shortest water paths; route around land when necessary."""
    line=LineString([a,b])
    if water.covers(line):return [a,b]
    import shapely
    shapely.prepare(water)
    import numpy as np
    height,width=mask.shape
    def cell(point):
        x,y=round(point[0]/step),round(point[1]/step)
        choices=[]
        for radius in range(9):
            for yy in range(max(0,y-radius),min(height,y+radius+1)):
                for xx in range(max(0,x-radius),min(width,x+radius+1)):
                    xy=(xx*step,yy*step)
                    if mask[yy,xx] and water.covers(LineString([point,xy])):choices.append((math.dist(point,xy),(xx,yy)))
            if choices:return min(choices)[1]
        raise ValueError('No water grid access near '+str(point))
    start,end=cell(a),cell(b);queue=[(math.dist(start,end),0,start)];cost={start:0};parent={}
    while queue:
        _,g,p=heapq.heappop(queue)
        if g!=cost[p]:continue
        if p==end:break
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            q=(p[0]+dx,p[1]+dy)
            if not (0<=q[0]<width and 0<=q[1]<height and mask[q[1],q[0]]):continue
            if dx and dy and not(mask[p[1],q[0]] and mask[q[1],p[0]]):continue
            if not water.covers(LineString([(p[0]*step,p[1]*step),(q[0]*step,q[1]*step)])):continue
            distance=g+math.hypot(dx,dy)
            if distance<cost.get(q,math.inf):cost[q]=distance;parent[q]=p;heapq.heappush(queue,(distance+math.dist(q,end),distance,q))
    else:raise ValueError('Water grid components cannot connect')
    path=[end]
    while path[-1]!=start:path.append(parent[path[-1]])
    points=[a,*[(x*step,y*step) for x,y in reversed(path)],b]
    # Greedy line-of-sight removes grid stair steps without crossing land.
    smooth=[a];i=0
    while i<len(points)-1:
        j=len(points)-1
        while j>i+1 and not water.covers(LineString([points[i],points[j]])):j-=1
        if not water.covers(LineString([points[i],points[j]])):raise ValueError('Grid route crosses source land')
        smooth.append(points[j]);i=j
    return smooth


def connect(d):
    from PIL import Image,ImageDraw
    import numpy as np
    from tools.compact_water_v160 import encode_compact
    sea={n for n,r in d.rows.items() if r[1]=='Sea Zone'}
    ocean={n for n,r in d.rows.items() if r[1]=='Ocean'}
    links={n:set(filter(None,r[5].split(';'))) for n,r in d.rows.items()}
    groups=components(links,sea)
    shapes={n:U([P(r).buffer(0) for r in d.geometry['polygons'][n]]) for n in sea|ocean}
    oceans=U([shapes[n] for n in sorted(ocean)]);water=U(list(shapes.values()))
    safe=water.buffer(-.05)
    step=2 if d.map_id.startswith('world') else 3
    mask=Image.new('L',(math.ceil(d.width/step)+1,math.ceil(d.height/step)+1),255);draw=ImageDraw.Draw(mask)
    for n,r in d.rows.items():
        if r[1] not in ('Sea Zone','Ocean'):
            for ring in d.geometry['polygons'][n]:draw.polygon([(x/step,y/step) for x,y in ring],fill=0)
    # Exact segment predicates below provide the coast guard; an additional
    # raster dilation would close real narrow straits on regional maps.
    mask=np.asarray(mask)>0
    group_shapes=[U([shapes[n] for n in sorted(g)]) for g in groups]
    # Keep landlocked basins (for example the Caspian) separate from the ocean.
    # Their islands connect to their own shores, not through an invented canal.
    basins=parts(safe);basin_tree=STRtree(basins);basin_ids=[]
    for s in group_shapes:
        point=s.representative_point()
        hits=[int(i) for i in basin_tree.query(point) if basins[int(i)].covers(point)]
        if not hits:raise ValueError('Coastal group outside authoritative water')
        basin_ids.append(max(hits,key=lambda i:basins[i].area))
    edges=[]
    for i,a in enumerate(group_shapes):
        for j in range(i):
            if basin_ids[i]!=basin_ids[j]:continue
            p,q=nearest_points(a,group_shapes[j]);edges.append((p.distance(q),j,i,tuple(q.coords[0]),tuple(p.coords[0])))
    parent=list(range(len(groups)))
    def root(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    from pathlib import Path
    cache=Path(__file__).resolve().parents[1]/'validation_current/world_v168_candidates'/d.map_id/'routes_checkpoint.json'
    cached=json.loads(cache.read_text(encoding='utf-8')) if cache.exists() else None
    corridors=[];routes=[];radius=1.5 if d.map_id.startswith('world') else 2.5
    for distance,i,j,a,b in ([] if cached else sorted(edges)):
        if root(i)==root(j):continue
        # Start inside each coastal cell, including zero-distance coastal tips.
        def endpoint(point,group):
            # A tiny inlet can have no access to the conservative routing grid.
            # Start deeper inside the same coastal group, never on source land.
            interior=group.intersection(safe).buffer(-2*step)
            if interior.is_empty:interior=group.intersection(safe).buffer(-.2)
            return tuple(nearest_points(Point(point),interior)[1].coords[0])
        a=endpoint(a,group_shapes[i]);b=endpoint(b,group_shapes[j])
        try:coords=route_water(a,b,safe,mask,step)
        except ValueError:
            fine_step=step/4
            fine=Image.new('L',(math.ceil(d.width/fine_step)+1,math.ceil(d.height/fine_step)+1),255);pen=ImageDraw.Draw(fine)
            for n,r in d.rows.items():
                if r[1] not in ('Sea Zone','Ocean'):
                    for ring in d.geometry['polygons'][n]:pen.polygon([(x/fine_step,y/fine_step) for x,y in ring],fill=0)
            coords=route_water(a,b,safe,np.asarray(fine)>0,fine_step)
        corridor=LineString(coords).buffer(radius,quad_segs=4).intersection(oceans)
        if corridor.is_empty and group_shapes[i].boundary.intersection(group_shapes[j].boundary).length>.001:
            parent[root(i)]=root(j);continue
        assert not corridor.is_empty,(d.map_id,a,b)
        corridors.append(corridor);parent[root(i)]=root(j)
        routes.append(dict(from_group=sorted(groups[i]),to_group=sorted(groups[j]),nearest_distance=distance,path=coords))
        print(d.map_id,'water route',len(routes),'of',len(groups)-len(set(basin_ids)),flush=True)
    if cached:
        combined=U([P(r).buffer(0) for r in cached['polygons']]);routes=cached['routes']
    else:
        combined=U(corridors) if corridors else P()
        cache.write_text(json.dumps(dict(polygons=encode_compact(combined),routes=routes)),encoding='utf-8')
    # Clipping around coastal cells can leave tiny dead-end inlet fragments.
    # A useful ocean segment must meet two coastal cells,not just graze one.
    coastal_names=sorted(sea);coastal_tree=STRtree([shapes[n] for n in coastal_names]);kept=[]
    for s in parts(combined):
        if s.area<.01:continue
        contacts=0
        for index in coastal_tree.query(s.buffer(.00001)):
            q=shapes[coastal_names[int(index)]]
            if s.distance(q)<=.00001 and s.boundary.intersection(q.boundary.buffer(.00001,cap_style=2)).length>.001:contacts+=1
        if contacts>=2:kept.append(s)
    combined=U(kept) if kept else P()
    # A water-only corridor can cross existing sea cells; each remaining ocean
    # fragment becomes its own connected connector location, never a multipolygon.
    additions={}
    for i,s in enumerate(sorted(parts(combined),key=lambda s:(s.centroid.y,s.centroid.x)),1):
        if s.area<1e-8:continue
        n=f'Connector168 {d.map_id}-{i:03d}';point=s.representative_point()
        d.rows[n]=[n,'Sea Zone',str(point.x),str(point.y),'Neutral','','none','Ocean','None','{}','{"tag":"Neutral","since_day":1}','{}',json.dumps(dict(water_kind='island_connector',source='v168 nearest coastal network tree'))]
        d.geometry['polygons'][n]=encode_compact(s);shapes[n]=s;links[n]=set();additions[n]=s
    removed=[]
    for n in sorted(ocean):
        revised=shapes[n].difference(combined)
        if revised.is_empty:removed.append(n);del d.rows[n],d.geometry['polygons'][n],links[n],shapes[n];continue
        d.geometry['polygons'][n]=encode_compact(revised);shapes[n]=revised
        if not revised.covers(Point(*map(float,d.rows[n][2:4]))):
            point=revised.representative_point();d.rows[n][2:4]=[str(point.x),str(point.y)]
    names=sorted(shapes);tree=STRtree([shapes[n] for n in names])
    # Rebuild water links from positive physical contact, including connector
    # junctions; retain existing land/coast links and every land/land edge.
    for n in names:
        links[n]={q for q in links[n] if q in d.rows and (d.rows[q][1] not in ('Sea Zone','Ocean') or (n in sea and q in sea))}
    for n in removed:
        for values in links.values():values.discard(n)
    contact_buffers={}
    for i,n in enumerate(names):
        for index in tree.query(shapes[n].buffer(.00001)):
            j=int(index)
            if j<=i:continue
            q=names[j]
            # Existing encoded fill cuts can differ by sub-micropixels. The
            # tolerance is200x smaller than the existing .002water fill guard.
            shared=0
            if shapes[n].distance(shapes[q])<=.00001:
                if q not in contact_buffers:contact_buffers[q]=shapes[q].boundary.buffer(.00001,cap_style=2)
                shared=shapes[n].boundary.intersection(contact_buffers[q]).length
            if shared>.001:links[n].add(q);links[q].add(n)
        if i%100==0:print(d.map_id,'water contacts',i,'/',len(names),flush=True)
    for n,row in d.rows.items():row[5]=';'.join(sorted(links[n]))
    sea_after=sea|set(additions)
    groups_after=components(links,sea_after)
    allowed={n for n,r in d.rows.items() if r[1]!='Ocean' and not json.loads(r[12]).get('impassable')}
    reachable=components(links,allowed)
    land_groups=[c for c in reachable if any(d.rows[n][1] not in ('Sea Zone','Ocean') for n in c)]
    if len(groups_after)!=len(set(basin_ids)) or len(land_groups)!=1:raise ValueError(f'{d.map_id}: disconnected seas/land {len(groups_after)}/{len(land_groups)};physical basins {len(set(basin_ids))}')
    # New routes inherit initial charting from a touching previously known sea.
    catalog=d.catalogs['regions.json']['maps'][d.map_id]
    for values in catalog.get('initial_known_water',{}).values():
        known=set(values);known.difference_update(removed)
        known.update(n for n in additions if links[n]&known)
        values[:]=sorted(known)
    for region in catalog['regions'].values():region['provinces']=[n for n in region['provinces'] if n not in removed]
    return dict(sea_components_before=len(groups),sea_components_after=len(groups_after),physical_basins=len(set(basin_ids)),passable_land_components=len(land_groups),connectors=len(additions),routes=routes,removed_oceans=removed,connector_names=sorted(additions),corridor_radius=radius)
