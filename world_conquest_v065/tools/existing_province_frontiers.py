"""Shared offline fixed-ID frontier fitter;source coverage and existing IDs retained."""
import copy,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from tools.historical_frontiers_v169 import P,U,Point,shape,projected,project,centre
from tools.compact_water_v160 import encode_compact
from tools.australia_testing import parts
from tools.sea_connectors_v168 import components

def realign(d,reference,seats):
    before=copy.deepcopy(d.rows);shapes={n:U([P(v).buffer(0) for v in rs]) for n,rs in d.geometry['polygons'].items()}
    original=shapes.copy();legal=lambda n:d.rows[n][1] not in ('Sea Zone','Ocean') and not json.loads(d.rows[n][12]).get('impassable')
    zones=[(v,projected(d.map_id,shape(v['geometry']))) for v in reference['zones']]
    protected={}
    for c in d.countries['countries']:
        n=c.get('capital_provinces',{}).get(d.map_id)
        if n in d.rows and c['tag'] not in seats:protected[n]=before[n][4]
    assignment_zones=([v for v in zones if v[0]['tag']=='Neutral']+[v for v in zones if v[0]['tag']!='Neutral']) if reference.get('neutral_underlay') else zones
    for n,s in shapes.items():
        if not legal(n):continue
        # Last guide wins in overlapping local-control envelopes. Uncovered area
        # retains its old owner;assign the existing location by greatest area.
        remaining=s;areas={}
        for zone,g in reversed(assignment_zones):
            if zone.get('replace_only') and before[n][4] not in zone['replace_only']:continue
            hit=remaining.intersection(g)
            if hit.area:areas[zone['tag']]=areas.get(zone['tag'],0)+hit.area;remaining=remaining.difference(g)
        areas[before[n][4]]=areas.get(before[n][4],0)+remaining.area
        d.rows[n][4]=protected.get(n,max(areas,key=areas.get))
    anchors={}
    for tag,xy in seats.items():
        p=Point(*project(d.map_id,*xy));eligible=[n for n in shapes if legal(n) and n not in protected]
        n=min(eligible,key=lambda n:shapes[n].distance(p));distance=shapes[n].distance(p)
        if distance>1.5:raise ValueError(('Unrepresented historical seat',tag,distance))
        if n in anchors and anchors[n][0]!=tag:raise ValueError(('Seats need same existing location;manual redistribution required',tag,n))
        anchors[n]=(tag,p);d.rows[n][4]=tag
    changes=[];used=set()
    for zone,g in zones:
        if zone['tag']=='Neutral':continue
        for a in sorted(shapes):
            if a in used or not legal(a) or d.rows[a][4]!=zone['tag']:continue
            for b in filter(None,before[a][5].split(';')):
                if b in used or not legal(b) or d.rows[b][4]==zone['tag']:continue
                sa,sb=shapes[a],shapes[b]
                if sa.boundary.intersection(sb.boundary).length<.001:continue
                combined=U([sa,sb]);aa=combined.intersection(g);bb=combined.difference(g)
                if aa.is_empty or bb.is_empty:continue
                # Preserve source islands,prevent sliver locations and excessive
                # moves. No new IDs,vertices outside the pair union,or missing land.
                if len(parts(aa))>len(parts(sa)) or len(parts(bb))>len(parts(sb)):continue
                transfer=sa.symmetric_difference(aa).area
                if transfer<.03 or transfer>min(sa.area,sb.area)*.45:continue
                if min(aa.area,bb.area)<.75:continue
                if any(n in anchors and not s.covers(anchors[n][1]) for n,s in [(a,aa),(b,bb)]):continue
                if any(n in protected and not s.covers(Point(*map(float,before[n][2:4]))) for n,s in [(a,aa),(b,bb)]):continue
                assert combined.symmetric_difference(U([aa,bb])).area<1e-6
                if not aa.is_valid or not bb.is_valid:continue
                shapes[a],shapes[b]=aa,bb;used.update((a,b))
                changes.append(dict(provinces=[a,b],feature=zone['name'],kind='historical frontier',region=zone.get('region'),transferred_area=transfer,pair_union_difference=combined.symmetric_difference(U([aa,bb])).area))
                break
    historical_changes=changes[:]
    # Physical guides and same-owner modern internal boundaries stay offline.
    for n in used:d.geometry['polygons'][n]=encode_compact(shapes[n]);d.rows[n][2:4]=centre(shapes[n],d.rows[n][2:4])
    from tools.geographic_borders_v166 import naturalize
    all_guides=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
    physical=[]
    scopes=reference.get('physical_regions',[dict(name='East Asia',bounds=[96,9,123,40],limit=18)])
    for scope in scopes:
        x0,y0,x1,y1=scope['bounds']
        excluded=[n for n,r in d.rows.items() if n in used or not (x0<float(r[2])*360/3000-180<x1 and y0<90-float(r[3])*180/1620<y1)] if d.map_id=='world_1400' else [n for n in d.rows if n in used]
        guides=[f for f in all_guides if f['kind'] in ('river','lake shore','mountain axis') and all(x0<x<x1 and y0<y<y1 for x,y in f['coordinates'])]
        changes=naturalize(d,guides,limit=scope.get('limit',8),excluded=excluded) if guides else []
        for change in changes:change['region']=scope['name']
        physical+=changes;used.update(n for c in changes for n in c['provinces'])
        if scope.get('modern_internal'):
            modern=[f for f in all_guides if f['kind'] in ('modern province boundary','modern country boundary') and all(x0<x<x1 and y0<y<y1 for x,y in f['coordinates'])]
            changes=naturalize(d,modern,limit=scope.get('modern_limit',3),excluded=set(excluded)|used,pair_filter=lambda a,b:d.rows[a][4]==d.rows[b][4]) if modern else []
            for change in changes:change['region']=scope['name'];change['political_effect']='Internal province edge only;same owner on both sides'
            physical+=changes;used.update(n for c in changes for n in c['provinces'])
    for c in physical:
        for n in c['provinces']:shapes[n]=U([P(v).buffer(0) for v in d.geometry['polygons'][n]])
    changed_geometry={n for n in shapes if not shapes[n].equals(original[n])}
    links={n:set(filter(None,r[5].split(';'))) for n,r in before.items()}
    # Preserve old abstract/coastal links;update actual land contacts only where
    # an existing shape moved. New contacts must have a measurable shared edge.
    from shapely.strtree import STRtree
    names=[n for n in shapes if legal(n)];tree=STRtree([shapes[n] for n in names])
    for a in changed_geometry:
        for b in list(links[a]):
            if not legal(b):continue
            if original[a].boundary.intersection(original[b].boundary).length>.0001 and shapes[a].boundary.intersection(shapes[b].boundary).length<=.0001:links[a].discard(b);links[b].discard(a)
        for i in tree.query(shapes[a]):
            b=names[int(i)]
            if a!=b and shapes[a].boundary.intersection(shapes[b].boundary).length>.0001:links[a].add(b);links[b].add(a)
    owners=[]
    for n,row in d.rows.items():
        row[5]=';'.join(sorted(links[n]))
        if row[4]!=before[n][4]:
            row[9]='{}' if row[4]=='Neutral' else json.dumps({row[4]:dict(since_day=1,expires_day=None)});row[10]=json.dumps(dict(tag=row[4],since_day=1));row[11]='{}'
            owners.append(dict(province=n,before=before[n][4],after=row[4]))
    allowed={n for n,r in d.rows.items() if r[1]!='Ocean' and not json.loads(r[12]).get('impassable')}
    assert len(components(links,allowed))==1
    assert set(d.rows)==set(before)
    d.geometry.pop('render_borders',None)
    return dict(changed=sorted(changed_geometry),edited_records=[n for n in before if before[n]!=d.rows[n]],owner_changes=owners,historical_borders=historical_changes,physical_borders=physical,added=0,land=sum(r[1] not in ('Sea Zone','Ocean') for r in d.rows.values()),total=len(d.rows),exploration_components=1,capital_moves=[])
