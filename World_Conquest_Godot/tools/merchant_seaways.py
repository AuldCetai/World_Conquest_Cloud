"""Offline merchant navigation chart, in campaign coordinates (y south).

Points hold x, y and water radius. Both adjacent segments support that radius.
The display can interpolate the radius and subtract its own hull clearance.
"""
import argparse
import base64
import json
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
import shapely as geo

from prepare_japan_harbors import port_bounds

DATA = Path(__file__).resolve().parents[1] / "data"
JAPAN = DATA / "scenarios/japan_1400"
KOREA = DATA / "regions/korea"
OUT = KOREA / "seaways.json"

# Each lane is a single continuous cubic spline with hand-placed steering
# marks. The two outermost marks are the offshore anchorages from the harbor
# survey. Extra marks in the narrow straits leave room to round the capes.
VOYAGES = [
    ("hakata", 198, 756, 1, [(294,1791),(265,1724),(230,1635),(129,1605)]),
    ("tsushima", 756, 627, 0, [(99,1620),(117,1630),(158,1637),(179,1665),(165,1707)]),
    ("hirado", 627, 343, 1, [(135,1755),(124,1828),(144,1914),(207,1950)]),
    ("nagasaki", 343, 665, 2, [(234,1974),(106,2100),(42,2365),(-106,2655),(-159,2880)]),
    ("okinawa", 664, 668, 2, [(-114,2820),(-99,2771),(-45,2746),(32,2663),(83,2655),(132,2665),(162,2643)]),
    ("tokara", 668, 546, 2, [(198,2607),(233,2575),(244,2541),(271,2464),(369,2351),(370,2264),(313,2220),(254,2157),(266,2137),(275,2132),(294,2127)]),
    ("tosa", 546, 615, 1, [(324,2181),(380,2225),(445,2215),(522,2208),(613,2140),(772,2012),(822,1881)]),
    ("kumano", 615, 634, 1, [(855,1863),(972,1946),(1165,1929),(1272,1818)]),
    ("izu", 634, 387, 1, [(1305,1806),(1468,1838),(1682,1742),(1764,1674)]),
    ("boso", 387, 491, 1, [(1794,1668),(1811,1676),(1840,1674),(1885,1679),(1956,1684),(2157,1540),(2216,1331),(2130,1155)]),
    ("sanriku", 659, 488, 1, [(2184,1134),(2313,1053),(2340,887),(2310,833),(2256,816)]),
    ("tsugaru", 488, 279, 1, [(2244,774),(2252,682),(2199,624),(2136,576)]),
    ("kushiro", 279, 265, 1, [(2088,552),(2157,556),(2282,563),(2452,617),(2684,528),(2847,405)]),
    ("okhotsk", 265, 294, 1, [(2841,351),(2950,296),(3064,223),(3040,163),(2797,175),(2550,69),(2350,8),(2290,6),(2232,45)]),
    ("rishiri", 294, 247, 1, [(2181,78),(2111,24),(2071,64),(2096,193),(2100,301),(2136,366)]),
    ("matsumae", 247, 200, 1, [(2043,345),(1874,435),(1782,609),(1821,808),(1911,936)]),
    ("sado", 200, 537, 1, [(1911,975),(1857,995),(1781,1079),(1755,1149)]),
    ("wakasa", 537, 606, 1, [(1719,1179),(1713,1090),(1570,1120),(1365,1179),(1227,1332),(1197,1500)]),
    ("izumo", 606, 394, 1, [(1167,1485),(1059,1430),(911,1439),(786,1512)]),
    ("nagato", 394, 198, 1, [(738,1521),(575,1520),(405,1614),(315,1791)]),
    ("northern_crossing", 247, 771, 0, [(2091,363),(1982,264),(1712,240),(1129,579),(822,984),(414,1218)]),
    ("ulleung", 771, 760, 0, [(390,1221),(275,1146),(144,1161)]),
    ("east_sea", 785, 756, 0, [(-126,900),(42,981),(105,1160),(174,1237),(226,1362),(224,1508),(186,1558),(159,1575)]),
    ("southern_islands", 756, 740, 0, [(84,1638),(-1,1740),(-175,1776),(-309,1812)]),
    ("yellow_sea", 740, 700, 0, [(-354,1806),(-481,1668),(-522,1448),(-451,1310),(-428,1273),(-384,1257)]),
    ("shandong", 699, "china", 3, [(-417,1221),(-642,1352),(-835,1327),(-966,1254)]),
    ("jeju", "china", 740, 3, [(-1140,2040),(-821,1795),(-536,1786),(-372,1827)]),
    ("kume", 740, 681, 0, [(-327,1884),(-185,2198),(-240,2530),(-276,2886)]),
    ("yaeyama", 665, 683, 2, [(-168,2952),(-361,2998),(-534,3061),(-637,3108),(-702,3186)]),
    ("taiwan_strait", 683, "west", 2, [(-753,3171),(-1031,3006),(-1284,2970),(-1476,3231)]),
    ("fujian", 681, "china", 3, [(-330,2874),(-702,2944),(-1047,2861),(-1275,2667)]),
]

