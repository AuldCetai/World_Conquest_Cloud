"""Neighbour-pair roads on the campaign's actual relief and stream geometry."""
from collections import defaultdict
import heapq
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, unary_union


class RiverCrossings:
    def __init__(self, rows):
        self.lines = np.asarray([LineString(r["points"]) for r in rows])
        self.widths = np.asarray([r["width_map_units"] + .20 for r in rows])
        self.banks = shapely.buffer(self.lines, self.widths * .5, quad_segs=12)
        self.index = shapely.STRtree(self.banks)

    def cost(self, xy, pairs):
        """Keep both abutments dry. Prefer transverse, short, single spans."""
        cost = np.zeros(len(pairs))
        roads = shapely.linestrings(xy[pairs])
        ii, jj = self.index.query(roads, predicate="dwithin", distance=.35)
        if not len(ii):
            return cost
        spans = roads[ii]
        channels = self.lines[jj]
        lengths = shapely.length(shapely.intersection(spans, self.banks[jj]))
        ends = shapely.boundary(spans)
        dry_ends = shapely.distance(ends, self.banks[jj]) > .36
        transverse = shapely.crosses(spans, channels) & dry_ends
        # A partial touch is much more expensive than one clean crossing.
        extra = np.where(transverse, 4.5 + 6. * (lengths / self.widths[jj])**2,
                         70. + 48. * lengths)
        np.add.at(cost, ii, extra)
        return cost

    def penalty(self, line):
        hits = self.index.query(line, predicate="dwithin", distance=.28)
        if not len(hits):
            return 0.
        water = unary_union(self.banks[hits])
        contacts = line.intersection(water.buffer(.28))
        streams = unary_union(self.lines[hits])
        total = 0.
        for part in shapely.get_parts(contacts):
            if part.geom_type != "LineString":
                continue
            if not part.intersects(streams):
                total += 120. + part.length * 20.
            else:
                total += 3. + part.length**2
        return total


def land_pairs(world, sites):
    return sorted({tuple(sorted((pid, other))) for pid in sites
                   for other in world["provinces"][pid]["neighbors"]
                   if other in sites and pid != other})


def connect_neighbours(xy, adjacency, terminals, pairs, boundary_links):
    """Reuse valley trunks while keeping each neighbour pair locally linked."""
    index = {t["id"]: i for i,t in enumerate(terminals)}
    targets = {int(t["graph_node"]) for t in terminals}
    coords = xy.tolist()
    used = defaultdict(int)
    parents = list(range(len(terminals)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    def route(a, b):
        start, end = terminals[a]["graph_node"], terminals[b]["graph_node"]
        queue = [(0., 0., start)]
        dist = {start: 0.}
        previous = {}
        while queue:
            _, cost, here = heapq.heappop(queue)
            if here == end:
                while here != start:
                    node = previous[here]
                    used[min(here, node), max(here, node)] += 1
                    here = node
                parents[root(a)] = root(b)
                return
            if cost != dist[here]:
                continue
            for other, weight in adjacency[here]:
                segment = (min(here, other), max(here, other))
                if segment in used:
                    weight *= .74
                if other in targets and other != end:
                    weight += 15.
                candidate = cost + weight
                if candidate >= dist.get(other, math.inf):
                    continue
                dist[other] = candidate
                previous[other] = here
                remaining = .74 * math.dist(coords[other], coords[end])
                heapq.heappush(queue, (candidate + remaining, candidate, other))
        raise ValueError(f"No path between {terminals[a]['id']} and {terminals[b]['id']}")

    direct = [(index[a], index[b]) for a,b in pairs if a in index and b in index]
    for a,b in sorted(direct, key=lambda p: (math.dist(terminals[p[0]]["point"], terminals[p[1]]["point"]),p)):
        route(a,b)
    # Some decorative islands have no gameplay neighbours. Keep one connected
    # network and a coastal terminus on every inhabited landmass.
    for (a,b), _ in boundary_links:
        if root(a) != root(b):
            route(a,b)
    return used


def ferry_terminals(groups, masses, pairs, rivers):
    """One local dry landing per province facing a strait, shared across sailings."""
    towns = {t["id"]: t for rows in groups.values() for t in rows}
    pairs_by_shore = defaultdict(list)
    for a,b in pairs:
        if towns[a]["landmass"] != towns[b]["landmass"]:
            pairs_by_shore[a].append(b)
            pairs_by_shore[b].append(a)
    for pid, destinations in sorted(pairs_by_shore.items()):
        town = towns[pid]
        mass = town["landmass"]
        origin = Point(town["point"])
        coast = masses[mass].exterior
        safe = masses[mass].buffer(-.36)
        near = coast.intersection(origin.buffer(origin.distance(coast) + 32.))
        options = []
        for line in shapely.get_parts(near):
            if line.geom_type != "LineString":
                continue
            count = max(1, math.ceil(line.length / 1.5))
            for n in range(count):
                point = line.interpolate((n + .5)/count, normalized=True)
                approach = nearest_points(point, safe)[1]
                if rivers.index.query(approach, predicate="dwithin", distance=.55).size:
                    continue
                distance = sum(approach.distance(Point(towns[j]["point"])) for j in destinations)
                cost = origin.distance(approach) + .75 * distance / len(destinations)
                options.append((cost, approach.x, approach.y))
        if not options:
            raise ValueError("No dry landing at "+pid)
        _,x,y = min(options)
        groups[mass].append({"id": "landing:"+pid, "kind":"landing", "province":pid,
                             "point":[x,y], "landmass":mass})
    return [(pid,"landing:"+pid) for pid in sorted(pairs_by_shore)]
