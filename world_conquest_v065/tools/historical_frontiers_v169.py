"""Offline conservative historical-envelope overlays and high-crest barriers.

Source coasts/water are immutable. Existing capitals and small jurisdictions are
protected. No runtime GIS dependency or movement rule changes are introduced.
"""
import copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.australia_testing import geometry_tools,parts
P,box,U=geometry_tools()
from shapely.geometry import Point,LineString,shape
from shapely.affinity import affine_transform
from tools.geographic_borders_v166 import project,naturalize
from tools.compact_water_v160 import encode_compact
from tools.consolidate_boundaries_v158 import contained_centre
from tools.sea_connectors_v168 import components
from core.map_editor_document import MapDocument
MAPS=('world_1400','world_1401_1350','japan_1400','north_america')


def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')


def projected(m,g):
    a,b=project(m,0,0);x,y=project(m,1,1)
    return affine_transform(g,[x-a,0,0,y-b,a,b])


def centre(s,original=('-1','-1')):
    fallback=contained_centre(s,'Europe',list(original))
    if s.covers(Point(*map(float,original))):return list(original)
    point=s.representative_point();x,y=round(point.x),round(point.y);best=None
    # A legal integral point on the edge can pick the neighbouring province at
    # low zoom. Prefer clearance inside the shape,not merely containment.
    for radius in range(9):
        for u in range(x-radius,x+radius+1):
            for v in range(y-radius,y+radius+1):
                if max(abs(u-x),abs(v-y))!=radius:continue
                p=Point(u,v)
                if not s.contains(p):continue
                score=(min(.8,p.distance(s.boundary)),-p.distance(point))
                if best is None or score>best[0]:best=(score,[str(u),str(v)])
        if best is not None and best[0][0]>=.8:break
    return best[1] if best else fallback


def historical_cells(s,owner,zones,capital=None,minimum=.75):
    """Partition one source cell; tiny/unaddressable pieces retain old coverage."""
    cells=[(s,owner,'unchanged')]
    for zone,g in zones:
        if not s.intersects(g):continue
        revised=[]
        for cell,tag,label in cells:
            if zone.get('replace_only') and owner not in zone['replace_only']:
                revised.append((cell,tag,label));continue
            inside=cell.intersection(g);outside=cell.difference(g)
            if inside.area<minimum:
                revised.append((cell,tag,label));continue
            if outside.area<minimum:inside=cell;outside=P()
            if capital is not None and inside.covers(capital) and zone['tag']!=owner:
                revised.append((cell,tag,label));continue
            # Every resulting land location must have a legal integral centre.
            try:
                centre(inside)
                if not outside.is_empty:centre(outside)
            except ValueError:
                revised.append((cell,tag,label));continue
            revised.append((inside,zone['tag'],zone['name']))
            if not outside.is_empty:revised.append((outside,tag,label))
        cells=revised
    grouped={}
    for cell,tag,label in cells:
        grouped.setdefault(tag,[]).append(cell)
    return [(U(values),tag) for tag,values in grouped.items()]


def separate_island(d,name,region,tag,new_id):
    """Separate an island from an old merged archipelago without a land bridge."""
    source=U([P(r).buffer(0) for r in d.geometry['polygons'][name]])
    inside=max(parts(source),key=lambda p:p.intersection(region).area)
    if inside.intersection(region).area<inside.area*.5:raise ValueError('Island reference does not match a physical component')
    outside=source.difference(inside)
    if min(inside.area,outside.area)<.75:raise ValueError('Island split is negligible')
    if any(c.get('capital_provinces',{}).get(d.map_id)==name for c in d.countries['countries']):raise ValueError('Move the capital before separating an island')
    row=d.rows[name][:];old_links=set(filter(None,row[5].split(';')));other=row[:];other[0]=new_id
    row[2:4]=centre(inside,row[2:4]);other[2:4]=centre(outside)
    row[4]=tag;row[9]=json.dumps({tag:dict(since_day=1,expires_day=None)});row[10]=json.dumps(dict(tag=tag,since_day=1));row[11]='{}'
    targets={name:inside,new_id:outside};links={n:set() for n in targets}
    for q in old_links:
        s=U([P(r).buffer(0) for r in d.geometry['polygons'][q]])
        touching=[n for n,g in targets.items() if g.boundary.intersection(s.boundary).length>.0001]
        if not touching:touching=[min(targets,key=lambda n:targets[n].distance(s))]
        edges=set(filter(None,d.rows[q][5].split(';')));edges.discard(name);edges.update(touching);d.rows[q][5]=';'.join(sorted(edges))
        for n in touching:links[n].add(q)
    if inside.boundary.intersection(outside.boundary).length>.0001:links[name].add(new_id);links[new_id].add(name)
    row[5]=';'.join(sorted(links[name]));other[5]=';'.join(sorted(links[new_id]));d.rows[name]=row;d.rows[new_id]=other
    for n,s in targets.items():d.geometry['polygons'][n]=encode_compact(s)
    profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];profiles[new_id]=copy.deepcopy(profiles[name])
    for region in d.catalogs['regions.json']['maps'][d.map_id]['regions'].values():
        if name in region['provinces']:region['provinces'].append(new_id)
    d.geometry.pop('render_borders',None);d.validate()
    return dict(parent=name,child=new_id,inside_owner=tag,outside_owner=other[4],source_area=source.area)


