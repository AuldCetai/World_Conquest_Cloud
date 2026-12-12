"""Pre-survey the Japan 1400 river works. No runtime layout or simulation.

Run after the river, road, town, harbor and countryside bakes with the pinned
packages in requirements-import.txt. No changes are made to map.json. The
--check mode re-surveys all reaches and checks the shipped geometry bytewise.
"""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import struct

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from japan_lake_water import lake_geometry
from japan_rice_terraces import arrange
from prepare_japan_harbors import port_bounds


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/scenarios/japan_1400"
OUT = FOLDER / "irrigation.json"
DAM_HALF = .53
CANAL_HALF = .15
BUND = .08
MIN_FIELDS = 6
MAX_FIELDS = 16


def read(name):
    return json.loads((FOLDER / (name + ".json")).read_text(encoding="utf-8-sig"))


def line_parts(shape):
    for part in shapely.get_parts(shape):
        if part.geom_type == "LineString" and part.length > 1e-5:
            yield part
        elif part.geom_type in ("MultiLineString", "GeometryCollection"):
            yield from line_parts(part)


def rural_structures():
    # Keep inns, shrines, stores, hayracks and other permanent roadside lots.
    # Farm texture tiles, bushes and trees are surface cover. The impoundment
    # and reclaimed paddies replace this cover only once built.
    with (FOLDER / "countryside.bin").open("rb") as stream:
        version, count = struct.unpack("<II", stream.read(8))
        if version != 2:
            raise ValueError("Unsupported Japan countryside format")
        for _ in range(count):
            kind, _, _, n = struct.unpack("<4I", stream.read(16))
            if kind != 2:
                stream.seek(64*n, 1)
                continue
            rows = np.frombuffer(stream.read(64*n), "<f4").reshape(n, 16)
            for x1, x2, _, x, y1, y2, _, y, _, _, _, _, tile, *_ in rows:
                if tile < 8:
                    continue
                quad = np.array([[x, y]]) + np.array(
                    [[-.5, -.5], [.5, -.5], [.5, .5], [-.5, .5]]) @ np.array([[x1, y1], [x2, y2]])
                yield Polygon(quad).buffer(.15, quad_segs=3)


class Survey:
    def __init__(self):
        self.map = read("map")["provinces"]
        rings = read("polygons")["polygons"]
        self.land = {pid: shapely.union_all([Polygon(r) for r in rings[pid] if len(r) >= 3])
                     for pid, row in self.map.items() if row.get("habitable")}
        self.rows = read("rivers")["rivers"]
        self.lines = [LineString(r["points"]) for r in self.rows]
        self.river_tree = shapely.STRtree(self.lines)
        self.water = [line.buffer(.5*row["width_map_units"]+.32, quad_segs=5)
                      for line, row in zip(self.lines, self.rows)]
        self.banks = shapely.STRtree(self.water)
        towns = read("settlement_sites")
        districts = read("building_districts")
        # Protect the disk of every possible building layout and settlement
        # orientation, even the max-development capital of a future campaign.
        avoid = [Point(site[2:4]).buffer(site[4]+.16, quad_segs=22)
                 for sites in (towns, districts) for site in sites.values()]
        avoid += [LineString([towns[pid][2:4], point]).buffer(.39, quad_segs=4)
                  for pid, point in read("district_approaches").items()]
        avoid += [LineString(e["points"]).buffer(.5*e["width_map_units"]+.34, quad_segs=4)
                  for e in read("roads")["edges"]]
        avoid += [LineString(path).buffer(.5*b["width_map_units"]+.32, quad_segs=5)
                  for b in read("bridges")["bridges"] for path in b["deck_paths"]]
        for h in read("harbors")["harbors"]:
            avoid.extend([box.buffer(.51) for box in port_bounds(h)])
            avoid.append(LineString(h["connector"]).buffer(.33, quad_segs=5))
        avoid += [part.buffer(.77) for part in shapely.get_parts(lake_geometry(FOLDER))]
        avoid += list(rural_structures())
        self.avoid = shapely.STRtree(avoid)
        # Shared province lines can border the works. Coast ribbons instead
        # need additional clearance for the decorative shoreline rounding.
        land = shapely.union_all(list(self.land.values())).buffer(.002).buffer(-.002)
        shores = [Polygon(g.exterior).boundary for g in shapely.get_parts(land)]
        self.coast = shapely.STRtree(shores)

    def room(self, shape):
        dry = shape.buffer(-.44, quad_segs=4)
        occupied = self.avoid.query(dry, predicate="intersects")
        if len(occupied):
            dry = dry.difference(shapely.union_all(self.avoid.geometries[occupied]))
        nearby = self.coast.query(dry, predicate="dwithin", distance=2.24)
        if len(nearby):
            edge = shapely.union_all([self.coast.geometries[i].intersection(shape.envelope.buffer(3.))
                                      for i in nearby])
            dry = dry.difference(edge.buffer(2.24, quad_segs=5))
        return dry


