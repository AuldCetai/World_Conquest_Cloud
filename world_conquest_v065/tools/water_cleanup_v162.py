"""Offline touching-water consolidation; preserve every authoritative fill ring.

Never use nearest-centre merging. Initial sea charts must match exactly; known
coastal fragments cannot reveal previously unknown ocean cells. Cache edits
only remap owner IDs and remove boundaries made internal by the merge.
"""
import base64,hashlib,json,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
MAPS=('world_1400','world_1401_1350','japan_1400','north_america')

def remap_borders(cache,old_names,new_names,aliases):
    import numpy as np
    indices={p:i for i,p in enumerate(new_names)}
    def root(p):
        while p in aliases:p=aliases[p]
        return p
    mapping=np.array([indices[root(p)] for p in old_names],dtype='i4')
    rows=np.frombuffer(zlib.decompress(base64.b64decode(cache['data'])),dtype='<f4').reshape(-1,6).copy()
    if len(rows)!=cache['count']:raise ValueError('Invalid border cache')
    rows[:,4]=mapping[rows[:,4].astype('i4')];shared=rows[:,5]>=0
    rows[shared,5]=mapping[rows[shared,5].astype('i4')]
    keep=(rows[:,5]<0)|(rows[:,4]!=rows[:,5]);removed=int((~keep).sum());rows=rows[keep]
    result=dict(cache);result.update(ids_sha256=hashlib.sha256('\n'.join(new_names).encode()).hexdigest(),count=len(rows),data=base64.b64encode(zlib.compress(rows.astype('<f4').tobytes(),9)).decode('ascii'))
    return result,removed

def consolidate(document,minimum_area=25.):
    from tools.australia_testing import geometry_tools,parts
    P,_,U=geometry_tools()
    import shapely
    from shapely.strtree import STRtree
    d=document;before=d.snapshot();old_names=sorted(d.rows)
    shapes={p:U([P(r) for r in rings]) for p,rings in d.geometry['polygons'].items() if d.rows[p][1] in ('Sea Zone','Ocean')}
    names=sorted(shapes);tree=STRtree([shapes[p] for p in names]);original=shapes.copy()
    charts=d.catalogs['regions.json']['maps'][d.map_id].get('initial_known_water',{})
    signature={p:frozenset(k for k,values in charts.items() if p in values) for p in names}
    aliases={};groups={p:[p] for p in names};skipped={}
    def root(p):
        while p in aliases:p=aliases[p]
        return p
    candidates=sorted((s.area,p) for p,s in shapes.items() if d.rows[p][1]=='Sea Zone' and s.area<minimum_area)
    try:
        for _,p in candidates:
            if p in aliases or shapes[p].area>=minimum_area:continue
            s=shapes[p];choices=[]
            for q in {root(names[int(i)]) for i in tree.query(s.buffer(.000002))}-{p}:
                if signature[p]!=signature[q]:continue
                if d.rows[q][1]=='Ocean':
                    land_neighbors={root(n) for n in filter(None,d.rows[p][5].split(';')) if d.rows[root(n)][1] not in ('Sea Zone','Ocean')}
                    if land_neighbors-set(filter(None,d.rows[q][5].split(';'))):continue
                t=shapes[q]
                if s.distance(t)>.000002:continue
                shared=shapely.intersection(shapely.set_precision(s,.000001).boundary,shapely.set_precision(t,.000001).boundary).length
                if shared<.01:continue
                merged=shapely.union_all([s,t],grid_size=.000001)
                if len([g for g in parts(merged) if g.area>1e-8])>len([g for g in parts(t) if g.area>1e-8]):continue
                choices.append((d.rows[q][1]=='Sea Zone',shared,t.area,q))
            if not choices:
                skipped[p]='No touching materially connected neighbour with identical initial charts';continue
            q=max(choices)[-1]
            aliases[p]=q;groups[q].extend(groups.pop(p))
            # Preserve ALL original fill coordinates and cuts. No floating GEOS
            # rewrite of coasts; only province ownership of these rings changes.
            d.geometry['polygons'][q]=d.geometry['polygons'][q]+d.geometry['polygons'][p]
            shapes[q]=U([shapes[q],shapes.pop(p)])
            neighbors=set(filter(None,d.rows[q][5].split(';')))|set(filter(None,d.rows[p][5].split(';')))
            d.rows[q][5]=';'.join(sorted(neighbors));del d.rows[p];del d.geometry['polygons'][p]
        aliases={p:root(p) for p in aliases}
        for row in d.rows.values():row[5]=';'.join(sorted({aliases.get(q,q) for q in filter(None,row[5].split(';'))}-{row[0]}))
        regions=d.catalogs['regions.json']['maps'][d.map_id]
        for region in regions['regions'].values():region['provinces']=[p for p in region['provinces'] if p not in aliases]
        for key,values in charts.items():charts[key]=sorted({aliases.get(p,p) for p in values})
        profiles=d.catalogs.get('historical_demographics_1400.json',{}).get('maps',{}).get(d.map_id,{})
        for p in aliases:profiles.pop(p,None)
        removed=0
        if d.geometry.get('render_borders'):
            d.geometry['render_borders'],removed=remap_borders(d.geometry['render_borders'],old_names,sorted(d.rows),aliases)
        for key in ('render_outlines','water_boundaries','shared_edges'):d.geometry.pop(key,None)
        d.validate()
        # A precision-bounded topology check supplements byte-preserved rings.
        for q,source in groups.items():
            if len(source)>1:
                assert signature[q]==signature[source[0]]
                assert all(signature[p]==signature[q] for p in source)
                expected=U([original[p] for p in source]);assert abs(expected.area-shapes[q].area)<1e-5
        result=dict(map=d.map_id,threshold_source_square_units=minimum_area,small_before=len(candidates),aliases=aliases,remaining_small={p:why for p,why in skipped.items() if p in d.rows and shapes[p].area<minimum_area},removed_border_instances=removed,groups={q:source for q,source in groups.items() if len(source)>1},land_unchanged=True,all_original_fill_rings_preserved=True,initial_chart_signatures_unchanged=True)
        d.geometry['water_cleanup_v162']={k:v for k,v in result.items() if k not in ('groups','remaining_small')}
        return result
    except Exception:d.restore(before);raise