def mountain_shapes(d,reference,land,capitals):
    if not d.map_id.startswith('world'):return {},[]
    protected=U([Point(*map(float,d.rows[n][2:4])).buffer(1.5) for n in capitals])
    ranges={};passes=[]
    for entry in reference['mountain_ranges']:
        line=LineString([project(d.map_id,*p) for p in entry['coordinates']])
        strip=line.buffer(1.1,quad_segs=4).intersection(land).difference(protected)
        for name,lon,lat in entry['passes']:
            point=Point(*project(d.map_id,lon,lat));gap=point.buffer(2.2,quad_segs=8)
            strip=strip.difference(gap);passes.append(dict(name=name,range=entry['name'],point=list(point.coords[0]),radius=2.2))
        valid=[]
        for part in parts(strip):
            if part.area<.75:continue
            try:centre(part)
            except ValueError:continue
            valid.append(part)
        ranges[entry['name']]=U(valid) if valid else P()
    return ranges,passes


def partition(d,reference):
    original={n:U([P(r).buffer(0) for r in rs]) for n,rs in d.geometry['polygons'].items() if d.rows[n][1] not in ('Sea Zone','Ocean') and not json.loads(d.rows[n][12]).get('impassable')}
    capitals={c.get('capital_provinces',{}).get(d.map_id) for c in d.countries['countries']};capitals.discard(None)
    zones=[(z,projected(d.map_id,shape(z['geometry']))) for z in reference['zones']] if d.map_id.startswith('world') else []
    ranges,passes=mountain_shapes(d,reference,U(list(original.values())),capitals)
    ridge=U(list(ranges.values())) if ranges else P();skipped=[]
    # Never leave a new inaccessible sliver without a valid map-location centre.
    # Keep that source cell passable instead of deleting its remaining territory.
    for n,s in original.items():
        if not s.intersects(ridge):continue
        try:
            for p in parts(s.difference(ridge)):centre(p)
        except ValueError:ridge=ridge.difference(s);skipped.append(n)
    for name in ranges:
        valid=[]
        for p in parts(ranges[name].intersection(ridge)):
            if p.area<.75:continue
            try:centre(p)
            except ValueError:continue
            valid.append(p)
        ranges[name]=U(valid) if valid else P()
    ridge=U(list(ranges.values())) if ranges else P()
    oldrows=copy.deepcopy(d.rows);parent={n:n for n in d.rows};changed=[];mountains=[];owners=[];next_id=0;coarse_frontiers=[]
    profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]
    regions=d.catalogs['regions.json']['maps'][d.map_id]['regions']
    def inherit(n,source,s,tag,impassable=False,range_name=None):
        row=oldrows[source][:];row[0]=n;row[2:4]=centre(s,oldrows[source][2:4] if n==source else ('-1','-1'));row[4]=tag;row[5]=''
        if tag!=oldrows[source][4]:
            # An initial setup correction is not a wartime occupation.
            row[9]=json.dumps({tag:dict(since_day=1,expires_day=None)}) if tag!='Neutral' else '{}'
            row[10]=json.dumps(dict(tag=tag,since_day=1));row[11]='{}'
        if impassable:
            row[6]='none';row[7]='Mountains';row[8]='None';row[9]='{}';row[10]='{"tag":"Neutral","since_day":1}';row[11]='{}'
            props=json.loads(row[12]);props.update(impassable=True,uninhabited=True,mountain_range=range_name,source='v169 high-crest abstraction');row[12]=json.dumps(props)
        d.rows[n]=row;d.geometry['polygons'][n]=encode_compact(s);parent[n]=source
        if n!=source:
            profiles[n]=copy.deepcopy(profiles[source])
            for region in regions.values():
                if source in region['provinces']:region['provinces'].append(n)
        if tag=='GRND':profiles[n].update(cultures={'Andalusian':100},religions={'Sunni Islam':100},rule='Approximate Nasrid Granada1400')
    for source,s in original.items():
        point=Point(*map(float,oldrows[source][2:4]));cells=historical_cells(s,oldrows[source][4],zones,point if source in capitals else None)
        remainder=[]
        for cell,tag in cells:
            clipped=cell.difference(ridge)
            if cell.intersection(ridge).area>.000001:
                remainder.extend((p,tag) for p in parts(clipped))
            elif not clipped.is_empty:remainder.append((clipped,tag))
        try:
            for cell,tag in remainder:centre(cell)
        except ValueError:
            # At this resolution a historical frontier and a narrow crest can
            # enclose an unaddressable sliver. Retain that source-cell frontier,
            # while still separating the two physical sides of the mountain.
            tag=next((tag for cell,tag in cells if cell.covers(point)),oldrows[source][4])
            remainder=[(p,tag) for p in parts(s.difference(ridge))];coarse_frontiers.append(source)
        if not remainder:raise ValueError('Ridge consumed entire source province: '+source)
        remainder.sort(key=lambda item:(item[0].covers(point),item[0].area),reverse=True)
        if len(remainder)==1 and remainder[0][1]==oldrows[source][4] and s.symmetric_difference(remainder[0][0]).area<1e-7:continue
        for i,(cell,tag) in enumerate(remainder):
            if i:next_id+=1;n=f'Frontier169 {d.map_id}-{next_id:03d}'
            else:n=source
            inherit(n,source,cell,tag)
            changed.append(n)
            if tag!=oldrows[source][4]:owners.append(dict(province=n,parent=source,before=oldrows[source][4],after=tag))
    for range_name,strip in ranges.items():
        for i,s in enumerate(parts(strip),1):
            if s.area<.75:continue
            try:centre(s)
            except ValueError:continue
            source=max(original,key=lambda n:original[n].intersection(s).area)
            n=f'Impassable169 {range_name} {d.map_id}-{i:02d}'
            inherit(n,source,s,'Neutral',True,range_name);changed.append(n)
            mountains.append(dict(province=n,range=range_name,area=s.area))
    # New passable pieces must use real contacts; do not preserve a virtual jump
    # between opposite sides of an impassable crest through their former parent.
    links={n:set() for n in d.rows};children={}
    for n,p in parent.items():children.setdefault(p,[]).append(n)
    newshapes={n:U([P(r).buffer(0) for r in rs]) for n,rs in d.geometry['polygons'].items()}
    def legal(n):return not json.loads(d.rows[n][12]).get('impassable')
    for a,row in oldrows.items():
        for b in filter(None,row[5].split(';')):
            if b<=a:continue
            if a not in changed and b not in changed:
                links[a].add(b);links[b].add(a);continue
            aa=[n for n in children[a] if legal(n)];bb=[n for n in children[b] if legal(n)]
            pairs=[(n,q) for n in aa for q in bb if newshapes[n].boundary.intersection(newshapes[q].boundary).length>.0001]
            if not pairs and aa and bb:
                n,q=min(((n,q) for n in aa for q in bb),key=lambda p:newshapes[p[0]].distance(newshapes[p[1]]))
                line=LineString([tuple(map(float,d.rows[n][2:4])),tuple(map(float,d.rows[q][2:4]))])
                if not line.intersects(ridge):pairs=[(n,q)]
            for n,q in pairs:links[n].add(q);links[q].add(n)
    for source,names in children.items():
        for i,n in enumerate(names):
            if not legal(n):continue
            for q in names[:i]:
                if legal(q) and newshapes[n].boundary.intersection(newshapes[q].boundary).length>.0001:links[n].add(q);links[q].add(n)
    for n,row in d.rows.items():row[5]=';'.join(sorted(links[n]))
    allowed={n for n,r in d.rows.items() if r[1]!='Ocean' and legal(n)}
    land_groups=[g for g in components(links,allowed) if any(d.rows[n][1] not in ('Sea Zone','Ocean') for n in g)]
    if len(land_groups)!=1:raise ValueError(f'{d.map_id}: barrier created {len(land_groups)}land components: '+str([sorted(g)[:4] for g in land_groups if len(g)<20]))
    d.geometry.pop('render_borders',None)
    return dict(changed=changed,owner_changes=owners,mountains=mountains,passes=passes,skipped_ridge_cells=skipped,coarse_frontier_cells=coarse_frontiers,parents={n:parent[n] for n in changed},passable_land_components=len(land_groups))


