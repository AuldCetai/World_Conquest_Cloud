"""Ming 1400 drainage, lake surfaces and the surrounding uncharted mainland.

Offline inputs and the deliberately approximate historical routing are described
in data/regions/ming/water_sources.md. No political borders come from this file.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import zipfile
import zlib

import numpy as np
import shapely as geo
from shapely.affinity import affine_transform

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/regions/ming"
SX, SY = 3000 / 17.8, 2400 / 16.1
SHEET = (-5880, 0, 8880, 4450)


def load(path):
    return json.loads(Path(path).read_bytes())


def verify(path, digest):
    if sha256(Path(path).read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected Natural Earth edition {path}")
    return path


def project(shape):
    return affine_transform(shape, [SX, 0, 0, -SY, -128.5 * SX, 45.8 * SY])


def xy(lon, lat):
    return np.array([(lon - 128.5) * SX, (45.8 - lat) * SY])


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(obj, allow_nan=False, separators=(",", ":"), ensure_ascii=False) + "\n").encode())


def polygons(shape, area=0):
    for part in geo.get_parts(shape):
        if part.geom_type == "Polygon" and part.area > area:
            yield part
        elif part.geom_type in ("GeometryCollection", "MultiPolygon"):
            yield from polygons(part, area)


def lines(shape):
    for part in geo.get_parts(shape):
        if part.geom_type == "LineString" and part.length > 1e-5:
            yield part
        elif part.geom_type in ("GeometryCollection", "MultiLineString"):
            yield from lines(part)


def rings(polygon):
    return [np.round(path.coords, 4)[:-1].tolist()
            for path in [polygon.exterior, *polygon.interiors]]


def raw_lakes(source):
    """Read polygons and display names from the public-domain SHP / DBF pair."""
    with zipfile.ZipFile(verify(source, "0803a06f9c3cb4671d89b68c48b142aad9366ba40f665245e12a913fbc61722a")) as archive:
        dbf = archive.read("ne_10m_lakes.dbf")
        table = archive.read("ne_10m_lakes.shp")
    records, header, stride = struct.unpack_from("<IHH", dbf, 4)
    offset = 100
    for i in range(records):
        num, words = struct.unpack_from(">2I", table, offset)
        offset += 8
        data = table[offset:offset + 2 * words]
        offset += 2 * words
        west, south, east, north, parts, vertices = struct.unpack_from("<4dII", data, 4)
        if east < 95 or west > 125 or north < 18 or south > 44:
            continue
        row = header + i * stride + 1
        kind = dbf[row:row+32].decode().strip()
        name = dbf[row+42:row+296].decode().strip()
        # Do not place modern artificial reservoirs, the Qing expansion of
        # Hongze, or the modern Weishan and Luoma impoundments on this map.
        if kind != "Lake" or num in (489, 592, 649, 650, 787):
            continue
        starts = list(struct.unpack_from(f"<{parts}I", data, 44)) + [vertices]
        coords = np.frombuffer(data, dtype="<f8", offset=44 + 4 * parts).reshape(-1, 2)
        poly = geo.Polygon()
        for a, b in zip(starts[:-1], starts[1:]):
            poly = poly.symmetric_difference(geo.Polygon(coords[a:b]).buffer(0))
        yield name, project(poly)


def lakes(source, land):
    features = list(raw_lakes(source))
    # Smaller natural lakes of the southern plateau are below this edition's
    # cutoff. Trace approximate shorelines separately from the valley rivers.
    extra = {
        "Erhai": [(100.151,25.89),(100.164,25.925),(100.203,25.952),(100.209,25.913),
                  (100.181,25.875),(100.233,25.836),(100.227,25.819),(100.261,25.75),
                  (100.288,25.731),(100.279,25.684),(100.294,25.637),(100.254,25.615),
                  (100.201,25.703),(100.189,25.756),(100.15,25.807)],
        "Dian": [(102.644,24.972),(102.676,24.962),(102.7,24.888),(102.756,24.848),
                 (102.772,24.802),(102.751,24.771),(102.761,24.718),(102.729,24.669),
                 (102.697,24.679),(102.672,24.718),(102.633,24.732),(102.623,24.806),
                 (102.689,24.838),(102.627,24.892),(102.652,24.92)],
        "Fuxian": [(102.87,24.665),(102.916,24.66),(102.948,24.678),(102.964,24.605),
                   (102.917,24.539),(102.892,24.493),(102.909,24.444),(102.879,24.393),
                   (102.82,24.391),(102.815,24.467),(102.861,24.523),(102.844,24.574)],
    }
    for name, pts in extra.items():
        p = project(geo.Polygon(pts))
        features.append((name, p.buffer(1.7).buffer(-3.4).buffer(1.7)))
    results = []
    for name, poly in features:
        for part in polygons(poly.intersection(land), 9):
            p = part.simplify(.18, preserve_topology=True)
            if p.area <= 9: continue
            label = name or "Floodplain lake"
            results.append(dict(name=label, rings=rings(geo.orient_polygons(p))))
    return results


def drainage(source, land):
    features = load(verify(source, "bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a"))["features"]
    def part(i, j=0):
        line = geo.geometry.shape(features[abs(i)]["geometry"]).geoms[j]
        return line.coords[::1 if i > 0 else -1]

    # Follow the full trunk even where the source breaks at a junction,
    # changes name or reverses its segment order. Close tiny survey gaps.
    groups = []
    def add(name, width, *paths):
        coords = []
        for path in paths:
            coords.extend(part(path) if isinstance(path,int) else path)
        groups.append((name, width, project(geo.LineString(coords))))

    add("Yangtze", 3.65, 214, 241, part(241,1), part(289,1), 289, part(301,2), -301,
        [(119.71,32.27),(119.82,32.29),(119.94,32.27),(120.13,32.04),(120.27,31.94),
         (120.38,31.91),(120.49,31.93),(120.68,31.98),(120.82,31.95),
         (120.98,31.84),(121.05,31.75),(121.17,31.69),(121.26,31.57),
         (121.45,31.43),(121.61,31.35),(121.79,31.3),(121.86,31.24),(122.02,31.22)])
    # Early Ming diversion. Do not copy the post-1855 northward channel.
    add("Yellow River", 3.15, part(954,1), part(1326,1)[:-27],
        [(114.405,34.804),(114.452,34.695),(114.466,34.591),(114.538,34.492),(114.58,34.45),
         (114.638,34.213),(114.75,34.08),(114.963,33.975),(115.035,33.906),
         (115.181,33.901),(115.311,33.895),(115.525,33.846),(115.724,33.818),
         (115.835,33.742),(116.012,33.649),(116.117,33.616),(116.188,33.505),
         (116.374,33.432),(116.482,33.326),(116.63,33.263),(116.715,33.205),
         (116.856,33.083),(117.018,32.961),(117.155,32.94)])
    add("Huai", 2.85, 683, part(683,1), part(629,1),
        [(117.938,33.055),(118.103,33.055),(118.272,33.12),(118.386,33.18),(118.516,33.243),
         (118.676,33.313),(118.813,33.442),(118.947,33.511),(119.018,33.585),(119.123,33.642),
         (119.207,33.759),(119.313,33.79),(119.457,33.969),(119.578,34.046),
         (119.773,34.15),(119.938,34.282),(120.252,34.406)])
    add("Pearl",2.5,201,223,224,225,1337,[(113.19,22.43),(113.22,22.25),(113.29,22.15),(113.4,22.091)])
    add("Bei",1.82,791,part(1337,1),part(1337,3),[(113.509,22.932),(113.558,22.836),(113.653,22.737)])
    add("Dong",1.55,776,part(776,4),[(113.572,22.887),(113.574,22.811)])
    add("Pearl delta",1.33,part(1337,4),[(113.26,22.779),(113.348,22.75),(113.385,22.67),(113.45,22.52),(113.505,22.51),(113.575,22.442)])
    add("Pearl delta",1.55,part(1337,5),[(113.61,22.457)])
    add("Han",2.03,412,part(412,1),-411,part(412,2))
    add("Dan",1.2,1381,1380)
    add("Yuan",1.86,part(364,2),[(112.051,28.96),(112.202,28.976),(112.348,28.942)])
    add("Dongting narrows",1.67,[(112.404,28.923),(112.5,28.878),(112.591,28.884),
        (112.712,28.91),(112.806,28.996),(112.925,29.047)])
    add("Dongting outlet",1.93,part(364,1),[(113.063,29.189),(113.079,29.287)],364)
    add("Gan",1.95,426,425,part(301,1))
    add("Huangpu",1.5,824,[(121.523,31.433)])
    add("Qiantang",1.79,557,-556,part(557,1),[(120.221,30.23),(120.356,30.328),(120.446,30.299),(120.509,30.216),(120.608,30.196),(120.754,30.255),(120.88,30.282)])
    add("Min of Fujian",1.86,700,[(119.211,26.091),(119.274,26.073),(119.335,26.051),(119.405,26.07),(119.531,26.115),(119.718,26.151)])
    add("Ou",1.41,1242,[(120.654,28.039),(120.75,28.014),(120.961,27.979)])
    add("Wei",1.72,1228)
    add("Wu",1.61,part(681,2),681)
    add("Yongding",1.67,part(636,1),636,part(635)[3:],855,882)
    add("Duliu and Liu",1.46,-1174,-1297,-1296)
    add("You and Yu",1.53,786,part(786,1),841,872)
    add("Dadu and Min of Sichuan",1.82,465,531)
    add("Ying",1.43,-146,-178)
    add("Wuding",1.12,1237,1310)
    add("Jing",1.36,1238)
    add("Huan",1.16,103)
    add("Luan",1.35,1071,1269,[(119.292,39.386)])
    add("Zhang",1.52,1250,[(115.867,36.98),(116.061,37.144),(116.127,37.252),
        (116.294,37.432),(116.477,37.573),(116.541,37.755),(116.678,37.95),
        (116.71,38.267),(116.865,38.445),(116.967,38.542),(116.981,38.727),
        (117.057,38.898),(117.183,39.096)])
    for key, width in [(90,1.31),(91,1.26),(107,1.22),(108,1.16),(109,1.41),(222,1.92),
                       (362,1.93),(-462,1.74),(609,1.94),(682,1.88),(775,1.82),
                       (778,1.73),(1072,1.4),(1123,1.43),(1173,1.21),(1241,1.34),(1321,1.42)]:
        add(features[abs(key)]["properties"]["name"] or "Yuxi",width,key)
    # Additional small valleys and island channels omitted at this scale.
    add("Nandu",1.24,[(109.281,19.112),(109.437,19.168),(109.588,19.217),(109.683,19.302),
        (109.812,19.372),(109.855,19.467),(109.952,19.512),(110.074,19.557),(110.163,19.634),
        (110.254,19.65),(110.351,19.69),(110.364,19.755),(110.408,19.839),(110.373,19.951),(110.402,20.06)])
    add("Wanquan",1.09,[(109.72,18.963),(109.823,18.997),(109.961,19.057),(110.02,19.129),
        (110.124,19.176),(110.243,19.202),(110.293,19.27),(110.393,19.221),(110.468,19.195),
        (110.49,19.155),(110.627,19.146)])
    add("Changhua",1.14,[(109.762,18.874),(109.696,18.897),(109.601,18.856),(109.506,18.889),
        (109.384,18.87),(109.297,18.912),(109.216,18.938),(109.102,18.922),(109.048,19.021),
        (108.981,19.129),(108.864,19.176),(108.792,19.275),(108.643,19.338)])
    rows = channels(groups, land)
    early_ming_branch(rows)
    town_clearance(rows)
    return rows


def early_ming_branch(rows):
    """Split the lower channels at the 1391 avulsion and the Ying confluence.

    Preserve the smaller Guo watercourse. Operating on the surveyed lines
    keeps nearby roads and bends of the shared channels at their anchors.
    """
    from shapely.ops import substring
    lower = [r for r in rows if r["name"]=="Yellow River"][-1]
    ying = next(r for r in rows if r["name"]=="Ying")
    old, receive = (geo.LineString(r["points"]) for r in [lower,ying])
    split = old.project(geo.Point(xy(114.758,34.079)))
    join = receive.project(geo.Point(xy(114.906,33.452)))
    branch = [old.interpolate(split).coords[0], xy(114.758,34.037),xy(114.717,33.969),
              xy(114.710,33.916),xy(114.733,33.838),xy(114.807,33.757),
              xy(114.855,33.711),xy(114.873,33.640),xy(114.910,33.553),
              xy(114.93,33.507),receive.interpolate(join).coords[0]]
    channel = flowing_line(geo.LineString(branch),lower["width"],np.random.default_rng(1391))
    main = list(substring(old,0,split).coords)[:-1] + list(channel.coords)
    main.extend(list(substring(receive,join,receive.length).coords)[1:])
    lower["points"] = np.round(main,4).tolist()
    ying["points"] = np.round(substring(receive,0,join).coords,4).tolist()
    rows.append(dict(name="Guo",width=1.28,taper=False,outlet=False,
                     points=np.round(substring(old,split,old.length).coords,4).tolist()))


def town_clearance(rows):
    # The last southern waterways were added after district seats were fixed.
    # An offline bend around these seats leaves their street and port anchors
    # untouched. Other source vertices and all river junctions remain fixed.
    obstacles = {
        "Pearl delta":[(-2531.0523,3474.0031)],
        "Dongting narrows":[(-2652.7629,2506.9244)],
        "Tuo":[(-4172.9084,2126.0643)],
        "Nandu":[(-3218.7034,3978.4194),(-3074.0734,3893.7899)],
        "Wanquan":[(-3141.9688,3998.6689),(-3050.2797,3962.9324)],
        "Changhua":[(-3182.1172,4011.8783),(-3297.8108,3970.954)],
    }
    for row in rows:
        for obstacle in obstacles.get(row["name"],[]):
            line = geo.LineString(row["points"])
            point = geo.Point(obstacle)
            minimum = line.distance(point)
            if minimum >= 5.: continue
            station = line.project(point)
            center = np.asarray(line.interpolate(station).coords[0])
            shift = (center-obstacle)*((5.72-minimum)/minimum)
            line = line.segmentize(2.4)
            values = np.asarray(line.coords)
            s = np.r_[0,np.cumsum(np.linalg.norm(np.diff(values,axis=0),axis=1))]
            span = min(21.,station,line.length-station)
            weight = np.maximum(0,1-((station-s)/span)**2)**2
            guide = geo.LineString(values+weight[:,None]*shift)
            row["points"] = np.round(guide.simplify(.034).coords,4).tolist()


def flowing_line(line, width, rng):
    """Round surveyed corners and add small bends only on long plain reaches."""
    guide = np.asarray(line.simplify(.25).coords)
    for _ in range(5):
        d = np.diff(guide, axis=0)
        long = np.flatnonzero(np.linalg.norm(d, axis=1) > 9.)
        if not len(long): break
        mid = (guide[long] + guide[long + 1]) / 2
        mid += (d[long, ::-1] * [1,-1]) * rng.uniform(-.086, .086, (len(long),1))
        guide = np.insert(guide, long + 1, mid, axis=0)
    # Filtering evenly spaced samples avoids kinks where a tightly surveyed
    # river meander meets a much longer hand-traced section of the same stream.
    distance = np.r_[0, np.cumsum(np.linalg.norm(np.diff(guide, axis=0), axis=1))]
    stations = np.linspace(0, distance[-1], int(distance[-1] / .75) + 2)
    s = np.arange(-8,9) * .75
    weights = np.exp(-.5 * (s / (1.04 + .37*width))**2)
    weights /= weights.sum()
    result = []
    for axis in (0,1):
        values = np.interp(stations, distance, guide[:,axis])
        padded = np.pad(values,8,mode="reflect",reflect_type="odd")
        result.append(np.convolve(padded,weights,"valid"))
    return geo.LineString(np.column_stack(result)).simplify(.078)


def channels(groups, land):
    rng = np.random.default_rng(1400)
    area = land.buffer(.92)
    traces = []
    for name, width, raw in groups:
        # Keep every frontier crossing. At the coast stop at the first mouth,
        # before ocean water would flow over islands in the estuary.
        multi = name in ("Yellow River", "Daling")
        for piece in lines(raw.intersection(area)):
            if piece.length < 6: continue
            line = flowing_line(piece,width,rng)
            traces.append((name,width,line))
            if not multi: break

    results = []
    interior_sources = {"Pearl delta","Dongting narrows","Dongting outlet","Huangpu","Yuxi"}
    for i, (name,width,line) in enumerate(traces):
        p, q = map(geo.Point, [line.coords[0],line.coords[-1]])
        outlet = q.distance(land.boundary) < 1.05
        taper = p.distance(land.boundary) > 1.05 and name not in interior_sources
        if name == "Pearl delta":
            trunk = min((l for n,_,l in traces if n in ("Pearl","Bei")),key=p.distance)
            points = np.asarray(line.coords).copy()
            points[0] = trunk.interpolate(trunk.project(p)).coords[0]
            line = geo.LineString(points)
        # Tie tributaries to the smoothed trunk, not a stale survey vertex.
        if not outlet:
            target = min((l for j,(_,_,l) in enumerate(traces) if j != i),key=q.distance)
            if target.distance(q) < 10:
                end = target.interpolate(target.project(q))
                points = np.asarray(line.coords).copy()
                if end.distance(q) > 1.5:
                    points = np.vstack([points,end.coords[0]])
                else:
                    points[-1] = end.coords[0]
                line = geo.LineString(points)
        pts = np.round(line.coords,4).tolist()
        results.append(dict(name=name,width=width,points=pts,taper=taper,outlet=outlet))
    return results


def unknown_lands(source, land, korea, sheet=SHEET):
    """Clip unplayable terrain to the board, preserving the surveyed frontiers."""
    x,y,width,height = sheet
    # The ink shader's 260-unit fade occurs entirely under the tabletop.
    pad = 375
    clip = geo.box(x-pad, y-pad, x+width+pad, y+height+pad)
    west, north, east, south = clip.bounds
    extent = geo.box(128.5 + west / SX, 45.8 - south / SY,
                     128.5 + east / SX, 45.8 - north / SY)
    a = verify(source, "239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255")
    blocks = []
    for feature in load(a)["features"]:
        if feature["properties"]["ADM0_A3"] in {"JPN", "PRK", "KOR"}: continue
        shape = geo.geometry.shape(feature["geometry"])
        if shape.intersects(extent):
            blocks.append(project(shape).intersection(clip))
    other = geo.union_all(blocks).difference(land)
    parts = sorted(polygons(other, 3.0),key=lambda p: (-p.area,p.bounds))
    # Replace the NE Asia arc with the exact existing Yalu/Tumen vertices,
    # including short edge subdivisions introduced by Korean provinces.
    border = geo.LineString(load(korea / "unknown_lands.json")["frontier"])
    mainland = geo.orient_polygons(parts[0], exterior_cw=True)
    full = np.asarray(mainland.exterior.coords)[:-1]
    near = geo.distance(geo.points(full), border) < .001
    cut = int(np.flatnonzero(~near)[0])
    full, near = np.roll(full,-cut,axis=0), np.roll(near,-cut)
    start, stop = np.flatnonzero(near)[[0,-1]]
    if not near[start:stop+1].all():
        raise ValueError("Check northern Korean frontier arc")
    from shapely.ops import substring
    arc = substring(border, border.project(geo.Point(full[start])), border.project(geo.Point(full[stop])))
    main = geo.Polygon(np.concatenate((full[:start],np.asarray(arc.coords),full[stop+1:])))
    def snapped(poly):
        return geo.set_precision(poly, 0.0001)
    if main.interiors or not main.is_valid:
        raise ValueError(geo.is_valid_reason(main))
    reduced = [snapped(main)]
    for p in parts[1:]:
        p = snapped(p.simplify(.28,preserve_topology=True))
        if p.intersects(land): p = snapped(p.difference(land))
        reduced.extend(polygons(p,3))
    mask = geo.MultiPolygon(reduced)
    if not mask.is_valid: raise ValueError(geo.is_valid_reason(mask))
    if mask.intersection(land).area > 1: raise ValueError("Overlapping Ming provinces")
    front = geo.union_all([geo.Polygon(ring).buffer(0)
                           for row in load(korea / "coasts.json") for ring in row["rings"]])
    if mask.intersection(front).area > .005: raise ValueError("Overlapping Korean provinces")
    outlines, triangles, chunks = [],[],[]
    for shape in reduced:
        if shape.interiors: raise ValueError("Unexpected inland hole")
        outlines.append(rings(geo.orient_polygons(shape,exterior_cw=True))[0])
        faces = geo.constrained_delaunay_triangles(shape)
        if abs(shape.area-faces.area) > 1e-5: raise ValueError("Missing mask area")
        vertices = geo.get_coordinates(faces).reshape(-1,4,2)[:,:3].reshape(-1,2)
        x0,y0,x1,y1 = shape.bounds
        chunks.append([x0,y0,round(x1-x0,4),round(y1-y0,4),len(triangles),len(vertices)])
        triangles.extend(vertices.round(4).tolist())
    return dict(schema=1,bounds=[west,north,east-west,south-north],
                frontier=np.round(arc.coords,4).tolist(),rings=outlines,triangles=triangles,chunks=chunks)


def ribbons(rivers):
    """Bake the paired strips expected by river_surface.gdshader."""
    fields = [[] for _ in range(5)]
    first = 0
    for row in rivers:
        points = np.asarray(row["points"])
        n = len(points)
        delta = np.diff(points,axis=0)
        lengths = np.linalg.norm(delta,axis=1)
        if lengths.min() < 1e-4 or not geo.LineString(points).is_simple:
            raise ValueError(f"Bad reach {row['name']}")
        distances = np.r_[0,np.cumsum(lengths)]
        # Negative station values advance to zero at the sea. Keep inland
        # confluences outside the shader's last two units of estuary fade.
        station = distances - distances[-1] - (0 if row["outlet"] else 5)
        strength = np.ones(n)
        if row["taper"]:
            t = np.minimum(1, distances / min(8, distances[-1]*.18))
            strength = t*t*(3-2*t)
        tangents = delta / lengths[:,None]
        normals = tangents[:,::-1] * [1,-1]
        a, b = normals[np.maximum(np.arange(n)-1,0)],normals[np.minimum(np.arange(n),n-2)]
        axis = (a + b) / np.maximum(1e-5, np.linalg.norm(a+b, axis=1))[:,None]
        offset = axis * (strength / np.clip((axis*b).sum(axis=1),.5,1))[:,None]
        across = np.tile([-1,1],n)
        offset = np.repeat(offset,2,axis=0) * across[:,None]
        pos = np.repeat(points,2,axis=0)
        radius = row["width"] * .5
        uv = np.column_stack((across, np.repeat(station,2)))
        colors = np.full((2*n,4),[.5,.5,.5,1.])
        colors[:,1] = {
            "Yellow River":.89, "Huai":.76, "Ying":.68, "Guo":.66,
            "Yangtze":.26, "Lancang":.08, "Nu":.1, "Yalong":.13,
        }.get(row["name"],.34)
        colors[:,2] = .04+.96*(.5+np.arctan2(offset[:,1],offset[:,0])/(2*np.pi))
        if row["taper"]: colors[:2,2] = 0
        faces = (first+2*np.arange(n-1)[:,None]+[0,1,2,2,1,3]).ravel()
        for parts, array in zip(fields, (pos+offset*radius*.92, pos+offset*(radius+.22), uv, colors, faces)):
            parts.append(array)
        first += 2*n
    return tuple(np.concatenate(parts) for parts in fields)


def lake_mesh(lakes):
    """Bake a shallow margin following both the outer shore and inner islands."""
    def rounded(ring):
        # Round cartographic corners within the shallow bank. Never alter
        # the source polygons used to place towns and survey the road graph.
        xy = np.asarray(geo.segmentize(geo.LinearRing(ring),3).coords)[:-1]
        for _ in range(2):
            step = np.roll(xy,-1,axis=0)-xy
            xy = np.stack((xy+.23*step,xy+.77*step),axis=1).reshape(-1,2)
        return geo.LinearRing(xy).simplify(.068)
    vertices, uv, faces = [],[],[]
    first = 0
    for row in lakes:
        shore = geo.Polygon(row["rings"][0],row["rings"][1:])
        if not shore.is_valid: raise ValueError(f"Bad lake {row['name']}")
        smooth = geo.Polygon(rounded(shore.exterior),[rounded(h) for h in shore.interiors])
        if smooth.is_valid: shore = smooth
        # A constrained inner ring gives the shader distance to the nearest
        # bank even on a narrow winding lake. Tessellate once at build time.
        shallows = shore.buffer(-.35,quad_segs=2)
        deep = shallows.buffer(-1.50,quad_segs=2)
        pieces = [deep, shallows.difference(deep), shore.difference(shallows)]
        triangles = geo.constrained_delaunay_triangles(geo.GeometryCollection(pieces))
        if abs(triangles.area-shore.area) > 1e-5:
            raise ValueError(f"Missing lake area {row['name']}")
        corners = geo.get_coordinates(triangles).reshape(-1,4,2)[:,:3].reshape(-1,2)
        xy, index = np.unique(corners,return_inverse=True,axis=0)
        dist = geo.distance(geo.points(xy),shore.boundary)
        vertices.append(xy)
        uv.append(np.column_stack((np.minimum(1,dist/1.85),np.zeros(len(dist)))))
        faces.append(first+index.ravel())
        first += len(xy)
    return np.concatenate(vertices),np.concatenate(uv),np.concatenate(faces)


def bake(water):
    stream, banks, flow, colors, indices = ribbons(water["rivers"])
    lake, depth, triangles = lake_mesh(water["lakes"])
    header = struct.pack("<8s6I", b"MNGWTR01",len(water["rivers"]), len(stream)//2,
                         len(stream),len(indices),len(lake),len(triangles))
    buffers = []
    for vertices, attrs, faces in [(stream,[banks,flow,colors],indices),(lake,[depth],triangles)]:
        if faces.min()<0 or faces.max()>=len(vertices) or len(faces)%3:
            raise ValueError("Invalid water index")
        for field in [vertices,*attrs]:
            if not np.isfinite(field).all(): raise ValueError("Invalid water vertex")
            buffers.append(field.astype("<f4").tobytes())
        buffers.append(faces.astype("<i4").tobytes())
    return header + zlib.compress(b"".join(buffers),6)


def validate(water, districts):
    traces = [geo.LineString(r["points"]) for r in water["rivers"]]
    basins = geo.union_all([geo.Polygon(r["rings"][0],r["rings"][1:]) for r in water["lakes"]])
    for i, row in enumerate(water["rivers"]):
        if row["outlet"]: continue
        mouth = geo.Point(traces[i].coords[-1])
        outlets = [l for j,l in enumerate(traces) if i!=j]
        if min(mouth.distance(basins),min(map(mouth.distance,outlets))) > .01:
            raise ValueError(f"Unconnected inland channel {row['name']}")
    if districts.is_file():
        import csv
        with districts.open(encoding="utf-8-sig") as file:
            towns = geo.points([[float(r["x"]),float(r["y"])] for r in csv.DictReader(file)])
        rivers = geo.MultiLineString(traces)
        road_gap = geo.distance(towns,rivers).min()
        lake_gap = geo.distance(towns,basins).min()
        print(f"{len(towns)} district seats, river clearance {road_gap:.3f}, lake clearance {lake_gap:.3f}")
        if road_gap < 5 or lake_gap < 4: raise ValueError("Seat too close to water")
    print(f"{len(traces)} reaches, {sum(len(l.coords) for l in traces)} points, {len(water['lakes'])} lakes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--land",type=Path,default=OUT/"terrain_coast.geojson")
    parser.add_argument("--countries",type=Path)
    parser.add_argument("--rivers",type=Path)
    parser.add_argument("--lakes",type=Path)
    parser.add_argument("--korea",type=Path,default=OUT.parent/"korea")
    parser.add_argument("--output",type=Path,default=OUT)
    parser.add_argument("--survey",type=Path,help="Also emit standalone input arrays for ming_survey.py")
    parser.add_argument("--check",action="store_true",help="Validate shipped JSON and binary without GIS sources")
    args = parser.parse_args()
    folder = args.output
    if args.check:
        water = load(folder/"water.json")
        validate(water,folder/"districts.csv")
        actual, expected = (folder/"water.bin").read_bytes(),bake(water)
        if actual[:32]!=expected[:32] or zlib.decompress(actual[32:]) != zlib.decompress(expected[32:]):
            raise ValueError("Rebuild water.bin")
        return
    if not all([args.countries,args.rivers,args.lakes]):
        parser.error("Provide --countries, --rivers and --lakes, or use --check")
    land = project(geo.geometry.shape(load(args.land)))
    water = dict(schema=1,rivers=drainage(args.rivers,land),lakes=lakes(args.lakes,land))
    validate(water,folder/"districts.csv")
    binary = bake(water)
    unknown = unknown_lands(args.countries,land,args.korea)
    dump(folder/"unknown_lands.json",unknown)
    dump(folder/"water.json",water)
    (folder/"water.bin").write_bytes(binary)
    if args.survey:
        for field in ("rivers","lakes"): dump(args.survey/(field+".json"),water[field])


if __name__ == "__main__":
    main()
