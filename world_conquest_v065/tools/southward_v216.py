"""Offline, staged regional regional remesh. No runtime geometry generation."""
import copy,json,sys,hashlib,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools import us_states_v186 as mesh
from tools.geographic_names_v212 import geographic,project,sources
from core.map_editor_document import MapDocument
from core.province_names import next_id
from shapely.geometry import Point
from shapely.strtree import STRtree
from core.areas import partition

STAGE=ROOT/'validation_current/southward_v216_candidate'

def selection(d):
    import shapefile
    from shapely.geometry import shape
    from tools.regional_rebuild_v187 import SOURCE
    countries={s.record.as_dict()['ADMIN']:mesh.projected(d.map_id,shape(s.shape.__geo_interface__)) for s in shapefile.Reader(str(SOURCE)).iterShapeRecords()}
    definitions={'Anatolia':['Turkey','Georgia','Armenia'],'Levant':['Syria','Lebanon','Jordan','Israel','Palestine','Iraq'],'Arabia':['Saudi Arabia','Yemen','Oman','United Arab Emirates','Qatar','Kuwait','Bahrain'],'Horn':['Ethiopia','Eritrea','Djibouti','Somalia','Somaliland']}
    domains={k:mesh.U([countries[n] for n in v if n in countries]) for k,v in definitions.items()};members={}
    exclude={'WLD-000692','WLD-002779','WLD-000763','WLD-000682'}
    for p,r in sorted(d.rows.items()):
        if p in exclude or r[1] in ('Sea Zone','Ocean') or json.loads(r[12]).get('impassable'):continue
        point=Point(*map(float,r[2:4]))
        for k,g in domains.items():
            if g.covers(point):members[p]=k;break
    zones={k:mesh.U([mesh.geometry(d.geometry['polygons'][p]) for p in members if members[p]==k]) for k in domains}
    reserve={'Anatolia':3,'Levant':0,'Arabia':2,'Horn':2}
    counts={k:sum(v==k for v in members.values()) for k in domains}
    targets={k:n+max(0,math.floor(n*.15)-reserve[k]) for k,n in counts.items()}
    print('Regional counts',counts,'remesh targets',targets,'crest reserves',reserve,flush=True)
    return set(members),members,zones,targets

def fronts(d,changed):
    from tools.geographic_borders_v166 import naturalize,parts_lines,replace_pair
    from shapely.geometry import LineString
    from shapely.ops import linemerge
    from tools.regional_rebuild_v190 import packed
    features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    fits=naturalize(d,features,limit=35,excluded=set(d.rows)-changed,pair_filter=lambda a,b:d.rows[a][4]!=d.rows[b][4],pack=packed)
    geographic={p for f in fits for p in f['provinces']};ss={p:mesh.geometry(d.geometry['polygons'][p]) for p in changed};edits=[]
    for p in sorted(changed):
        if p in geographic:continue
        for q in sorted(filter(None,d.rows[p][5].split(';'))):
            if q<=p or q not in ss or q in geographic or d.rows[p][4]==d.rows[q][4]:continue
            lines=parts_lines(ss[p].boundary.intersection(ss[q].boundary))
            if not lines:continue
            if len(lines)>1:lines=parts_lines(linemerge(lines))
            line=max(lines,key=lambda l:l.length)
            if line.length<6:continue
            length=line.length;phase=int(hashlib.sha256((p+q).encode()).hexdigest()[:8],16)/2**32*math.tau;coords=[]
            for i in range(33):
                t=i/32;s=line.interpolate(t*length);a=line.interpolate(max(0,t*length-.01));b=line.interpolate(min(length,t*length+.01));dx,dy=b.x-a.x,b.y-a.y;norm=max(math.hypot(dx,dy),1e-9)
                offset=min(.55,length*.035)*math.sin(math.pi*t)**2*(math.sin(3*math.pi*t+phase)+.28*math.sin(9*math.pi*t-phase))
                coords.append((s.x-dy/norm*offset,s.y+dx/norm*offset))
            coords[0],coords[-1]=tuple(line.coords[0]),tuple(line.coords[-1]);guide=LineString(coords)
            result=replace_pair(ss[p],ss[q],line,guide,[Point(*map(int,d.rows[x][2:4])) for x in (p,q)],.9)
            if result:
                (ss[p],ss[q]),area=result
                for x in (p,q):d.geometry['polygons'][x]=packed(ss[x])
                edits.append(dict(provinces=[p,q],transferred_area=area,maximum_shift=.9,method='cartographic irregularity on approximate existing front'))
    print('National front fits',len(fits),'geographic /',len(edits),'cartographic',flush=True)
    return fits,edits

