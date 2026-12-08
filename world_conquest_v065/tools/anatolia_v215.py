"""Offline, staged Anatolian regional remesh. No runtime geometry generation."""
import copy,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools import us_states_v186 as mesh
from tools.geographic_names_v212 import geographic,project,sources
from core.map_editor_document import MapDocument
from core.province_names import next_id
from shapely.geometry import Point
from shapely.strtree import STRtree
from core.areas import partition

STAGE=ROOT/'validation_current/anatolia_v215_candidate'
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')

def preserve_islets(payload,original,rows,selected,changed):
    old={p:mesh.geometry(original['polygons'][p]) for p in selected};new={p:mesh.geometry(payload['polygons'][p]) for p in changed};edits=[]
    for tag in sorted({rows[p][4] for p in changed}):
        front=mesh.U([g for p,g in old.items() if rows[p][4]==tag]);local=[p for p in changed if rows[p][4]==tag]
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
    original=json.loads((ROOT/'maps/world_1400/province_polygons.json').read_text());folder=STAGE/'maps/world_1400'
    payload=json.loads((folder/'province_polygons.json').read_text());report=json.loads((STAGE/'report.json').read_text());selected=set(report['original_ids']);changed=set(report['changed_ids'])
    assert hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256'],'Resume against the original v214 source geometry, not the integrated map'
    shapes={p:mesh.geometry(payload['polygons'][p]) for p in changed};box=mesh.U(list(shapes.values())).envelope.buffer(2)
    # Bounded offline mask: include every old fill intersecting the regional
    # guard. Unchanged distant continents never enter an expensive union.
    cache=original['land_raster_cache'];near={p:r for p,r in cache['polygons'].items() if any(box.intersects(mesh.P(ring)) for ring in r)}
    local=dict(original,land_raster_cache=dict(cache,polygons=near))
    result=mesh.remesh_cache(local,payload,selected,shapes)
    result['polygons']={**{p:r for p,r in cache['polygons'].items() if p not in selected},**result['polygons']}
    land={p:payload['polygons'][p] for p in result['polygons']};result['source_sha256']=hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    result['authoring_release']='v215';payload['land_raster_cache']=result;dump(folder/'province_polygons.json',payload)
    from tools import build_render_outlines
    previous=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:report['borders']=build_render_outlines.build('world_1400')
    finally:build_render_outlines.ROOT=previous
    dump(STAGE/'report.json',report);print('CANDIDATE COMPLETE',report['before'],'->',report['after'],flush=True)

