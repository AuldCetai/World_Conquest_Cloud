"""Offline, baseline-guarded microprovince consolidation. No runtime GIS work.

Stage and audit all maintained maps before --install replaces built-in data.
Land is never merged across water or into another impassability class.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.australia_testing import geometry_tools
P,_,U=geometry_tools()
from shapely.strtree import STRtree
from core.map_editor_document import MapDocument
from tools.compact_water_v160 import encode_compact
from tools.density_history_v178 import retained_fill_cache,dump

MAPS=('world_1400','north_america','japan_1400')
STAGE=ROOT/'validation_current/micro_v180_candidate'


def metrics(g):
    points=list(g.minimum_rotated_rectangle.exterior.coords)
    sides=[math.dist(points[i],points[i+1]) for i in range(4)]
    return dict(area=g.area,width=min(sides),length=max(sides))


def micro(g):
    m=metrics(g)
    return m['area']<20 or (m['area']<80 and m['width']<2.5 and m['length']>4*m['width'])


def neighbours(shapes):
    names=sorted(shapes);tree=STRtree([shapes[n]for n in names]);links={n:set()for n in names}
    for n in names:
        for i in tree.query(shapes[n]):
            q=names[int(i)]
            if n<q and shapes[n].boundary.intersection(shapes[q].boundary).length>.001:
                links[n].add(q);links[q].add(n)
    return links


def consolidate(d):
    old=copy.deepcopy(d.rows)
    original_regions={n:key for key,region in d.catalogs['regions.json']['maps'][d.map_id]['regions'].items() for n in region['provinces']}
    land={n for n,r in old.items()if r[1]not in('Sea Zone','Ocean')}
    source={n:U([P(r).buffer(0)for r in d.geometry['polygons'][n]])for n in land}
    shapes=source.copy();adj=neighbours(shapes)
    groups={n:{n}for n in land};aliases={};steps=[]
    caps={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']}
    flags=lambda n:json.loads(d.rows[n][12])
    initial=sorted((n for n in land if micro(shapes[n])),key=lambda n:(shapes[n].area,n))
    for n in initial:
        if n not in shapes or not micro(shapes[n]):continue
        candidates=[]
        for q in adj[n]:
            if q not in shapes or flags(n).get('impassable',False)!=flags(q).get('impassable',False):continue
            if flags(n).get('uninhabited',False)!=flags(q).get('uninhabited',False):continue
            same=d.rows[n][4]==d.rows[q][4] and json.loads(d.rows[n][10])['tag']==json.loads(d.rows[q][10])['tag']
            if n in caps and (q in caps or not same):continue
            # Never replace a microprovince by an even smaller detached fragment.
            if shapes[q].area<shapes[n].area and q not in caps:continue
            distance=shapes[n].representative_point().distance(shapes[q].representative_point())
            edge=shapes[n].boundary.intersection(shapes[q].boundary).length
            candidates.append((distance,not same,-edge,q))
        if not candidates:continue
        distance,_,_,q=min(candidates)
        keep,lose=(n,q)if n in caps else(q,n)
        merged=U([shapes[n],shapes[q]])
        if not merged.is_valid:continue
        steps.append(dict(removed=lose,keep=keep,micro_source=n,micro_metrics=metrics(shapes[n]),
                          removed_owner=d.rows[lose][4],retained_owner=d.rows[keep][4],distance=distance))
        groups[keep]|=groups.pop(lose);shapes[keep]=merged;del shapes[lose]
        aliases[lose]=keep
        for a,b in list(aliases.items()):
            if b==lose:aliases[a]=keep
        nearby=(adj[n]|adj[q])-{n,q}
        for a in nearby:adj[a].difference_update((n,q));adj[a].add(keep)
        adj[keep]=nearby;del adj[lose];del d.rows[lose]

    profiles=d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]
    original_profiles=copy.deepcopy(profiles)
    for n,row in d.rows.items():
        members=groups.get(n,{n});connections=set()
        for a in members:connections.update(aliases.get(q,q)for q in filter(None,old[a][5].split(';')))
        connections.discard(n);row[5]=';'.join(sorted(connections))
        if len(members)==1:continue
        d.geometry['polygons'][n]=encode_compact(shapes[n])
        from shapely.geometry import Point
        if not shapes[n].covers(Point(*map(float,row[2:4]))):
            p=shapes[n].representative_point();row[2:4]=[str(p.x),str(p.y)]
        # Preserve all cores and claims; retained owner/controller/good stay explicit.
        for index in(9,11):
            titles={}
            for p in sorted(members-{n}):titles.update(json.loads(old[p][index]))
            titles.update(json.loads(old[n][index]));row[index]=json.dumps(titles)
        weights={p:source[p].area for p in members if p in original_profiles}
        if weights:
            total=sum(weights.values());profile=copy.deepcopy(original_profiles.get(n,original_profiles[next(iter(weights))]))
            for category in('cultures','religions'):
                values={}
                for p,w in weights.items():
                    for key,value in original_profiles[p][category].items():values[key]=values.get(key,0)+value*w/total
                profile[category]=values
            for p in members:profiles.pop(p,None)
            profiles[n]=profile
    for n in aliases:d.geometry['polygons'].pop(n,None)
    rc=d.catalogs['regions.json']['maps'][d.map_id]
    for region in rc['regions'].values():region['provinces']=sorted({aliases.get(n,n)for n in region['provinces']})
    for key,values in rc.get('initial_known_water',{}).items():rc['initial_known_water'][key]=sorted({aliases.get(n,n)for n in values})
    # Keep each survivor in its original region, avoiding duplicate membership.
    for n,members in groups.items():
        if len(members)==1:continue
        original=original_regions.get(n)
        for key,region in rc['regions'].items():
            if key!=original and n in region['provinces']:region['provinces'].remove(n)
    remaining=[]
    for n,g in shapes.items():
        if micro(g):
            sameflags=[q for q in adj[n]if all(bool(flags(n).get(k))==bool(flags(q).get(k))for k in('impassable','uninhabited'))]
            reason='Isolated island/detached source component'if not adj[n]else'Impassable/uninhabited barrier class retained'if not sameflags else'Capital seat preserved;no noncapital same-owner neighbour'
            remaining.append(dict(province=n,metrics=metrics(g),reason=reason,capital=n in caps))
    report=dict(before_land=len(land),land=len(shapes),total=len(d.rows),aliases=aliases,steps=steps,
                groups={n:sorted(v)for n,v in groups.items()if len(v)>1},remaining=remaining,retain_source_fill_parts=True)
    if aliases:
        source_geometry=_SOURCE_GEOMETRY[d.map_id]
        if 'land_raster_cache' not in source_geometry:
            source_geometry=dict(source_geometry,land_raster_cache=dict(radius=0,polygons={n:source_geometry['polygons'][n]for n in land}))
        report['land_raster_guard']=retained_fill_cache(d.geometry,source_geometry,report)
    d.validate()
    return report


_SOURCE_GEOMETRY={}


def stage():
    baseline=json.loads((ROOT/'BASELINE_V179.json').read_text(encoding='utf-8'))
    catalogs=None;reports={}
    for m in MAPS:
        for f in('wc_world_map.txt','province_polygons.json'):
            rel=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],rel
        d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');_SOURCE_GEOMETRY[m]=copy.deepcopy(d.geometry)
        if catalogs:d.catalogs=copy.deepcopy(catalogs)
        reports[m]=consolidate(d);catalogs=d.catalogs
        out=STAGE/f'maps/{m}';out.mkdir(parents=True,exist_ok=True)
        (out/'wc_world_map.txt').write_text(d.text().replace('v178 editor export','v180 editor export'),encoding='utf-8')
        dump(out/'province_polygons.json',d.geometry)
        print(m,'merged',len(reports[m]['aliases']),'remaining',len(reports[m]['remaining']),flush=True)
    dump(STAGE/'catalogs.json',catalogs);dump(STAGE/'report.json',reports)
    from tools import build_render_outlines
    prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:
        for m in MAPS:
            if reports[m]['aliases']:reports[m]['borders']=build_render_outlines.build(m)
    finally:build_render_outlines.ROOT=prior
    dump(STAGE/'report.json',reports)


def install():
    reports=json.loads((STAGE/'report.json').read_text(encoding='utf-8'));baseline=json.loads((ROOT/'BASELINE_V179.json').read_text(encoding='utf-8'))
    for m in MAPS:
        for f in('wc_world_map.txt','province_polygons.json'):
            rel=f'maps/{m}/{f}';actual=hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
            assert actual in(baseline['sha256'][rel],hashlib.sha256((STAGE/rel).read_bytes()).hexdigest()),rel
    for m in MAPS:
        if not reports[m]['aliases']:continue
        for f in('wc_world_map.txt','province_polygons.json'):(ROOT/f'maps/{m}/{f}').write_bytes((STAGE/f'maps/{m}/{f}').read_bytes())
    for name,data in json.loads((STAGE/'catalogs.json').read_text(encoding='utf-8')).items():dump(ROOT/'data/scenarios'/name,data)
    docs={m:MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')for m in MAPS}
    live=set().union(*(set(d.rows)for d in docs.values()))
    pairs=set().union(*({'|'.join(sorted((n,q)))for n,r in d.rows.items()for q in filter(None,r[5].split(';'))}for d in docs.values()))
    p=ROOT/'data/content/wc_connection_types.json';updated={}
    for key,value in json.loads(p.read_text(encoding='utf-8')).items():
        a,b=key.split('|')
        if key in pairs:updated[key]=value
        for report in reports.values():
            aa,bb=report['aliases'].get(a,a),report['aliases'].get(b,b);k='|'.join(sorted((aa,bb)))
            if aa!=bb and k in pairs:updated[k]='sea'if value=='sea'or updated.get(k)=='sea'else'land'
    dump(p,updated)
    removed=set().union(*(set(v['aliases'])for v in reports.values()))-live
    p=ROOT/'data/content/wc_location_names.txt';lines=p.read_text(encoding='utf-8-sig').splitlines()
    p.write_text('\n'.join(line for line in lines if'|'not in line or line.split('|',1)[0].strip()not in removed)+'\n',encoding='utf-8')
    p=ROOT/'data/location_environment_audit.json';environment=json.loads(p.read_text(encoding='utf-8'))
    for m,v in reports.items():
        for n in v['aliases']:environment.get('scenarios',{}).get(m,{}).pop(n,None)
    dump(p,environment)
    p=ROOT/'data/content/wc_map_registry.json';registry=json.loads(p.read_text(encoding='utf-8'))
    for v in registry['maps']:
        if v['id']in reports:
            report=reports[v['id']];v.update(province_count=report['total'],land_province_count=report['land'])
            if v['id']=='world_1400':v['name']=f"World1400 - Edited baseline ({report['land']}land provinces)"
    dump(p,registry);dump(ROOT/'validation_current/microprovinces_v180.json',reports)


if __name__=='__main__':install()if'--install'in sys.argv else stage()