def add_barriers(d,ss,selected,changed,report,members):
    from shapely.geometry import Polygon
    specs=[('Kackar high crest','Anatolia',40.9,40.8),('Bolkar high crest','Anatolia',34.4,37.4),('Greater Caucasus crest','Anatolia',43.1,42.7),('Hajar high crest','Arabia',57.25,23.25),('Simien high crest','Horn',38.18,13.2),('Bale high crest','Horn',39.75,6.9)]
    mask=mesh.U([ss[p] for p in changed]);caps={c.get('capital_provinces',{}).get(d.map_id) for c in d.countries['countries']};protect=mesh.U([Point(*map(int,d.rows[p][2:4])).buffer(1.1) for p in caps if p in ss]);added=[];skipped=[]
    for name,label,lon,lat in specs:
        x,y=project(d.map_id,lon,lat);ring=[]
        for i in range(48):
            t=i*math.tau/48;w=1+.09*math.sin(5*t)+.04*math.cos(9*t);ring.append((x+2.25*w*math.cos(t),y+1.4*w*math.sin(t)))
        g=Polygon(ring).intersection(mask.buffer(-.35)).difference(protect)
        local=[p for p in changed if ss[p].intersects(g) and not json.loads(d.rows[p][12]).get('impassable')]
        cuts={p:ss[p].difference(g) for p in local};g=g.intersection(mesh.U([ss[p] for p in local]))
        if g.area<8 or len(mesh.parts(g))!=1 or any(v.area<max(12,ss[p].area*.6) or len([a for a in mesh.parts(v) if a.area>1])>len([a for a in mesh.parts(ss[p]) if a.area>1]) for p,v in cuts.items()):
            skipped.append(dict(name=name,reason='Crest footprint too small or would divide an inhabited location'));continue
        try:
            mesh.anchor(g)
            for p,v in cuts.items():mesh.anchor(v,Point(*map(int,d.rows[p][2:4])))
        except ValueError:
            skipped.append(dict(name=name,reason='No safe interior location anchor'));continue
        p=next_id(d.rows,d.map_id);donor=max(local,key=lambda p:ss[p].intersection(g).area);row=copy.deepcopy(d.rows[donor]);row[0]=p;row[4]='Neutral';row[5]='';row[6]='none';row[7]='Mountains';row[8]='None';row[9]='{}';row[10]='{"tag":"Neutral","since_day":1}';row[11]='{}';row[12]=json.dumps(dict(impassable=True,uninhabited=True,mountain_range=name,source='v216 narrow approximate high-crest gameplay abstraction; see SOUTHWARD_REBUILD_V216.txt'))
        d.rows[p]=row;ss.update(cuts);ss[p]=g;changed.add(p);report['states'][p]=label
        for q in cuts:d.geometry['polygons'][q]=mesh.encode_compact(ss[q])
        d.geometry['polygons'][p]=mesh.encode_compact(g)
        for q in [p]+list(cuts):
            point=mesh.anchor(ss[q],Point(*map(int,d.rows[q][2:4])));d.rows[q][2:4]=[str(int(point.x)),str(int(point.y))]
        profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id];profiles[p]=copy.deepcopy(profiles[donor])
        for region in d.catalogs['regions.json']['maps'][d.map_id]['regions'].values():
            if donor in region['provinces']:region['provinces'].append(p)
        added.append(dict(id=p,name=name,region=label,area=g.area,affected=sorted(cuts),approximate_coordinates=[lon,lat]))
    print('Crests added',len(added),'skipped',skipped,flush=True)
    return dict(added=added,skipped=skipped)