def normal(vec):
    return np.stack([-vec[..., 1], vec[..., 0]], axis=-1)


def xy(line, stations):
    return shapely.get_coordinates(shapely.line_interpolate_point(
        line, np.clip(stations, 0., line.length))).reshape((*stations.shape, 2))


def dams(line, radius, stations, length):
    """Sample each reservoir *backwards* along its real upstream thalweg.
    Pool edges widen behind the gates, then taper to the original channel.
    Reject tight folded meanders rather than generating a self-intersection.
    """
    t = np.linspace(0, 1, 17)
    along = stations[:, None] - t*length
    pos = xy(line, along)
    f = xy(line, along+.49) - xy(line, along-.49)
    f /= np.maximum(1e-8, np.linalg.norm(f, axis=-1, keepdims=True))
    across = normal(f)
    broad = min(1., length/6.5)
    half = .99 + radius*.9 + broad*.41
    axis = pos[:, 0, :]
    span = across[:, 0, :]*half
    endpoints = np.stack([axis-span, axis+span], axis=1)
    phase = stations[:, None]*2.32
    # The crest has short, dry abutments on either shore. The stream enters
    # through the narrow tip; the bell-shaped upstream body follows its bends.
    taper = np.sin(np.pi*t)**1.4
    banks = []
    for side in (-1, 1):
        wobble = np.sin(2.2*np.pi*t+phase*side) + .43*np.sin(5.3*np.pi*t-phase)
        width = (half-.29)*(1.-t) + radius*.54*t + taper*(.41+.76*broad+.21*wobble)
        banks.append(pos+side*across*width[:, :, None])
    pools = np.concatenate([banks[0], banks[1][:, ::-1]], axis=1)
    return np.round(endpoints, 3), np.round(pools, 3), f[:, 0]


@lru_cache(maxsize=32)
def cell_grid(seed, scale):
    """Measure irrigable space using the original survey's reference cells.
    The actual field shapes are generated separately after selecting a dam.
    """
    ix, iy = np.mgrid[0:9, 0:10]
    phi = (seed%113)*.18
    x = ix*(2.85+.22*math.sin(phi)) + .29*np.sin(ix*2.7+phi) + .42*np.sin(.64*iy-.35*ix+phi)
    y = iy*(2.12+.11*math.cos(phi)) + .15*np.cos(iy*2.8-phi) + .32*np.cos(.85*ix+.23*iy-phi)
    grid = np.stack([x, y], axis=-1)*scale
    grid -= grid[0, 0].copy()
    # Terrace order spreads down the main canal first, branching from it
    # into short side runs. Predecessors always occur earlier in this order.
    cells = sorted(np.ndindex(8, 9), key=lambda k: (k[0]*1.35+k[1], k))
    ij = np.array(cells)
    i, j = ij.T
    quad = np.stack([grid[i, j], grid[i+1, j], grid[i+1, j+1], grid[i, j+1]], axis=1)
    return cells, quad


def survey_slots(layout, dry, start, delta, along, limit):
    # Reuse the original land survey as a capacity measure so an installed
    # dam can always support the same number of levels in an existing save.
    cells, grid = layout
    nodes = np.round(start+grid @ np.array([delta, along]), 3)
    fits = shapely.covers(dry, shapely.polygons(nodes))
    reached = set()
    for (i,j),ok in zip(cells,fits):
        if ok and (not (i or j) or (i-1,j) in reached or (i,j-1) in reached):
            reached.add((i,j))
            if len(reached)==limit:
                break
    return len(reached)


# Candidate rotations in radians and plot scales in priority order. Narrow
# valleys also try a longer feeder starting farther up the bank.
BROAD = ((-.17, 1.), (.055, 1.), (-.47, .9))
SLIM = BROAD + ((-.24, .75), (.16, .76), (-.75, .72), (-.08, .72),
                (.035, .72), (-.28, .75), (-.34, .70))
OFFSET = ((-.08, .72), (.0, .68), (-.19, .7), (.26, .71),
          (-.56, .72), (-.75, .72), (-.24, .75), (.16, .76))


