"""Offline v148 migration: modern location fields and complete ocean coverage.

Retains the regional land districts, their coastline and historical profiles.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def build():
    try:import shapely
    except ImportError:
        sys.path.append(str(ROOT.parent/'research_v104/vendor'));import shapely
    from shapely.geometry import Polygon,box
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    from core.map_data import read_map_records
    path=ROOT/'maps/north_america/wc_world_map.txt';w,h,records=read_map_records(path)
    rows={v[0]:v for line in path.read_text().splitlines() if '|' in line for v in [[s.strip() for s in line.split('|')]]}
    geo=path.with_name('province_polygons.json');payload=json.loads(geo.read_text());polygons=payload['polygons']
    # Idempotent: derived ocean locations are replaced, never duplicated.
    for p in list(rows):
        if p.startswith('Ocean North America '):del rows[p];polygons.pop(p,None)
    for p,row in rows.items():
        while len(row)<9:row.append('none' if len(row)==6 else 'Ocean' if len(row)==7 else 'None')
        if row[6]=='trade':row[6]='spices'
        owner=row[4];titles={} if owner=='Neutral' else {owner:dict(since_day=1,expires_day=None)}
        row[9:]=[json.dumps(titles),json.dumps(dict(tag=owner,since_day=1)),'{}','{}']
    shapes={p:unary_union([Polygon(r).buffer(0) for r in rings if len(r)>=3]) for p,rings in polygons.items()}
    occupied=unary_union(list(shapes.values()))
    def parts(s):
        if s.is_empty:return []
        if s.geom_type=='Polygon':return [s]
        return [p for child in getattr(s,'geoms',()) for p in parts(child)]
    def hole_free(s,depth=0):
        result=[]
        for p in parts(s):
            if not p.interiors:result.append(p);continue
            assert depth<30
            a,b,c,d=p.bounds
            if c-a>d-b:
                mid=(a+c)/2;rects=(box(a,b,mid,d),box(mid,b,c,d))
            else:
                mid=(b+d)/2;rects=(box(a,b,c,mid),box(a,mid,c,d))
            for rect in rects:result.extend(hole_free(p.intersection(rect),depth+1))
        return result
    serial=0
    for y in range(0,h,180):
        for x in range(0,w,200):
            for shape in parts(box(x,y,min(w,x+200),min(h,y+180)).difference(occupied)):
                if shape.area<.01:continue
                serial+=1;p=f'Ocean North America {serial:04d}';center=shape.representative_point()
                polygons[p]=[[list(xy) for xy in r.exterior.coords[:-1]] for r in hole_free(shape)]
                rows[p]=[p,'Ocean',str(center.x),str(center.y),'Neutral','','none','Ocean','None','{}','{"tag":"Neutral","since_day":1}','{}','{}']
                shapes[p]=shape
    # Existing land crossings are retained. Water adjacency supplies sight only.
    adjacency={p:{q.strip() for q in row[5].split(';') if q.strip() in rows} for p,row in rows.items()}
    names=list(shapes);tree=STRtree([shapes[p] for p in names]);new=set(p for p in rows if p.startswith('Ocean North America '))
    for p in sorted(new):
        for index in tree.query(shapes[p].buffer(.00001)):
            q=names[int(index)]
            if p!=q and shapes[p].boundary.intersection(shapes[q].boundary).length>1e-6:
                adjacency[p].add(q);adjacency[q].add(p)
    for p,neighbors in list(adjacency.items()):
        for q in neighbors:adjacency[q].add(p)
    for p,row in rows.items():row[5]=';'.join(sorted(adjacency[p]))
    path.write_text(f'; v148 maintained North America: modern titles, environment, production, ocean/TI coverage\n[map]\nwidth = {w}\nheight = {h}\n[territories]\n'+'\n'.join(' | '.join(rows[p]) for p in sorted(rows))+'\n')
    # Drop obsolete derived borders: GL builds them from the canonical rings.
    geo.write_text(json.dumps(dict(width=w,height=h,method='Existing regional coast/districts; complete ocean complement and modern location records',polygons=polygons)))
    region_path=ROOT/'data/scenarios/regions.json';regions=json.loads(region_path.read_text());config=regions['maps']['north_america']
    for r in config['regions'].values():r['provinces']=[p for p in r['provinces'] if p in rows and p not in new]
    config['regions']['ocean']=dict(name='Ocean',color='#14344b',provinces=sorted(new))
    region_path.write_text(json.dumps(regions,indent=2))
    read_map_records(path)
    result=dict(land=sum(r[1] not in ('Sea Zone','Ocean') for r in rows.values()),sea=sum(r[1]=='Sea Zone' for r in rows.values()),ocean=len(new),total=len(rows),land_geometry_retained=True)
    (ROOT/'validation_current/north_america_v148.json').write_text(json.dumps(result,indent=2));print(result,flush=True)
    return result

if __name__=='__main__':build()
