"""Offline independent LOD validity/error and complete map/asset preservation."""
import argparse,json,sys,zipfile
from pathlib import Path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--vendor',type=Path,required=True);parser.add_argument('--baseline-zip',type=Path,required=True)
    args=parser.parse_args();sys.path.insert(0,str(args.vendor.resolve()))
    from shapely.geometry import Polygon,LineString
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from core.drawing_geometry import DrawingGeometry
    archive=zipfile.ZipFile(args.baseline_zip);prefix=archive.namelist()[0].split('/')[0]+'/'
    report=dict(release='v112',unchanged_data_map_asset_files=0,maps={})
    for name in archive.namelist():
        relative=name[len(prefix):]
        if relative.startswith(('assets/','maps/','data/')) and not name.endswith('/'):
            assert archive.read(name)==(root/relative).read_bytes(),relative
            report['unchanged_data_map_asset_files']+=1
    for scenario in ('world_1401_1350','japan_1400'):
        payload=json.loads((root/'maps'/scenario/'province_polygons.json').read_text());geometry=payload['polygons'];cache=DrawingGeometry();measurements=[]
        for zoom in (2.,3.,6.):
            paths=cache.prepare(geometry,zoom,excluded=payload.get('water_boundaries',{}));max_error=0;changed=0
            for p,rings in geometry.items():
                for original,flat in zip(rings,paths[p]):
                    points=list(zip(flat[::2],flat[1::2]))
                    if points==[tuple(pt) for pt in original]:continue
                    old=Polygon(original);new=Polygon(points)
                    assert new.is_valid and not new.is_empty,(p,zoom)
                    error=old.boundary.hausdorff_distance(new.boundary)*zoom
                    assert error<=.200001,(p,zoom,error)
                    max_error=max(max_error,error);changed+=1
                    assert {tuple(pt) for pt in original}&cache.protected<=set(points),(p,zoom,'shared vertex')
            measurements.append(dict(zoom=zoom,changed_rings=changed,maximum_screen_error=max_error,**cache.stats))
            print(scenario,measurements[-1],flush=True)
        report['maps'][scenario]=measurements
    (root/'validation_current/drawing_lod_v112.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':main()