def budget(free, crest, pool, flow, seed, limit, slim=False):
    """Measure usable ground on both banks before choosing a single intake."""
    poly = Polygon(pool)
    # Do not let the plots reach back into the reservoir or dam.
    dry = free.difference(poly.buffer(.30, quad_segs=4))
    dry = dry.difference(LineString(crest).buffer(DAM_HALF+.24, quad_segs=4))
    shapely.prepare(dry)
    origin = np.mean(crest, axis=0)
    width = np.linalg.norm(crest[1]-crest[0])*.5
    banks = []
    for sign in (-1, 1):
        across = sign*normal(flow)
        inlet = np.round(origin-flow*1.14+across*.89, 3)
        if not poly.contains(Point(inlet)):
            continue
        best = 0
        anchor = None
        for shift, layouts in ((.91, SLIM if slim else BROAD), (2.15, OFFSET)):
            if shift > 1 and (not slim or best >= MIN_FIELDS):
                break
            x = np.round(origin+across*(width+.74)-flow*shift, 3)
            if not free.covers(LineString([inlet, x])):
                continue
            for angle, scale in layouts:
                lateral = across*math.cos(angle)+flow*math.sin(angle)
                length = flow*math.cos(angle)-across*math.sin(angle)
                slots = survey_slots(cell_grid(seed+sign, scale), dry, x, lateral, length, limit)
                if slots > best:
                    best, anchor = slots, x
                if best == limit:
                    break
        if best >= limit:
            return limit, [(inlet,anchor)]
        if best:
            banks.append((best, (inlet,anchor)))
    banks.sort(key=lambda t: -t[0])
    return min(limit,sum(v[0] for v in banks)), [v[1] for v in banks]


def candidates(survey, idx, clear, length):
    river = survey.lines[idx]
    segs = []
    # Intersect against each free reach before sampling. A boundary sliver
    # or the very tip of a stream cannot hold a complete dam.
    for piece in line_parts(river.intersection(clear)):
        lo, hi = sorted(river.project(Point(pt)) for pt in (piece.coords[0], piece.coords[-1]))
        lo = max(lo, .72)+length+.02
        hi = min(hi, river.length-.86)-.01
        if hi >= lo:
            segs.append(np.linspace(lo, hi, max(2, math.ceil((hi-lo)/1.07)+1)))
    if not segs:
        return []
    stations = np.concatenate(segs)
    radius = survey.rows[idx]["width_map_units"]*.5
    spans, pools, flows = dams(river, radius, stations, length)
    polygons = shapely.polygons(pools)
    ok = shapely.is_valid(polygons)
    ok &= shapely.covers(clear, polygons)
    ok &= shapely.covers(clear, shapely.linestrings(spans))
    result = []
    for s in np.flatnonzero(ok):
        pool = polygons[s]
        deck = LineString(spans[s])
        # Clear both shores of junctions, parallel channels and sharp bends.
        if len(list(line_parts(river.intersection(pool.buffer(.015))))) != 1:
            continue
        if len(survey.banks.query(deck, predicate="dwithin", distance=.54)) != 1:
            continue
        if len(survey.banks.query(pool, predicate="dwithin", distance=.22)) != 1:
            continue
        # Prefer broad reaches beyond the headwaters.
        score = length+radius*8. + min(stations[s], 25.)*.05
        result.append((score, idx, spans[s], pools[s], flows[s]))
    return result


def choose(survey, pid, region, ids):
    room = survey.room(region)
    clear = room.buffer(-DAM_HALF, quad_segs=4)
    if clear.is_empty:
        return None
    shapely.prepare(clear)
    nearby = survey.banks.query(region, predicate="dwithin", distance=.4)
    wet = shapely.union_all(survey.banks.geometries[nearby])
    free = room.buffer(-.216, quad_segs=4).difference(wet)
    shapely.prepare(free)
    best = None
    best_score = 0
    seed = int(pid.split("-")[-1])
    for length in (7.2, 5.25, 3.8):
        choices = []
        for idx in ids:
            choices.extend(candidates(survey, idx, clear, length))
        choices.sort(key=lambda row: -row[0])
        for _, idx, crest, pool, flow in choices:
            row = survey.rows[idx]
            width = row["width_map_units"]
            # The maximum water budget is larger for wider rivers and a
            # longer retained reach. Actual land availability can reduce it.
            limit = int(np.clip(round(width*13+length*.72), MIN_FIELDS, MAX_FIELDS))
            capacity, starts = budget(free, crest, pool, flow, seed, limit, slim=length < 6.)
            if capacity < MIN_FIELDS:
                continue
            if capacity > best_score:
                best = {"river": row["id"], "capacity": capacity, "dam": crest.tolist(),
                        "flow": np.round(flow, 6).tolist(), "pool": pool.tolist()}
                best_score, intakes = capacity, starts
            if capacity == limit:
                break
        if best is not None:
            # Edge canals now touch parcel boundaries. Allow their outer
            # half-width before checking neighbouring riverbanks.
            others = [survey.water[k] for k in nearby if survey.rows[k]["id"]!=best["river"]]
            dry = free.difference(shapely.union_all(others).buffer(CANAL_HALF+.01)) if others else free
            best["fields"] = arrange(dry, best["dam"], best["pool"], best["flow"],
                                     seed, best_score, intakes)
            break
    return best


