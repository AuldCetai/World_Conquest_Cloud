"""Offline organic Germany expansion and Low Countries shared national fronts."""
import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.national_only_v220 import rebuild
from tools.cleanup_fronts_v221 import exact_pack
from tools.southward_v216 import dump
from tools.us_states_v186 import geometry,projected,U
from tools.geographic_borders_v166 import naturalize
from core.map_editor_document import MapDocument
from shapely.geometry import shape,Point
MAP='world_1400';STAGE=ROOT/'validation_current/german_v222_candidate'
def stage_for(m):
    assert m==MAP
    return STAGE

def main():
    if '--bake' in sys.argv:
        from tools.regional_mesh_bake import bake
        bake(ROOT,STAGE,'v222',map_id=MAP);return
    path=ROOT/f'maps/{MAP}/province_polygons.json';digest=hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest==json.loads((ROOT/'BASELINE_V221.json').read_text(encoding='utf-8'))['sha256'][f'maps/{MAP}/province_polygons.json']
    import shapefile
    from tools.regional_rebuild_v187 import SOURCE
    wanted={'Germany':'Germany','Netherlands':'Low Countries','Belgium':'Low Countries','Luxembourg':'Low Countries'};groups={}
    for record in shapefile.Reader(str(SOURCE)).iterShapeRecords():
        name=record.record.as_dict()['ADMIN']
        if name in wanted:groups.setdefault(wanted[name],[]).append(projected(MAP,shape(record.shape.__geo_interface__)))
    masks={key:U(values) for key,values in groups.items()};d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');members={}
    for p,r in d.rows.items():
        if r[1] in ('Sea Zone','Ocean') or json.loads(r[12]).get('impassable'):continue
        for label,mask in masks.items():
            if mask.covers(Point(*map(float,r[2:4]))):members[p]=label;break
    from tools import us_states_v186 as mesh
    from core.province_names import next_id
    from collections import Counter
    selected=set(members);german={p for p in members if members[p]=='Germany'}
    original=copy.deepcopy(d.geometry);oldrows=copy.deepcopy(d.rows)
    allocations={}
    for key in sorted({(oldrows[p][4],json.loads(oldrows[p][10])['tag']) for p in german}):
        ids=[p for p in german if (oldrows[p][4],json.loads(oldrows[p][10])['tag'])==key]
        pieces=sorted(mesh.parts(U([geometry(original['polygons'][p]) for p in ids])),key=lambda g:-g.area)
        for p in ids:
            pt=Point(*map(float,oldrows[p][2:4]));i=next(i for i,g in enumerate(pieces) if g.covers(pt))
            allocations[p]=f'Germany|{key[0]}|{key[1]}|{i:03d}'
    zones={k:U([geometry(original['polygons'][p]) for p in allocations if allocations[p]==k]) for k in sorted(set(allocations.values()))}
    targets=Counter(allocations.values());base=dict(targets)
    for _ in range(21):
        candidates=[k for k,g in zones.items() if g.area/(targets[k]+1)>=12]
        assert candidates,'No safe room for additional provinces'
        k=max(candidates,key=lambda k:zones[k].area/(targets[k]+1));targets[k]+=1
    assert len(german)==68 and sum(targets.values())==89
    counts={(k,(oldrows[p][4],json.loads(oldrows[p][10])['tag'])):targets[k] for p,k in allocations.items()}
    restore,reference,organic,encoder=mesh.restore_island_links,mesh.SOURCE,mesh.organic_cells,mesh.encode_compact
    mesh.restore_island_links=lambda *args:{};mesh.SOURCE=path;mesh.encode_compact=exact_pack
    def safe_cells(*args,**kw):
        kw.update(minimum_area=12,roughness=1.,bounded_edges=True)
        result=organic(*args,**kw)
        assert abs(sum(g.area for g in result[1])-U(result[1]).area)<1e-6
        return result
    mesh.organic_cells=safe_cells
    try:
        report=mesh.author(d,regional=(german,zones),targets=dict(targets),memberships=allocations,group_counts=counts,
            finalize_cache=False,integer_seeds=True,maximum_curve=1.1,partition_directory=STAGE/'regional_partitions',national_borders=False)
    finally:mesh.restore_island_links=restore;mesh.SOURCE=reference;mesh.organic_cells=organic;mesh.encode_compact=encoder
    assert not report['removed_ids'] and len(report['new_ids'])==21
    renames={};reserved=set(oldrows)
    # The source high-water ID remains reserved even when an earlier merge retired it.
    for p in report['new_ids']:
        q=next_id(reserved,MAP);reserved.add(q);renames[p]=q
    def convert(v):
        if isinstance(v,str):return renames.get(v,v)
        if isinstance(v,list):return [convert(x) for x in v]
        if isinstance(v,dict):return {renames.get(k,k):convert(x) for k,x in v.items()}
        return v
    d.rows={renames.get(p,p):convert(r) for p,r in d.rows.items()}
    for r in d.rows.values():r[5]=';'.join(sorted(renames.get(q,q) for q in filter(None,r[5].split(';'))))
    d.geometry['polygons']={renames.get(p,p):v for p,v in d.geometry['polygons'].items()};d.catalogs=convert(d.catalogs);report=convert(report)
    report['mapped_edges']={k:'|'.join(sorted(renames.get(p,p) for p in v.split('|'))) for k,v in report['mapped_edges'].items()}
    report['allocation_states']=dict(report['states']);regional=set(report['changed_ids']);selected=(selected-german)|regional
    from tools.regional_fragments import preserve_islets
    report['islets_preserved_whole']=preserve_islets(d.geometry,original,d.rows,german,regional)
    eligible=selected|{q for p in selected for q in filter(None,d.rows[p][5].split(';')) if d.rows[q][1] not in ('Sea Zone','Ocean') and not json.loads(d.rows[q][12]).get('impassable')}
    guides=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    guides=[f for f in guides if any(-6<=x<=16 and 46<=y<=56 for x,y in f['coordinates'])]
    fits=naturalize(d,guides,limit=len(selected),excluded=set(d.rows)-eligible,pair_filter=lambda a,b:d.rows[a][4]!=d.rows[b][4] and bool({a,b}&selected),pack=exact_pack)
    fronts=rebuild(d,selected=selected,precision=1e-9,exclude_pairs=[e['provinces'] for e in fits]);fronts['geographic_fits']=fits
    changed=regional|{p for p in eligible if p not in original['polygons'] or not geometry(original['polygons'][p]).equals(geometry(d.geometry['polygons'][p]))}
    extra=changed-regional;report['front_neighbours']=sorted(extra)
    report['states']={p:'Germany' for p in regional}
    for p in extra:report['states'][p]=members.get(p,'Front neighbour')
    report.update(release='v222',map=MAP,source_sha256=digest,changed_ids=sorted(changed),selected_ids=sorted(selected),selected_regions={'Germany':sorted(regional),'Low Countries':sorted(p for p,v in members.items() if v=='Low Countries')},region_source_ids={'Germany':sorted(german)},original_ids=sorted((changed-set(report['new_ids']))),national_fronts=fronts,geographic_province_fits=[],budgets={'Germany':{'before':68,'after':89},'Low Countries':{'before':11,'after':11}},policy='Joint organic regional Germany rebuild plus paired national outlines, no owner exemption; coast/water preserved.')
    from tools import regional_rebuild_v219 as support
    support.STAGE=STAGE
    shapes={p:geometry(v) for p,v in d.geometry['polygons'].items()}
    support.update_links(d,oldrows,changed,shapes,report,original)
    # Include new cells when repartitioning only affected Areas.
    for p in report['new_ids']:
        donor=max(report['overlap_areas'][p],key=report['overlap_areas'][p].get)
        areas=d.catalogs['areas.json']['maps'][MAP]['areas']
        next(a for a in areas.values() if donor in a['provinces'])['provinces'].append(p)
        markets=d.catalogs['historical_markets.json'].get('assignments',{}).get(MAP,{})
        if donor in markets:markets[p]=markets[donor]
    support.update_catalogs(d,oldrows,changed,shapes,report,release='v222')
    d.validate();dump(STAGE/f'maps/{MAP}/province_polygons.json',d.geometry)
    (STAGE/f'maps/{MAP}/wc_world_map.txt').write_text(d.text().replace('v202 editor export','v222 editor export'),encoding='utf-8');dump(STAGE/'report.json',report)
    for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
    print('Germany 68 -> 89; national fits',len(fits),len(fronts['cartographic_fits']),'changed',len(changed),flush=True)
if __name__=='__main__':main()