def candidates():
    reference=json.loads((ROOT/'data/scenarios/historical_frontiers_1400.json').read_text(encoding='utf-8'))
    features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features'];report={}
    for m in MAPS:
        folder=ROOT/'validation_current/frontier_v169_candidates'/m;folder.mkdir(parents=True,exist_ok=True)
        if (folder/'report.json').exists():report[m]=json.loads((folder/'report.json').read_text(encoding='utf-8'));continue
        d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')
        old_genoa=None
        if m.startswith('world'):
            genoa=next(c for c in d.countries['countries'] if c['tag']=='GENO')
            old_genoa=genoa['capital_provinces'][m]
            # The old coarse capital province covers Chambery,not Genoa. Allow
            # its frontier to be corrected;choose the actual Ligurian seat after
            # partitioning (it initially shares a source cell with Florence).
            genoa['capital_provinces'][m]=None
        if m.startswith('world') and not any(c['tag']=='GRND' for c in d.countries['countries']):
            d.countries['countries'].append(dict(tag='GRND',name='Emirate of Granada',primary_culture='Andalusian',starting_ruler='Nasrid dynasty',capital_name='Granada',continent='Europe',color='#a42c37',capital_provinces={k:None for k in MAPS},nomadic=False,historical_context='Approximate Nasrid mainland1400;not exact surveyed frontier.',historical_sources=reference['sources'][:3]))
        excluded={n for key in ('geographic_borders_v166','geographic_borders_v167') for c in d.geometry.get(key,{}).get('changes',[]) for n in c['provinces']}
        physical=naturalize(d,[f for f in features if f['kind'] in ('river','lake shore','historic lake shore','salt-flat margin','coarse mountain axis')],limit=100000,excluded=excluded)
        print(m,'physical borders',len(physical),flush=True)
        entry=partition(d,reference)
        if m.startswith('world'):
            point=Point(*project(m,-3.598,37.177));owned=[n for n,r in d.rows.items() if r[4]=='GRND']
            if not owned:raise ValueError('Granada has no territory')
            cap=min(owned,key=lambda n:U([P(r) for r in d.geometry['polygons'][n]]).distance(point))
            c=next(c for c in d.countries['countries'] if c['tag']=='GRND');c['capital_provinces'][m]=cap;c['capital_province']=cap
            genoa_point=Point(*project(m,8.946,44.405))
            owned=[n for n,r in d.rows.items() if r[4]=='GENO']
            seat=min(owned,key=lambda n:U([P(r) for r in d.geometry['polygons'][n]]).distance(genoa_point))
            c=next(c for c in d.countries['countries'] if c['tag']=='GENO');c['capital_provinces'][m]=seat;c['capital_province']=seat
            entry['capital_relocations']=[dict(tag='GENO',before=old_genoa,after=seat,reason='Source capital cell covered Chambery;actual Genoa retained in Liguria')]
        d.validate();entry.update(physical_borders=physical,land=sum(r[1] not in ('Sea Zone','Ocean') for r in d.rows.values()),total=len(d.rows))
        d.geometry['historical_frontiers_v169']=entry
        (folder/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
        for name,data in [('province_polygons.json',d.geometry),('countries.json',d.countries),*d.catalogs.items()]:dump(folder/name,data)
        dump(folder/'report.json',entry);report[m]=entry
        print(m,'ready',len(entry['owner_changes']),'owners',len(entry['mountains']),'mountain zones',flush=True)
    dump(ROOT/'validation_current/historical_frontiers_v169_candidates.json',report)


if __name__=='__main__':candidates()
