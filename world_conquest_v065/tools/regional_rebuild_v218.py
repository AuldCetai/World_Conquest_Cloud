"""Offline East Africa / India / Persia remesh, including national fronts."""
import copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools import us_states_v186 as mesh
from tools.southward_v216 import dump,preserve_islets
from core.map_editor_document import MapDocument
from tools.national_fronts import rebuild
from shapely.geometry import Point,shape
from shapely.strtree import STRtree
STAGE=ROOT/'validation_current/regions_v218_candidate'

def selection(d):
    import shapefile
    from tools.regional_rebuild_v187 import SOURCE
    countries={s.record.as_dict()['ADMIN']:mesh.projected(d.map_id,shape(s.shape.__geo_interface__)) for s in shapefile.Reader(str(SOURCE)).iterShapeRecords()}
    definitions={'East Africa':['Eritrea','Ethiopia','Djibouti','Somalia','Somaliland','Kenya','Uganda','Rwanda','Burundi','United Republic of Tanzania','Tanzania','Mozambique','Malawi','Madagascar'],
                 'India':['India','Pakistan','Bangladesh','Nepal','Bhutan','Sri Lanka'],
                 'Persia':['Iran','Afghanistan']}
    domains={k:mesh.U([countries[n] for n in v if n in countries]) for k,v in definitions.items()}
    members={};protected={k:[] for k in domains}
    for p,r in sorted(d.rows.items()):
        if r[1] in ('Sea Zone','Ocean'):continue
        point=Point(*map(float,r[2:4]))
        for region,g in domains.items():
            if not g.covers(point):continue
            if json.loads(r[12]).get('impassable') or json.loads(r[12]).get('uninhabited'):
                protected[region].append(p)
            else:members[p]=region
            break
    # Keep allocation/ID matching on the same geographic landmass. Otherwise
    # a shared Neutral owner can send Madagascar IDs to Africa, or Andaman IDs
    # to mainland India, while retaining the aggregate regional count.
    components={k:sorted(mesh.parts(g),key=lambda p:-p.area) for k,g in domains.items()}
    allocations={p:f'{region}|{next(i for i,g in enumerate(components[region]) if g.covers(Point(*map(float,d.rows[p][2:4])))):03d}' for p,region in members.items()}
    # A political enclave is also a separate allocation pool. It must not be
    # attached as a detached fragment to a new cell elsewhere in the same tag.
    footprints={}
    for label in sorted(set(allocations.values())):
        for owner in sorted({(d.rows[p][4],json.loads(d.rows[p][10])['tag']) for p in allocations if allocations[p]==label}):
            ids=[p for p in allocations if allocations[p]==label and (d.rows[p][4],json.loads(d.rows[p][10])['tag'])==owner]
            pieces=sorted(mesh.parts(mesh.U([mesh.geometry(d.geometry['polygons'][p]) for p in ids])),key=lambda g:-g.area)
            for p in ids:
                point=Point(*map(float,d.rows[p][2:4]));i=next(i for i,g in enumerate(pieces) if g.covers(point))
                footprints[p]=f'{label}:{owner[0]}:{owner[1]}:{i:03d}'
    allocations=footprints
    zones={k:mesh.U([mesh.geometry(d.geometry['polygons'][p]) for p in allocations if allocations[p]==k]) for k in sorted(set(allocations.values()))}
    before={k:sum(v==k for v in members.values()) for k in domains}
    # No extra density is necessary for this pass; the permitted +15% is a
    # ceiling, not a reason to add provinces to already dense areas.
    targets={k:sum(v==k for v in allocations.values()) for k in zones}
    return members,allocations,zones,before,targets,protected

