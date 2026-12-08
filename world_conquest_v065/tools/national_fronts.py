"""Offline paired national-border authoring; never imported by the game.

Ownership is attached to province IDs, not frozen polygon footprints. Rebuild
the shared line once and split its unchanged two-province union. Junctions,
coasts, anchors and connectivity stay fixed. Geographic guides take priority.
"""
import hashlib
import json
import math
from shapely.geometry import LineString, Point
from shapely.ops import linemerge
from tools.geographic_borders_v166 import parts_lines, replace_pair, naturalize
from tools.us_states_v186 import geometry, encode_compact, parts


def replace_front(a,b,line,guide,centres,maximum_shift):
    """Edit contacting mainland pieces while keeping inherited islands intact."""
    groups=[parts(a),parts(b)];local=[];remote=[];anchors=[]
    for pieces,centre in zip(groups,centres):
        touching=[g for g in pieces if g.boundary.intersection(line).length>=line.length*.99]
        if len(touching)!=1:return None
        g=touching[0];local.append(g)
        remote.append([other for other in pieces if other is not g])
        anchors.append(centre if g.contains(centre) else g.representative_point())
    outcome=replace_pair(*local,line,guide,anchors,maximum_shift)
    if outcome is None:return None
    from shapely import union_all
    pair,area=outcome
    result=[union_all([g,*rest]) for g,rest in zip(pair,remote)]
    if not all(g.contains(c) for g,c in zip(result,centres)):return None
    return result,area


def rebuild(d, selected=None, geographic=True, protected=()):
    eligible={p for p,r in d.rows.items() if p not in protected and r[1] not in ('Sea Zone','Ocean')
              and not json.loads(r[12]).get('impassable')}
    # Include the opposite side of every selected national front. A regional
    # selection must not silently preserve its external owner boundary again.
    selected=eligible if selected is None else set(selected)&eligible
    eligible={p for p in eligible if p in selected or any(
        q in selected and d.rows[q][4]!=d.rows[p][4]
        for q in filter(None,d.rows[p][5].split(';')))}
    original={p:geometry(d.geometry['polygons'][p]) for p in eligible}
    fits=[]
    if geographic:
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        features=json.loads((root/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
        fits=naturalize(d,features,limit=len(eligible),excluded=set(d.rows)-eligible,
            pair_filter=lambda a,b:d.rows[a][4]!=d.rows[b][4] and (a in selected or b in selected),pack=encode_compact)
    shapes={p:geometry(d.geometry['polygons'][p]) for p in eligible}
    fitted={tuple(sorted(f['provinces'])) for f in fits};edits=[];skipped={}
    for p in sorted(eligible):
        for q in sorted(filter(None,d.rows[p][5].split(';'))):
            if q<=p or q not in eligible or d.rows[p][4]==d.rows[q][4] or not ({p,q}&selected):continue
            if (p,q) in fitted:continue
            a,b=shapes[p],shapes[q]
            lines=parts_lines(a.boundary.intersection(b.boundary))
            if len(lines)>1:lines=parts_lines(linemerge(lines))
            lines=[l for l in lines if l.length>=2 and not l.is_ring]
            if not lines:
                skipped['short_or_inexact_contact']=skipped.get('short_or_inexact_contact',0)+1;continue
            done=False
            for line in sorted(lines,key=lambda l:-l.length):
                phase=int(hashlib.sha256((p+q).encode()).hexdigest()[:8],16)/2**32*math.tau
                for amplitude in (min(1.6,line.length*.085),min(.75,line.length*.04),.2):
                    coordinates=[]
                    for i in range(49):
                        t=i/48;s=line.interpolate(t*line.length)
                        v=line.interpolate(max(0,t*line.length-.01));w=line.interpolate(min(line.length,t*line.length+.01))
                        dx,dy=w.x-v.x,w.y-v.y;norm=max(math.hypot(dx,dy),1e-9)
                        offset=amplitude*math.sin(math.pi*t)**2*(math.sin(3*math.pi*t+phase)+.28*math.sin(11*math.pi*t-phase)+.12*math.sin(19*math.pi*t))
                        coordinates.append((s.x-dy/norm*offset,s.y+dx/norm*offset))
                    coordinates[0],coordinates[-1]=line.coords[0],line.coords[-1]
                    result=replace_front(a,b,line,LineString(coordinates),[Point(*map(float,d.rows[n][2:4])) for n in (p,q)],amplitude*1.5)
                    if result is None:continue
                    pair,area=result
                    # Preserve inherited islands and do not create detached tips.
                    if any(len(parts(new))>len(parts(old)) for old,new in zip((a,b),pair)):continue
                    if any(new.area<old.area*.75 for old,new in zip((a,b),pair)):continue
                    for n,g in zip((p,q),pair):shapes[n]=g;d.geometry['polygons'][n]=encode_compact(g)
                    edits.append(dict(provinces=[p,q],transferred_area=area,amplitude=amplitude,method='paired cartographic irregularity; not a new historical claim'))
                    done=True;break
                if done:break
            if not done:skipped['topology_or_anchor_guard']=skipped.get('topology_or_anchor_guard',0)+1
    changed=sorted(p for p in eligible if not original[p].equals(shapes[p]))
    return dict(geographic_fits=fits,cartographic_fits=edits,changed_ids=changed,skipped=skipped,
                policy='National boundaries are editable shared edges; coast/junction/anchor/topology guards remain.')