def main():
    from core.map_editor_document import MapDocument
    reports={};documents={}
    for m in MAPS:
        d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')
        if d.geometry.get('water_cleanup_v162'):raise ValueError('Already consolidated '+m)
        result=consolidate(d);reports[m]=result;documents[m]=d
        d.path.write_text(d.text(),encoding='utf-8');d.path.with_name('province_polygons.json').write_text(json.dumps(d.geometry,separators=(',',':')),encoding='utf-8')
        for name,payload in d.catalogs.items():(ROOT/'data/scenarios'/name).write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(m,'merged',len(result['aliases']),'retained small',len(result['remaining_small']),flush=True)
    # Preserve special edge classifications, after scenario-specific aliasing.
    path=ROOT/'data/content/wc_connection_types.json';old=json.loads(path.read_text());types={}
    for m,d in documents.items():
        aliases=reports[m]['aliases'];edges={tuple(sorted((p,q))) for p,row in d.rows.items() for q in filter(None,row[5].split(';'))}
        for key,value in old.items():
            a,b=key.split('|');edge=tuple(sorted((aliases.get(a,a),aliases.get(b,b))))
            if edge in edges:types['|'.join(edge)]='sea' if value=='sea' or types.get('|'.join(edge))=='sea' else value
    path.write_text(json.dumps(types,indent=2)+'\n',encoding='utf-8')
    live=set().union(*(set(d.rows) for d in documents.values()));lost=set().union(*(set(r['aliases']) for r in reports.values()))-live
    path=ROOT/'data/content/wc_location_names.txt';lines=path.read_text(encoding='utf-8-sig').splitlines();path.write_text('\n'.join(line for line in lines if '|' not in line or line.split('|',1)[0].strip() not in lost)+'\n',encoding='utf-8')
    path=ROOT/'data/content/wc_map_registry.json';registry=json.loads(path.read_text())
    for entry in registry['maps']:
        d=documents[entry['id']];entry.update(province_count=len(d.rows),land_province_count=sum(row[1] not in ('Sea Zone','Ocean') for row in d.rows.values()),ocean_location_count=sum(row[1]=='Ocean' for row in d.rows.values()),description='v162 touching small sea-zone consolidation; v161 historical land ownership retained.')
    path.write_text(json.dumps(registry,indent=2)+'\n',encoding='utf-8')
    (ROOT/'validation_current/water_cleanup_v162.json').write_text(json.dumps(reports,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
