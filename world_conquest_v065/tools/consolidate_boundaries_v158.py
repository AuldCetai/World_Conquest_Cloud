"""Offline square-cell consolidation. Preserve territory through union, not deletion.

Disjoint neighbour groups retain national/geographic/environment boundaries,
capitals and route hubs. Fresh coherent deformation follows the merged checkpoint.
"""
import copy,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
MAPS=('world_1400','world_1401_1350','japan_1400','north_america')

def rectangularity(shape):
    simple=shape.simplify(.5,preserve_topology=True)
    rectangle=simple.minimum_rotated_rectangle
    return min(1.,simple.area/max(rectangle.area,1e-12))

def contained_centre(shape,kind,original):
    from shapely.geometry import Point
    if shape.covers(Point(*map(float,original))):return original[:]
    point=shape.representative_point()
    if kind in ('Sea Zone','Ocean'):return [str(point.x),str(point.y)]
    # The game's land-coordinate format is integral; do not export floats.
    x,y=round(point.x),round(point.y)
    for radius in range(9):
        candidates=[(u,v) for u in range(x-radius,x+radius+1) for v in range(y-radius,y+radius+1) if max(abs(u-x),abs(v-y))==radius]
        for u,v in sorted(candidates,key=lambda p:(p[0]-point.x)**2+(p[1]-point.y)**2):
            if shape.covers(Point(u,v)):return [str(u),str(v)]
    raise ValueError('No integral land centre fits the refined province')

def select_groups(shapes,rows,regions,capitals,limits):
    from tools.australia_testing import parts
    from shapely.strtree import STRtree
    names=list(shapes);tree=STRtree(list(shapes.values()));scores={p:rectangularity(s) for p,s in shapes.items()}
    assignment={p:k for k,r in regions.get('regions',{}).items() for p in r['provinces']}
    charts={p:tuple(k for k,values in regions.get('initial_known_water',{}).items() if p in values) for p,r in rows.items() if r[1] in ('Sea Zone','Ocean')}
    def protected(p):
        r=rows[p];props=json.loads(r[12])
        return (props.get('impassable') or props.get('uninhabited') or 'corridor' in str(props.get('geography_kind','')) or p.startswith(('Sea Route','Sahara Hub','Andes Hub')) or r[6] in ('gold','gems','silver'))
    def category(p):return rows[p][1] if rows[p][1] in ('Sea Zone','Ocean') else 'land'
    def compatible(p,q):
        a,b=rows[p],rows[q]
        return (not protected(p) and not protected(q) and category(p)==category(q) and a[1]==b[1] and a[4]==b[4] and
                json.loads(a[10])['tag']==json.loads(b[10])['tag'] and assignment.get(p)==assignment.get(q) and
                (category(p)!='land' or a[7]==b[7]) and charts.get(p)==charts.get(q) and not (p in capitals and q in capitals))
    graph={p:{} for p in names};edges=[]
    for p,s in shapes.items():
        if protected(p) or len(parts(s))!=1:continue
        for index in tree.query(s.buffer(.003)):
            q=names[int(index)]
            if p>=q or not compatible(p,q) or len(parts(shapes[q]))!=1:continue
            t=shapes[q];shared=s.boundary.intersection(t.boundary).length
            if shared<.1:continue  # No point-touch/nearby islands; require an actual shared chain.
            graph[p][q]=shared;graph[q][p]=shared
            edges.append((p,q))
    candidates=[]
    def candidate(group):
        if sum(p in capitals for p in group)>1:return
        cat=category(group[0]);square=max(scores[p] for p in group)
        if square<.76:return
        from shapely import union_all
        merged=union_all([shapes[p] for p in group])
        if not merged.is_valid or len(parts(merged))!=1:return
        rect=rectangularity(merged);improvement=sum(scores[p]*shapes[p].area for p in group)/sum(shapes[p].area for p in group)-rect
        if improvement<.012:return  # Reject two equal squares becoming one long rectangle.
        a,b,c,d=merged.bounds
        if max(c-a,d-b)/max(min(c-a,d-b),.01)>5:return
        shared=sum(graph[p].get(q,0) for i,p in enumerate(group) for q in group[i+1:])
        priority=3*improvement+square+.08*shared/math.sqrt(merged.area)
        candidates.append((priority,tuple(sorted(group)),cat,rect,improvement))
    for p,q in edges:candidate((p,q))
    # L-shaped three-cell groups break regular grids which cannot improve in pairs.
    for p in names:
        neighbors=sorted(graph[p],key=lambda q:-graph[p][q])[:5]
        for i,q in enumerate(neighbors):
            for t in neighbors[i+1:]:
                if compatible(q,t) and len({assignment.get(n) for n in (p,q,t)})==1:candidate((p,q,t))
    used=set();removed=dict.fromkeys(limits,0);groups=[];seen=set()
    for priority,group,cat,rect,improvement in sorted(candidates,key=lambda v:(-v[0],v[1])):
        if group in seen:continue
        seen.add(group)
        if used.intersection(group) or removed[cat]+len(group)-1>limits[cat]:continue
        keep=next((p for p in group if p in capitals),max(group,key=lambda p:(shapes[p].area,p)))
        groups.append(dict(keep=keep,members=list(group),category=cat,rectangularity_before={p:scores[p] for p in group},rectangularity_after=rect,improvement=improvement))
        used.update(group);removed[cat]+=len(group)-1
    return groups,removed

