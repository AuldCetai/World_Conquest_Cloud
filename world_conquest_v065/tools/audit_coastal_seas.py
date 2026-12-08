"""Offline GIS and previous-release preservation audit; Shapely is optional tooling."""
import argparse
import json
from pathlib import Path
import sys
import zipfile


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--vendor',type=Path,required=True)
    parser.add_argument('--baseline-zip',type=Path,required=True)
    args=parser.parse_args();sys.path.insert(0,str(args.vendor.resolve()))
    from shapely import set_precision, intersection
    from shapely.geometry import Polygon,box
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from core.map_data import read_map_records
    from tools.build_coastal_seas import coast_land
    manifest=json.loads((root/'data/scenarios/coastal_seas.json').read_text())
    def polygon_parts(shape):
        if shape.geom_type=='Polygon':return [shape]
        return [p for child in getattr(shape,'geoms',()) for p in polygon_parts(child)]
    result={}
    with zipfile.ZipFile(args.baseline_zip) as archive:
        for scenario,audit in manifest['maps'].items():
            path=root/'maps'/scenario/'wc_world_map.txt';w,h,rows=read_map_records(path)
            sea_ids={r[0] for r in rows if r[1]=='Sea Zone'}
            geometry=json.loads((path.parent/'province_polygons.json').read_text())['polygons']
            prefix=next(n.rsplit('/',1)[0]+'/' for n in archive.namelist() if n.endswith(f'maps/{scenario}/wc_world_map.txt'))
            old=json.loads(archive.read(prefix+'province_polygons.json'))['polygons']
            def fields(text):
                out={}
                for line in text.splitlines():
                    if '|' not in line or line.lstrip().startswith((';','#')):continue
                    v=[f.strip() for f in line.split('|')]
                    if v[1]=='Sea Zone':continue
                    v[5]=sorted(n.strip() for n in v[5].split(';') if n.strip() and not n.strip().startswith(('Sea Zone','Coastal Sea ')))
                    out[v[0]]=v
                return out
            unchanged_fields=fields(path.read_text(encoding='utf-8-sig'))==fields(archive.read(prefix+'wc_world_map.txt').decode('utf-8-sig'))
            land_ids=set(geometry)-sea_ids
            unchanged_geometry=all(geometry[p]==old[p] for p in land_ids)
            invalid=sum(not Polygon(r).is_valid for p in sea_ids for r in geometry[p])
            land=coast_land([set_precision(unary_union([Polygon(r).buffer(0) for r in geometry[row[0]]]),.001) for row in rows if row[1]!='Sea Zone'])
            # Zones are clipped to disjoint grid cells. Audit each cell without a
            # costly whole-world sea union or whole-world boolean intersection.
            buckets={}
            for p in sea_ids:
                for ring in geometry[p]:
                    shape=Polygon(ring);anchor=shape.representative_point()
                    cell=(int(anchor.x//120)*120,int(anchor.y//120)*120)
                    clip=box(cell[0],cell[1],min(cell[0]+120,w),min(cell[1]+120,h))
                    assert shape.difference(clip).area<1e-6,(scenario,p,'outside coastal cell')
                    buckets.setdefault(cell,[]).append(shape)
            missing=0.0;omitted_offshore=0.0;overlap=0.0;sea_overlap=0.0;outside_band=0.0
            shoreline=land.boundary
            for y in range(0,h,120):
                for x in range(0,w,120):
                    local=land.intersection(box(x-19,y-19,x+139,y+139))
                    expected=local.buffer(18,quad_segs=2).difference(local).intersection(box(x,y,min(x+120,w),min(y+120,h)))
                    shapes=buckets.get((x,y),[])
                    local_land=unary_union(polygon_parts(local))
                    cell_overlap=0.0
                    if shapes:
                        tree=STRtree(shapes)
                        for i,shape in enumerate(shapes):
                            outside_band+=shape.difference(expected).area
                            overlap+=intersection(shape,local_land,grid_size=.001).area
                            for other in tree.query(shape,predicate='intersects'):
                                if int(other)>i:
                                    cell_overlap+=intersection(shape,shapes[int(other)],grid_size=.001).area
                    # Independent containment + pairwise-disjointness + area
                    # conservation verifies coverage without rebuilding a sea union.
                    uncovered=max(0.0,expected.area-sum(shape.area for shape in shapes)+cell_overlap)
                    sea_overlap+=cell_overlap
                    if shoreline.intersects(box(x,y,min(x+120,w),min(y+120,h))):missing+=uncovered
                    else:omitted_offshore+=uncovered
            result[scenario]=dict(land_count=len(land_ids),sea_count=len(sea_ids),land_fields_unchanged=unchanged_fields,land_geometry_unchanged=unchanged_geometry,invalid_sea_rings=invalid,uncovered_band_area=missing,sea_land_overlap_area=overlap,sea_sea_overlap_area=sea_overlap,omitted_offshore_only_area=omitted_offshore,outside_band_area=outside_band)
            print(scenario,result[scenario],flush=True)
            assert unchanged_fields and unchanged_geometry and invalid==0 and missing<.05 and overlap<.05 and abs(sea_overlap)<.05 and outside_band<.05,result[scenario]
    (root/'validation_current/coastal_geometry_v110.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
