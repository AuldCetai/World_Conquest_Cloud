"""Offline preservation, shared-path coverage and real-background pixel checks."""
import argparse,hashlib,json,math,random,sys,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.background_pyramid import open_pyramid
from core.country_borders import shared_land_segments,joined_land_paths
from core.map_data import read_map_records


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--baseline',type=Path,required=True);args=parser.parse_args()
    from PIL import Image,ImageChops
    Image.MAX_IMAGE_PIXELS=max(Image.MAX_IMAGE_PIXELS or 0,160_000_000)
    result=dict(release='v118',preserved_files=0,maps={})
    with zipfile.ZipFile(args.baseline) as archive:
        for name in archive.namelist():
            relative=name.split('/',1)[-1]
            if relative.startswith(('assets/','data/','maps/')) and not name.endswith('/'):
                assert archive.read(name)==(ROOT/relative).read_bytes(),relative
                result['preserved_files']+=1
    for scenario in ('world_1401_1350','japan_1400'):
        width,height,rows=read_map_records(ROOT/'maps'/scenario/'wc_world_map.txt')
        geometry=json.loads((ROOT/'maps'/scenario/'province_polygons.json').read_text())['polygons']
        territories={r[0]:(r[2],r[3],r[1]) for r in rows};owners={r[0]:r[4] for r in rows}
        raw=shared_land_segments(geometry,territories)
        active={edge:tuple(sorted((owners[a],owners[b]))) for edge,(a,b) in raw.items() if owners[a]!=owners[b]}
        paths=joined_land_paths(active)
        reconstructed={tuple(sorted((a,b))):pair for path,pair in paths.items() for a,b in zip(path,path[1:])}
        assert reconstructed==active
        source_path=ROOT/'assets/backgrounds'/f'{scenario}_background.png'
        source=open_pyramid(source_path,(width,height));assert source is not None
        maximum=0;checks=0;rng=random.Random(118)
        with Image.open(source_path) as master:
            master.load()
            for zoom in [1.5+i*.25 for i in range(13)]:
                tw,th=round(width*zoom),round(height*zoom)
                for _ in range(16):
                    # Include source-tile seams and representative interior patches.
                    x=max(0,min(tw-64,rng.randrange(max(1,tw//512))*512-16))
                    y=max(0,min(th-64,rng.randrange(max(1,th//512))*512-16))
                    actual=source.sample_chunk(zoom,(x,y,x+64,y+64),(width,height))
                    expected=master.resize((64,64),Image.Resampling.BILINEAR,
                        box=(x*master.width/tw,y*master.height/th,(x+64)*master.width/tw,(y+64)*master.height/th))
                    error=max(high for low,high in ImageChops.difference(actual,expected).getextrema())
                    assert error<=2,(scenario,zoom,x,y,error)
                    maximum=max(maximum,error);checks+=1
        tile_files=list(source.folder.rglob('*.png'))
        result['maps'][scenario]=dict(raw_shared_edges=len(raw),international_edges=len(active),national_paths=len(paths),
            exact_path_coverage=True,max_geometry_displacement=0,background_pixel_patches=checks,
            maximum_channel_error=maximum,tile_files=len(tile_files),derived_bytes=sum(p.stat().st_size for p in source.folder.rglob('*') if p.is_file()),
            native_size=source.size,logical_size=[width,height],master_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest())
    path=ROOT/'validation_current/renderer_audit_v118.json';path.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':main()