def desert(d,shapes,changed,report):
    from shapely.geometry import box
    core=mesh.projected(d.map_id,box(48.5,18.3,54,22.8));added=[]
    caps={c.get('capital_provinces',{}).get(d.map_id) for c in d.countries['countries']}
    for p in sorted(changed):
        r=d.rows[p]
        if len(added)==2:break
        if p in caps or r[4]!='Neutral' or r[7]!='Desert' or json.loads(r[12]).get('impassable') or shapes[p].intersection(core).area<shapes[p].area*.85:continue
        neighbors={q for q in filter(None,r[5].split(';')) if d.rows[q][1] not in ('Sea Zone','Ocean')}
        if len(neighbors)<2:continue
        seen={min(neighbors)};todo=list(seen)
        while todo:
            for q in filter(None,d.rows[todo.pop()][5].split(';')):
                if q!=p and q not in seen and d.rows[q][1] not in ('Sea Zone','Ocean'):seen.add(q);todo.append(q)
        if not neighbors<=seen:continue
        r[5]='';r[6]='none';r[8]='None';r[9]='{}';r[11]='{}';r[12]=json.dumps(dict(impassable=True,uninhabited=True,geographic_region='Rub al Khali interior',source='v216 conservative interior sand-sea abstraction; inhabited coastal routes retained'))
        for q,row in d.rows.items():row[5]=';'.join(x for x in filter(None,row[5].split(';')) if x!=p)
        added.append(p)
    report['desert_impassable']=added;print('Central sand sea locations',added,flush=True)
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')

def preserve_islets(payload,original,rows,selected,changed):
    old={p:mesh.geometry(original['polygons'][p]) for p in selected};new={p:mesh.geometry(payload['polygons'][p]) for p in changed if not json.loads(rows[p][12]).get('impassable')};edits=[]
    for tag in sorted({rows[p][4] for p in new}):
        front=mesh.U([g for p,g in old.items() if rows[p][4]==tag]);local=[p for p in new if rows[p][4]==tag]
        inherited=mesh.parts(front)
        for component in inherited:
            if component.area>=10:continue
            owners=[p for p in local if new[p].intersection(component).area>1e-8]
            if len(owners)<2:continue
            target=max(owners,key=lambda p:new[p].intersection(component).area)
            for p in owners:new[p]=new[p].difference(component)
            new[target]=new[target].union(component);edits.append(dict(owner=tag,province=target,area=component.area))
        # A curved cell can cut off a tiny peninsula tip. Transfer such a new
        # detached part across its actual shared edge; inherited islands stay.
        for attempt in range(100):
            transfer=None
            for p in sorted(local):
                for piece in sorted(mesh.parts(new[p]),key=lambda s:-s.area)[1:]:
                    if piece.area<1e-8 or any(piece.symmetric_difference(s).area<1e-8 for s in inherited):continue
                    candidates=[q for q in local if q!=p and piece.boundary.intersection(new[q].boundary.buffer(1e-7)).length>1e-5]
                    if not candidates:raise ValueError(('Detached peninsula has no shared-edge recipient',p,piece.area))
                    q=max(candidates,key=lambda q:piece.boundary.intersection(new[q].boundary.buffer(1e-7)).length)
                    transfer=(p,q,piece);break
                if transfer:break
            if not transfer:break
            p,q,piece=transfer;new[p]=new[p].difference(piece);new[q]=new[q].union(piece)
            edits.append(dict(owner=tag,province=q,from_province=p,area=piece.area,kind='detached peninsula transfer'))
        else:raise ValueError('Coastal fragment transfer did not converge')
    for p,g in new.items():payload['polygons'][p]=mesh.encode_compact(g)
    return edits

