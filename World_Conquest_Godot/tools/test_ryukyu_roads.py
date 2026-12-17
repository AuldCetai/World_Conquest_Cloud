"""Audit shipped route geometry and the actual clipped Float32 road surfaces."""
from pathlib import Path
import hashlib
import json
from itertools import combinations

import numpy as np
import shapely as geo
from ryukyu_roads import _footprint, MAX_OVERLAP

ROOT = Path(__file__).resolve().parents[1]
REGION = ROOT/"data/regions/ryukyu"
BASE = ROOT/"data/scenarios/japan_1400"
EPS = .0005  # two Float32 steps near the south edge of this map


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def test_roads():
    campaign = read(BASE/"campaign.json")
    g = read(REGION/"geometry.json")
    scenery = read(REGION/"scenery.json")
    meta = g["road_mesh"]
    raw = (REGION/"roads.bin").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta["sha256"]
    assert len(meta["ids"]) == len(g["harbors"]) == len(scenery["towns"]) == 22
    lands = [geo.union_all([geo.Polygon(r).buffer(0) for r in g["polygons"][pid]]) for pid in meta["ids"]]
    land = geo.union_all(lands)
    paths = [strip for pieces in g["road_paths"].values() for strip in pieces]
    lines = [geo.LineString([v[:2] for v in strip]) for strip in paths]
    network = geo.union_all(lines)
    largest = max(a.intersection(b).area for a,b in combinations(map(_footprint,paths),2))
    assert largest < MAX_OVERLAP, largest
    assert all(not a.crosses(b) and a.intersection(b).length < EPS for a,b in combinations(lines,2))

    # Use the same binary records as the engine, after any province clipping.
    for layer in ("shoulders","surface"):
        offset, count, n = meta[layer]
        vertices = np.frombuffer(raw,"<f4",6*count,offset).reshape(-1,6)
        indices = np.frombuffer(raw,"<u4",n,offset+24*count).reshape(-1,3)
        rows = vertices[indices]
        assert np.isfinite(rows).all() and (rows[:,:,4] == rows[:,0:1,4]).all()
        triangles = geo.polygons(rows[:,:,:2])
        assert geo.is_valid(triangles).all()
        for i, area in enumerate(lands):
            parts = triangles[rows[:,0,4]==i]
            assert len(parts) and geo.covers(area.buffer(EPS),parts).all(), (layer,meta["ids"][i])
        surface = geo.union_all(triangles)
        assert land.covers(surface), layer
        assert surface.buffer(EPS).covers(network), layer
        if layer=="shoulders": shoulders=surface
        else: assert shoulders.buffer(EPS).covers(surface)

    def access(points, halfwidth, name):
        lane = geo.LineString(points)
        assert lane.is_simple and land.covers(lane.buffer(halfwidth)), name
        assert network.distance(geo.Point(points[-1]))<EPS, name
        assert lane.difference(geo.Point(points[-1]).buffer(EPS)).disjoint(network), name
        direction = np.diff(np.asarray(points),axis=0)
        direction /= np.linalg.norm(direction,axis=1)[:,None]
        assert np.all(np.sum(direction[:-1]*direction[1:],axis=1)>np.cos(np.radians(21))), name
        return lane.buffer(halfwidth)

    reserved = [shoulders]
    for h in g["harbors"]:
        pid = h["province"]
        town = campaign["provinces"][pid]
        assert np.linalg.norm(np.array(h["connector"][0])-[town["x"],town["y"]]) < EPS
        tip = np.array(h["point"]) + h["scale"]*.6*np.array([np.sin(h["angle"]),-np.cos(h["angle"])])
        assert np.linalg.norm(tip-h["connector"][-1])<EPS and network.distance(geo.Point(tip))<EPS, pid
    for pid, m in g["mines"].items():
        a = m["angle"]
        gate = np.array(m["center"]) + m["radius"]*np.array([-.15*np.cos(a)-.72*np.sin(a),-.15*np.sin(a)+.72*np.cos(a)])
        assert np.linalg.norm(gate-m["road"][0])<EPS, pid
        reserved.append(access(m["road"],.17,pid))
    for site in scenery["sites"]:
        a = site["angle"]
        gate = np.array(site["point"]) + .275*site["size"]*np.array([-np.sin(a),np.cos(a)])
        assert np.linalg.norm(gate-site["path"][0])<EPS,site["name"]
        reserved.append(access(site["path"],.12,site["name"]))
    pads = []
    for pid, layout in scenery["towns"].items():
        town = geo.Point(layout["site"][:2])
        island = next(part for part in geo.get_parts(lands[meta["ids"].index(pid)]) if part.contains(town))
        for key in ("site","district"):
            row = layout[key]
            disk = geo.Point(row[2:4]).buffer(row[4])
            assert island.contains(disk) and all(disk.disjoint(x) for x in reserved),pid
            pads.append(disk)
        assert np.linalg.norm(np.array(layout["spur"][-1])-layout["site"][2:4])<EPS,pid
        access(layout["spur"][::-1],.083,pid)
        access([layout["entry"],layout["district"][:2]],.075,pid)
    assert all(a.disjoint(b) for a,b in combinations(pads,2))

    # Check crown extents as well as trunks. West and south have negative x.
    clear = geo.union_all(reserved+pads)
    trees = np.fromfile(REGION/"canopy.bin",dtype="<f4").reshape(-1,8)
    trees = np.delete(trees,scenery["town_clearings"]+scenery["omit"],axis=0)
    plants = np.array([v for rows in scenery["plants"].values() for v in rows])
    assert np.all(geo.distance(geo.points(trees[:,:2]),clear) >= trees[:,2]*read(BASE/"trees.json")["crown_scale"])
    assert np.all(geo.distance(geo.points(plants[:,:2]),clear) >= plants[:,2]*.38)
    print(f"{len(lines)} public strips, {len(g['mines'])} quarries, {len(scenery['sites'])} castle paths, "
          f"{len(pads)} settlement pads, {len(trees)+len(plants)} crowns. Largest junction {largest:.4f} square units.")


if __name__=="__main__":
    test_roads()
