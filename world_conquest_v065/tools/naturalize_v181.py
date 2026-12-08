"""Offline river/lake/mountain fitting of existing province pairs."""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.geographic_borders_v166 import naturalize,P,U,Point,project
from tools.australia_testing import parts
from tools.compact_water_v160 import encode_compact
from tools.remove_microprovinces_v180 import micro
from core.map_editor_document import MapDocument

MAPS=('world_1400','north_america','japan_1400')
STAGE=ROOT/'validation_current/natural_v181_candidate'


def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')


def geometry(rings):return U([P(r).buffer(0)for r in rings])


def patch_fills(payload,source,changes):
    """Repartition existing coverage, never extend its coastline/outer guard."""
    if not changes:return []
    old=source['land_raster_cache'];fills=copy.deepcopy(old['polygons'])
    radius=max(old['radius'],.001);audits=[]
    for change in changes:
        a,b=change['provinces'];mask=U([geometry(fills[n])for n in(a,b)])
        shapes={n:geometry(payload['polygons'][n])for n in(a,b)}
        buffers={n:shapes[n].buffer(radius,join_style=3)for n in(a,b)}
        uncovered=mask.difference(U(list(buffers.values())))
        for n in(a,b):
            # Keep original fill cuts, important for stable float32 rasterization.
            clipped=[]
            for q in(a,b):
                for ring in old['polygons'][q]:
                    clipped.extend(encode_compact(P(ring).buffer(0).intersection(buffers[n])))
            clipped.extend(encode_compact(uncovered.intersection(geometry(old['polygons'][n]))))
            fills[n]=clipped
        error=mask.symmetric_difference(U([geometry(fills[n])for n in(a,b)])).area
        assert error<1e-6,(a,b,'raster coverage changed',error)
        audits.append(dict(provinces=[a,b],union_error=error))
    land={n:payload['polygons'][n]for n in fills}
    digest=hashlib.sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    payload['land_raster_cache']=dict(old,radius=radius,source_sha256=digest,polygons=fills)
    return audits


def stage():
    baseline=json.loads((ROOT/'BASELINE_V180.json').read_text(encoding='utf-8'))
    features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    physical=[f for f in features if f['kind']in('river','lake shore','mountain axis','coarse mountain axis')]
    modern=[f for f in features if f['kind']in('modern country boundary','modern province boundary')]
    reports={}
    for m in MAPS:
        for f in('wc_world_map.txt','province_polygons.json'):
            rel=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],rel
        d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');source=copy.deepcopy(d.geometry)
        original={n:geometry(rs)for n,rs in source['polygons'].items()if d.rows[n][1]not in('Sea Zone','Ocean')}
        excluded=[n for n,g in original.items()if g.area<32 or micro(g)or json.loads(d.rows[n][12]).get('uninhabited')]
        proposed=naturalize(d,physical,limit=32 if m=='world_1400'else 12,excluded=excluded)
        for change in proposed:change['reference_class']='physical'
        used={n for change in proposed for n in change['provinces']}
        same_owner=lambda a,b:d.rows[a][4]!='Neutral'and d.rows[a][4]==d.rows[b][4]and json.loads(d.rows[a][10])['tag']==json.loads(d.rows[b][10])['tag']
        administrative=naturalize(d,modern,limit=24 if m=='world_1400'else 8,excluded=set(excluded)|used,pair_filter=same_owner)
        for change in administrative:change['reference_class']='modern internal guide'
        proposed.extend(administrative)
        changes=[];rejected=[];guide_cache={}
        for change in proposed:
            names=change['provinces'];new={n:geometry(d.geometry['polygons'][n])for n in names}
            safe=all(not micro(new[n])and len(parts(new[n]))<=len(parts(original[n]))for n in names)
            for c in d.countries['countries']:
                cap=c.get('capital_provinces',{}).get(m)
                if cap in names and c.get('capital_coordinates'):
                    p=Point(*project(m,*c['capital_coordinates'][::-1]))
                    if original[cap].covers(p)and not new[cap].covers(p):safe=False
            key=(change['feature'],change['kind'])
            if key not in guide_cache:
                from shapely.geometry import LineString
                guide_cache[key]=U([LineString([project(m,*p)for p in f['coordinates']])for f in features if(f['name'],f['kind'])==key])
            guide=guide_cache[key];distances=[]
            for shapes in(original,new):
                shared=shapes[names[0]].boundary.intersection(shapes[names[1]].boundary)
                distances.append(sum(guide.distance(shared.interpolate(t/20,normalized=True))for t in range(1,20))/19)
            change['mean_guide_distance_before'],change['mean_guide_distance_after']=distances
            if distances[1]>=distances[0]:safe=False;change['reason']='Guide distance did not improve'
            if not safe:
                for n in names:d.geometry['polygons'][n]=source['polygons'][n]
                rejected.append(change);continue
            error=U([original[n]for n in names]).symmetric_difference(U(list(new.values()))).area
            assert error<1e-6
            assert new[names[0]].intersection(new[names[1]]).area<1e-6
            change['union_error']=error;changes.append(change)
        # Reject even visually small changes to third-neighbour contacts.
        from shapely.strtree import STRtree
        names=sorted(original);tree=STRtree([original[n]for n in names])
        current={n:geometry(d.geometry['polygons'][n])if d.geometry['polygons'][n]!=source['polygons'][n]else g for n,g in original.items()}
        again=True
        while again:
            again=False
            for change in changes[:]:
                safe=True
                for n in change['provinces']:
                    near={names[int(i)]for i in tree.query(U([original[n],current[n]]))}-{n}
                    before={q for q in near if original[n].boundary.intersection(original[q].boundary).length>.001}
                    after={q for q in near if current[n].boundary.intersection(current[q].boundary).length>.001}
                    if before!=after:safe=False
                if not safe:
                    for n in change['provinces']:d.geometry['polygons'][n]=source['polygons'][n];current[n]=original[n]
                    changes.remove(change);rejected.append(dict(change,reason='Third-neighbour topology changed'));again=True
        report=dict(changes=changes,rejected=rejected,pairs=len(changes),changed_provinces=2*len(changes),location_data_unchanged=True)
        report['raster_audits']=patch_fills(d.geometry,source,changes)
        d.validate();out=STAGE/f'maps/{m}';dump(out/'province_polygons.json',d.geometry)
        (out/'wc_world_map.txt').write_bytes(d.path.read_bytes());reports[m]=report
        print(m,len(changes),'pairs',json.dumps([c['feature']for c in changes],ensure_ascii=True),flush=True)
    from tools import build_render_outlines
    prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:
        for m in MAPS:
            if reports[m]['changes']:reports[m]['borders']=build_render_outlines.build(m)
    finally:build_render_outlines.ROOT=prior
    dump(STAGE/'report.json',reports)


def install():
    baseline=json.loads((ROOT/'BASELINE_V180.json').read_text(encoding='utf-8'))
    reports=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
    for m in MAPS:
        for f in('wc_world_map.txt','province_polygons.json'):
            rel=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],rel
    for m in MAPS:
        if reports[m]['changes']:(ROOT/f'maps/{m}/province_polygons.json').write_bytes((STAGE/f'maps/{m}/province_polygons.json').read_bytes())
    dump(ROOT/'validation_current/naturalization_v181.json',reports)


if __name__=='__main__':install()if'--install'in sys.argv else stage()
