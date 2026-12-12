"""Independent topology/length QA for the baked economic road adapter."""
import argparse
import itertools
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(args):
    if args.vendor:
        sys.path.insert(0, str(args.vendor))
    import shapely
    from shapely.geometry import LineString, Polygon
    import prepare_trade_road_routes as adapter
    checks = []
    def check(value, message):
        checks.append(bool(value))
        if not value:
            raise AssertionError(message)
    data = read(ROOT/"data/content/trade_road_routes.json")
    check(data["schema"] == 1 and set(data["maps"]) == {"japan_1400", "world_1400", "north_america"}, "combined schema/map isolation")
    fixture = {"provinces": {"p1": {"owner":"A","market":"hub","habitable":True},
        "p2":{"owner":"B","habitable":True}, "p3":{"owner":"C","market":"sea","terrain":"Ocean"}},
        "market_centres":{"hub":{"centre":"p2"},"unused":"p1"}}
    check(adapter.normalize_centres(fixture) == {"hub":"p2","local:B":"p2","unused":"p1"}, "string/centre/local/unused market normalization")
    fixture["market_centres"]["hub"] = {"province":"missing","centre":"p2"}
    check(adapter.normalize_centres(fixture)["hub"] == "p1", "invalid explicit province uses first inhabited province, matching C++")
    for scenario, record in data["maps"].items():
        check(record["map_id"] == scenario and record["schema"] == 1, "map guard "+scenario)
        centres = record["market_centres"]
        check(set(record["routes"]) == {a+"|"+b for a,b in itertools.combinations(sorted(centres),2)}, "every pair including inactive candidate "+scenario)
        for key, route in record["routes"].items():
            a, b = key.split("|")
            check(route["source"] == a and route["target"] == b and route["source_province"] == centres[a] and route["target_province"] == centres[b], "runtime centre guard values "+key)
        if scenario != "japan_1400":
            check(not record["has_physical_roads"] and all(not r["available"] and r["total_length"] == 0 and not r["province_lengths"] and not r["road_path"] for r in record["routes"].values()), "no invented road bonus "+scenario)
    japan = data["maps"]["japan_1400"]
    folder = ROOT/"data/scenarios/japan_1400"
    graph = read(folder/"roads.json")
    roads = {edge["id"]:edge for edge in graph["edges"]}
    road_lengths = {key:sum(math.dist(a,b) for a,b in zip(row["points"],row["points"][1:])) for key,row in roads.items()}
    nodes = {node["id"]:node for node in graph["nodes"]}
    route = japan["routes"]["kyoto|tosaminato"]
    check(route["available"] and route["total_length"] > 0, "Kyoto/Tosaminato actually share Honshu's physical road graph")
    from japan_strait_paths import _coast
    coast = _coast(folder)
    for pair in ("hakata|kyoto", "hakata|tosaminato"):
        ferry = japan["routes"][pair]
        check(ferry["available"] and not ferry["road_path"] and len(ferry["land_legs"]) == 2,
              "Cross-island commerce has two independent land legs")
        first, second = ferry["land_legs"]
        sea = ferry["sea_leg"]
        check(first["node_path"][0] == ferry["source_province"] and second["node_path"][-1] == ferry["target_province"],
              "Dry legs connect their actual hubs")
        check(first["node_path"][-1] == sea["from"] and second["node_path"][0] == sea["to"],
              "Roads terminate at both ends of the sailing")
        for key, index in (("from", 0), ("to", -1)):
            node = nodes[sea[key]]
            check(node["kind"] == "landing" and node["point"] == sea["points"][index], "Transfer uses a real landing")
        check(LineString(sea["points"][1:-1]).intersection(coast).length < .001, "Sailing passes through open water")
        measured = 0.
        for leg in (first, second):
            check(len(leg["node_path"]) == len(leg["road_path"])+1, "Each land leg is continuous")
            for i, key in enumerate(leg["road_path"]):
                check(set(leg["node_path"][i:i+2]) == {roads[key]["from"], roads[key]["to"]},
                      "Ferry approach is a rendered road")
                measured += road_lengths[key]
        check(sea["length"] > 0 and abs(ferry["total_length"]-measured) < .000001 and
              abs(sum(ferry["province_lengths"].values())-measured) < .000001,
              "Only measured land distance earns a road bonus")
    check(route["node_path"][0] == japan["market_centres"]["kyoto"] and route["node_path"][-1] == japan["market_centres"]["tosaminato"], "physical route reaches actual market towns")
    check(len(route["node_path"]) == len(route["road_path"])+1 and len(set(route["node_path"])) == len(route["node_path"]), "route is a connected simple walk")
    coordinates = []
    for index,key in enumerate(route["road_path"]):
        edge = roads[key]
        a,b = route["node_path"][index:index+2]
        check({edge["from"],edge["to"]} == {a,b}, "every traversed edge physically joins consecutive nodes")
        points = edge["points"] if edge["from"] == a else list(reversed(edge["points"]))
        check(math.dist(points[0],nodes[a]["point"]) < .00002 and math.dist(points[-1],nodes[b]["point"]) < .00002, "edge geometry matches its graph endpoints")
        coordinates.extend(points if not coordinates else points[1:])
    measured = sum(road_lengths[key] for key in route["road_path"])
    check(abs(route["total_length"]-measured) < .000001, "total is actual curving polyline length")
    check(abs(sum(route["province_lengths"].values())-measured) < .000001 and all(v>0 for v in route["province_lengths"].values()), "positive province lengths partition the entire journey")
    # Bellman-Ford is independent of the baker's heap/Voronoi machinery.
    distances = {route["source_province"]:0.}
    for iteration in range(len(nodes)):
        changed = False
        for key,edge in roads.items():
            for a,b in [(edge["from"],edge["to"]),(edge["to"],edge["from"])]:
                candidate = distances.get(a,math.inf)+road_lengths[key]
                if candidate < distances.get(b,math.inf):
                    distances[b] = candidate; changed = True
        if not changed:
            break
    check(abs(distances[route["target_province"]]-route["total_length"]) < .000001, "independent Bellman-Ford confirms globally shortest physical length")
    raw = read(folder/"polygons.json")["polygons"]
    world = read(folder/"map.json")
    physical = LineString(coordinates)
    for pid,weight in route["province_lengths"].items():
        check(pid in world["provinces"] and not world["provinces"][pid].get("water"), "only existing dry provinces contribute road length")
        polygon = shapely.union_all([Polygon(r) for r in raw[pid]])
        check(weight <= physical.intersection(polygon).length + .003, "assigned province length is actually inside that province")
    largest = max(route["province_lengths"],key=route["province_lengths"].get)
    fraction = route["province_lengths"][largest]/route["total_length"]
    check(0 < fraction < 1 and abs(fraction-1/len(route["province_lengths"])) > .005, "partial paving is length-weighted rather than province-count weighted")
    check(abs(sum(route["province_lengths"].values())/route["total_length"]-1) < 1.e-10, "all paved provinces produce exactly full paved share")
    print(json.dumps({"ok":True,"checks":len(checks),"length":route["total_length"],"road_edges":len(route["road_path"]),"provinces":len(route["province_lengths"]),"largest_partial_share":fraction}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor",type=Path)
    main(parser.parse_args())
