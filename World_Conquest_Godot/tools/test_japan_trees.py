"""Independent geometric/data QA for offline trees. No runtime or source edits.

Run with the same tools/requirements-import.txt dependencies. Optional --report
is a scratch JSON file. Geometry assertions use original raw land polygons and
the road/river/lake/district sources, not the placement generator's functions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
import shapely
from shapely.geometry import LineString, Point, Polygon, shape
from japan_lake_water import lake_sources

ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/"data/scenarios/japan_1400"


def load(path):return json.loads(path.read_text(encoding="utf-8-sig"))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run(report=None):
    checks=[]
    def check(value,message):
        checks.append({"pass":bool(value),"message":message})
        if not value:print("FAIL",message)
    manifest=load(SCENARIO/"trees.json")
    records=np.fromfile(SCENARIO/"trees.bin",dtype="<f4").reshape(-1,8)
    check(len(records)==manifest["count"] and np.isfinite(records).all(),"binary count and all floats finite")
    check(not manifest["provisional_without_roads"],"production dataset includes roads")
    for name,value in manifest["source_sha256"].items():
        matches=list(SCENARIO.rglob(name))+list((ROOT/"Assets/terrain").glob(name))
        check(len(matches)==1 and sha(matches[0])==value,"source hash current: "+name)
    check(sha(SCENARIO/"trees.bin")==manifest["binary_sha256"],"binary digest")
    atlas=ROOT/"Assets/terrain/japan_tree_crowns.png"
    check(sha(atlas)==manifest["atlas_sha256"],"atlas digest")
    check(manifest["lod_zoom"]==[5.5,8.0],"complementary tree/canopy LOD endpoints")
    covered=np.zeros(len(records),np.uint8)
    chunks_inside=True
    for chunk in manifest["chunks"]:
        a,b=chunk["offset"],chunk["offset"]+chunk["count"]
        covered[a:b]+=1
        x,y,w,h=chunk["rect"];r=records[a:b]
        chunks_inside=chunks_inside and bool(np.all((r[:,0]>=x)&(r[:,0]<x+w)&(r[:,1]>=y)&(r[:,1]<y+h)))
    check(chunks_inside,"every chunk contains its record centers")
    check(np.all(covered==1),"chunk ranges partition the binary exactly")
    check(np.all((records[:,4]>=0)&(records[:,4]<16)&(records[:,4]==np.floor(records[:,4]))),"atlas index in sixteen cells")
    check(len(np.unique(records[:,4]))==16,"all stable species variants used")
    radius=records[:,2].astype(float)
    points=shapely.points(records[:,0],records[:,1])
    world=load(SCENARIO/"map.json")
    raw=load(SCENARIO/"polygons.json")["polygons"]
    land=shapely.union_all([shapely.make_valid(Polygon(r)) for pid,rings in raw.items()
                           if not world["provinces"].get(pid,{}).get("water",False)
                           for r in rings if len(r)>=3])
    shapely.prepare(land)
    check(np.all(shapely.covers(land,points)),"every tree center lies on actual raw dry land")
    # Boundary segments indexed individually avoid one enormous distance scan.
    segments=[]
    for polygon in shapely.get_parts(land):
        if polygon.geom_type!="Polygon":continue
        for ring in [polygon.exterior,*polygon.interiors]:
            xy=np.asarray(ring.coords)
            segments.extend(shapely.linestrings(np.stack((xy[:-1],xy[1:]),axis=1)))
    coast_pairs=shapely.STRtree(segments).query(points,predicate="dwithin",distance=radius+.001)
    check(coast_pairs.shape[1]==0,"entire padded crown stays inside raw coastline")
    protections={
        "reserved building plots":[Point(v[2],v[3]).buffer(v[4],quad_segs=24) for v in load(SCENARIO/"building_districts.json").values()],
        "town cores":[Point(v[2],v[3]).buffer(2.2,quad_segs=10) for v in load(SCENARIO/"settlement_sites.json").values()],
        "river banks":[LineString(v["points"]).buffer(v["width_map_units"]*.5+.1,quad_segs=16) for v in load(SCENARIO/"rivers.json")["rivers"]],
        "road carriageways and margins":[LineString(v["points"]).buffer(v["width_map_units"]*.5+.10,quad_segs=16) for v in load(SCENARIO/"roads.json")["edges"]],
        "actual lake water":[shape(f["geometry"]) for path in lake_sources(SCENARIO) for f in load(path)["features"]],
    }
    approaches_path=SCENARIO/"district_approaches.json"
    if approaches_path.exists():
        sites=load(SCENARIO/"settlement_sites.json");districts=load(SCENARIO/"building_districts.json")
        protections["short local district approach lanes"]=[LineString([sites[pid][2:4],end]).buffer(.014*districts[pid][4]+.06,quad_segs=16)
                                                         for pid,end in load(approaches_path).items() if pid in sites and pid in districts]
    for name,geometry in protections.items():
        hits=shapely.STRtree(geometry).query(points,predicate="dwithin",distance=radius-.000001)
        check(hits.shape[1]==0,"no crown intersects "+name)
    mask=np.asarray(Image.open(ROOT/"Assets/terrain/japan_1400_landscape_mask.png"))
    sampled=mask[np.minimum(mask.shape[0]-1,(records[:,1]*mask.shape[0]/2400).astype(int)),np.minimum(mask.shape[1]-1,(records[:,0]*mask.shape[1]/3000).astype(int))]
    check(np.all((sampled[:,0]>30)&(sampled[:,1]<46)&(sampled[:,3]>253)),"all trees follow forest cover, spare rice parcels, respect legal mask")
    dem=np.asarray(Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")),dtype=np.float32)-12000.
    def altitude(x,y):
        return dem[(y.astype(float)*dem.shape[0]/2400).astype(int),
                   (x.astype(float)*dem.shape[1]/3000).astype(int)]
    elevation=altitude(records[:,0],records[:,1])
    check(manifest.get("timberline_m")==[1850,2370] and np.all(elevation<2370),"alpine summits remain tree-free")
    t=np.clip((elevation.astype(float)-1850.)/520.,0,1)
    retention=1.-t*t*(3.-2.*t)
    check(np.all(radius>0) and np.all(radius<=.6*(.43+.57*retention)+1e-6),"high crowns taper with altitude")
    check(np.all(np.abs(np.sin(records[:,3].astype(float)*521.7))<=retention),"alpine stands are thinned")
    from prepare_japan_clearances import batches
    clear=True
    for kind,_,xy,_,tiles in batches():
        if kind=="trees" or kind.startswith("0:"): continue
        if tiles is not None:
            xy=xy[(tiles<8)|(tiles==14)]
        if np.any(altitude(xy[:,0],xy[:,1])>1840): clear=False
    check(clear,"alpine rock faces stay clear of boulders, scrub and roadside trees")
    check(np.all(np.isin((records[elevation>1600,4]/4).astype(int),[1,3])),"high-altitude stands use conifer crown species")
    q=manifest["crown_opaque_diameter_quantiles"]
    check(.45<=q[1]<=.60 and .55<=q[2]<=.80 and q[3]<=1.07,"visible crown diameter median/Q3/rare size agrees with roof scale")
    result={"checks":len(checks),"passed":sum(c["pass"] for c in checks),"trees":len(records),"chunks":len(manifest["chunks"]),"crown_quantiles_world":q,"failures":[c["message"] for c in checks if not c["pass"]]}
    if report:report.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result));return not result["failures"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--report",type=Path);args=p.parse_args()
    raise SystemExit(0 if run(args.report) else 1)
