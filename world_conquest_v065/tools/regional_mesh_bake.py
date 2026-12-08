"""Bounded offline cache baking for regional remeshes, including added IDs, and paired fronts."""
import hashlib,json
from shapely.geometry import box
from shapely.strtree import STRtree
from tools import us_states_v186 as mesh
from tools.southward_v216 import dump

def component_source_ids(group,original_ids,overlaps):
    """Include retired donors when a regional rebuild reduces province count."""
    return (set(group) | {donor for p in group for donor in overlaps.get(p,{})}) & set(original_ids)


def conserved_groups(report,rows):
    """Group live targets by their full source lineage, including retired donors."""
    changed=set(report['changed_ids'])
    parent={p:p for p in changed}
    def find(p):
        while parent[p]!=p:parent[p]=parent[parent[p]];p=parent[p]
        return p
    def join(a,b):parent[find(a)]=find(b)
    allocations={}
    for p in changed:
        if p in report['front_neighbours']:continue
        key=(report['allocation_states'][p],rows[p][4],json.loads(rows[p][10])['tag'])
        if key in allocations:join(p,allocations[key])
        else:allocations[key]=p
    for edit in report['national_fronts']['geographic_fits']+report['national_fronts']['cartographic_fits']+report['geographic_province_fits']:
        join(*edit['provinces'])
    for edit in report['islets_preserved_whole']:
        if edit.get('from_province') in parent and edit['province'] in parent:join(edit['province'],edit['from_province'])
    for group in report.get('bake_groups',[]):
        for p in group[1:]:join(group[0],p)
    # Shared source donors connect both sides of merges and border transfers.
    # This retains independently conserved components without forcing remote
    # continents through one enormous fill-support union.
    donor_targets={}
    for p in changed:
        for donor in report.get('overlap_areas',{}).get(p,{}):
            if donor in parent:join(p,donor)
            if donor in donor_targets:join(p,donor_targets[donor])
            else:donor_targets[donor]=p
    groups={}
    for p in changed:groups.setdefault(find(p),set()).add(p)
    return groups


def bake(root,stage,release,map_id='world_1400',build_borders=True):
    folder=stage/f'maps/{map_id}'
    original=json.loads((root/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
    report=json.loads((stage/'report.json').read_text(encoding='utf-8'))
    assert hashlib.sha256((root/f'maps/{map_id}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256'],'Use the original comparison source'
    payload=json.loads((folder/'province_polygons.json').read_text(encoding='utf-8'));changed=set(report['changed_ids'])
    rows={r[0]:r for line in (folder/'wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}
    groups=conserved_groups(report,rows)
    cache=original['land_raster_cache'];ids=list(cache['polygons'])
    # Conservative boxes avoid dissolving every source triangle for an index.
    envelopes=[]
    for p in ids:
        points=[xy for ring in cache['polygons'][p] for xy in ring]
        envelopes.append(box(min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)))
    tree=STRtree(envelopes);shapes={p:mesh.geometry(payload['polygons'][p]) for p in changed}
    actual={p for p in changed if p not in original['polygons'] or not shapes[p].equals(mesh.geometry(original['polygons'][p]))}
    result=dict(cache,polygons=dict(cache['polygons']));audits=[]
    for index,group in enumerate(sorted(groups.values(),key=lambda g:min(g))):
        old_group=component_source_ids(group,original['polygons'],report.get('overlap_areas',{}));source=mesh.U([mesh.geometry(original['polygons'][p]) for p in old_group]);target=mesh.U([shapes[p] for p in group]);error=source.symmetric_difference(target).area
        assert error<1e-6,('Bake component does not preserve its union',sorted(group),error)
        near=set(group)
        for p in group:near.update(ids[int(i)] for i in tree.query(shapes[p].envelope.buffer(2)))
        local=dict(original,land_raster_cache=dict(cache,polygons={p:cache['polygons'][p] for p in near if p in cache['polygons']}))
        diagnostic=stage/f'fill_component_{index:03d}'
        try:
            saved=diagnostic/'fill_audit_checkpoint.json'
            if saved.exists() and (diagnostic/'cache_audit_checkpoint.json').exists():
                state=json.loads(saved.read_text(encoding='utf-8'))
                signature=hashlib.sha256(''.join(p+shapes[p].wkb_hex for p in sorted(group)).encode()).hexdigest()
                if state['source_signature']==cache['source_sha256'] and state['layout_signature']==signature:
                    raise AssertionError('Resume unsupported conversion checkpoint')
            baked=mesh.remesh_cache(local,payload,old_group,{p:shapes[p] for p in group},diagnostics=diagnostic)
        except AssertionError as failure:
            # Geometry already passed the independent unchanged-union check.
            # Clamp conversion output to the authoritative source support;
            # retain every existing audit threshold and re-run the full audit.
            checkpoint=diagnostic/'cache_audit_checkpoint.json'
            if not checkpoint.exists() or 'unsupported' not in str(failure).lower():raise
            from shapely import from_wkb
            from shapely.prepared import prep
            from tools.southern_prototype_v185 import ensure_cache_coverage,fill_support,support_union
            from tools.compact_water_v160 import encode_compact
            state=json.loads(checkpoint.read_text(encoding='utf-8'));baked=state['cache'];allowed=from_wkb(state['allowed_wkb']);prepared=prep(allowed)
            before=support_union([fill_support(baked['polygons'][p]) for p in group]);clipped=0
            for p in group:
                rings=[]
                for ring in baked['polygons'][p]:
                    polygon=mesh.P(ring)
                    if prepared.covers(polygon):rings.append(ring);continue
                    cut=polygon.intersection(allowed);encoded=encode_compact(cut)
                    assert mesh.geometry(encoded).symmetric_difference(cut).area<1e-8
                    rings.extend(encoded);clipped+=1
                baked['polygons'][p]=rings
            ensure_cache_coverage(local,baked,old_group,{p:shapes[p] for p in group},allowed=allowed,allowed_is_stable=True)
            baked['exact_source_clip']=dict(rings=clipped,unsupported_area_removed=before.difference(allowed).area,reason='Positive-ring conversion clipped to source; audit tolerances unchanged')
            print('Exact source-support clip',baked['exact_source_clip'],flush=True)
        result['polygons'].update({p:baked['polygons'][p] for p in group&actual})
        audits.append(dict(ids=sorted(group),coverage_error=error,boundary_rounding_audit=baked.get('boundary_rounding_audit'),exact_source_clip=baked.get('exact_source_clip')))
        print('Baked regional component',index+1,'/',len(groups),'provinces',len(group),flush=True)
    from tools.compact_land_fills_v195 import compact
    for p in sorted(actual):result['polygons'][p]=compact(result['polygons'][p])[0]
    for p in report.get('removed_ids',[]):result['polygons'].pop(p,None)
    result['source_sha256']=hashlib.sha256(json.dumps({p:payload['polygons'][p] for p in result['polygons']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
    result['authoring_release']=release
    result['component_audit_provenance']='Current component audits are in the release report; inherited global audit describes the unchanged source support.'
    payload['land_raster_cache']=result;dump(folder/'province_polygons.json',payload)
    from tools import build_render_outlines
    previous=build_render_outlines.ROOT;build_render_outlines.ROOT=stage
    try:
        if build_borders:report['borders']=build_render_outlines.build(map_id)
    finally:build_render_outlines.ROOT=previous
    report['fill_components']=audits;report['geometry_changed_ids']=sorted(actual);report['unchanged_fill_ids_retained']=sorted(changed-actual);dump(stage/'report.json',report)
    print('Candidate complete',flush=True)
