"""Compare border sampling with the archived v131 implementation, without Tk."""
import argparse,json,sys,time,statistics,types,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.geometry_display import GeometryBorderSource
from core.map_data import read_map_records
from PIL import ImageChops


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--baseline',type=Path,required=True);args=parser.parse_args()
    with zipfile.ZipFile(args.baseline) as archive:
        name=next(n for n in archive.namelist() if n.endswith('/core/geometry_display.py'))
        old=types.ModuleType('previous_geometry');exec(compile(archive.read(name),name,'exec'),old.__dict__)
    results=[]
    for scenario in ('world_1401_1350','japan_1400'):
        folder=ROOT/'maps'/scenario;width,height,rows=read_map_records(folder/'wc_world_map.txt')
        geometry=json.loads((folder/'province_polygons.json').read_text())['polygons'];territories={r[0]:(r[2],r[3],r[1]) for r in rows}
        started=time.perf_counter();previous=old.GeometryBorderSource(geometry,territories,(width,height));old_build=(time.perf_counter()-started)*1000
        started=time.perf_counter();current=GeometryBorderSource(geometry,territories,(width,height));new_build=(time.perf_counter()-started)*1000
        known=frozenset(p for i,p in enumerate(sorted(current.geometry)) if i%3);previous=previous.filtered(known);current=current.filtered(known)
        centers=[territories[p][:2] for p in sorted(known)[::max(1,len(known)//8)]][:8]
        requests=[]
        for zoom in (1.5,3.,4.5):
            for x,y in centers:
                left=max(0,min(round(x*zoom)-128,round(width*zoom)-256));top=max(0,min(round(y*zoom)-128,round(height*zoom)-256))
                requests.append((zoom,(left,top,left+256,top+256)))
        for zoom,box in requests:
            a=previous.sample_chunk(zoom,box,(width,height));b=current.sample_chunk(zoom,box,(width,height))
            assert all(extrema==(0,0) for extrema in ImageChops.difference(a,b).getextrema()),(scenario,zoom,box)
        timings=[[],[]]
        for repeat in range(3):
            for index,source in ((0,previous),(1,current)) if repeat%2==0 else ((1,current),(0,previous)):
                started=time.perf_counter()
                for zoom,box in requests:source.sample_chunk(zoom,box,(width,height))
                timings[index].append((time.perf_counter()-started)*1000)
        row=dict(scenario=scenario,requests=len(requests),pixels_equal=True,previous_ms=timings[0],current_ms=timings[1],previous_build_ms=old_build,current_build_ms=new_build,edge_count=len(current.segments),sample_speedup=statistics.median(timings[0])/statistics.median(timings[1]))
        results.append(row);print(json.dumps(row),flush=True)
    (ROOT/'validation_current/border_sampling_v132.json').write_text(json.dumps(dict(release='v132',scope='CPU border sampling only, not campaign/frame speedup',results=results),indent=2))

if __name__=='__main__':main()
