"""Bake terrain-conforming Japanese harbors. Reuses the sea outline from straits.
Run after roads and rivers, before prepare_japan_shoreline.py.
Coordinates are world units. The harbor frame is X along shore and Y to sea.
"""
import json
import math
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from japan_lake_water import lake_geometry
from japan_strait_paths import _coast

FOLDER = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"


def port_bounds(row):
    """Reuse the reserved footprint on both sides of the largest quay."""
    axis = np.array([[np.cos(row["angle"]), np.sin(row["angle"])]])
    offshore = np.column_stack((-axis[:,1],axis[:,0]))
    point = np.asarray([row["point"]])
    size = row["scale"]
    front = .82*np.linalg.norm(np.subtract(row["shoreline"][-1],row["shoreline"][0]))*.5
    return (box(point,axis,offshore,3.35*size,.265*size,4.90*size)[0],
            box(point,axis,offshore,front if row["narrow"] else 2.30*size,-.265*size,-1.62*size)[0])


def load(name):
    return json.loads((FOLDER / (name + ".json")).read_text(encoding="utf-8-sig"))


def coastlines(land, lakes):
    # _coast fills all enclosed holes, including lakes. A tiny tolerance
    # compensates for float32 border mismatches at province junctions.
    borders = shapely.STRtree(list(shapely.get_parts(land.boundary)))
    provinces = load("polygons")["polygons"]
    for pid, site in sorted(load("settlement_sites").items()):
        town = Point(site[2:4])
        area = shapely.union_all([Polygon(r) for r in provinces[pid] if len(r) >= 3])
        area = next(p for p in shapely.get_parts(area) if p.covers(town))
        clip = area.buffer(.003)
        lines = [borders.geometries[i].intersection(clip) for i in borders.query(clip)]
        coast = shapely.line_merge(shapely.union_all(lines).difference(lakes))
        if coast.length > .05:
            yield pid, town, area, coast


def candidates(coast, size, front):
    result = []
    for line in shapely.get_parts(coast):
        if line.length < 2 * front + .025:
            continue
        count = max(3, math.ceil((line.length - 2*front) / max(.3, size*.84)))
        distances = np.linspace(front + .01, line.length - front - .01, count)
        sample = distances[:, None] + np.linspace(-front, front, 17)
        xy = shapely.get_coordinates(shapely.line_interpolate_point(line, sample))
        result.append(xy.reshape(count, 17, 2))
    if result:
        return np.concatenate(result)
    return np.empty((0, 17, 2))


def box(origin, along, out, half, near, far):
    return shapely.polygons(np.stack([origin + along*x + out*y for x,y in
        [(-half, near), (half, near), (half, far), (-half, far)]], axis=1))


def connector(start, end, dry):
    # A gentle curve fits the same clearance as a straight driveway. Never
    # let smoothing take a short cut across a river, sea or provincial border.
    delta = end - start
    count = int(np.clip(np.linalg.norm(delta) / 1.4, 4, 28))
    t = np.linspace(0., 1., count)[:, None]
    lateral = np.array([-delta[1], delta[0]])
    for offset in (.073, -.055, .025, 0.):
        xy = start + t * delta + lateral * offset * np.sin(t * np.pi) * (1. + .38 * np.cos(t * np.pi))
        if dry.covers(LineString(xy)):
            return xy
    return None