def finish():
    original=json.loads((ROOT/'maps/world_1400/province_polygons.json').read_text(encoding='utf-8-sig'));folder=STAGE/'maps/world_1400'
    payload=json.loads((folder/'province_polygons.json').read_text(encoding='utf-8-sig'));report=json.loads((STAGE/'report.json').read_text(encoding='utf-8-sig'));selected=set(report['original_ids']);changed=set(report['changed_ids'])
    assert hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256'],'Resume against the original v215 source geometry, not the integrated map'
    shapes={p:mesh.geometry(payload['polygons'][p]) for p in changed};box=mesh.U(list(shapes.values())).envelope.buffer(2)
    # Bounded offline mask: include every old fill intersecting the regional
    # guard. Unchanged distant continents never enter an expensive union.
    cache=original['land_raster_cache'];near={p:r for p,r in cache['polygons'].items() if any(box.intersects(mesh.P(ring)) for ring in r)}
    local=dict(original,land_raster_cache=dict(cache,polygons=near))
    result=mesh.remesh_cache(local,payload,selected,shapes)
    result['polygons']={**{p:r for p,r in cache['polygons'].items() if p not in selected},**result['polygons']}
    land={p:payload['polygons'][p] for p in result['polygons']};result['source_sha256']=hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    result['authoring_release']='v216';payload['land_raster_cache']=result;dump(folder/'province_polygons.json',payload)
    from tools.compact_land_fills_v195 import compact
    for p in changed:payload['land_raster_cache']['polygons'][p]=compact(payload['land_raster_cache']['polygons'][p])[0]
    dump(folder/'province_polygons.json',payload)
    from tools import build_render_outlines
    previous=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:report['borders']=build_render_outlines.build('world_1400')
    finally:build_render_outlines.ROOT=previous
    dump(STAGE/'report.json',report);print('CANDIDATE COMPLETE',report['before'],'->',report['after'],flush=True)

