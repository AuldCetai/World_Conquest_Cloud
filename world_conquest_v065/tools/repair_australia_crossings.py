"""Reconnect surviving land components after removing Australian locations."""
import argparse
import json
import sys
from pathlib import Path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--vendor',type=Path,required=True)
    args=parser.parse_args();sys.path.insert(0,str(args.vendor.resolve()))
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from core.map_data import read_map_records
    from tools.build_coastal_seas import digest
    path=root/'maps/world_1401_1350/wc_world_map.txt';rows=read_map_records(path)[2]
    land={r[0] for r in rows if r[1] not in ('Sea Zone','Ocean')}
    neighbors={r[0]:set(r[5]) for r in rows}
    geom=json.loads(path.with_name('province_polygons.json').read_text())['polygons']
    shapes={p:unary_union([Polygon(r).buffer(0) for r in geom[p]]) for p in land}
    report_path=root/'data/scenarios/geography_changes_v111.json';report=json.loads(report_path.read_text())
    added=report.get('replacement_crossings',[])
    while True:
        remaining=set(land);groups=[]
        while remaining:
            start=min(remaining);remaining.remove(start);group={start};queue=[start]
            while queue:
                for p in neighbors[queue.pop()]&remaining&land:
                    remaining.remove(p);group.add(p);queue.append(p)
            groups.append(group)
        if len(groups)<=1:break
        groups.sort(key=lambda g:(-len(g),min(g)))
        a,b=min(((a,b) for a in sorted(groups[0]) for b in sorted(groups[1])),key=lambda pair:(shapes[pair[0]].distance(shapes[pair[1]]),pair))
        neighbors[a].add(b);neighbors[b].add(a);added.append([a,b])
    output=[]
    for line in path.read_text(encoding='utf-8').splitlines():
        if '|' in line and not line.lstrip().startswith((';','#')):
            fields=[v.strip() for v in line.split('|')];fields[5]=';'.join(sorted(neighbors[fields[0]]));line=' | '.join(fields)
        output.append(line)
    path.write_text('\n'.join(output)+'\n',encoding='utf-8')
    report['replacement_crossings']=added;report_path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    types_path=root/'data/content/wc_connection_types.json';types=json.loads(types_path.read_text());removed=set(report['removed_provinces'])
    types={edge:kind for edge,kind in types.items() if not set(edge.split('|'))&removed}
    for a,b in added:types['|'.join(sorted((a,b)))]='sea'
    types_path.write_text(json.dumps(types,indent=2)+'\n',encoding='utf-8')
    manifest_path=root/'data/scenarios/coastal_seas.json';manifest=json.loads(manifest_path.read_text())
    manifest['maps']['world_1401_1350']['land_rows']=digest([[*r[:5],sorted(neighbors[r[0]]&land)] for r in rows if r[0] in land])
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print('Replacement abstract crossings:',added)


if __name__=='__main__':main()
