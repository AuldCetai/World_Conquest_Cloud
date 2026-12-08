"""Regenerate the maintained testing map from World1401, with explicit density rules.

Offline authoring only: requires Shapely. Runtime never generates provinces.
Province provenance makes regeneration deterministic; do not regenerate a live save.
"""
import copy,hashlib,heapq,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def build():
    policy=json.loads((ROOT/'data/scenarios/world_1400_density.json').read_text())
    if policy.get('manual_baseline'):
        from tools.promote_manual_world import promote
        return promote()
    try:import shapely
    except ImportError:
        sys.path.append(str(ROOT.parent/'research_v104/vendor'));import shapely
    from shapely.geometry import Polygon,GeometryCollection,Point,box
    from shapely.ops import unary_union
    from core.map_data import read_map_records,read_location_properties
    source=ROOT/'maps/world_1401_1350/wc_world_map.txt'
    geo=source.with_name('province_polygons.json')
    width,height,records=read_map_records(source);props=read_location_properties(source)
    rows={v[0]:v for line in source.read_text().splitlines() if '|' in line
          for v in [[s.strip() for s in line.split('|')]]}
    polygons=json.loads(geo.read_text())['polygons']
    regions=json.loads((ROOT/'data/scenarios/regions.json').read_text())
    config=copy.deepcopy(regions['maps']['world_1401_1350'])
    assignment={p:k for k,r in config['regions'].items() for p in r['provinces']}
    rules=json.loads((ROOT/'data/scenarios/world_1400_density.json').read_text())
    countries=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text())
    capitals={c.get('capital_provinces',{}).get('world_1401_1350') for c in countries['countries']}
    extra=None
    if rules.get('restore_australia'):
        from tools.australia_testing import supplement
        extra=supplement();rows.update(copy.deepcopy(extra['rows']));polygons.update(extra['polygons'])
        config['regions']['Australia']=dict(name='Australia',color='#ac8e62',provinces=[])
        config['initial_visibility']['Australia']=[]
        for p,row in extra['rows'].items():
            props[p]=json.loads(row[12]);assignment[p]='Australia'
            records.append((p,row[1],int(row[2]),int(row[3]),row[4],tuple(filter(None,row[5].split(';')))))
    land={r[0] for r in records if r[1] not in ('Sea Zone','Ocean')}
    def parts(shape):
        if shape.is_empty:return []
        if shape.geom_type=='Polygon':return [shape]
        return [p for child in getattr(shape,'geoms',()) for p in parts(child)]
    shapes={p:GeometryCollection([Polygon(r).buffer(0) for r in polygons[p] if len(r)>=3]) for p in land}
    area_before=sum(s.area for s in shapes.values());origins={p:[p] for p in rows}
    links={r[0]:set(r[5]) for r in records};redirect={p:p for p in rows};merges=[]
    # Merge only adjacent low-density districts with the same owner and region.
    # Capitals, impassable land and uninhabited corridors are never merged/split.
    def is_sparse(p):
        x,y=map(float,rows[p][2:4]);lon=x/width*360-180;lat=90-y/height*180
        return assignment[p] in rules['sparse_regions'] or any(a<=lon<=c and b<=lat<=d for a,b,c,d in rules['sparse_bounds'])
    sparse={p for p in land if is_sparse(p) and p not in capitals and (not extra or p not in extra['rows']) and not any(props[p].get(k) for k in ('impassable','uninhabited'))}
    limit=int(len(sparse)*rules['merge_fraction'])
    used=set()
    for a in sorted(sparse,key=lambda p:(shapes[p].area,p)):
        if len(merges)>=limit:break
        if a in used or a not in rows:continue
        candidates=[b for b in links[a]&sparse if b in rows and b not in used and b!=a and rows[a][4]==rows[b][4] and assignment[a]==assignment[b]]
        for b in sorted(candidates):
            sa=unary_union(parts(shapes[a]));sb=unary_union(parts(shapes[b]))
            if sa.boundary.intersection(sb.boundary).length<1e-6:continue
            merged=sa.union(sb)
            if any(p.interiors for p in parts(merged)):continue
            shapes[a]=merged;del shapes[b];del rows[b]
            origins[a]+=origins.pop(b);redirect[b]=a;used.update((a,b));merges.append([a,b]);break
    children={p:[p] for p in shapes}
    def weight(p):
        if is_sparse(p):return 0.
        return rules['region_weights'].get(assignment[p],rules['default_weight'])*max(1.,shapes[p].area)**.35
    eligible=[p for p in shapes if not any(props[p].get(k) for k in ('impassable','uninhabited')) and weight(p)>0]
    weights={p:weight(p) for p in eligible}
    heap=[(1/weights[p],p) for p in eligible];heapq.heapify(heap);serial=0
    def clip(shape,rect):return GeometryCollection([piece for p in parts(shape) for piece in parts(p.intersection(rect))])
    while len(shapes)<rules['land_count']:
        _,parent=heapq.heappop(heap);name=max(children[parent],key=lambda n:shapes[n].area)
        shape=shapes[name];a,b,c,d=shape.bounds
        if c-a>=d-b:
            mid=(a+c)/2;left=clip(shape,box(a-1,b-1,mid,d+1));right=clip(shape,box(mid,b-1,c+1,d+1))
        else:
            mid=(b+d)/2;left=clip(shape,box(a-1,b-1,c+1,mid));right=clip(shape,box(a-1,mid,c+1,d+1))
        assert min(left.area,right.area)>0
        # Preserve capital/source point in the original ID when possible.
        if right.covers(Point(float(rows[name][2]),float(rows[name][3]))):left,right=right,left
        serial+=1;new=f'World1400 District {serial:04d}'
        shapes[name]=left;shapes[new]=right;rows[new]=list(rows[parent]);rows[new][0]=new
        origins[new]=list(origins[parent]);children[parent].append(new)
        heapq.heappush(heap,(len(children[parent])/weights[parent],parent))
    adjacency={p:set() for p in rows}
    boundaries={p:unary_union([r.boundary for r in parts(s)]) for p,s in shapes.items()}
    for parent,names in children.items():
        for i,a in enumerate(names):
            for b in names[i+1:]:
                if boundaries[a].intersection(boundaries[b]).length>1e-8:adjacency[a].add(b);adjacency[b].add(a)
    for record in records:
        for original_b in record[5]:
            if record[0]>=original_b:continue
            a,b=redirect[record[0]],redirect[original_b]
            if a==b:continue
            aa,bb=children.get(a,[a]),children.get(b,[b])
            if a in shapes and b in shapes:
                candidates=[(shapes[x].distance(shapes[y]),x,y) for x in aa for y in bb]
                pairs=[(x,y) for distance,x,y in candidates if distance<1e-7]
                if not pairs:_,x,y=min(candidates);pairs=[(x,y)]
            else:pairs=[(aa[0],bb[0])]
            for x,y in pairs:adjacency[x].add(y);adjacency[y].add(x)
    for p,shape in shapes.items():
        pieces=parts(shape);assert all(not r.interiors for r in pieces)
        polygons[p]=[[list(xy) for xy in r.exterior.coords[:-1]] for r in pieces]
        if not shape.covers(Point(float(rows[p][2]),float(rows[p][3]))):
            center=shape.representative_point();rows[p][2:4]=[str(round(center.x)),str(round(center.y))]
    polygons={p:polygons[p] for p in rows}
    for p,row in rows.items():row[5]=';'.join(sorted(adjacency[p]))
    restoration=None
    if extra:
        from tools.australia_testing import integrate_water
        restoration=integrate_water(rows,polygons,extra,origins,config)
    boundary_report=None
    if rules.get('naturalize_boundaries'):
        from tools.naturalize_boundaries import naturalize
        polygons,boundary_report=naturalize(polygons,{p:(float(r[2]),float(r[3]),r[1]) for p,r in rows.items()},land_focus=bool(rules.get('land_boundary_pass')))
    target=ROOT/'maps/world_1400';target.mkdir(exist_ok=True)
    (target/'wc_world_map.txt').write_text(f'; v149 testing map: derived from World1401, optional sparse Australia\n[map]\nwidth = {width}\nheight = {height}\n[territories]\n'+'\n'.join(' | '.join(rows[p]) for p in sorted(rows))+'\n')
    (target/'province_polygons.json').write_text(json.dumps(dict(width=width,height=height,method='World1401 inherited coast, weighted subdivisions and sparse-region merges',polygons=polygons)))
    for r in config['regions'].values():r['provinces']=[]
    for p in shapes:config['regions'][assignment[origins[p][0]]]['provinces'].append(p)
    regions['maps']['world_1400']=config
    (ROOT/'data/scenarios/regions.json').write_text(json.dumps(regions,indent=2))
    path=ROOT/'data/scenarios/historical_demographics_1400.json';profiles=json.loads(path.read_text())
    base=dict(profiles['maps']['world_1401_1350'])
    if extra:base.update(extra['profiles'])
    profiles['maps']['world_1400']={p:copy.deepcopy(base[origins[p][0]]) for p in shapes}
    path.write_text(json.dumps(profiles,indent=2))
    for country in countries['countries']:
        country['capital_provinces']['world_1400']=country['capital_provinces'].get('world_1401_1350')
        country['capital_province']=country['capital_provinces'].get('world_1401_1350') or country['capital_province']
    (ROOT/'data/countries/wc_country_tags_1400.json').write_text(json.dumps(countries,indent=2))
    area_after=sum(s.area for s in shapes.values());assert abs(area_before-area_after)<max(1e-6,area_before*1e-8)
    report=dict(schema=1,source_sha256=hashlib.sha256(source.read_bytes()+geo.read_bytes()).hexdigest(),land=len(shapes),water=len(rows)-len(shapes),merged=merges,origins=origins,area_before=area_before,area_after=area_after,restoration=restoration,boundary_naturalization=boundary_report,
                notes='Density weights are approximate gameplay choices, not census data. Optional eight-province Australia uses the retained exclusion coastline; World1401 stays untouched. Merge profiles inherit the retained source district.')
    (target/'provenance.json').write_text(json.dumps(report,indent=2))
    read_map_records(target/'wc_world_map.txt')
    registry_path=ROOT/'data/content/wc_map_registry.json';registry=json.loads(registry_path.read_text())
    entry=next(v for v in registry['maps'] if v['id']=='world_1400')
    entry.update(province_count=len(rows),land_province_count=len(shapes),ocean_location_count=sum(r[1]=='Ocean' for r in rows.values()),
                 background_file='assets/backgrounds/world_1400_testing_background.png' if extra else 'assets/backgrounds/world_1401_1350_background.png',maintained=True,testing=True)
    registry_path.write_text(json.dumps(registry,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ('origins','merged')},indent=2));print('merged',len(merges),flush=True)
    return report

if __name__=='__main__':build()