def merge_groups(document,groups,shapes):
    alias={p:g['keep'] for g in groups for p in g['members']};removed={p for p,q in alias.items() if p!=q}
    profiles=document.catalogs['historical_demographics_1400.json']['maps'][document.map_id]
    regions=document.catalogs['regions.json']['maps'][document.map_id]
    for group in groups:
        keep=group['keep'];members=group['members'];row=document.full_row(keep)
        row[5]=';'.join(sorted({alias.get(q,q) for p in members for q in filter(None,document.rows[p][5].split(';'))}-{keep}))
        for column in (9,11):
            titles={}
            for p in members:titles.update(json.loads(document.full_row(p)[column]))
            titles.update(json.loads(row[column]));row[column]=json.dumps(titles)
        # Preserve the exact filled pieces, as the GUI editor does. Re-cutting
        # union holes can recurse on microscopic source slits. Display borders
        # dissolve internal cuts independently in the globally noded cache.
        document.geometry['polygons'][keep]=[ring for p in members for ring in document.geometry['polygons'][p]];document.rows[keep]=row
        if keep in profiles:
            weights={p:shapes[p].area for p in members};total=sum(weights.values());profile=copy.deepcopy(profiles[keep])
            for category in ('cultures','religions'):
                values={}
                for p,w in weights.items():
                    for k,n in profiles[p][category].items():values[k]=values.get(k,0)+n*w/total
                profile[category]=values
            profiles[keep]=profile
        for p in members:
            if p==keep:continue
            document.rows.pop(p);document.geometry['polygons'].pop(p);profiles.pop(p,None)
    for p,row in document.rows.items():row[5]=';'.join(sorted({alias.get(q,q) for q in filter(None,row[5].split(';'))}-{p}))
    for region in regions['regions'].values():region['provinces']=sorted({alias.get(p,p) for p in region['provinces']})
    for k,values in regions.get('initial_known_water',{}).items():regions['initial_known_water'][k]=sorted({alias.get(p,p) for p in values})
    for key in ('render_borders','render_outlines','shared_edges','water_boundaries','natural_flow'):document.geometry.pop(key,None)
    return alias,removed

def refine(document,coasts):
    from tools.natural_flow_boundaries import deform,repair_precision,validate,polygon_hash
    from tools.australia_testing import geometry_tools,parts
    from shapely.geometry import Point
    Polygon,_,union=geometry_tools();before=document.geometry['polygons'];old={p:union([Polygon(r).buffer(0) for r in rs]) for p,rs in before.items()}
    config=json.loads((ROOT/'data/scenarios/boundary_flow.json').read_text())
    boxes={};audit=None;original_centres={p:document.rows[p][2:4] for p in old}
    for scale in (1.,.5,.25):
        for _ in range(4):
            after,flow=deform(before,document.rows,(document.width,document.height),config,scale,(),coasts,boxes.values())
            new,repairs=repair_precision(before,after,old)
            fragile=[p for p in old if len(parts(new[p]))>len(parts(old[p])) and p not in boxes]
            if fragile:boxes.update({p:old[p].bounds for p in fragile});continue
            moved=[];unplaceable=[];preexisting_outside=[]
            for p,s in new.items():
                if not old[p].covers(Point(*map(float,original_centres[p]))):
                    # Some source micro-islands have no integer interior point.
                    # Preserve their existing coordinates, rather than invent a
                    # new location or silently changing the land data format.
                    document.rows[p][2:4]=original_centres[p][:];preexisting_outside.append(p);continue
                try:document.rows[p][2:4]=contained_centre(s,document.rows[p][1],original_centres[p])
                except ValueError:unplaceable.append(p);continue
                if document.rows[p][2:4]!=original_centres[p]:moved.append(p)
            if unplaceable:
                boxes.update({p:old[p].bounds for p in unplaceable});continue
            try:audit=validate(before,after,document.rows,(old,new),coasts);break
            except ValueError as error:print('Rejected refinement: '+str(error),flush=True);break
        if audit is not None:break
    if audit is None:raise ValueError('No safe refinement')
    document.geometry['polygons']=after
    document.geometry['natural_flow']=dict(release='v158',source_sha256=polygon_hash(before),result_sha256=polygon_hash(after),config=config,report=flow,merged_checkpoint=True)
    return dict(config=config,flow=flow,audit=audit,repositioned_centres=moved,preexisting_outside_centres=preexisting_outside,preserved_fragile_regions=sorted(boxes),microscopic_repairs=repairs)