def main():
    expected=json.loads((ROOT/'BASELINE_V217.json').read_text(encoding='utf-8'))['sha256']['maps/world_1400/province_polygons.json']
    assert hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest()==expected,'Requires the preserved v217 source'
    d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');members,allocations,zones,before,targets,protected=selection(d)
    print('Regional inventory',before,'allocation pools',len(targets),'protected',{k:len(v) for k,v in protected.items()},flush=True)
    if '--inventory' in sys.argv:return
    oldrows=copy.deepcopy(d.rows);original=copy.deepcopy(d.geometry);selected=set(members)
    from collections import Counter
    group_counts=Counter((allocations[p],(oldrows[p][4],json.loads(oldrows[p][10])['tag'])) for p in selected)
    retained=[];small_island_masks=[]
    for (label,key),count in group_counts.items():
        if count<2:continue
        ids=sorted(p for p in selected if allocations[p]==label and (oldrows[p][4],json.loads(oldrows[p][10])['tag'])==key)
        cells=[mesh.geometry(original['polygons'][p]) for p in ids];mask=mesh.U(cells)
        if mask.area/count<40 and len(mesh.parts(mask))>1 and min(g.area for g in mesh.parts(mask))<12:
            small_island_masks.append((mask,cells));retained.append(dict(allocation=label,ids=ids,reason='Keep existing natural archipelago cells; distant tiny islets must not become standalone seeds'))
    restore=mesh.restore_island_links;mesh.restore_island_links=lambda *args:{}
    reference=mesh.SOURCE;mesh.SOURCE=ROOT/'maps/world_1400/province_polygons.json';organic=mesh.organic_cells
    def safe_cells(*args,**kw):
        for mask,cells in small_island_masks:
            if len(cells)==args[1] and args[0].symmetric_difference(mask).area<1e-7:
                return [mesh.anchor(g) for g in cells],cells,None
        kw['minimum_area']=max(12,kw.get('minimum_area',0));kw.update(roughness=1.,bounded_edges=True)
        return organic(*args,**kw)
    mesh.organic_cells=safe_cells
    try:
        # Mandatory shared-front pass follows island reconciliation below;
        # allocation domains are not the final national outlines.
        report=mesh.author(d,regional=(selected,zones),targets=targets,memberships=allocations,
            finalize_cache=False,integer_seeds=True,maximum_curve=1.4,
            partition_directory=STAGE/'partitions',group_counts=group_counts,national_borders=False)
    finally:mesh.restore_island_links=restore;mesh.organic_cells=organic;mesh.SOURCE=reference
    assert not report['removed_ids'] and not report['new_ids'],'This pass must retain every standardized province ID'
    print('Allocation and ID matching complete',flush=True)
    report['retained_small_archipelagos']=retained
    report['allocation_states']=dict(report['states'])
    report['allocation_source_ids']={k:sorted(p for p,v in allocations.items() if v==k) for k in zones}
    report['states']={p:label.split('|')[0] for p,label in report['states'].items()}
    changed=set(report['changed_ids'])
    report['islets_preserved_whole']=preserve_islets(d.geometry,original,d.rows,selected,changed)
    print('Inherited islands reconciled',flush=True)
    from tools.geographic_borders_v166 import naturalize
    features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    report['geographic_province_fits']=naturalize(d,features,limit=len(selected),excluded=set(d.rows)-changed,
        pair_filter=lambda a,b:d.rows[a][4]==d.rows[b][4],pack=mesh.encode_compact)
    report['national_fronts']=rebuild(d,changed)
    print('Geographic and national front fits complete',flush=True)
    changed.update(report['national_fronts']['changed_ids']);extra=changed-selected;selected.update(extra)
    report['original_ids']=sorted(selected);report['changed_ids']=sorted(changed)
    report['front_neighbours']=sorted(extra)
    for p in extra:report['states'][p]='Front neighbour'
    shapes={p:mesh.geometry(rings) for p,rings in d.geometry['polygons'].items()}
    update_links(d,oldrows,changed,shapes,report,original)
    update_catalogs(d,oldrows,changed,shapes,report)
    d.validate()
    report.update(release='v218',method='Regional bounded organic remesh followed by paired geographic/cartographic national-front rebuilding',source_sha256=expected,
        budgets=dict(before=before,targets=dict(before),after={k:sum(report['states'][p]==k for p in changed) for k in before}),
        region_source_ids={k:sorted(p for p,v in members.items() if v==k) for k in before},protected=protected,
        before=len(selected),after=len(changed),world_total=len(d.rows),new_ids=[],changed_ids=sorted(changed))
    for k,n in before.items():assert report['budgets']['after'][k]<=math.floor(n*1.15)
    for k in ('district_of_columbia','source_url','coastal_extension'):report.pop(k,None)
    folder=STAGE/'maps/world_1400';dump(folder/'province_polygons.json',d.geometry)
    (folder/'wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(STAGE/'report.json',report)
    for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
    print('Geometry candidate complete',len(changed),'including',len(extra),'opposite-front neighbours',flush=True)
    finish()

def update_links(d,oldrows,changed,shapes,report,original):
    def contact(p,q):return shapes[p].boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>.001
    metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
    source_shapes={};crossings={};audit=[]
    for p,r in oldrows.items():
        if r[1] in ('Sea Zone','Ocean'):continue
        for q in filter(None,r[5].split(';')):
            if q<=p or (p not in changed and q not in changed) or oldrows[q][1] in ('Sea Zone','Ocean'):continue
            for n in (p,q):
                if n not in source_shapes:source_shapes[n]=mesh.geometry(original['polygons'][n])
            distance=source_shapes[p].distance(source_shapes[q])
            if distance>1e-7:
                key='|'.join((p,q));target=report['mapped_edges'].get(key,key);crossings[target]=True
                audit.append(dict(source=key,target=target,source_distance=distance))
    report['preserved_legacy_land_links']=audit
    # Only special edges need remapping. Ordinary land contacts are geometric.
    metadata={report['mapped_edges'].get(k,k):v for k,v in metadata.items()}
    for p,r in d.rows.items():
        links=[]
        for q in filter(None,r[5].split(';')):
            key='|'.join(sorted((p,q)))
            if json.loads(r[12]).get('impassable') or json.loads(d.rows[q][12]).get('impassable'):continue
            if (p in changed or q in changed) and r[1] not in ('Sea Zone','Ocean') and d.rows[q][1] not in ('Sea Zone','Ocean') and key not in metadata and key not in crossings and not contact(p,q):continue
            links.append(q)
        r[5]=';'.join(links)
    ids=list(shapes);tree=STRtree([shapes[p] for p in ids])
    for p in changed:
        for i in tree.query(shapes[p].buffer(1e-7)):
            q=ids[int(i)]
            if p==q or d.rows[q][1] in ('Sea Zone','Ocean') or json.loads(d.rows[q][12]).get('impassable'):continue
            if contact(p,q):
                for a,b in ((p,q),(q,p)):d.rows[a][5]=';'.join(sorted(set(filter(None,d.rows[a][5].split(';')))|{b}))
    valid={'|'.join(sorted((p,q))) for p,r in d.rows.items() for q in filter(None,r[5].split(';'))}
    dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in metadata.items() if not k.startswith('WLD-') or k in valid})

