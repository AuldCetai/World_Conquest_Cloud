"""Survey Joseon reservoirs and paddy blocks during the offline campaign build.

The dam, gate, inundation and terrace geometry use Japan's drawing dimensions.
In Korea major rivers are wider than Japan's small streams. Only the intake may
cross its own bank. Never place fields across a river or on a bridge.
"""
import json
from pathlib import Path

import numpy as np
import shapely as geo
from shapely.geometry import LineString, Point, Polygon

from japan_rice_terraces import arrange
from prepare_japan_clearances import stages
from prepare_japan_harbors import port_bounds
from prepare_japan_irrigation import Survey, candidates, normal, validate, MIN_FIELDS, MAX_FIELDS


def reservations(provinces, data):
    for p in provinces.values():
        if not p.get("water"):
            yield Point(p["x"], p["y"]).buffer(8.15)
    for paths in data["road_paths"].values():
        for path in paths:
            yield LineString([v[:2] for v in path]).buffer(.78, quad_segs=5)
    for bridge in data["bridges"]:
        for deck in bridge["deck_paths"]:
            yield LineString(deck).buffer(.5*bridge["width_map_units"]+.45)
    for harbor in data["harbors"]:
        for box in port_bounds(harbor):
            yield box.buffer(.6)
        yield LineString(harbor["connector"]).buffer(.42)
    for fort in data["fort_sites"].values():
        yield Point(fort["point"]).buffer(fort["radius"]+.4)
        yield LineString(fort["path"]).buffer(.36)
    for mine in data["mines"].values():
        yield Point(mine["center"]).buffer(1.25*mine["radius"]+.35)
        yield LineString(mine["road"]).buffer(.35)


class KoreaSurvey(Survey):
    def __init__(self, region, provinces, shapes, data):
        self.map = provinces
        self.land = {p: shapes[p] for p in provinces if not provinces[p].get("water")}
        self.rows = json.loads((region/"rivers.json").read_bytes())["rivers"]
        self.lines = [LineString(r["points"]) for r in self.rows]
        self.water = [line.buffer(.5*row["width_map_units"]+.32, quad_segs=5)
                      for line, row in zip(self.lines, self.rows)]
        self.banks = geo.STRtree(self.water)
        self.river_tree = geo.STRtree(self.lines)
        self.avoid = geo.STRtree(list(reservations(provinces,data)))
        land = geo.union_all(list(self.land.values()))
        self.coast = geo.STRtree([g.exterior for g in geo.get_parts(land)])
        self.towns = geo.STRtree([Point(p["x"],p["y"]) for p in provinces.values() if not p.get("water")])

    def plan(self, pid):
        shape = self.land[pid]
        channels = [k for k in sorted(self.river_tree.query(shape, predicate="intersects"))
                    if self.rows[k]["name"] not in ("Yalu","Tumen")]
        if not channels: return None
        room = self.room(shape)
        # Keep the downstream spillway and lateral posts inside the reservation.
        clear = room.buffer(-.54, quad_segs=5)
        if clear.is_empty: return None
        geo.prepare(clear)
        banks = self.banks.geometries[self.banks.query(shape, predicate="dwithin", distance=.6)]
        free = room.buffer(-.24,quad_segs=4).difference(geo.union_all(banks))
        geo.prepare(free)
        for length in (7.2,5.25,3.8):
            options = []
            for idx in channels:
                options.extend(candidates(self,idx,clear,length))
            if not options: continue
            # Prefer reaches with a broad floodplain and room on both banks.
            options.sort(key=lambda t: -(t[0] + min(11.,room.boundary.distance(Point(t[2].mean(axis=0))))))
            for _,idx,dam,pool,flow in options:
                plan = self.parcels(pid,idx,dam,pool,flow,length,room,free)
                if plan: return plan
        return None

    def parcels(self, pid, idx, dam, pool, flow, length, room, free):
        r = self.rows[idx]
        center = dam.mean(axis=0)
        half = np.linalg.norm(dam[1]-dam[0])*.5
        water = Polygon(pool)
        starts = []
        for sign in (-1,1):
            across = sign*normal(flow)
            inlet = np.round(center-flow*1.14+across*.89,3)
            entrance = np.round(center-flow*.98+across*(half+.76),3)
            if not water.contains(Point(inlet)) or not free.covers(Point(entrance)): continue
            reach = LineString([inlet,entrance])
            if not room.covers(reach.buffer(.18)): continue
            if any(k!=idx for k in self.banks.query(reach,predicate="dwithin",distance=.18)): continue
            starts.append((inlet,entrance))
        if not starts: return None
        # The same river can support fewer parcels upstream in a tight valley.
        penalty = {"Plains":0,"Hills":2,"Mountains":5}[self.map[pid]["terrain"]]
        limit = min(MAX_FIELDS,max(MIN_FIELDS,round(r["width_map_units"]*9 + length*.68)-penalty))
        seed = int(pid.split("-")[-1])
        for count in dict.fromkeys((limit,max(MIN_FIELDS,limit-3),MIN_FIELDS)):
            try:
                fields = arrange(free,dam,pool,flow,seed,count,starts)
            except ValueError as ex:
                if not str(ex).startswith("No connected layout"): raise
                continue
            plan = dict(river=r["id"],capacity=count,dam=dam.tolist(),pool=pool.tolist(),
                        flow=np.round(flow,6).tolist(),fields=fields)
            footprint = geo.union_all(list(stages(plan)))
            if not room.covers(footprint): continue
            if list(self.banks.query(footprint,predicate="intersects")) != [idx]: continue
            # Scenery bakes exclude a single enclosing disk for the largest
            # stage. Do not mask an existing town or force its marker to shrink.
            disk = geo.minimum_bounding_circle(footprint).centroid
            radius = round(float(geo.minimum_bounding_radius(footprint))+.05,4)
            if len(self.towns.query(disk,predicate="dwithin",distance=radius+7.8)): continue
            plan.update(center=np.round(disk.coords[0],5).tolist(),radius=radius)
            return plan
        return None


def build(region, provinces, shapes, data):
    region = Path(region)
    survey = KoreaSurvey(region,provinces,shapes,data)
    target = region/"irrigation.json"
    if target.exists():
        result = json.loads(target.read_bytes())
    else:
        result = {"version":1,"sites":{}}
        for pid in sorted(survey.land):
            plan = survey.plan(pid)
            if plan: result["sites"][pid] = plan
    validate(survey,result)
    inland = {r["id"] for r in survey.rows if r["name"] not in ("Yalu","Tumen")}
    used = {p["river"] for p in result["sites"].values()}
    if used!=inland:
        raise ValueError(f"Incorrect inland river coverage: {inland ^ used}")
    if not target.exists():
        target.write_bytes((json.dumps(result,allow_nan=False,separators=(",",":"))+"\n").encode())
    return result["sites"]