def main():
    d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');oldrows=copy.deepcopy(d.rows);original=copy.deepcopy(d.geometry)
    assert len(d.rows)==3635,'This release-specific author requires the v215 source map; do not add six twice'
    selected,members,zones,budgets=selection(d)
    old={p:mesh.geometry(original['polygons'][p]) for p in selected};mask=mesh.U(list(old.values()))
    # Regional Voronoi sites relax across the entire same-owner footprint, not
    # recursive splits of the old cells. One curved edge is shared by both sides.
    # This older author assumes exact float equality for shared contact tests.
    # Reconcile contacts below before treating any inland cell as an island.
    restore=mesh.restore_island_links;mesh.restore_island_links=lambda *args:{}
    reference=mesh.SOURCE;mesh.SOURCE=ROOT/'maps/world_1400/province_polygons.json'
    organic=mesh.organic_cells
    def safe_cells(*args,**kw):
        kw['minimum_area']=max(12,kw.get('minimum_area',0));kw.update(roughness=1.,bounded_edges=True);return organic(*args,**kw)
    mesh.organic_cells=safe_cells
    try:report=mesh.author(d,regional=(selected,zones),targets=budgets,memberships=members,prefix='REG216',finalize_cache=False,integer_seeds=True,maximum_curve=1.4)
    finally:mesh.restore_island_links=restore;mesh.organic_cells=organic;mesh.SOURCE=reference
    assert not report['removed_ids']
    renames={};ids=set(oldrows)
    for p in report['new_ids']:
        q=next_id(ids,d.map_id);ids.add(q);renames[p]=q
    def convert(v):
        if isinstance(v,str):return renames.get(v,v)
        if isinstance(v,list):return [convert(x) for x in v]
        if isinstance(v,dict):return {renames.get(k,k):convert(x) for k,x in v.items()}
        return v
    d.rows={renames.get(p,p):convert(r) for p,r in d.rows.items()}
    for p,r in d.rows.items():r[5]=';'.join(sorted(renames.get(q,q) for q in filter(None,r[5].split(';'))))
    d.geometry['polygons']={renames.get(p,p):v for p,v in d.geometry['polygons'].items()};d.catalogs=convert(d.catalogs);report=convert(report)
    report['id_renames']=renames
    report['mapped_edges']={k:'|'.join(renames.get(p,p) for p in v.split('|')) for k,v in report['mapped_edges'].items() if selected.intersection(k.split('|'))}
    changed=set(report['changed_ids']);shapes={p:mesh.geometry(r) for p,r in d.geometry['polygons'].items()}
    report['budgets']=dict(before={k:sum(v==k for v in members.values()) for k in zones},targets=budgets)
    report['region_source_ids']={k:sorted(p for p in members if members[p]==k) for k in zones}
    report['geographic_fits'],report['front_fits']=fronts(d,changed)
    shapes.update({p:mesh.geometry(d.geometry['polygons'][p]) for p in changed})
    report['barriers']=add_barriers(d,shapes,selected,changed,report,members)
    # Fine bends are generated ONCE on the shared organic edge network, with
    # fixed endpoints. No per-cell coordinate warping or independent jitter.
    report['islets_preserved_whole']=preserve_islets(d.geometry,original,d.rows,selected,changed)
    shapes.update({p:mesh.geometry(d.geometry['polygons'][p]) for p in changed})
    def contact(p,q):
        return shapes[p].boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>.001
    # Drop obsolete ordinary land contacts; leave special crossing links intact.
    metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8-sig'))
    metadata={report['mapped_edges'].get(k,k):v for k,v in metadata.items()}
    for p,r in d.rows.items():
        links=[]
        for q in filter(None,r[5].split(';')):
            key='|'.join(sorted((p,q)))
            if json.loads(r[12]).get('impassable') or json.loads(d.rows[q][12]).get('impassable'):continue
            if (p in changed or q in changed) and r[1] not in ('Sea Zone','Ocean') and d.rows[q][1] not in ('Sea Zone','Ocean') and key not in metadata and not contact(p,q):continue
            links.append(q)
        r[5]=';'.join(links)
    spatial=STRtree(list(shapes.values()));shape_ids=list(shapes)
    for p in changed:
        if json.loads(d.rows[p][12]).get('impassable'):continue
        for i in spatial.query(shapes[p].buffer(1e-7)):
            q=shape_ids[int(i)]
            if p==q or d.rows[q][1] in ('Sea Zone','Ocean') or json.loads(d.rows[q][12]).get('impassable'):continue
            if contact(p,q):
                for a,b in ((p,q),(q,p)):d.rows[a][5]=';'.join(sorted(set(filter(None,d.rows[a][5].split(';')))|{b}))
    desert(d,shapes,changed,report)
    # Repartition only Areas touching this edit. All unrelated names/IDs survive.
    areas=d.catalogs['areas.json']['maps'][d.map_id]['areas'];affected={k:v for k,v in areas.items() if changed.intersection(v['provinces'])}
    region_of={p:k for k,v in d.catalogs['regions.json']['maps'][d.map_id]['regions'].items() for p in v['provinces']}
    nodes=(changed-set(oldrows))|{p for v in affected.values() for p in v['provinces']}
    graph={p:set(filter(None,d.rows[p][5].split(';')))&nodes for p in nodes}
    for p in nodes:
        if json.loads(d.rows[p][12]).get('impassable'):
            for q in nodes:
                if p!=q and shapes[p].boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>.001:graph[p].add(q);graph[q].add(p)
    # Geographic Area links may cross non-movement water/impassable boundaries.
    # Preserve these authored links outside the changed footprint only.
    for a in affected.values():
        for p,q in a.get('links',[]):
            if p not in changed and q not in changed:graph[p].add(q);graph[q].add(p)
    for k in affected:areas.pop(k)
    for region in sorted({region_of[p] for p in nodes}):
        local={p for p in nodes if region_of[p]==region};available={k:v for k,v in affected.items() if v['region']==region}
        for group in partition(local,graph):
            g=set(group)
            if available:
                key=max(available,key=lambda k:len(g.intersection(available[k]['provinces'])));a=copy.deepcopy(available.pop(key))
            else:
                i=1
                while (key:=f'{region}-v216-{i:03d}') in areas:i+=1
                a=dict(name='Anatolia',region=region,color='#8b9b76')
            a['provinces']=sorted(g);a['links']=[[p,q] for p in sorted(g) for q in sorted(graph[p]&g) if p<q]
            a.pop('exception',None)
            if len(g)<3:a['exception']='Isolated geographic component in unchanged regional envelope'
            areas[key]=a
    # Local names use real settlements inside each new polygon, not ID suffixes.
    towns,_=sources();points=[Point(*project(d.map_id,t['lon'],t['lat'])) for t in towns];tree=STRtree(points)
    names=d.catalogs['province_names.json']['maps'][d.map_id];name_audit={}
    for p in sorted(changed):
        inside=list(tree.query(shapes[p],predicate='covers'))
        i=max(inside,key=lambda i:towns[i]['population']) if inside else int(tree.nearest(shapes[p].representative_point()))
        props=json.loads(d.rows[p][12]);names[p]=props.get('mountain_range',props.get('geographic_region',towns[i]['name']));name_audit[p]=dict(towns[i],inside=bool(inside))
    for k,a in areas.items():
        if nodes.intersection(a['provinces']):a['name']=names[max(a['provinces'],key=lambda p:shapes[p].area)]
    # Refit affected market points only; retain IDs and all remote memberships.
    for hub in d.catalogs['historical_markets.json']['maps'][d.map_id]:
        if hub['province'] in changed and hub.get('coordinates') and hub.get('placement')!='manually moved in editor':
            point=Point(*project(d.map_id,*hub['coordinates']));hub['province']=min((p for p in changed if not json.loads(d.rows[p][12]).get('impassable')),key=lambda p:shapes[p].distance(point))
    d.validate()
    report.update(release='v216',method='Bounded shared organic edges, geographic/front fits, narrow crest abstractions; unchanged coast',source_sha256=hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest(),names=name_audit,affected_areas=list(affected),new_ids=sorted(changed-set(oldrows)),changed_ids=sorted(changed),after=len(changed))
    report['budgets']['after']={k:sum(report['states'][p]==k for p in changed) for k in zones}
    assert all(report['budgets']['after'][k]<=math.floor(n*1.15) for k,n in report['budgets']['before'].items()),report['budgets']
    for k in ('district_of_columbia','source_url','coastal_extension'):report.pop(k,None)
    folder=STAGE/'maps/world_1400';dump(folder/'province_polygons.json',d.geometry);(folder/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
    # Save the small checkpoint before the more expensive one-time fill mesh.
    dump(STAGE/'report.json',report)
    for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
    valid={'|'.join(sorted((p,q))) for p,r in d.rows.items() for q in filter(None,r[5].split(';'))}
    dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in metadata.items() if not k.startswith('WLD-') or k in valid})
    finish()

