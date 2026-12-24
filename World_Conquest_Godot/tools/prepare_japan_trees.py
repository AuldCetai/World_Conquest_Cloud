"""Deterministic nadir crown art and compact Japan tree instances.

Offline only; install tools/requirements-import.txt. Uses actual forest mask,
DEM, protected land, building districts, rivers and reconstructed road corridors.
No textures, geometry or random values are created by the runtime layer.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely
from shapely.geometry import LineString, Point, Polygon
from japan_lake_water import lake_geometry, lake_sources

from generate_japan_ground import value_noise

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "data/scenarios/japan_1400"
SEED = 1400261215
CHUNK = 64.
SPACING = .52
CELL = 128
DIAMETER_MAX = 1.2
CROWN_SCALE = .85


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def crown_atlas(destination, preview=None):
    """Photo-textured, layered top views with irregular botanical silhouettes."""
    source = Image.open(ROOT / "Assets/terrain/forest_topdown_tile.png").convert("RGB")
    atlas = Image.new("RGBA", (CELL*4, CELL*4))
    yy, xx = np.mgrid[:CELL, :CELL].astype(np.float32)
    dx, dy = (xx-63.5)/52., (yy-63.5)/52.
    r, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    for cell in range(16):
        rng = np.random.default_rng(SEED+cell*193)
        kind = cell//4
        phase = rng.uniform(-math.pi, math.pi, 5)
        edge = 1.+.055*np.sin(a*7+phase[0])+.045*np.sin(a*11+phase[1])+.025*np.sin(a*17+phase[2])
        if kind in (1, 3):
            # Japanese cedar/pine crowns seen vertically, not upright fir icons.
            edge -= .15*(.5+.5*np.cos(a*(9 if kind == 1 else 13)+phase[3]))
        alpha = np.clip((edge-r)*22, 0, 1)
        sx, sy = int(rng.integers(0, 760)), int(rng.integers(0, 760))
        texture = np.asarray(source.crop((sx, sy, sx+256, sy+256)).resize((CELL, CELL), Image.Resampling.LANCZOS), dtype=np.float32)
        # Fine leaf clusters and radial depth keep each small tree legible.
        leaf = value_noise(xx, yy, 8., SEED+cell)+.45*value_noise(xx, yy, 3.2, SEED+800+cell)
        radial = np.clip(1.-r, 0, 1)
        light = .72+.35*radial+.19*(leaf-.7)+.09*(-dx-dy)
        if kind in (1, 3):
            light += .12*np.cos(a*(11 if kind == 1 else 17)+phase[0])*(.3+.7*r)
        tint = np.array(((.91,1.02,.85),(.83,.96,.84),(1.06,1.05,.81),(.86,.95,.94))[kind])
        rgb = np.clip(texture*light[...,None]*tint, 0, 255).astype(np.uint8)
        tile = Image.fromarray(np.dstack((rgb, np.uint8(alpha*255))), "RGBA")
        # Small contact shadow lives underneath the crown and never becomes a trunk.
        shadow = Image.new("RGBA", (CELL,CELL))
        shadow.putalpha(Image.fromarray(np.uint8(alpha*52)).filter(ImageFilter.GaussianBlur(2)))
        shifted = Image.new("RGBA", (CELL,CELL)); shifted.alpha_composite(shadow, (1,2))
        shifted.alpha_composite(tile)
        atlas.alpha_composite(shifted, ((cell%4)*CELL,(cell//4)*CELL))
    destination.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(destination, optimize=True)
    if preview:
        sheet = Image.new("RGBA", atlas.size, (126,130,97,255)); sheet.alpha_composite(atlas)
        sheet.convert("RGB").save(preview)


def sample(array, x, y):
    height, width = array.shape[:2]
    return array[np.minimum(height-1, (y*height/2400).astype(np.int32)),
                 np.minimum(width-1, (x*width/3000).astype(np.int32))]


def timberline(records, dem):
    """Keep the original seeded placement stream intact below the alpine zone.

    Sample at the packed position. Reuse the crown angle as a stable thinning
    key, so tapering one stand never rerolls the next chunk or costs a frame.
    """
    x, y = records[:, :2].astype(float).T
    heights = sample(dem, x, y)
    high = heights > 1850
    if not high.any():
        return records
    t = np.clip((heights[high].astype(float) - 1850.) / 520., 0., 1.)
    density = 1. - t*t*(3.-2.*t)
    records[high, 2] *= .43 + .57*density
    keep = ~high
    keep[high] = np.abs(np.sin(records[high, 3].astype(float)*521.7)) < density
    return records[keep]


def woodland_chunks(dem, allow_no_roads=False):
    """Reserve sites before thinning, shared by the forest and rural bakes."""
    roads_path = SCENARIO / "roads.json"
    if not roads_path.exists() and not allow_no_roads:
        raise SystemExit("roads.json is required for production placement; --draft-no-roads is preview only")
    mask = np.asarray(Image.open(ROOT / "Assets/terrain/japan_1400_landscape_mask.png").convert("RGBA"))
    districts = load(SCENARIO / "building_districts.json")
    sites = load(SCENARIO / "settlement_sites.json")
    world=load(SCENARIO/"map.json")
    raw=load(SCENARIO/"polygons.json")["polygons"]
    land=shapely.union_all([shapely.make_valid(Polygon(r)) for pid,rings in raw.items()
                           if not world["provinces"].get(pid,{}).get("water",False)
                           for r in rings if len(r)>=3])
    shapely.prepare(land)
    # Reserve future house plots too. Tree crowns cannot reach the reserved disk.
    obstacles = [Point(v[2],v[3]).buffer(v[4]+.16, quad_segs=24) for v in districts.values()]
    for polygon in shapely.get_parts(land):
        if polygon.geom_type!="Polygon":continue
        for ring in [polygon.exterior,*polygon.interiors]:
            xy=np.asarray(ring.coords)
            obstacles.extend(shapely.linestrings(np.stack((xy[:-1],xy[1:]),axis=1)))
    obstacles += [Point(v[2],v[3]).buffer(2.2, quad_segs=10) for v in sites.values()]
    obstacles.extend(part.buffer(.4, quad_segs=4) for part in shapely.get_parts(lake_geometry(SCENARIO)))
    rivers = load(SCENARIO / "rivers.json")["rivers"]
    obstacles += [LineString(r["points"]).buffer(r["width_map_units"]*.5+.4, quad_segs=4) for r in rivers]
    roads = load(roads_path).get("edges",[]) if roads_path.exists() else []
    obstacles += [LineString(e["points"]).buffer(e["width_map_units"]*.5+.46, quad_segs=4) for e in roads]
    approaches_path=SCENARIO/"district_approaches.json"
    if approaches_path.exists():
        obstacles += [LineString([sites[pid][2:4],endpoint]).buffer(.014*districts[pid][4]+.46,quad_segs=4)
                      for pid,endpoint in load(approaches_path).items() if pid in sites and pid in districts]
    tree = shapely.STRtree(obstacles)
    rng = np.random.default_rng(SEED)
    for cy in np.arange(0,2400,CHUNK):
        for cx in np.arange(0,3000,CHUNK):
            # Empty water chunks never allocate the candidate cloud.
            sub = mask[int(cy/2400*len(mask)):int(min(2400,cy+CHUNK)/2400*len(mask))+1,
                       int(cx/3000*mask.shape[1]):int(min(3000,cx+CHUNK)/3000*mask.shape[1])+1]
            if not np.any((sub[...,0] > 28)&(sub[...,3] > 250)): continue
            yy,xx=np.mgrid[cy:min(2400,cy+CHUNK):SPACING,cx:min(3000,cx+CHUNK):SPACING]
            x=(xx.ravel()+rng.uniform(.02,SPACING-.02,xx.size)).astype(np.float32)
            y=(yy.ravel()+rng.uniform(.02,SPACING-.02,yy.size)).astype(np.float32)
            inside=(x<min(3000,cx+CHUNK))&(y<min(2400,cy+CHUNK));x,y=x[inside],y[inside]
            m=sample(mask,x,y).astype(np.float32)/255.
            z=sample(dem,x,y)
            # Multi-scale nonperiodic groupings, irregular openings and fringes.
            group=.52*value_noise(x,y,19.,SEED+1)+.30*value_noise(x,y,6.1,SEED+2)+.18*value_noise(x,y,1.7,SEED+3)
            density=np.clip((m[:,0]-.07)*1.25,0,.92)*np.clip((group-.25)*2.1,0,1)
            density*=np.clip((3000-z)/1000,.15,1.)
            keep=(rng.random(len(x))<density)&(m[:,0]>.12)&(m[:,1]<.18)&(m[:,3]>.995)&(z<3200)
            x,y,z=x[keep],y[keep],z[keep]
            if not len(x): continue
            # Crown occupies ~81% of padded quad: visible median .54, Q3 .70.
            d=np.clip(rng.lognormal(math.log(.67),.36,len(x)),.37,DIAMETER_MAX).astype(np.float32)
            points=shapely.points(x,y)
            pairs=tree.query(points,predicate="dwithin",distance=d*.5+.002)
            safe=shapely.covers(land,points)
            if len(pairs): safe[np.unique(pairs[0])]=False
            x,y,z,d=x[safe],y[safe],z[safe],d[safe]
            if not len(x): continue
            species=rng.choice(4,len(x),p=[.44,.27,.15,.14])
            species=np.where(z>1600,rng.choice([1,3],len(x)),species)
            variants=rng.integers(0,4,len(x))
            tint=np.clip(rng.normal(1.,.055,(len(x),3)),.84,1.12)
            tint[:,1]*=rng.uniform(.97,1.03,len(x))
            records=np.column_stack((x,y,d*.5,rng.uniform(-math.pi,math.pi,len(x)),species*4+variants,tint)).astype("<f4")
            yield [float(cx),float(cy),CHUNK,CHUNK], records


def bake(allow_no_roads=False, preview=None):
    started = time.perf_counter()
    roads_path = SCENARIO / "roads.json"
    approaches_path = SCENARIO / "district_approaches.json"
    dem = np.asarray(Image.open((Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png")), dtype=np.float32)-12000.
    arrays, chunks = [], []
    total = 0
    for rect, rows in woodland_chunks(dem, allow_no_roads):
        records = timberline(rows, dem)
        if not len(records):
            continue
        chunks.append({"rect":rect, "offset":total, "count":len(records)})
        arrays.append(records)
        total += len(records)
    records=np.concatenate(arrays) if arrays else np.empty((0,8),dtype="<f4")
    binary=SCENARIO/"trees.bin";binary.write_bytes(records.tobytes())
    atlas=ROOT/"Assets/terrain/japan_tree_crowns.png";crown_atlas(atlas,preview)
    sources=[SCENARIO/"map.json",SCENARIO/"polygons.json",SCENARIO/"rivers.json",SCENARIO/"building_districts.json",SCENARIO/"settlement_sites.json",(Path(__file__).resolve().parents[1] / "Assets/source_geography/japan_dem_z8.png"),ROOT/"Assets/terrain/japan_1400_landscape_mask.png",ROOT/"Assets/terrain/forest_topdown_tile.png"]
    if roads_path.exists():sources.append(roads_path)
    sources.extend(lake_sources(SCENARIO))
    if approaches_path.exists():sources.append(approaches_path)
    manifest={"schema":1,"map_id":"japan_1400","world_rect":[0,0,3000,2400],"atlas":"res://Assets/terrain/japan_tree_crowns.png","atlas_grid":[4,4],"atlas_cell":CELL,"instances":"res://data/scenarios/japan_1400/trees.bin","record_floats":8,"record_fields":["x","y","radius","rotation","atlas_index","tint_r","tint_g","tint_b"],"count":total,"chunk_size":CHUNK,"chunks":chunks,"seed":SEED,"lod_zoom":[5.5,8.0],"diameter_quantiles":np.quantile(records[:,2]*2,[.25,.5,.75,.99]).tolist() if total else [],"max_diameter":float(records[:,2].max()*2) if total else 0,"source_sha256":{p.name:sha(p) for p in sources},"binary_sha256":sha(binary),"atlas_sha256":sha(atlas),"provisional_without_roads":not roads_path.exists(),"protection":{"district_radius_factor":.97,"town_core":2.2,"river_extra":.4,"road_extra":.46,"crown_radius_included":True},"placement":"jittered candidates with multiscale coherent cluster thinning; actual forest mask and elevation; explicit crown-distance corridors"}
    manifest["protection"]["district_radius_factor"]=1.0
    manifest["protection"]["local_approach_extra"]=.46
    manifest["crown_scale"]=CROWN_SCALE
    manifest["timberline_m"]=[1850,2370]
    manifest["record_radius_note"]="Conservative reserved radius; rendered radius multiplies crown_scale."
    # Distinguish transparent padding from actual opaque crown size for QA.
    alpha=np.asarray(Image.open(atlas))[...,3]
    ratios=[]
    for cell in range(16):
        yy,xx=np.where(alpha[(cell//4)*CELL:(cell//4+1)*CELL,(cell%4)*CELL:(cell%4+1)*CELL]>128)
        ratios.append(((xx.max()-xx.min()+1)+(yy.max()-yy.min()+1))/(2*CELL))
    visible_diameter=records[:,2]*2*np.array(ratios)[records[:,4].astype(np.int32)]*CROWN_SCALE
    manifest["crown_opaque_diameter_quantiles"]=np.quantile(visible_diameter,[.25,.5,.75,.99]).tolist()
    manifest["crown_opaque_cell_ratios"]=ratios
    (SCENARIO/"trees.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"trees":total,"chunks":len(chunks),"diameter_quantiles":manifest["diameter_quantiles"],"bytes":binary.stat().st_size,"seconds":round(time.perf_counter()-started,2),"provisional_without_roads":manifest["provisional_without_roads"]}))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft-no-roads",action="store_true")
    parser.add_argument("--preview",type=Path)
    args=parser.parse_args();bake(args.draft_no_roads,args.preview)
