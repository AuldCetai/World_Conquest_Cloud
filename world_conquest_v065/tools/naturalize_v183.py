"""Offline southern South America border authoring; no runtime GIS work."""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.geographic_borders_v166 import guide_section,replace_pair,parts_lines,project,P,U,Point,LineString,linemerge
from tools.naturalize_v181 import geometry,patch_fills,dump
from tools.australia_testing import parts,rings
from tools.remove_microprovinces_v180 import micro
from core.map_editor_document import MapDocument

STAGE=ROOT/'validation_current/south_v183_candidate'
MAP='world_1400'


def southern(row):
    lon=float(row[2])*360/3000-180;lat=90-float(row[3])*180/1620
    return row[1]not in('Sea Zone','Ocean')and -80<lon<-48 and -57<lat<-32


def irregular_guide(line,amplitude=.65):
    """Modest deterministic bends, fixed endpoints; never a geographic claim."""
    start,end=line.coords[0],line.coords[-1]
    dx,dy=end[0]-start[0],end[1]-start[1];length=math.hypot(dx,dy)
    if not length:return line
    coords=[]
    for i in range(25):
        t=i/24;p=line.interpolate(t,normalized=True)
        offset=amplitude*math.sin(math.pi*t)**2*(math.sin(2*math.pi*t)+.3*math.sin(5*math.pi*t))
        coords.append((p.x-dy/length*offset,p.y+dx/length*offset))
    coords[0],coords[-1]=start,end
    return LineString(coords)


def guard():
    b=json.loads((ROOT/'BASELINE_V182.json').read_text(encoding='utf-8'))
    for f in('province_polygons.json','wc_world_map.txt'):
        rel=f'maps/{MAP}/{f}'
        assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==b['sha256'][rel],rel


def fit_guides(d,features,allowed,used,same):
    """Southern sparse provinces permit at most 12 world units of guide fitting."""
    guides=[LineString([project(MAP,*xy)for xy in f['coordinates']])for f in features]
    shapes={n:geometry(d.geometry['polygons'][n])for n in allowed};changes=[]
    for n in sorted(allowed):
        if n in used:continue
        for q in filter(None,d.rows[n][5].split(';')):
            if q<=n or q not in allowed or q in used or not same(n,q):continue
            a,b=shapes[n],shapes[q];lines=parts_lines(a.boundary.intersection(b.boundary))
            if not lines:continue
            lines=parts_lines(linemerge(lines))if len(lines)>1 else lines
            line=max(lines,key=lambda l:l.length)
            if line.length<4:continue
            candidates=sorted(range(len(guides)),key=lambda i:guides[i].distance(line.interpolate(.5,normalized=True)))
            for i in candidates:
                if guides[i].distance(line)>12:continue
                section=guide_section(guides[i],guides[i].project(Point(line.coords[0])),guides[i].project(Point(line.coords[-1])))
                if section.geom_type!='LineString' or not .65*line.length<section.length<1.8*line.length or section.hausdorff_distance(line)>12:continue
                coords=[]
                for j in range(41):
                    t=j/40;p=line.interpolate(t,normalized=True);target=section.interpolate(t,normalized=True)
                    weight=min(1.,t/.2,(1-t)/.2);weight=weight*weight*(3-2*weight)
                    coords.append((p.x+(target.x-p.x)*weight,p.y+(target.y-p.y)*weight))
                coords[0],coords[-1]=line.coords[0],line.coords[-1]
                outcome=replace_pair(a,b,line,LineString(coords),[Point(*map(float,d.rows[p][2:4]))for p in(n,q)],12.)
                if outcome is None:continue
                own,area=outcome
                for p,s in zip((n,q),own):d.geometry['polygons'][p]=rings(s)
                changes.append(dict(provinces=[n,q],feature=features[i]['name'],kind=features[i]['kind'],transferred_area=area,max_shift=12.))
                used.update((n,q));break
            if n in used:break
    return changes


