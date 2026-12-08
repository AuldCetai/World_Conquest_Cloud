"""Build narrow, connected water routes between every coastal sea component."""
import argparse
import heapq
import json
import sys
from pathlib import Path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--vendor',type=Path,required=True)
    parser.add_argument('--map',choices=('world_1401_1350','japan_1400'))
    args=parser.parse_args();sys.path.insert(0,str(args.vendor.resolve()))
    from shapely.geometry import Polygon,LineString
    from shapely.ops import unary_union,nearest_points
    from shapely.strtree import STRtree
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from core.map_data import read_map_records,read_location_properties
    from tools.build_water_locations import fill_parts,polygon_parts
    regions=json.loads((root/'data/scenarios/regions.json').read_text())
    manifest=json.loads((root/'data/scenarios/coastal_seas.json').read_text())
    registry=json.loads((root/'data/content/wc_map_registry.json').read_text())
    report={}
    for scenario in ('world_1401_1350','japan_1400'):
        if args.map and args.map!=scenario:continue
        folder=root/'maps'/scenario;path=folder/'wc_world_map.txt'
        width,height,rows=read_map_records(path);data=json.loads((folder/'province_polygons.json').read_text())
        blocked={p for p,v in read_location_properties(path).items() if v.get('impassable')}
        by_name={r[0]:r for r in rows};sea={r[0] for r in rows if r[1]=='Sea Zone'}
        water={p:Polygon(rings[0],rings[1:]) for p,rings in data['water_boundaries'].items()}
        # Start with existing coastal connectivity. Then multi-source Dijkstra
        # grows the connected sea component through real, adjacent water cells.
        unseen=set(water);components=[]
        while unseen:
            component={unseen.pop()};todo=list(component)
            while todo:
                for n in set(by_name[todo.pop()][5])&unseen:
                    if n in water:unseen.remove(n);component.add(n);todo.append(n)
            components.append(component)
        open_water=max(components,key=lambda part:sum(water[p].area for p in part))
        closed_seas=sea-open_water;target_seas=sea&open_water
        root_sea=max(target_seas,key=lambda p:water[p].area);connected={root_sea};routes=set();ports={}
        def flood():
            stack=list(connected)
            while stack:
                p=stack.pop()
                for n in by_name[p][5]:
                    if n in sea and n not in connected:connected.add(n);stack.append(n)
        flood();initial=len(target_seas-connected);links=0
        anchors={p:shape.representative_point() for p,shape in water.items()}
        while not target_seas<=connected:
            queue=[(0.,p) for p in connected];heapq.heapify(queue)
            distance={p:0. for p in connected};previous={};target=None
            while queue:
                cost,p=heapq.heappop(queue)
                if cost!=distance[p]:continue
                if p in target_seas-connected:target=p;break
                for n in by_name[p][5]:
                    if n not in water:continue
                    new=cost+anchors[p].distance(anchors[n])+.001
                    if new<distance.get(n,float('inf')):
                        distance[n]=new;previous[n]=p;heapq.heappush(queue,(new,n))
            if target is None:raise ValueError(f'Disconnected ocean graph: {scenario}')
            p=target;connected.add(p)
            while p in previous:
                n=previous[p]
                contact=water[p].boundary.intersection(water[n].boundary)
                if contact.is_empty:raise ValueError('Water route crosses a land gap')
                def lines(geometry):
                    if geometry.geom_type in ('LineString','LinearRing'):return [geometry]
                    return [line for child in getattr(geometry,'geoms',()) for line in lines(child)]
                segments=lines(contact)
                if not segments:raise ValueError('Point-only water contact')
                point=max(segments,key=lambda line:line.length).interpolate(.5,normalized=True)
                for name in (p,n):ports.setdefault(name,[]).append(point)
                if by_name[p][1]=='Ocean':routes.add(p)
                if by_name[n][1]=='Ocean':routes.add(n)
                p=n
            links+=1;flood()
        new_shapes={p:s for p,s in water.items() if p not in routes}
        kinds={p:by_name[p][1] for p in new_shapes};created=[]
        for number,p in enumerate(sorted(routes),1):
            shape=water[p];anchor=anchors[p]
            strips=[LineString([point,anchor]).buffer(1.5,cap_style=1) for point in ports[p]]
            corridor=unary_union(strips).intersection(shape)
            if corridor.geom_type!='Polygon':
                # Boundary rims and bridges around holes provide a water-only
                # detour when an island cuts a straight three-unit-wide strip.
                rims=shape.boundary.buffer(1.5)
                bridges=[]
                for ring in shape.interiors:
                    a,b=nearest_points(ring,shape.exterior)
                    bridges.append(LineString([a,b]).buffer(1.5))
                corridor=unary_union([corridor,rims,*bridges]).intersection(shape)
            corridor=unary_union(polygon_parts(corridor))
            if corridor.geom_type!='Polygon' or not corridor.is_valid:raise ValueError(f'Broken route polygon: {p}')
            name=f'Sea Route {scenario}-{number:04d}'
            new_shapes[name]=corridor;kinds[name]='Sea Zone';created.append(name)
            for i,part in enumerate(polygon_parts(shape.difference(corridor))):
                name=p if i==0 else f'{p}-remainder-{i}'
                new_shapes[name]=part;kinds[name]='Ocean'
        # Recompute all contact links after splitting. Never add abstract links
        # across land: shared physical boundary length is required.
        land={r[0] for r in rows if r[1] not in ('Sea Zone','Ocean')}
        neighbors={p:set(by_name[p][5])&land for p in land}
        land_shapes={p:unary_union([Polygon(r).buffer(0) for r in data['polygons'][p]]) for p in land}
        all_shapes={**land_shapes,**new_shapes};names=list(all_shapes);shapes=list(all_shapes.values());tree=STRtree(shapes)
        for p in new_shapes:neighbors[p]=set()
        for p,shape in new_shapes.items():
            for index in tree.query(shape.buffer(1.002)):
                n=names[int(index)]
                if n==p or n in blocked:continue
                other=all_shapes[n]
                adjacent=(shape.distance(other)<1.002 if n in land else
                    shape.distance(other)<1e-5 and shape.boundary.buffer(1e-5).intersection(other.boundary).length>1e-5)
                if adjacent:neighbors[p].add(n);neighbors[n].add(p)
        sea_ids={p for p,k in kinds.items() if k=='Sea Zone'};open_seas=sea_ids-closed_seas;seen={next(iter(open_seas))};stack=list(seen)
        while stack:
            for n in neighbors[stack.pop()]&sea_ids:
                if n not in seen:seen.add(n);stack.append(n)
        if seen!=open_seas:
            missing=list(sorted(open_seas-seen))
            print('Unconnected route check',len(missing),'of',len(open_seas),'first',missing[:8],flush=True)
            for p in missing[:3]:
                print(p,'nearest connected',min((new_shapes[p].distance(new_shapes[n]),n) for n in seen),flush=True)
        assert seen==open_seas,(scenario,len(open_seas-seen))
        encode=lambda ring:[[float(x),float(y)] for x,y in ring.coords[:-1]]
        data['polygons']={p:r for p,r in data['polygons'].items() if p in land};data['water_boundaries']={}
        region_config=regions['maps'][scenario]['regions']
        old_assignment={p:key for key,v in region_config.items() for p in v['provinces']}
        for v in region_config.values():v['provinces']=[p for p in v['provinces'] if p in land]
        region_config['sea_routes']=dict(name='Open sea routes',color='#315b73',provinces=[])
        fields={line.split('|')[0].strip():[v.strip() for v in line.split('|')] for line in path.read_text().splitlines() if '|' in line and not line.lstrip().startswith((';','#'))}
        output=['; v116 cleaned islands and regenerated coastal water and narrow connected sea routes','[map]',f'width = {width}',f'height = {height}','[territories]']
        for row in rows:
            if row[0] in land:
                values=fields[row[0]];values[5]=';'.join(sorted(neighbors[row[0]]));output.append(' | '.join(values))
        sea_links={};sea_regions={}
        for p,shape in new_shapes.items():
            data['polygons'][p]=[encode(part.exterior) for part in fill_parts(shape)]
            data['water_boundaries'][p]=[encode(shape.exterior),*[encode(ring) for ring in shape.interiors]]
            point=shape.representative_point();kind=kinds[p]
            region=old_assignment.get(p,'ocean') if kind=='Ocean' or p not in created else 'sea_routes'
            region_config[region]['provinces'].append(p)
            output.append(' | '.join(map(str,[p,kind,point.x,point.y,'Neutral',';'.join(sorted(neighbors[p])),'none','Ocean','None','{}','{"tag":"Neutral","since_day":1}','{}'])))
            if kind=='Sea Zone':sea_links[p]=sorted(neighbors[p]&land);sea_regions[p]=region
        data['sea_routes']=dict(width=3.,locations=created)
        data['polygons']={p:rings for p,rings in data['polygons'].items() if p in land or p in new_shapes}
        data['water_boundaries']={p:rings for p,rings in data['water_boundaries'].items() if p in new_shapes}
        path.write_text('\n'.join(output)+'\n');(folder/'province_polygons.json').write_text(json.dumps(data,separators=(',',':')))
        manifest['maps'][scenario].update(sea_count=len(sea_ids),ocean_count=sum(k=='Ocean' for k in kinds.values()),sea_links=sea_links,sea_regions=sea_regions)
        entry=next(e for e in registry['maps'] if e['id']==scenario)
        entry.update(province_count=len(land)+len(new_shapes),ocean_location_count=sum(k=='Ocean' for k in kinds.values()))
        report[scenario]=dict(initial_unconnected_sea_locations=initial,route_links=links,route_locations=len(created),all_open_seas_connected=True,enclosed_seas=len(closed_seas),water_locations=len(new_shapes))
        print(scenario,report[scenario],flush=True)
    (root/'data/scenarios/regions.json').write_text(json.dumps(regions,indent=2)+'\n')
    (root/'data/scenarios/coastal_seas.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (root/'data/content/wc_map_registry.json').write_text(json.dumps(registry,indent=2)+'\n')
    (root/'validation_current/sea_routes_v116.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':main()