def process(map_id):
    import base64,zlib,numpy as np
    from collections import Counter
    from core.map_editor_document import MapDocument
    from tools.australia_testing import geometry_tools
    from tools.build_render_outlines import build
    Polygon,_,union=geometry_tools();document=MapDocument(ROOT/f'maps/{map_id}/wc_world_map.txt')
    if document.geometry.get('consolidation',{}).get('release')=='v158':return
    document.rows={p:document.full_row(p) for p in document.rows};rows=document.rows
    original_hash=hashlib.sha256(document.path.read_bytes()+document.path.with_name('province_polygons.json').read_bytes()).hexdigest()
    borders=np.frombuffer(zlib.decompress(base64.b64decode(document.geometry['render_borders']['data'])),dtype='<f4').reshape(-1,6);coasts=borders[borders[:,5]<0,:4].tolist()
    shapes={p:union([Polygon(r).buffer(0) for r in rs]) for p,rs in document.geometry['polygons'].items()}
    capitals={c.get('capital_provinces',{}).get(map_id) for c in document.countries['countries']}-{None,''}
    count=Counter('land' if r[1] not in ('Sea Zone','Ocean') else r[1] for r in rows.values());limits={k:math.floor(n*(.1 if k=='land' else .25)) for k,n in count.items()}
    groups,removed_counts=select_groups(shapes,rows,document.catalogs['regions.json']['maps'][map_id],capitals,limits)
    print(map_id+' selected '+str(removed_counts)+' limits '+str(limits),flush=True)
    alias,removed=merge_groups(document,groups,shapes);report=dict(map=map_id,source_sha256=original_hash,before=dict(count),limits=limits,removed_counts=removed_counts,groups=groups,aliases={p:q for p,q in alias.items() if p!=q})
    print(map_id+' merged; refine shared curves',flush=True)
    document.validate();report['refinement']=refine(document,coasts);document.validate()
    print(map_id+' validated; rebuild borders',flush=True)
    assert capitals<=document.rows.keys()
    document.geometry['consolidation']=dict(release='v158',source_sha256=original_hash,aliases=report['aliases'])
    # Commit only the fully validated working document; every removed ID redirects.
    document.path.write_text(document.text(),encoding='utf-8');document.path.with_name('province_polygons.json').write_text(json.dumps(document.geometry,separators=(',',':')))
    for name,catalog in document.catalogs.items():
        path=ROOT/'data/scenarios'/name;data=json.loads(path.read_text());data['maps'][map_id]=catalog['maps'][map_id];path.write_text(json.dumps(data))
    path=ROOT/'data/content/wc_map_registry.json';data=json.loads(path.read_text());entry=next(m for m in data['maps'] if m['id']==map_id)
    land=sum(r[1] not in ('Sea Zone','Ocean') for r in document.rows.values());entry.update(province_count=len(document.rows),land_province_count=land,ocean_location_count=sum(r[1]=='Ocean' for r in document.rows.values()))
    if map_id=='world_1400':entry['name']=f'World 1400 - Edited baseline ({land} land provinces)'
    path.write_text(json.dumps(data,indent=2));report['borders']=build(map_id)
    report['after']=dict(Counter('land' if r[1] not in ('Sea Zone','Ocean') else r[1] for r in document.rows.values()))
    (ROOT/f'validation_current/consolidation_v158_{map_id}.json').write_text(json.dumps(report,indent=2));print(map_id+' committed '+str(report['after']),flush=True)

if __name__=='__main__':
    for m in sys.argv[1:] or MAPS:process(m)
