"""Offline v116 connected coast/ocean partition for maintained maps only.

Requires Shapely via --vendor. Every exported water location is one connected
Polygon. Hole cuts are fill-only; actual boundary rings are exported separately.
"""
import argparse
import json
import sys
from pathlib import Path


def polygon_parts(shape):
    if shape.is_empty:
        return []
    if shape.geom_type == 'Polygon':
        return [shape]
    return [p for child in getattr(shape, 'geoms', ()) for p in polygon_parts(child)]


def fill_parts(shape):
    from shapely.geometry import Polygon, box
    if not shape.interiors:
        return [shape]
    cut = Polygon(shape.interiors[0]).representative_point().x
    a, b, c, d = shape.bounds
    return [piece for side in (box(a-1,b-1,cut,d+1),box(cut,b-1,c+1,d+1))
            for p in polygon_parts(shape.intersection(side)) for piece in fill_parts(p)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--vendor', type=Path, required=True)
    parser.add_argument('--gap-tolerance',type=float,default=.5,help='Close coastal cracks up to about twice this map-unit radius')
    parser.add_argument('--minimum-hole-area',type=float,default=4.)
    parser.add_argument('--map', choices=('world_1401_1350','japan_1400'))
    args = parser.parse_args()
    if not 0<=args.gap_tolerance<=2 or not 0<=args.minimum_hole_area<=16:parser.error('Water tolerance out of bounds')
    sys.path.insert(0, str(args.vendor.resolve()))
    from shapely import set_precision
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from core.map_data import read_map_records,read_location_properties
    from tools.build_coastal_seas import digest, coast_land
    regions_path = root/'data/scenarios/regions.json'
    regions = json.loads(regions_path.read_text())
    registry_path = root/'data/content/wc_map_registry.json'
    registry = json.loads(registry_path.read_text())
    manifest_path = root/'data/scenarios/coastal_seas.json'
    manifest = json.loads(manifest_path.read_text())
    audit_path=root/'validation_current/water_geometry_v116.json'
    audit = json.loads(audit_path.read_text()) if audit_path.is_file() else {'release':'v116','maps':{}}
    for entry in registry['maps']:
        scenario = entry['id']
        if scenario not in ('world_1401_1350','japan_1400'):
            continue
        if args.map and scenario!=args.map:continue
        path = root/entry['map_file']
        width,height,rows = read_map_records(path)
        land_rows = [r for r in rows if r[1] not in ('Sea Zone','Ocean')]
        land_ids = {r[0] for r in land_rows}
        blocked={p for p,v in read_location_properties(path).items() if v.get('impassable')}
        geom_path = path.parent/'province_polygons.json'
        geom = json.loads(geom_path.read_text())
        polygons = {p:geom['polygons'][p] for p in sorted(land_ids)}
        shapes = [set_precision(unary_union([Polygon(r).buffer(0) for r in polygons[row[0]]]),.001) for row in land_rows]
        tree = STRtree(shapes)
        land = coast_land(shapes,args.gap_tolerance,args.minimum_hole_area)
        band_land = coast_land([shape for shape in shapes if shape.area>=4],args.gap_tolerance,args.minimum_hole_area)
        print(scenario, 'land ready',flush=True)
        neighbors = {r[0]:set(r[5]) & land_ids for r in land_rows}
        protected_rows = [[*r[:5],sorted(neighbors[r[0]])] for r in land_rows]
        config = regions['maps'][scenario]
        for region in config['regions'].values():
            region['provinces'] = [p for p in region['provinces'] if p in land_ids]
        config['regions'].pop('ocean',None)
        assignment = {p:key for key,region in config['regions'].items() for p in region['provinces']}
        config['regions']['ocean'] = dict(name='Uncharted Ocean',color='#26495d',provinces=[])
        water = []; boundaries = {}; sea_links = {}; sea_regions = {}; ocean_count = 0
        total_water_area = 0; max_cell_error = 0
        def encode(ring):return [[x,y] for x,y in ring.coords[:-1]]
        for y in range(0,height,120):
            for x in range(0,width,120):
                cell = box(x,y,min(x+120,width),min(y+120,height))
                local = land.intersection(box(x-19,y-19,x+139,y+139))
                wet = cell.difference(local)
                band_local = band_land.intersection(box(x-19,y-19,x+139,y+139))
                coastal = band_local.buffer(18,quad_segs=2).difference(local).intersection(cell)
                deep = wet.difference(coastal)
                partitions = [('Sea Zone',p) for p in polygon_parts(coastal)] + [('Ocean',p) for p in polygon_parts(deep)]
                area = 0
                for kind,shape in partitions:
                    if shape.area <= 1e-9:
                        continue
                    a,b,c,d = shape.bounds
                    adjacent = {land_rows[int(i)][0] for i in tree.query(box(a-1.,b-1.,c+1.,d+1.)) if shapes[int(i)].distance(shape)<max(.002,args.gap_tolerance*2+.002)}
                    if kind=='Sea Zone' and not adjacent:
                        kind='Ocean'
                    if kind=='Ocean' and adjacent and all(shapes[next(i for i,r in enumerate(land_rows) if r[0]==p)].area<4 for p in adjacent):
                        kind='Sea Zone'
                    key = f'{"Coastal Sea" if kind=="Sea Zone" else "Ocean"} {scenario}-{len(water)+1:04d}'
                    anchor = shape.representative_point()
                    row = [key,kind,anchor.x,anchor.y,'Neutral',set(adjacent)-blocked,'none','Ocean','None']
                    water.append((row,shape));neighbors[key]=row[5]
                    for p in adjacent-blocked:neighbors[p].add(key)
                    polygons[key] = [encode(p.exterior) for p in fill_parts(shape)]
                    boundaries[key] = [encode(shape.exterior),*[encode(r) for r in shape.interiors]]
                    if kind=='Sea Zone':
                        region=assignment[min(sorted(adjacent),key=lambda p:shapes[next(i for i,r in enumerate(land_rows) if r[0]==p)].distance(anchor))]
                        sea_links[key]=sorted(adjacent-blocked);sea_regions[key]=region
                    else:
                        region='ocean';ocean_count+=1
                    config['regions'][region]['provinces'].append(key)
                    assert shape.is_valid and shape.geom_type=='Polygon'
                    assert shape.covers(anchor)
                    area+=shape.area
                max_cell_error=max(max_cell_error,abs(area-wet.area))
                total_water_area+=area
            print(scenario,'row',y,flush=True)
        # Water adjacency is physical boundary contact, never a bridge across land.
        water_shapes=[shape for _,shape in water]; water_tree=STRtree(water_shapes)
        for i,(row,shape) in enumerate(water):
            a,b,c,d=shape.bounds
            for j in water_tree.query(box(a-.00001,b-.00001,c+.00001,d+.00001)):
                j=int(j)
                if j<=i:continue
                other=water_shapes[j]
                if shape.distance(other)<1e-8 and shape.boundary.intersection(other.boundary).length>1e-7:
                    name=water[j][0][0];neighbors[row[0]].add(name);neighbors[name].add(row[0])
        fields={}
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if '|' in line and not line.lstrip().startswith((';','#')):
                values=[v.strip() for v in line.split('|')];fields[values[0]]=values
        output=['; v116 connected coastal and ocean locations; water is impassable.','[map]',f'width = {width}',f'height = {height}','[territories]']
        for row in land_rows:
            values=fields[row[0]];values[5]=';'.join(sorted(neighbors[row[0]]));output.append(' | '.join(values))
        for row,_ in water:
            row[5]=';'.join(sorted(neighbors[row[0]]));output.append(' | '.join(map(str,row)))
        path.write_text('\n'.join(output)+'\n',encoding='utf-8')
        geom.update(polygons=polygons,water_boundaries=boundaries,coastal_seas='v116 tolerant connected water; tiny islands removed; fill cuts excluded',water_tolerance=dict(gap_radius=args.gap_tolerance,minimum_hole_area=args.minimum_hole_area))
        geom_path.write_text(json.dumps(geom,separators=(',',':')),encoding='utf-8')
        entry.update(province_count=len(land_rows)+len(water),land_province_count=len(land_rows),ocean_location_count=ocean_count,maintained=True)
        if scenario=='world_1401_1350':entry['name']=f'World1401 ({len(land_rows)} land provinces)'
        manifest['maps'][scenario]=dict(land_rows=digest(protected_rows),land_polygons=digest({p:polygons[p] for p in sorted(land_ids)}),land_count=len(land_rows),sea_count=len(sea_links),sea_links=sea_links,sea_regions=sea_regions,ocean_count=ocean_count)
        audit['maps'][scenario]=dict(gap_radius=args.gap_tolerance,minimum_hole_area=args.minimum_hole_area,land_count=len(land_rows),sea_count=len(sea_links),ocean_count=ocean_count,connected_components=len(water),water_area=total_water_area,max_cell_area_error=max_cell_error,all_water_connected_per_location=True)
        assert max_cell_error<.001,max_cell_error
    for entry in registry['maps']:
        if entry['id'] not in ('world_1401_1350','japan_1400'):entry['maintained']=False
    regions_path.write_text(json.dumps(regions,indent=2)+'\n',encoding='utf-8')
    registry_path.write_text(json.dumps(registry,indent=2)+'\n',encoding='utf-8')
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    audit_path.write_text(json.dumps(audit,indent=2)+'\n')


if __name__=='__main__':main()