def repair_checkpoint():
    original=json.loads((ROOT/'maps/world_1400/province_polygons.json').read_text(encoding='utf-8-sig'));folder=STAGE/'maps/world_1400';payload=json.loads((folder/'province_polygons.json').read_text(encoding='utf-8-sig'));report=json.loads((STAGE/'report.json').read_text(encoding='utf-8-sig'))
    rows={r[0]:r for line in (folder/'wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith(';') for r in [[v.strip() for v in line.split('|')]]}
    report['islets_preserved_whole']=preserve_islets(payload,original,rows,set(report['original_ids']),set(report['changed_ids']));dump(folder/'province_polygons.json',payload);dump(STAGE/'report.json',report);finish()

def refine_checkpoint():
    folder=STAGE/'maps/world_1400';d=MapDocument(folder/'wc_world_map.txt');report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
    for k in d.catalogs:d.catalogs[k]=json.loads((STAGE/'data/scenarios'/k).read_text(encoding='utf-8'))
    source=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');_,members,_,_=selection(source);report['region_source_ids']={k:sorted(p for p in members if members[p]==k) for k in report['budgets']['before']}
    eligible={p for p in report['changed_ids'] if not json.loads(d.rows[p][12]).get('impassable')}
    fits,rough=fronts(d,eligible);report['geographic_fits'].extend(fits);report['front_fits'].extend(rough)
    d.validate();dump(folder/'province_polygons.json',d.geometry);(folder/'wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(STAGE/'report.json',report)
    finish()

if __name__=='__main__':refine_checkpoint() if '--refine' in sys.argv else repair_checkpoint() if '--repair' in sys.argv else finish() if '--finish' in sys.argv else main()