def main():
    d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');oldrows=copy.deepcopy(d.rows);original=copy.deepcopy(d.geometry)
    assert len(d.rows)==3629,'This release-specific author requires the v214 source map; do not add six twice'
    # Whole Asian mainland provinces only: preserve Thrace, the Aegean islands,
    # Georgia, Syria/Mesopotamia and all water. The footprint is never expanded.
    excluded={'WLD-000692','WLD-002779','WLD-000763','WLD-000682','WLD-000761','WLD-000759','WLD-000664','WLD-003529','WLD-002472','WLD-000990','WLD-003098','WLD-000995','WLD-000987','WLD-002762','WLD-003519'}
    selected=set()
    for p,r in d.rows.items():
        lon,lat=geographic(d.map_id,*map(float,r[2:4]))
        if 26<lon<44.5 and 36<lat<42.1 and p not in excluded and r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable'):selected.add(p)
    old={p:mesh.geometry(original['polygons'][p]) for p in selected};mask=mesh.U(list(old.values()))
    # Regional Voronoi sites relax across the entire same-owner footprint, not
    # recursive splits of the old cells. One curved edge is shared by both sides.
    # This older author assumes exact float equality for shared contact tests.
    # Reconcile contacts below before treating any inland cell as an island.
    restore=mesh.restore_island_links;mesh.restore_island_links=lambda *args:{}
    reference=mesh.SOURCE;mesh.SOURCE=ROOT/'maps/world_1400/province_polygons.json'
    organic=mesh.organic_cells
    def safe_cells(*args,**kw):
        kw['minimum_area']=max(12,kw.get('minimum_area',0));kw['roughness']=1.;return organic(*args,**kw)
    mesh.organic_cells=safe_cells
    try:report=mesh.author(d,regional=(selected,{'Anatolia':mask}),targets={'Anatolia':len(selected)+6},prefix='ANAT215',finalize_cache=False,integer_seeds=True,maximum_curve=1.4)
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
    # Fine bends are generated ONCE on the shared organic edge network, with
    # fixed endpoints. No per-cell coordinate warping or independent jitter.
    report['islets_preserved_whole']=preserve_islets(d.geometry,original,d.rows,selected,changed)
    shapes.update({p:mesh.geometry(d.geometry['polygons'][p]) for p in changed})
    def contact(p,q):
        return shapes[p].boundary.intersection(shapes[q].boundary.buffer(1e-7)).length>.001
    # Drop obsolete ordinary land contacts; leave special crossing links intact.
    metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text())
    for p,r in d.rows.items():
        links=[]
        for q in filter(None,r[5].split(';')):
            key='|'.join(sorted((p,q)))
            if (p in changed or q in changed) and r[1] not in ('Sea Zone','Ocean') and d.rows[q][1] not in ('Sea Zone','Ocean') and key not in metadata and not contact(p,q):continue
            links.append(q)
        r[5]=';'.join(links)
    spatial=STRtree(list(shapes.values()));shape_ids=list(shapes)
    for p in changed:
        for i in spatial.query(shapes[p].buffer(1e-7)):
            q=shape_ids[int(i)]
            if p==q or d.rows[q][1] in ('Sea Zone','Ocean') or json.loads(d.rows[q][12]).get('impassable'):continue
            if contact(p,q):
                for a,b in ((p,q),(q,p)):d.rows[a][5]=';'.join(sorted(set(filter(None,d.rows[a][5].split(';')))|{b}))
    # Repartition only Areas touching this edit. All unrelated names/IDs survive.
    areas=d.catalogs['areas.json']['maps'][d.map_id]['areas'];affected={k:v for k,v in areas.items() if changed.intersection(v['provinces'])}
    region_of={p:k for k,v in d.catalogs['regions.json']['maps'][d.map_id]['regions'].items() for p in v['provinces']}
    nodes=set(report['new_ids'])|{p for v in affected.values() for p in v['provinces']}
    graph={p:set(filter(None,d.rows[p][5].split(';')))&nodes for p in nodes}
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
                while (key:=f'{region}-v215-{i:03d}') in areas:i+=1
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
        names[p]=towns[i]['name'];name_audit[p]=dict(towns[i],inside=bool(inside))
    for k,a in areas.items():
        if nodes.intersection(a['provinces']):a['name']=names[max(a['provinces'],key=lambda p:shapes[p].area)]
    # Refit affected market points only; retain IDs and all remote memberships.
    for hub in d.catalogs['historical_markets.json']['maps'][d.map_id]:
        if hub['province'] in changed and hub.get('coordinates') and hub.get('placement')!='manually moved in editor':
            point=Point(*project(d.map_id,*hub['coordinates']));hub['province']=min(changed,key=lambda p:shapes[p].distance(point))
    d.validate()
    report.update(release='v215',method='Whole-region relaxed organic cells; original owner/controller fronts and coast fixed',source_sha256=hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest(),names=name_audit,affected_areas=list(affected),new_ids=sorted(renames.values()))
    for k in ('district_of_columbia','source_url','coastal_extension'):report.pop(k,None)
    folder=STAGE/'maps/world_1400';dump(folder/'province_polygons.json',d.geometry);(folder/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
    # Save the small checkpoint before the more expensive one-time fill mesh.
    dump(STAGE/'report.json',report)
    for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
    finish()

def repair_checkpoint():
    original=json.loads((ROOT/'maps/world_1400/province_polygons.json').read_text());folder=STAGE/'maps/world_1400';payload=json.loads((folder/'province_polygons.json').read_text());report=json.loads((STAGE/'report.json').read_text())
    rows={r[0]:r for line in (folder/'wc_world_map.txt').read_text().splitlines() if '|' in line and not line.startswith(';') for r in [[v.strip() for v in line.split('|')]]}
    report['islets_preserved_whole']=preserve_islets(payload,original,rows,set(report['original_ids']),set(report['changed_ids']));dump(folder/'province_polygons.json',payload);dump(STAGE/'report.json',report);finish()

if __name__=='__main__':repair_checkpoint() if '--repair' in sys.argv else finish() if '--finish' in sys.argv else main()
