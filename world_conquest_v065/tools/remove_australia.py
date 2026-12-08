"""Offline authorized World1401 Australia removal; preserves other campaigns."""
import argparse
import json
import sys
from pathlib import Path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--vendor',type=Path,required=True)
    args=parser.parse_args();sys.path.insert(0,str(args.vendor.resolve()))
    from shapely.geometry import Polygon,Point,LineString
    from shapely.ops import unary_union
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from core.map_data import read_map_records
    from tools.build_water_locations import polygon_parts
    omission=json.loads((root/'data/scenarios/background_exclusions.json').read_text())['maps']['world_1401_1350'][0]
    mask=unary_union([Polygon(r).buffer(0) for r in omission['polygons']]).buffer(.002)
    path=root/'maps/world_1401_1350/wc_world_map.txt';width,height,rows=read_map_records(path)
    geom_path=path.with_name('province_polygons.json');geom=json.loads(geom_path.read_text())
    removed=set();clipped={}
    for row in rows:
        p,continent,x,y=row[:4]
        if continent in ('Sea Zone','Ocean'):continue
        shape=unary_union([Polygon(r).buffer(0) for r in geom['polygons'][p]])
        if not shape.intersects(mask):continue
        if mask.covers(Point(x,y)) or shape.difference(mask).area<.001:
            removed.add(p)
        else:
            remaining=shape.difference(mask)
            clipped[p]=[[[x,y] for x,y in poly.exterior.coords[:-1]] for poly in polygon_parts(remaining) if poly.area>1e-9]
    assert removed
    for p in removed:geom['polygons'].pop(p)
    geom['polygons'].update(clipped)
    geom['shared_edges']=[edge for edge in geom.get('shared_edges',[]) if not mask.intersects(LineString(edge))]
    geom_path.write_text(json.dumps(geom,separators=(',',':')),encoding='utf-8')
    output=[]
    for line in path.read_text(encoding='utf-8').splitlines():
        if '|' in line and not line.lstrip().startswith((';','#')):
            fields=[v.strip() for v in line.split('|')]
            if fields[0] in removed:continue
            fields[5]=';'.join(n for n in fields[5].split(';') if n not in removed)
            line=' | '.join(fields)
        output.append(line)
    path.write_text('\n'.join(output)+'\n',encoding='utf-8')
    regions_path=root/'data/scenarios/regions.json';regions=json.loads(regions_path.read_text())
    for region in regions['maps']['world_1401_1350']['regions'].values():
        region['provinces']=[p for p in region['provinces'] if p not in removed]
    regions_path.write_text(json.dumps(regions,indent=2)+'\n',encoding='utf-8')
    report=dict(release='v111',scenario='world_1401_1350',removed_provinces=sorted(removed),clipped_provinces=sorted(clipped),scope='Australia geographic outline including Tasmania; neighboring countries and frozen campaigns preserved')
    (root/'data/scenarios/geography_changes_v111.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