def stage():
    guard();d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');source=copy.deepcopy(d.geometry)
    allowed={n for n,r in d.rows.items()if southern(r)and not json.loads(r[12]).get('impassable')}
    original={n:geometry(source['polygons'][n])for n in allowed}
    features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    local=[f for f in features if any(-80<x<-48 and -57<y<-32 for x,y in f['coordinates'])]
    used=set();proposed=[]
    same=lambda a,b:d.rows[a][4]==d.rows[b][4]and json.loads(d.rows[a][10])['tag']==json.loads(d.rows[b][10])['tag']and json.loads(d.rows[a][12]).get('uninhabited')==json.loads(d.rows[b][12]).get('uninhabited')
    for kinds,label in[(('river','lake shore','mountain axis','coarse mountain axis'),'physical'),(('modern country boundary','modern province boundary'),'modern guide')]:
        refs=[f for f in local if f['kind']in kinds]
        changes=fit_guides(d,refs,allowed,used,same)
        for c in changes:c['reference_class']=label
        proposed.extend(changes);used.update(n for c in changes for n in c['provinces'])
    guides=[LineString([project(MAP,*xy)for xy in f['coordinates']])for f in local]
    rejected=[]
    for n in sorted(allowed-used):
        if n in used:continue
        for q in filter(None,d.rows[n][5].split(';')):
            if q<=n or q not in allowed-used or not same(n,q):continue
            a,b=original[n],original[q];lines=parts_lines(a.boundary.intersection(b.boundary))
            if not lines:continue
            lines=parts_lines(linemerge(lines))if len(lines)>1 else lines
            line=max(lines,key=lambda l:l.length)
            # Straight artificial segments only; retain existing natural curves.
            if line.length<6 or line.length>Point(line.coords[0]).distance(Point(line.coords[-1]))*1.08:continue
            if any(sum(g.distance(line.interpolate(t/10,normalized=True))for t in range(1,10))/9<3 for g in guides):continue
            outcome=replace_pair(a,b,line,irregular_guide(line),[Point(*map(float,d.rows[p][2:4]))for p in(n,q)],1.)
            if outcome is None:continue
            own,area=outcome
            for p,s in zip((n,q),own):d.geometry['polygons'][p]=rings(s)
            proposed.append(dict(provinces=[n,q],feature='Restrained artificial-line curve',kind='synthetic irregularity',reference_class='artistic',transferred_area=area,max_shift=1.))
            used.update((n,q));break
    changes=[]
    for c in proposed:
        ns=c['provinces'];new={n:geometry(d.geometry['polygons'][n])for n in ns}
        safe=all(new[n].is_valid and not micro(new[n])and len(parts(new[n]))<=len(parts(original[n]))and new[n].contains(Point(*map(float,d.rows[n][2:4])))for n in ns)
        if c['reference_class']!='artistic':
            guide=U([LineString([project(MAP,*xy)for xy in f['coordinates']])for f in local if(f['name'],f['kind'])==(c['feature'],c['kind'])])
            distances=[]
            for shapes in(original,new):
                shared=shapes[ns[0]].boundary.intersection(shapes[ns[1]].boundary)
                distances.append(sum(guide.distance(shared.interpolate(t/20,normalized=True))for t in range(1,20))/19)
            c['mean_guide_distance_before'],c['mean_guide_distance_after']=distances
            safe &= distances[1]<distances[0]
        error=U([original[n]for n in ns]).symmetric_difference(U(list(new.values()))).area
        safe &= error<1e-6 and new[ns[0]].intersection(new[ns[1]]).area<1e-6
        # Every third-neighbour boundary remains exactly where it was.
        for n in ns:
            third=original[n].boundary.difference(original[ns[1]if n==ns[0]else ns[0]].boundary)
            safe &= third.difference(new[n].boundary.buffer(1e-7)).length<1e-6
        if not safe:
            for n in ns:d.geometry['polygons'][n]=source['polygons'][n]
            rejected.append(c);continue
        c['union_error']=error;changes.append(c)
    assert changes,'No safe edits'
    print('Accepted pairs:',json.dumps(changes,ensure_ascii=True),flush=True)
    cache=patch_fills(d.geometry,source,changes);d.validate()
    out=STAGE/f'maps/{MAP}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_bytes(d.path.read_bytes())
    from tools import build_render_outlines
    old=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:borders=build_render_outlines.build(MAP)
    finally:build_render_outlines.ROOT=old
    report=dict(map=MAP,scope='Land centres south of 32S, 80W to 48W; southern South America',scope_provinces=sorted(allowed),changes=changes,rejected=rejected,raster_audits=cache,borders=borders,ids_unchanged=True,location_records_unchanged=True,guide_source='Retained pinned Natural Earth admin-0/admin-1, rivers/lakes',context_sources=['https://www.ign.gob.ar/ut/','https://www.bcn.cl/siit/mapoteca/regiones'])
    dump(STAGE/'report.json',report);print(json.dumps(report,ensure_ascii=True),flush=True)


def install():
    guard();report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
    (ROOT/f'maps/{MAP}/province_polygons.json').write_bytes((STAGE/f'maps/{MAP}/province_polygons.json').read_bytes())
    dump(ROOT/'validation_current/naturalization_v183.json',report)


if __name__=='__main__':install()if'--install'in sys.argv else stage()
