"""Revisit all previously rebuilt World national outlines, staged before install."""
import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.southward_v216 import dump
from tools import us_states_v186 as mesh
from tools.national_fronts import rebuild
from core.map_editor_document import MapDocument
STAGE=ROOT/'validation_current/national_fronts_v217_candidate'

def main():
    expected=json.loads((ROOT/'BASELINE_V216.json').read_text(encoding='utf-8'))['sha256']['maps/world_1400/province_polygons.json']
    assert hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest()==expected,'Run this release-specific author only against the preserved v216 source'
    d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt')
    original=copy.deepcopy(d.geometry)
    report=rebuild(d)
    changed=set(report['changed_ids']);assert changed
    print('Fronts:',len(report['geographic_fits']),'geographic,',len(report['cartographic_fits']),'cartographic;',len(changed),'provinces',flush=True)
    # Pair splits preserve the union and the end points of every edge, so all
    # source adjacencies, water links and province fields remain valid.
    d.validate()
    report.update(release='v217',map='world_1400',new_ids=[],states={p:d.rows[p][1] for p in changed},source_sha256=hashlib.sha256((ROOT/'maps/world_1400/province_polygons.json').read_bytes()).hexdigest())
    folder=STAGE/'maps/world_1400';dump(folder/'province_polygons.json',d.geometry)
    (folder/'wc_world_map.txt').write_bytes((ROOT/'maps/world_1400/wc_world_map.txt').read_bytes())
    dump(STAGE/'report.json',report)
    shapes={p:mesh.geometry(d.geometry['polygons'][p]) for p in changed}
    cache=original['land_raster_cache']
    # Changed provinces are scattered worldwide. Include direct spatial cache
    # neighbours only, rather than unioning every continent's fill mesh.
    from shapely.strtree import STRtree
    ids=list(cache['polygons']);cached=[mesh.geometry(cache['polygons'][p]) for p in ids];tree=STRtree(cached)
    adjacency={p:set() for p in changed}
    for edit in report['geographic_fits']+report['cartographic_fits']:
        a,b=edit['provinces'];adjacency[a].add(b);adjacency[b].add(a)
    groups=[];seen=set()
    for p in sorted(changed):
        if p in seen:continue
        group=set();todo=[p]
        while todo:
            q=todo.pop()
            if q in group:continue
            group.add(q);todo.extend(adjacency[q]-group)
        seen.update(group);groups.append(group)
    # Each connected edit component has its own unchanged union. Bake these
    # independently: a map-wide Boolean/audit of unrelated continents adds
    # minutes without improving the preserved source-support guarantee.
    result=dict(cache,polygons=dict(cache['polygons']));audits=[]
    for index,group in enumerate(groups):
        near=set(group)
        for p in group:near.update(ids[int(i)] for i in tree.query(shapes[p].envelope.buffer(2)))
        local=dict(original,land_raster_cache=dict(cache,polygons={p:cache['polygons'][p] for p in near}))
        baked=mesh.remesh_cache(local,d.geometry,group,{p:shapes[p] for p in group})
        result['polygons'].update({p:baked['polygons'][p] for p in group})
        audits.append(dict(ids=sorted(group),boundary_rounding_audit=baked.get('boundary_rounding_audit')))
        if index%20==0:print('Baked front component',index+1,'/',len(groups),flush=True)
    report['fill_components']=audits
    from tools.compact_land_fills_v195 import compact
    for p in changed:result['polygons'][p]=compact(result['polygons'][p])[0]
    land={p:d.geometry['polygons'][p] for p in result['polygons']}
    result['source_sha256']=hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    result['authoring_release']='v217';d.geometry['land_raster_cache']=result;dump(folder/'province_polygons.json',d.geometry)
    from tools import build_render_outlines
    prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:report['borders']=build_render_outlines.build('world_1400')
    finally:build_render_outlines.ROOT=prior
    dump(STAGE/'report.json',report);print('Candidate complete',flush=True)

if __name__=='__main__':main()