# Natural boundary conditions prevent the end tangents from turning back
# into headlands on the way out of the more enclosed anchorages.
STRAITS = {"boso","tsushima","tokara","okinawa","tosa","okhotsk","east_sea","yellow_sea"}


def read(path):
    return json.loads(path.read_bytes())


def key(value):
    return f"JPN-{value:06d}" if isinstance(value, int) else value


def obstacles():
    campaign = read(JAPAN/"campaign.json")
    provinces = campaign["provinces"]
    module = [read(DATA/"regions"/r/"geometry.json") for r in ("ryukyu", "korea")]
    harbors = read(JAPAN/"harbors.json")["harbors"] + sum((m["harbors"] for m in module), [])
    active = read(DATA/"content/trade_type_1.json")["japan_opening_harbors"]
    piers = {h["province"]:h["point"] for h in harbors
             if active.get(h["province"],0) or provinces[h["province"]]["buildings"].get("Harbor",0)}
    unknown = [geo.Polygon(r) for r in read(KOREA/"unknown_lands.json")["rings"]]
    solids = unknown + [port_bounds(h)[0] for h in harbors]
    water, ids = [], []
    for chart in [read(JAPAN/"polygons.json"),*module]:
        for pid, rings in chart["polygons"].items():
            for ring in rings:
                if len(ring)<3: continue
                area=geo.Polygon(ring).buffer(0)
                if provinces[pid]["water"]:
                    water.append(area)
                    ids.append(pid)
                else:
                    solids.append(area)
    # Fishers travel around the perimeter of little loops. Reserve the full
    # loop plus the hull and wake of the smaller craft, including future levels.
    blocks=[(JAPAN/"fishing_routes.bin").read_bytes()[40:]]
    blocks.extend(base64.b64decode(b) for region in module for b in region["fishing_tracks"].values())
    fleet=np.frombuffer(b"".join(blocks),"<f4").reshape(-1,97,2)
    for row in fleet:
        solids.append(geo.Polygon(row[:-1]).buffer(1.7,quad_segs=3))
    return geo.union_all(solids),geo.STRtree(water),ids,piers


class Pilot:
    def __init__(self):
        self.land,self.seas,self.ids,self.piers=obstacles()
        geo.prepare(self.land)
        # Exact vector clearance checks use short stretches of coastline.
        segments=[]
        for ring in geo.get_rings(geo.get_parts(self.land)):
            points=geo.get_coordinates(ring)
            segments.extend(geo.LineString(points[i:i+48]) for i in range(0,len(points)-1,47))
        self.reefs=geo.STRtree(segments)

    def widths(self,xy):
        legs=geo.linestrings(np.stack((xy[:-1],xy[1:]),axis=1))
        pair,dist=self.reefs.query_nearest(legs,all_matches=False,return_distance=True)
        radii=np.full(len(legs),22.)
        radii[pair[0]]=np.minimum(22.,np.floor((dist-.13)*100.)*.01)
        return np.minimum(np.r_[radii,radii[-1]],np.r_[radii[0],radii])

    def smooth(self,name,guides):
        nodes=np.asarray(guides,dtype=float)
        knots=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(nodes,axis=0),axis=1))]
        curve=CubicSpline(knots,nodes,bc_type="natural" if name in STRAITS else "not-a-knot")
        # Sample by arc length. The distance between two consecutive survey
        # points stays below 2.4 units even where the tangent changes fastest.
        u=np.linspace(0.,knots[-1],1+math.ceil(knots[-1]*3))
        distance=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(curve(u),axis=0),axis=1))]
        d=np.linspace(0.,distance[-1],1+math.ceil(distance[-1]/2.4))
        return np.round(curve(np.interp(d,distance,u)),4)

    def sea_zones(self,xy,station):
        waters=np.full(len(xy),"",dtype=object)
        hits=self.seas.query(geo.points(xy),predicate="intersects")
        waters[hits[0]]=np.array(self.ids)[hits[1]]
        zones=[[0.,waters[0]]]
        for i in np.flatnonzero(waters[:-1]!=waters[1:]):
            zones.append([round(.5*(station[i]+station[i+1]),3),waters[i+1]])
        return zones

    def route(self,name,start,end,style,guides):
        xy=self.smooth(name,guides)
        radii=self.widths(xy)
        dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
        zones=self.sea_zones(xy,dist)
        bound=lambda tag: 104. if tag=="west" else 71. if tag=="china" else 0.
        return {"id":name,"from":key(start),"to":key(end),"style":style,
                "width":round(min(radii),2),"length":round(dist[-1],3),
                "fog_start":bound(start),"fog_end":bound(end),
                "sea_ids":[zones[0][1],zones[-1][1]],"sea_zones":zones,
                "points":np.column_stack((xy,np.round(radii,2))).tolist()}


