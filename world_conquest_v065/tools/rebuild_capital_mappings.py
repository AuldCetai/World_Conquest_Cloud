"""Assign distinct geographic capital provinces and correct their starting owners.

Only Owner fields change in maps; geometry/coordinates/links remain intact.
Global minimum-cost assignment avoids nearby capitals overwriting each other.
"""
import json,sys,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.map_data import read_map_records,read_owner_tags


def polygon_distance(x,y,parts):
    best=float('inf')
    for poly in parts:
        inside=False
        for index,(ax,ay) in enumerate(poly):
            bx,by=poly[index-1]
            if (ay>y)!=(by>y) and x<(bx-ax)*(y-ay)/(by-ay)+ax:inside=not inside
            dx,dy=bx-ax,by-ay;den=dx*dx+dy*dy
            fraction=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/den)) if den else 0
            best=min(best,(x-ax-fraction*dx)**2+(y-ay-fraction*dy)**2)
        if inside:return 0
    return best


def distinct_assignment(costs):
    """Rectangular minimum-cost matching, one distinct province per capital."""
    n=len(costs);m=len(costs[0]) if n else 0
    if n>m:raise ValueError('Not enough land provinces for distinct capitals')
    u=[0.]*(n+1);v=[0.]*(m+1);matched=[0]*(m+1);way=[0]*(m+1)
    for i in range(1,n+1):
        matched[0]=i;j0=0;minimum=[float('inf')]*(m+1);used=[False]*(m+1)
        while True:
            used[j0]=True;i0=matched[j0];delta=float('inf');j1=0
            for j in range(1,m+1):
                if used[j]:continue
                current=costs[i0-1][j-1]-u[i0]-v[j]
                if current<minimum[j]:minimum[j]=current;way[j]=j0
                if minimum[j]<delta:delta=minimum[j];j1=j
            if not math.isfinite(delta):raise ValueError('No finite capital assignment')
            for j in range(m+1):
                if used[j]:u[matched[j]]+=delta;v[j]-=delta
                else:minimum[j]-=delta
            j0=j1
            if matched[j0]==0:break
        while True:
            j1=way[j0];matched[j0]=matched[j1];j0=j1
            if j0==0:break
    assigned=[None]*n
    for j in range(1,m+1):
        if matched[j]:assigned[matched[j]-1]=j-1
    return assigned


def rebuild():
    reference=json.loads((ROOT/'data/countries/capital_reference_1400.json').read_text(encoding='utf-8'))['countries']
    path=ROOT/'data/countries/wc_country_tags_1400.json';data=json.loads(path.read_text(encoding='utf-8'))
    countries=data['countries'];known={c['tag'] for c in countries}
    scenarios=('world_1400','world_1401_1350','europe_1400','north_america')
    source_rows=read_map_records(ROOT/'maps/world_1400/wc_world_map.txt')[2];source={r[0]:r for r in source_rows}
    source_polygons=json.loads((ROOT/'maps/world_1400/province_polygons.json').read_text())['polygons']
    original_owners={}
    for country in countries:
        ref=reference[country['tag']]
        if 'capital_name' in ref:country['capital_name']=ref['capital_name']
        country['capital_coordinates']=[ref['latitude'],ref['longitude']]
        country['capital_provinces']={name:None for name in scenarios}
    audit=[]
    for scenario in scenarios:
        map_path=ROOT/f'maps/{scenario}/wc_world_map.txt';rows=read_map_records(map_path)[2]
        candidates=sorted((r for r in rows if r[1]!='Sea Zone'),key=lambda r:r[0])
        active=countries if scenario.startswith('world_') else [c for c in countries if c['tag'] in {r[4] for r in rows}]
        geometry=(json.loads((map_path.parent/'province_polygons.json').read_text())['polygons']
                  if scenario.startswith('world_') else source_polygons)
        distances=[];costs=[]
        for country in active:
            lat,lon=country['capital_coordinates'];x=(lon+180)/360*3000;y=(90-lat)/180*1620
            ds=[];cs=[]
            for row in candidates:
                original=source.get(row[0],row) if not scenario.startswith('world_') else row
                distance=polygon_distance(x,y,geometry.get(row[0],[]));ds.append(distance)
                cs.append(distance+1.e-6*((original[2]-x)**2+(original[3]-y)**2))
            distances.append(ds);costs.append(cs)
        chosen=distinct_assignment(costs);edits={};original_owners.setdefault(scenario,{})
        for i,index in enumerate(chosen):
            country=active[i];row=candidates[index];tag=country['tag'];edits[row[0]]=tag
            country['capital_provinces'][scenario]=row[0]
            original_owners[scenario].setdefault(row[0],row[4])
            audit.append(dict(tag=tag,capital=country['capital_name'],scenario=scenario,province=row[0],
                owner_before=original_owners[scenario][row[0]],owner_after=tag,
                ownership_changed=original_owners[scenario][row[0]]!=tag,
                distance_to_capital_polygon_pixels=round(math.sqrt(distances[i][index]),3)))
        lines=[]
        for line in map_path.read_text(encoding='utf-8-sig').splitlines():
            parts=line.split('|',5)
            if len(parts)==6 and parts[0].strip() in edits:parts[4]=' '+edits[parts[0].strip()]+' ';line='|'.join(parts)
            lines.append(line)
        map_path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    for country in countries:country['capital_province']=country['capital_provinces']['world_1400']
    data['capital_mapping_notes']='Distinct nearest geographic capital provinces with explicit starting ownership corrections; geometry/links unchanged. Representative/disputed seats labelled.'
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    output=ROOT/'validation_current';output.mkdir(exist_ok=True)
    (output/'capital_mapping_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    print(f'Assigned {len(audit)} distinct country/scenario capitals; corrected {sum(r["ownership_changed"] for r in audit)} owner fields.')


if __name__=='__main__':rebuild()