def update_catalogs(d,oldrows,changed,shapes,report):
    from core.areas import partition
    from tools.geographic_names_v212 import sources,project
    areas=d.catalogs['areas.json']['maps'][d.map_id]['areas'];affected={k:v for k,v in areas.items() if changed.intersection(v['provinces'])}
    region_of={p:k for k,v in d.catalogs['regions.json']['maps'][d.map_id]['regions'].items() for p in v['provinces']}
    nodes={p for v in affected.values() for p in v['provinces']};graph={p:set(filter(None,d.rows[p][5].split(';')))&nodes for p in nodes}
    for p in nodes:
        if json.loads(d.rows[p][12]).get('impassable'):
            for q in nodes:
                if p!=q and shapes[p].boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>.001:graph[p].add(q);graph[q].add(p)
    for area in affected.values():
        for p,q in area.get('links',[]):
            if p not in changed and q not in changed:graph[p].add(q);graph[q].add(p)
    for k in affected:areas.pop(k)
    for region in sorted({region_of[p] for p in nodes}):
        local={p for p in nodes if region_of[p]==region};available={k:v for k,v in affected.items() if v['region']==region}
        for group in partition(local,graph):
            g=set(group)
            if available:
                key=max(available,key=lambda k:len(g.intersection(available[k]['provinces'])));area=copy.deepcopy(available.pop(key))
            else:
                i=1
                while (key:=f'{region}-v218-{i:03d}') in areas:i+=1
                area=dict(name=region,region=region,color='#8b9b76')
            area['provinces']=sorted(g);area['links']=[[p,q] for p in sorted(g) for q in sorted(graph[p]&g) if p<q];area.pop('exception',None)
            if len(g)<3:area['exception']='Isolated geographic component in unchanged regional envelope'
            areas[key]=area
    towns,_=sources();points=[Point(*project(d.map_id,t['lon'],t['lat'])) for t in towns];tree=STRtree(points)
    names=d.catalogs['province_names.json']['maps'][d.map_id];audit={}
    # Border-only neighbours keep their established geographic display names.
    for p in sorted(changed-set(report['front_neighbours'])):
        inside=list(tree.query(shapes[p],predicate='covers'))
        i=max(inside,key=lambda i:towns[i]['population']) if inside else int(tree.nearest(shapes[p].representative_point()))
        names[p]=towns[i]['name'];audit[p]=dict(towns[i],inside=bool(inside))
    for k,area in areas.items():
        if nodes.intersection(area['provinces']):area['name']=names[max(area['provinces'],key=lambda p:shapes[p].area)]
    for hub in d.catalogs['historical_markets.json']['maps'][d.map_id]:
        if hub['province'] in changed and hub.get('coordinates') and hub.get('placement')!='manually moved in editor':
            point=Point(*project(d.map_id,*hub['coordinates']))
            hub['province']=min((p for p in changed if not json.loads(d.rows[p][12]).get('impassable')),key=lambda p:shapes[p].distance(point))
    report.update(names=audit,affected_areas=list(affected))

def finish():
    from tools.regional_mesh_bake import bake
    bake(ROOT,STAGE,'v218')

if __name__=='__main__':finish() if '--finish' in sys.argv else main()
