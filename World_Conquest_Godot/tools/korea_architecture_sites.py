"""Reserve the Korean town center, a separate industrial district and its lane.

Called by the offline module builder after ground, routes, ports, waterworks,
mines and forts. No searches in the engine, no mutation of the input chart.
"""
import json
import math
from pathlib import Path

import numpy as np
import shapely as geo
from korea_architecture import MONUMENTS
from prepare_japan_harbors import port_bounds
from prepare_japan_clearances import stages

REGION = Path(__file__).resolve().parents[1] / "data/regions/korea"


def obstacles(module, forts):
    for river in json.loads((REGION/"rivers.json").read_bytes())["rivers"]:
        yield geo.LineString(river["points"]).buffer(.55*river["width_map_units"]+.3,quad_segs=5)
    for dock in module.get("harbors", []):
        for block in port_bounds(dock):
            yield block.buffer(.15)
        yield geo.LineString(dock["shoreline"]).buffer(.51*dock["scale"])
    for bridge in module.get("bridges", []):
        for path in bridge["deck_paths"]:
            yield geo.LineString(path).buffer(.5*bridge["width_map_units"]+.14)
    for row in module.get("irrigation",{}).values():
        if "center" in row:
            yield geo.Point(row["center"]).buffer(row["radius"]+.11)
        if all(k in row for k in ("dam","flow","fields","pool")):
            yield geo.union_all(list(stages(row))).buffer(.18)
    for mine in module.get("mines",{}).values():
        yield geo.Point(mine["center"]).buffer(mine["radius"]*1.25+.11)
    for fort in forts.values():
        yield geo.Point(fort["point"]).buffer(fort["radius"]+.08,quad_segs=24)


def lots(land, town, lines, roadbeds, hard, historic):
    # This point is also the exact endpoint of every intercity route here.
    point=geo.Point(town)
    near=hard.query(point,predicate="dwithin",distance=36.)
    blocked=hard.geometries[near]
    dry=land.buffer(-.21,quad_segs=5)
    if len(near):dry=dry.difference(geo.union_all(blocked))
    if not dry.contains(point):
        raise ValueError(f"Wet or obstructed city center {town}")
    radius=min(7.5 if historic else 5.5,point.distance(dry.boundary)-.04)
    radius=math.floor(radius*1000)/1000.
    if radius<=0:raise ValueError(f"No town disk {town}")
    mask=dry.difference(point.buffer(radius+.20,quad_segs=32))
    ids=roadbeds.query(point,predicate="dwithin",distance=36.)
    if len(ids):mask=mask.difference(geo.union_all(roadbeds.geometries[ids]))
    geo.prepare(mask)
    geo.prepare(dry)
    for step,limit in ((.93,17.),(.65,25.),(.23,15.)):
        # Score footprints by usable area, distance to town and walk from
        # the nearest public road. No axis or array order randomization.
        x,y=np.mgrid[-limit:limit:step,-limit:limit:step]
        xy=np.column_stack([x.ravel(),y.ravel()])+town
        xy=xy[geo.contains_xy(mask,*xy.T)].round(5)
        if not len(xy):continue
        markers=geo.points(xy)
        distance=np.linalg.norm(xy-town,axis=1)
        size=np.minimum(5.5,geo.distance(markers,mask.boundary)-.055)
        access=geo.distance(markers,lines)
        rank=1.9*size-.22*(distance-radius-size)-.33*(access-size)
        for i in np.argsort(-rank,kind="stable")[:80]:
            if size[i] < (.92 if step>.3 else .22):continue
            center=xy[i]
            district=math.floor(size[i]*1000.)/1000.
            station=np.array(geo.shortest_line(markers[i],lines).coords[-1])
            delta=(station-center)/access[i]
            entry=center+delta*(.975*district)
            path=np.linspace(station,entry,5)
            bend=np.array([-delta[1],delta[0]])*min(.185,.068*math.dist(station,entry))
            path+=np.sin(np.linspace(0,np.pi,5))[:,None]*bend
            lane=geo.LineString(path)
            if not dry.contains(lane.buffer(.15)):continue
            if lane.crosses(lines):continue
            if not mask.contains(markers[i]) or markers[i].distance(mask.boundary)<district:continue
            return {"site":[*town.tolist(),radius],"district":[*center.tolist(),district],
                    "entry":entry.round(5).tolist(),"path":path.round(5).tolist()}
    raise ValueError(f"No usable market lane at {town}")


def survey(module, forts, provinces):
    """Output world-unit disk centers, radii, gate and pre-cleared street."""
    hard=geo.STRtree(list(obstacles(module,forts)))
    roads={}
    for pid,paths in module["road_paths"].items():
        roads[pid]=[geo.LineString(np.asarray(strip)[:,:2]) for strip in paths if len(strip)>1]
    # On a handful of islets the mine and gate approaches legitimately end
    # at the town center. Keep them out of the separate workshop quarter.
    strips=[line.buffer(.34,quad_segs=5) for ways in roads.values() for line in ways]
    strips.extend(geo.LineString(m["road"]).buffer(.26) for m in module.get("mines",{}).values() if m.get("road"))
    strips.extend(geo.LineString(f["path"]).buffer(.21) for f in forts.values() if f.get("path"))
    roadbeds=geo.STRtree(strips)
    records={}
    for pid,row in sorted(provinces.items()):
        if row.get("water",False) or not row.get("habitable",True):continue
        town=np.array([row["x"],row["y"]],dtype=float)
        point=geo.Point(town)
        parts=(geo.Polygon(r).buffer(0) for r in module["polygons"][pid] if len(r)>2)
        land=next(poly for poly in parts if poly.contains(point))
        lines=geo.MultiLineString(roads[pid]) if roads.get(pid) else point
        try:
            records[pid]=lots(land,town,lines,roadbeds,hard,row.get("name") in MONUMENTS)
        except ValueError as exc:
            raise ValueError(f"{pid} {row.get('name')}: {exc}") from exc
    for key in ("site","district"):
        r=np.array([row[key][2] for row in records.values()])
        print("Joseon",key,len(r),"radii",np.round(np.percentile(r,[0,50,100]),2),flush=True)
    return records