def choose_site(pid, town, region, coast, land, wet, roads, lakes, occupied, allow_bridge=False, verge=0.):
    # Include the town anchor explicitly. Each driveway terminates exactly
    # on an existing centreline. Use only segments inside the same province.
    channels = [wet.geometries[i] for i in wet.query(region, predicate="intersects")]
    dry = region.difference(shapely.union_all(channels))
    street = shapely.geometry.GeometryCollection([roads.geometries[i] for i in roads.query(region)] + [town])
    for size, narrow in [(1.,False),(.81,False),(.64,False),(.48,False),
                         (.7,True),(.52,True),(.39,True),(.3,True)]:
        front = min(.29, coast.length*.38) if narrow else 2.45*size
        sites = candidates(coast, size, front)
        if not len(sites):
            continue
        origin = sites[:,8,:]
        tangent = sites[:,-1,:] - sites[:,0,:]
        tangent /= np.maximum(1e-8, np.linalg.norm(tangent, axis=1)[:,None])
        normal = np.column_stack((-tangent[:,1], tangent[:,0]))
        flip = shapely.covers(land, shapely.points(origin + normal * size*.28))
        normal[flip] *= -1
        tangent[flip] *= -1
        depth = np.abs(np.sum((sites-origin[:,None,:]) * normal[:,None,:], axis=2))
        valid = np.max(depth, axis=1) < size*.22
        # Reserve the complete maximum footprint, including moored craft.
        sea = box(origin,tangent,normal,size*3.35,.265*size,4.90*size)
        valid &= ~shapely.intersects(land, sea)
        yard = box(origin,tangent,normal,front*.82 if narrow else 2.30*size,-.265*size,-1.62*size)
        valid &= shapely.covers(dry, yard)
        idx = np.flatnonzero(valid)
        if not len(idx):
            continue
        corridor = region.difference(lakes) if allow_bridge else dry
        access = corridor.buffer(-.086 * min(1., size*1.35),quad_segs=3)
        ends = origin - normal * size*.6
        targets = street.intersection(access)
        if targets.is_empty:
            continue
        paths = shapely.shortest_line(shapely.points(ends[idx]), targets)
        score = shapely.length(paths) + .11*np.linalg.norm(origin[idx]-np.asarray(town.coords)[0], axis=1)
        score += np.max(depth[idx],axis=1)*7.
        # Avoid burying the existing road beneath the storehouses if possible.
        score += np.maximum(0., 2.1 - shapely.length(paths))*2.3
        shapely.prepare(access)
        for k in np.argsort(score,kind="stable"):
            i = idx[k]
            if any(other.intersects(sea[i]) for other in occupied):
                continue
            drive = connector(np.asarray(paths[k].coords[-1]), ends[i], access)
            if drive is None:
                continue
            if verge and not region.covers(LineString(drive).buffer(verge)):
                continue
            spans = []
            if allow_bridge:
                crossing = LineString(drive).intersection(shapely.union_all(channels))
                if crossing.geom_type != "LineString" or crossing.is_empty or crossing.length > 2.:
                    continue
                spans.append(np.round(crossing.coords, 6).tolist())
            occupied.append(sea[i].buffer(.15))
            shore = sites[i,::-1] if flip[i] else sites[i]
            return dict(province=pid, point=origin[i].round(6).tolist(), scale=size, narrow=narrow,
                angle=round(math.atan2(tangent[i,1],tangent[i,0]),8), shoreline=shore.round(6).tolist(),
                connector=drive.round(6).tolist(), spans=spans)
    # A river may divide the entire province with all roads on the inland
    # bank. Permit only one short timber span, never a lake or sea crossing.
    if not allow_bridge:
        return choose_site(pid,town,region,coast,land,wet,roads,lakes,occupied,True,verge)
    raise ValueError(f"No harbor site for {pid}")


def main():
    land = _coast(FOLDER)
    lakes = lake_geometry(FOLDER)
    shapely.prepare(land)
    rivers = [LineString(r["points"]).buffer(.5*r["width_map_units"]+.10, quad_segs=3)
              for r in load("rivers")["rivers"]]
    wet = shapely.STRtree(rivers + list(shapely.get_parts(lakes)))
    roads = shapely.STRtree([LineString(e["points"]) for e in load("roads")["edges"]])
    rows = []
    occupied = []
    for pid, town, region, coast in coastlines(land, lakes):
        row = choose_site(pid, town, region, coast, land, wet, roads, lakes, occupied)
        rows.append(row)
    # Re-check the quantized coordinates that ship with the game.
    for row in rows:
        centerline = LineString(row["connector"])
        link = Point(row["connector"][0])
        if not land.covers(centerline) or lakes.intersects(centerline):
            raise ValueError(f"Wet access lane for {row['province']}")
        if roads.geometries[roads.nearest(link)].distance(link) > .00002:
            raise ValueError(f"Unconnected driveway for {row['province']}")
    data = {"schema":1,"map_id":"japan_1400","harbors":rows}
    (FOLDER / "harbors.json").write_text(json.dumps(data,separators=(",",":"))+"\n", encoding="utf-8")
    from scenery_cache_manifest import refresh
    refresh(FOLDER.parents[2], ('japan_harbors',))
    print(len(rows), "harbors,", sum(row["narrow"] for row in rows), "narrow frontages")


if __name__ == "__main__":
    main()