def divide_channels(rows):
    """Keep moving ships on separate routes clear even at maximum offset."""
    lanes=[geo.LineString(np.asarray(row["points"])[:,:2]) for row in rows]
    minimum=math.inf
    for row,line in zip(rows,lanes):
        points=np.asarray(row["points"])
        legs=geo.linestrings(np.stack((points[:-1,:2],points[1:,:2]),axis=1))
        for other in lanes:
            if other is line or not geo.dwithin(line,other,45.): continue
            distance=geo.distance(legs,other)
            minimum=min(minimum,distance.min())
            limit=np.floor((distance*.5-.2)*100.)*.01
            for radii in [points[:-1,2],points[1:,2]]:
                np.minimum(radii,limit,out=radii)
        row["width"]=round(min(points[:,2]),2)
        points[:,2]=np.round(points[:,2],2)
        row["points"]=points.tolist()
    print(f"Closest pair of lanes: {minimum:.2f} units")


def audit(pilot,rows):
    if len(set(r["id"] for r in rows))!=len(VOYAGES):
        raise ValueError("Missing or repeated voyage")
    length=0.
    close=0
    worst=0.
    max_port=0.
    for row in rows:
        points=np.asarray(row["points"])
        xy=points[:,:2]
        line=geo.LineString(xy)
        if not line.is_simple or pilot.land.intersects(line):
            raise ValueError(f"Voyage runs aground or doubles back: {row['id']}")
        exact=pilot.widths(xy)
        if np.any(exact+.001<points[:,2]) or row["width"]<9. or min(points[:,2])!=row["width"]:
            raise ValueError(f"Unsafe channel width: {row['id']}")
        delta=np.diff(xy,axis=0)
        angles=np.unwrap(np.arctan2(delta[:,1],delta[:,0]))
        turn=np.max(abs(np.diff(angles)))*180/math.pi
        if turn>9.:
            raise ValueError(f"Sharp turn on {row['id']}")
        near=0.
        for endpoint,index in [("from",0),("to",-1)]:
            port=row[endpoint]
            if port in pilot.piers:
                near=max(near,math.dist(pilot.piers[port],xy[index]))
            elif port not in ("china","west"):
                raise ValueError(f"No opening harbor at {port}")
        if near>90.:
            raise ValueError(f"Anchorage too far from {row['id']}")
        print(row["id"],round(line.length),row["width"],"turn",round(turn,2),"port",round(near,1))
        worst=max(worst,turn)
        max_port=max(max_port,near)
        length+=line.length
        close+=np.sum(points[:,2]<12.)
    count=sum(len(r["points"]) for r in rows)
    print(f"{len(rows)} voyages, {count} points, {length:.1f} units, "
          f"{100.*close/count:.1f}% under 12, max turn {worst:.2f}, port {max_port:.2f}")


def build(check=False):
    pilot=Pilot()
    rows=[pilot.route(*voyage) for voyage in VOYAGES]
    divide_channels(rows)
    audit(pilot,rows)
    raw=json.dumps({"schema":1,"routes":rows},separators=(",",":"),allow_nan=False)+"\n"
    if check:
        if OUT.read_text(encoding="utf-8")!=raw: raise ValueError("Outdated merchant routes")
    else:
        OUT.write_bytes(raw.encode("utf-8"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)
