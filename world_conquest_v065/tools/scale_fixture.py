"""Disposable World1401 subdivision fixture. Never edits the playable map."""
import json,sys,hashlib,shutil,heapq
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
FOLDER=ROOT.parent/'scale_fixture147'

def build():
    try:import shapely
    except ImportError:
        sys.path.append(str(ROOT.parent/'research_v104/vendor'))
        import shapely
    from shapely.geometry import Polygon,box,GeometryCollection
    from shapely.ops import unary_union
    from core.map_data import read_map_records,read_location_properties
    source=ROOT/'maps/world_1401_1350/wc_world_map.txt';geo=source.with_name('province_polygons.json')
    digest=hashlib.sha256(source.read_bytes()+geo.read_bytes()).hexdigest()
    manifest=FOLDER/'manifest.json'
    if manifest.exists() and json.loads(manifest.read_text()).get('source_sha256')==digest and json.loads(manifest.read_text()).get('generator_revision')==2:
        try:read_map_records(FOLDER/'maps/world_1401_1350/wc_world_map.txt');return FOLDER
        except ValueError:pass
    FOLDER.mkdir(exist_ok=True);target=FOLDER/'maps/world_1401_1350';target.mkdir(parents=True,exist_ok=True)
    w,h,records=read_map_records(source);props=read_location_properties(source)
    polygons=json.loads(geo.read_text())['polygons'];rows={}
    for line in source.read_text().splitlines():
        if '|' in line:
            parts=[v.strip() for v in line.split('|')];rows[parts[0]]=parts
    land=[r[0] for r in records if r[1] not in ('Sea Zone','Ocean')]
    shapes={name:GeometryCollection([Polygon(r).buffer(0) for r in polygons[name]]) for name in land}
    area_before=sum(s.area for s in shapes.values())
    origins={r[0]:r[0] for r in records};children={name:[name] for name in land}
    eligible=[name for name in land if not props.get(name,{}).get('impassable') and not props.get(name,{}).get('uninhabited')]
    heap=[(1,-shapes[n].area,n) for n in eligible];heapq.heapify(heap);serial=0
    def parts(shape):
        if shape.is_empty:return []
        if shape.geom_type=='Polygon':return [shape]
        return [p for child in getattr(shape,'geoms',()) for p in parts(child)]
    def clip(shape,rectangle):
        return GeometryCollection([piece for p in parts(shape) for piece in parts(p.intersection(rectangle))])
    while len(shapes)<4000:
        count,_,root=heapq.heappop(heap)
        name=max(children[root],key=lambda n:shapes[n].area);shape=shapes[name]
        a,b,c,d=shape.bounds
        if c-a>=d-b:
            mid=(a+c)/2;left=clip(shape,box(a-1,b-1,mid,d+1));right=clip(shape,box(mid,b-1,c+1,d+1))
        else:
            mid=(b+d)/2;left=clip(shape,box(a-1,b-1,c+1,mid));right=clip(shape,box(a-1,mid,c+1,d+1))
        assert left.area>0 and right.area>0
        assert abs(left.area+right.area-shape.area)<=max(1e-7,shape.area*1e-7)
        serial+=1;new=f'TEST147-{serial:05d}'
        shapes[name]=left;shapes[new]=right;origins[new]=root;children[root].append(new)
        rows[new]=list(rows[root]);rows[new][0]=new
        heapq.heappush(heap,(count+1,-sum(shapes[x].area for x in children[root]),root))
    adjacency={r[0]:set() for r in records};adjacency.update({n:set() for n in shapes})
    boundaries={n:unary_union([p.boundary for p in parts(shape)]) for n,shape in shapes.items()}
    for root,names in children.items():
        for i,a in enumerate(names):
            for b in names[i+1:]:
                if boundaries[a].intersection(boundaries[b]).length>1e-8:adjacency[a].add(b);adjacency[b].add(a)
    # Preserve existing geographic connections, assigning each to touching child
    # pairs, or the nearest pair for existing straits/non-touching connections.
    for record in records:
        a=record[0]
        for b in record[5]:
            if a>=b:continue
            aa=children.get(a,[a]);bb=children.get(b,[b]);pairs=[]
            if a in shapes and b in shapes:
                candidates=[(shapes[x].distance(shapes[y]),x,y) for x in aa for y in bb]
                pairs=[(x,y) for dist,x,y in candidates if dist<1e-7]
                if not pairs:_,x,y=min(candidates);pairs=[(x,y)]
            else:pairs=[(aa[0],bb[0])]
            for x,y in pairs:adjacency[x].add(y);adjacency[y].add(x)
    for name,shape in shapes.items():
        pieces=parts(shape);assert all(not p.interiors for p in pieces),'Hole cannot be represented'
        polygons[name]=[list(map(list,p.exterior.coords))[:-1] for p in pieces]
        if name in land and len(children[name])==1:continue
        center=shape.representative_point();rows[name][2:4]=[str(round(center.x)),str(round(center.y))]
    for name,row in rows.items():row[5]=';'.join(sorted(adjacency[name]))
    (target/'wc_world_map.txt').write_text('[map]\nwidth = '+str(w)+'\nheight = '+str(h)+'\n[territories]\n'+'\n'.join(' | '.join(rows[n]) for n in sorted(rows))+'\n')
    (target/'province_polygons.json').write_text(json.dumps(dict(polygons=polygons)))
    shutil.copytree(ROOT/'data',FOLDER/'data',dirs_exist_ok=True)
    path=FOLDER/'data/scenarios/regions.json';regions=json.loads(path.read_text())
    for region in regions['maps']['world_1401_1350']['regions'].values():
        region['provinces']=[child for n in region['provinces'] for child in children.get(n,[n])]
    path.write_text(json.dumps(regions))
    area_after=sum(s.area for s in shapes.values());assert abs(area_before-area_after)<max(1e-6,area_before*1e-8)
    (FOLDER/'origins.json').write_text(json.dumps(origins))
    manifest.write_text(json.dumps(dict(generator_revision=2,source_sha256=digest,land=4000,water=len(records)-len(land),total=len(rows),base_land=len(land),
        area_before=area_before,area_after=area_after,method='Round-robin land subdivision, longest-bounds straight cuts; unchanged coast/background/water; source owner/good/environment/title inheritance; geographic edges redistributed; country and starting-army counts held fixed.'),indent=2))
    read_map_records(target/'wc_world_map.txt')
    print(manifest.read_text(),flush=True);return FOLDER

def inject(env):
    folder=build()
    profiles=folder/'data/scenarios/historical_demographics_1400.json'
    data=json.loads(profiles.read_text());origin=json.loads((folder/'origins.json').read_text())
    records=data['maps']['world_1401_1350']
    for child,parent in origin.items():
        if child not in records and parent in records:records[child]=records[parent]
    profiles.write_text(json.dumps(data))
    env['MAP_FILE']=folder/'maps/world_1401_1350/wc_world_map.txt';env['DATA_DIR']=folder/'data'
    env['TERRITORIES'],env['CONNECTIONS'],env['MAP_OWNERS']=env['load_world_map']()
    env['NEIGHBORS']=env['build_adjacency'](env['TERRITORIES'],env['CONNECTIONS'])
    env['refresh_game_state_bindings']()

if __name__=='__main__':build()