def survey_sites(survey, verbose=False):
    sites = {}
    crossed = 0
    for pid, region in sorted(survey.land.items()):
        ids = sorted(survey.river_tree.query(region, predicate="intersects"))
        if not ids:
            continue
        crossed += 1
        found = choose(survey, pid, region, ids)
        if found:
            sites[pid] = found
        if verbose:
            print(pid, survey.map[pid].get("name"), found["capacity"] if found else "-", flush=True)
    print("Habitable", len(survey.land), "river-touched", crossed, "suitable", len(sites), flush=True)
    capacities = Counter(s["capacity"] for s in sites.values())
    print("Capacity distribution", dict(sorted(capacities.items())), flush=True)
    return {"version": 1, "sites": sites}


def validate(survey, result):
    """Check the rounded coordinates that the renderer actually receives."""
    rivers = {r["id"]: i for i, r in enumerate(survey.rows)}
    footprints = []
    count = 0
    for pid, row in result["sites"].items():
        def require(ok, reason):
            if not ok:
                raise ValueError(f"{pid} {reason}")

        river_id = rivers[row["river"]]
        river = survey.lines[river_id]
        pool = Polygon(row["pool"])
        dam = LineString(row["dam"])
        center = dam.centroid
        flow = np.array(row["flow"])
        station = river.project(center)
        tangent = xy(river, np.array([station+.49, station-.49]))
        tangent = tangent[0] - tangent[1]
        require(abs(np.linalg.norm(flow)-1.) < 1e-5 and
                np.dot(flow, tangent) > .999*np.linalg.norm(tangent), "incorrect downstream vector")
        require(river.distance(center) < .001 and river.crosses(dam) and
                river.intersection(dam).geom_type == "Point", "missed river crossing")
        require(abs(np.dot(flow, np.subtract(*row["dam"]))) < .002, "skewed dam")
        # A continuous section of the original river has to feed the pool
        # and end at the crest. Project the centerline rather than the banks
        # since an outside bank can wrap around a sharp curve.
        reach = river.intersection(pool)
        require(pool.is_valid and reach.geom_type == "LineString" and reach.length >= 3.79 and
                abs(river.project(Point(reach.coords[-1]))-station) < .002, "detached pool")

        fields = row["fields"]
        n = len(fields)
        count += n
        require(n == row["capacity"] and MIN_FIELDS <= n <= MAX_FIELDS, "invalid capacity")
        plots = np.array([Polygon(f["plot"]) for f in fields])
        canals = np.array([LineString(f["canal"]) for f in fields])
        require(shapely.is_valid(plots).all() and (shapely.area(plots) > .6).all(), "invalid plot")
        require(not len(survey.banks.query(shapely.union_all(plots), predicate="intersects")),
                "field crosses a stream")
        # Shared banks must use the exact same vertices on both sides.
        require(shapely.coverage_is_valid(plots), "overlap or unmatched parcel edge")
        cluster = shapely.coverage_union_all(plots)
        require(cluster.geom_type=="Polygon" and not cluster.interiors, "broken field block")
        require(pool.contains(Point(canals[0].coords[0])), "missing inlet")
        reached = {canals[0].coords[0]}
        for plot, canal in zip(plots,canals):
            require(canal.coords[0] in reached and plot.boundary.covers(Point(canal.coords[-1])),
                    "detached irrigation branch")
            reached.update(canal.coords)
        require(shapely.distance(plots, pool).min() > BUND+.19 and
                shapely.distance(plots, dam).min() > BUND+DAM_HALF and
                shapely.distance(canals, dam).min() > CANAL_HALF+DAM_HALF, "obstructed crest")
        footprint = shapely.union_all([
            dam.buffer(.48), pool.buffer(.19),
            shapely.union_all(shapely.buffer(plots, BUND)),
            shapely.union_all(shapely.buffer(canals, CANAL_HALF))])
        require(survey.room(survey.land[pid]).covers(footprint), "crosses a reserved area or border")
        require(survey.banks.query(footprint, predicate="intersects").tolist() == [river_id],
                "intersects neighboring river")
        footprints.append(footprint)
    if len(footprints) == 0:
        raise ValueError("No irrigation sites")
    a, b = shapely.STRtree(footprints).query(footprints, predicate="intersects")
    if np.any(a != b):
        raise ValueError("Overlapping projects")
    print(f"Checked {len(footprints)} crossings and reservoirs and {count} connected fields.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--out", type=Path, default=OUT)
    options = parser.parse_args()
    survey = Survey()
    result = survey_sites(survey, options.verbose)
    validate(survey, result)
    payload = (json.dumps(result, separators=(",", ":"), allow_nan=False)+"\n").encode()
    if options.check:
        if options.out.read_bytes() != payload:
            raise SystemExit("Survey changed. Regenerate irrigation.json.")
    else:
        options.out.write_bytes(payload)


if __name__ == "__main__":
    main()
