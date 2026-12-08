"""Promote the user's authored world variant, with disjoint water geometry."""
import json,hashlib,sys,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
def clean_water(polygons,rows):
    from tools.australia_testing import geometry_tools,rings,parts
    Polygon,box,union=geometry_tools()
    from shapely.strtree import STRtree
    from shapely.geometry import Point
    def shape(rs):return union([Polygon(r).buffer(0) for r in rs if len(r)>=3])
    land={p:shape(polygons[p]) for p,r in rows.items() if r[1] not in ('Sea Zone','Ocean')}
    land_names=list(land);land_tree=STRtree(list(land.values()))
    names=sorted((p for p in rows if p not in land),key=lambda p:(rows[p][1]=='Ocean',p))
    original={p:shape(polygons[p]) for p in names};tree=STRtree([original[p] for p in names]);processed={};removed=[];land_overlap=water_overlap=0.
    output=copy.deepcopy(polygons)
    for p in names:
        current=original[p]
        nearby=[land[land_names[int(i)]] for i in land_tree.query(current)]
        if nearby:
            clipped=current.difference(union(nearby));land_overlap+=max(0,current.area-clipped.area);current=clipped
        prior=[processed[names[int(i)]] for i in tree.query(current) if names[int(i)] in processed]
        if prior:
            clipped=current.difference(union(prior));water_overlap+=max(0,current.area-clipped.area);current=clipped
        if current.is_empty or current.area<=1e-8:removed.append(p);output.pop(p,None);continue
        processed[p]=current;output[p]=rings(current)
        if not current.covers(Point(float(rows[p][2]),float(rows[p][3]))):
            point=current.representative_point();rows[p][2:4]=[str(point.x),str(point.y)]
    # Independent intersections, after encoding hole-free parts used by the game.
    decoded={p:shape(output[p]) for p in processed};check_names=list(decoded);check_tree=STRtree(list(decoded.values()));max_land=max_water=0.
    for p,s in decoded.items():
        for i in land_tree.query(s):max_land=max(max_land,s.intersection(land[land_names[int(i)]]).area)
        for i in check_tree.query(s):
            q=check_names[int(i)]
            if p<q:max_water=max(max_water,s.intersection(decoded[q]).area)
    if max_land>1e-5 or max_water>1e-5:raise ValueError(f'Water overlap remains: land={max_land} water={max_water}')
    for p in removed:rows.pop(p)
    for p,row in rows.items():row[5]=';'.join(sorted(q for q in set(filter(None,row[5].split(';'))) if q in rows and q!=p))
    return output,dict(clipped_land_overlap_area=land_overlap,clipped_water_overlap_area=water_overlap,removed_empty_water=removed,max_land_overlap_after=max_land,max_water_overlap_after=max_water,
                        disconnected_water_locations={p:len(parts(s)) for p,s in decoded.items() if len(parts(s))>1})
def promote():
    from core.map_editor_document import MapDocument
    from tools.naturalize_boundaries import naturalize
    source=ROOT/'europe_1400_m/world_configuration.json';document=MapDocument(source)
    source_map=document.path;source_geo=source_map.with_name('province_polygons.json');source_hash=hashlib.sha256(source_map.read_bytes()+source_geo.read_bytes()).hexdigest()
    geometry,cleanup=clean_water(document.geometry['polygons'],document.rows)
    territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in document.rows.items()}
    geometry,curves=naturalize(geometry,territories,water_focus=True)
    geometry,final_cleanup=clean_water(geometry,document.rows)
    document.geometry['polygons']=geometry
    for key in ('shared_edges','water_boundaries','render_outlines','render_borders'):document.geometry.pop(key,None)
    document.geometry['method']='v153 user-authored baseline; disjoint water; curved shared water chains'
    removed=set(cleanup['removed_empty_water'])|set(final_cleanup['removed_empty_water'])
    regions=document.catalogs['regions.json']['maps']['world_1400']
    for region in regions['regions'].values():region['provinces']=[p for p in region['provinces'] if p not in removed]
    for key,values in regions.get('initial_known_water',{}).items():regions['initial_known_water'][key]=[p for p in values if p not in removed]
    document.validate()
    target=ROOT/'maps/world_1400';target.mkdir(exist_ok=True)
    (target/'wc_world_map.txt').write_text(document.text(),encoding='utf-8')
    (target/'province_polygons.json').write_text(json.dumps(document.geometry,separators=(',',':')),encoding='utf-8')
    for name,catalog in document.catalogs.items():
        path=ROOT/'data/scenarios'/name;payload=json.loads(path.read_text(encoding='utf-8'));payload['maps']['world_1400']=catalog['maps']['world_1400'];path.write_text(json.dumps(payload),encoding='utf-8')
    # Only scenario capital assignments come from the imported country catalog.
    path=ROOT/'data/countries'/document.country_file;countries=json.loads(path.read_text(encoding='utf-8-sig'));authored={c['tag']:c for c in document.countries['countries']}
    for c in countries['countries']:
        value=authored.get(c['tag'],{}).get('capital_provinces',{}).get('world_1400')
        c.setdefault('capital_provinces',{})['world_1400']=value
        if value and value not in document.rows:raise ValueError('Imported capital missing: '+value)
    path.write_text(json.dumps(countries,indent=2),encoding='utf-8')
    count_land=sum(r[1] not in ('Sea Zone','Ocean') for r in document.rows.values())
    registry_path=ROOT/'data/content/wc_map_registry.json';registry=json.loads(registry_path.read_text());entry=next(m for m in registry['maps'] if m['id']=='world_1400')
    entry.update(name=f'World 1400 - Edited baseline ({count_land} land provinces)',province_count=len(document.rows),land_province_count=count_land,ocean_location_count=sum(r[1]=='Ocean' for r in document.rows.values()),derived_from='europe_1400_m',description='User-authored world baseline. Manual province setup retained; water overlaps clipped and shared sea boundaries curved. Start a new campaign after structural edits.')
    registry_path.write_text(json.dumps(registry,indent=2))
    report=dict(schema=1,mode='manual_baseline',source='europe_1400_m/world_configuration.json',source_sha256=source_hash,land=count_land,water=len(document.rows)-count_land,cleanup=cleanup,final_cleanup=final_cleanup,boundary_naturalization=curves)
    (target/'provenance.json').write_text(json.dumps(report,indent=2));(ROOT/'validation_current/manual_world_v153.json').write_text(json.dumps(report,indent=2))
    assert hashlib.sha256(source_map.read_bytes()+source_geo.read_bytes()).hexdigest()==source_hash
    policy=json.loads((ROOT/'data/scenarios/world_1400_density.json').read_text())
    if policy.get('trim_southernmost'):
        from tools.world_extent_v154 import apply
        report=apply()
    from tools.build_render_outlines import build
    build('world_1400')
    if policy.get('natural_flow'):
        from tools.natural_flow_boundaries import process
        process('world_1400',commit=True)
    print(json.dumps({k:v for k,v in report.items() if k!='boundary_naturalization'},indent=2),flush=True);return report
if __name__=='__main__':promote()
