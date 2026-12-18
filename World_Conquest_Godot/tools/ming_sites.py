"""Survey Ming quays and fort foundations in map space before geometry export.

The regional module exposes the same data contract as the other campaigns.
Only the occupied town component is eligible on a district with small islands.
"""
import math

import numpy as np
import shapely as g

from ming_survey import OUT, read
from prepare_japan_harbors import choose_site, port_bounds


def _water():
    water = read(OUT/"water.json")
    lakes = [g.Polygon(row["rings"][0],row["rings"][1:]) for row in water["lakes"]]
    blocks = list(lakes)
    # Index a few bends at a time so a query near Shanghai does not
    # involve the distant headwaters in the mountains of western China.
    for row in water["rivers"]:
        points = row["points"]
        for i in range(0,len(points)-1,18):
            chunk = g.LineString(points[i:i+19])
            blocks.append(chunk.buffer(.5*row["width"]+.19,quad_segs=3))
    return g.STRtree(blocks),g.union_all(lakes)


def _harbors(ports, districts, cells, streets, wet, lakes):
    unknown = read(OUT/"unknown_lands.json")
    dark = g.union_all([g.Polygon(ring) for ring in unknown["rings"]])
    land = g.coverage_union_all(cells)
    if not land.is_valid: land = g.union_all(cells)
    # Compute legal coast from the union. A shared district edge, a lake,
    # or uncharted inland terrain must never pass the seaward test.
    shore = land.boundary.difference(dark.buffer(3.2,quad_segs=2))
    edge = g.STRtree(g.get_parts(shore))
    solid = g.union_all([dark,land])
    g.prepare(solid)
    occupied, records = [],[]
    for pid in ports:
        town, district, radius = districts[pid]
        lines = edge.geometries[edge.query(district)]
        coast = g.line_merge(g.intersection(g.MultiLineString(lines.tolist()),district.boundary))
        if coast.length < .9: continue
        # Try another bay if the best dock would put a storehouse across the
        # road. A rejected candidate must not reserve coast for other ports.
        trials = occupied.copy()
        for _ in range(7):
            try:
                row = choose_site(pid,town,district,coast,solid,wet,streets,lakes,trials,verge=.109)
            except ValueError:
                break
            sea, yard = port_bounds(row)
            path = g.LineString(row["connector"])
            if not (solid.disjoint(sea) and district.covers(yard) and district.covers(path.buffer(.085))):
                continue
            if town.distance(yard) < radius: continue
            if len(streets.query(yard.buffer(.3),predicate="intersects")): continue
            occupied.append(trials[-1])
            records.append(row)
            break
    return records


def _fit(pid, town, district, radius, streets, wet, dock):
    # The castle faces the nearest road. Reserve the entire rotated square,
    # even its transparent corners. A short approach stem joins the centreline.
    box = district.envelope.buffer(1,quad_segs=1)
    roads = g.MultiLineString(streets.geometries[streets.query(box)].tolist())
    objects = wet.geometries[wet.query(box)].tolist()
    if dock:
        objects += [port_bounds(dock)[1],g.LineString(dock["connector"]).buffer(.23)]
    blocked = g.GeometryCollection(objects)
    center = np.array(town.coords[0])
    for step, radii, maximum, minimum in [(28,(10,12.6,15,8.5),2.82,1.96),
                                         (64,(9,11,13,16,19,21,7.5,6.6),2.45,1.15)]:
        angles = np.arange(step*len(radii)) * 2.39996323
        offsets = np.column_stack((np.cos(angles),np.sin(angles)))
        coords = np.round(center + offsets*np.repeat(radii,step)[:,None],5)
        coords = coords[g.contains_xy(district,*coords.T)]
        if not len(coords): continue
        pts = g.points(coords)
        gap = g.distance(pts, roads)
        border = g.distance(pts,district.boundary)
        free = g.distance(pts,blocked) if objects else np.full(len(pts),np.inf)
        dist = np.linalg.norm(coords-center,axis=1)
        size = np.minimum.reduce([gap-.45,border-.24,free-.31,dist-radius-.26])/math.sqrt(2)
        size = np.minimum(maximum,size)
        valid = (size>=minimum) & (gap<15)
        score = 6*size-np.abs(gap-size-2.85)-.12*dist
        for i in np.argsort(-score,kind="stable"):
            if not valid[i]: continue
            nearest = g.shortest_line(pts[i],roads)
            end = np.array(nearest.coords[-1])
            delta = end-coords[i]
            angle = math.atan2(-delta[0],delta[1])
            axis = np.array([math.cos(angle),math.sin(angle)])
            norm = np.array([-axis[1],axis[0]])
            gate = coords[i]+norm*.79*size[i]
            t = np.linspace(0,1,7)[:,None]
            lane = gate+t*(end-gate)+np.sin(np.pi*t)**2*.038*(gap[i]-size[i])*axis
            lane = np.round(lane,6)
            path = g.LineString(lane)
            if objects and path.distance(blocked)<.21: continue
            if not district.covers(path.buffer(.15,quad_segs=2)): continue
            if g.LineString(lane[:-1]).intersects(roads): continue
            return dict(point=coords[i].tolist(),angle=round(angle,6),
                        radius=round(float(size[i]),4),path=lane.tolist())
    raise ValueError(f"No clear fort site in {pid}")


def add_sites(points,cells,mod,w):
    """Call after exchange() while the geometry and provinces are mutable."""
    towns = mod["towns"]
    if len(points)!=len(towns): raise ValueError("Incomplete town survey")
    provinces = w["provinces"]
    districts, ports = {},[]
    for pid, xy, cell in zip(towns,points,cells):
        if towns[pid]["site"][:2] != list(xy): raise ValueError("Town order changed")
        town = g.Point(xy)
        district = next(d for d in g.get_parts(cell) if d.contains(town))
        scale = towns[pid]["site"][2]
        districts[pid] = (town,district,scale)
        if provinces[pid].get("sea_id"): ports.append(pid)
    wet, lakes = _water()
    streets = g.STRtree([g.LineString(path) for path in mod["march_routes"].values()])
    mod["harbors"] = _harbors(ports,districts,cells,streets,wet,lakes)
    docks = {row["province"]:row for row in mod["harbors"]}
    # A rocky sliver or cliff with no safe landing cannot host a building.
    for pid in ports:
        if pid in docks: continue
        province = provinces[pid]
        sea = province.pop("sea_id")
        province["neighbors"].remove(sea)
        provinces[sea]["neighbors"].remove(pid)
        province["buildings"].pop("Harbor",None)
    print("Ming harbors",len(docks),"of",len(ports),"coastal candidates",flush=True)
    mod["fort_sites"] = {pid:_fit(pid,*district,streets,wet,docks.get(pid))
                         for pid,district in districts.items()}
    print("Ming fort sites",len(mod["fort_sites"]),flush=True)
