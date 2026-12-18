"""Short dry footpaths to Ming courtyard clusters. No travel or picking records."""
from collections import defaultdict
import struct
import zlib

import numpy as np
import shapely as g

from ming_clearings import ROOT, axes, read

FILE = ROOT / "paths.bin"
STEP = 160
MAGIC = b"MNGPATH1"


def survey(annex):
    module = read("geometry.json")
    water = read("water.json")
    barriers = []
    for row in water["rivers"]:
        for j in range(0,len(row["points"])-1,18):
            barriers.append(g.LineString(row["points"][j:j+19]).buffer(row["width"]*.5+.2,quad_segs=3))
    barriers.extend(g.Polygon(lake["rings"][0],lake["rings"][1:]) for lake in water["lakes"])
    boundary = g.geometry.shape(read("terrain_coast.geojson")).boundary
    for curve in g.get_parts(boundary):
        p = (np.asarray(curve.coords)-[128.5,45.8])*[3000/17.8,-2400/16.1]
        barriers.extend(g.LineString(p[k:k+13]) for k in range(0,len(p)-1,12))
    discs = [t["site"] for t in module["towns"].values()]
    for p in module["fort_sites"].values():
        discs.append([*p["point"],p["radius"]*1.25])
        barriers.append(g.LineString(p["path"]))
    for dock in module["harbors"]:
        discs.append([*dock["point"],dock["scale"]*3.1])
    for p in read("precincts.json")["sites"]:
        discs.append([*p["at"],p["radius"]])
    for p in read("imperial_sites.json")["sites"]:
        discs.append([*p["at"],p["scale"]*(3 if p["kind"]=="gate" else 5.2)])
    for p in read("frontier.json")["walls"]:
        barriers.append(g.LineString(p["path"]).buffer(.38))
        discs.extend([*t["at"],[1.4,1.94,3.][t["kind"]]] for t in p["towers"])
    discs = np.concatenate((annex,discs))
    blocks = g.STRtree([*g.buffer(g.points(discs[:,:2]),discs[:,2]),*barriers])
    return blocks


def lanes():
    ann = np.array(read("annexes.json"))
    blocks = survey(ann)
    roads = g.STRtree(g.linestrings(axes()))
    centers = g.points(ann[:,:2])
    ends = g.get_coordinates(g.shortest_line(centers,roads.geometries[roads.nearest(centers)]))[1::2]
    rng = np.random.default_rng(1400)
    result = {}
    t = np.linspace(0,1,7)[None,:,None]
    bend = rng.uniform(-.135,.135,(len(ann),1,1))
    curl = rng.uniform(-.067,.067,(len(ann),1,1))
    def attempt(ids,targets,factor):
        if not len(ids): return
        origin = ann[ids,None,:2]
        delta = targets[:,None,:]-origin
        shift = delta[:,:,::-1]*[1,-1]
        curve = np.sin(np.pi*t)*bend[ids] + np.sin(2*np.pi*t)*curl[ids]
        guide = origin + t*delta + shift*curve*factor
        lines = g.linestrings(guide)
        i,j = blocks.query(lines,predicate="dwithin",distance=.147)
        valid = np.ones(len(ids),bool)
        valid[i[ids[i]!=j]] = False
        for k in np.flatnonzero(valid):
            result.setdefault(ids[k],guide[k])
    ids = np.arange(len(ann))
    for factor in (1.,-.92,0.):
        attempt(ids,ends[ids],factor)
        ids = np.array([i for i in ids if i not in result],dtype=int)
    for i in ids:
        c = centers[i]
        choices = roads.geometries[roads.query(c,predicate="dwithin",distance=12.)]
        best = g.line_locate_point(choices,c)
        for offset in (0.,.75,-.75,1.7,-1.7,3.,-3.):
            p = g.line_interpolate_point(choices,np.maximum(0,best+offset))
            order = np.argsort(g.distance(c,p))
            for factor in (1.,-1.,0.):
                attempt(np.full(len(p),i),g.get_coordinates(p[order]),factor)
                if i in result:break
            if i in result:break
    # A few ferry villages sit on the side of a town opposite all public
    # roads. Connect them to its local courtyard street at the outer edge
    # rather than threading a through-road directly across a house.
    ntowns = len(read("geometry.json")["towns"])
    town_edges = g.STRtree(blocks.geometries[len(ann):len(ann)+ntowns])
    tips = 0
    for i in ids:
        if i in result: continue
        c = centers[i]
        connector = g.shortest_line(c,town_edges.geometries[town_edges.nearest(c)])
        if connector.length > 9 or connector.length < .25: continue
        endpoint = connector.interpolate(connector.length-.162)
        for factor in (1.,-1.,0.):
            attempt(np.array([i]),g.get_coordinates(endpoint),factor)
            if i in result:
                tips += 1
                break
    print("Courtyard entrances",tips)
    # Link the outermost house via a neighboring courtyard when the latter
    # occupies the entire approach. A joining lane ends at its first fork.
    for i in ids:
        if i in result: continue
        nearby = blocks.query(centers[i],predicate="dwithin",distance=6.)
        for j in nearby:
            if j not in result: continue
            edge = g.shortest_line(centers[i],blocks.geometries[j])
            if edge.length <= .25: continue
            target = edge.interpolate(edge.length-.162)
            for factor in (1.,-1.,0.):
                attempt(np.array([i]),g.get_coordinates(target),factor)
            if i in result:break
    keys = list(result)
    paths = g.linestrings(np.array(list(result.values())))
    a,b = g.STRtree(paths).query(paths,predicate="crosses")
    for i,j in zip(a,b):
        if paths[i].length >= paths[j].length: continue
        fork = paths[i].intersection(paths[j])
        if fork.geom_type!="Point":continue
        length = paths[i].project(fork)
        if length>ann[keys[i],2]*.74:
            result[keys[i]] = g.get_coordinates(g.line_interpolate_point(paths[i],np.linspace(0,length,7)))
    print("Hamlets",len(ann),"connected",len(result),"missing",len(ann)-len(result))
    return result


def bake():
    paths = lanes()
    buckets = defaultdict(list)
    for i,path in paths.items():
        buckets[tuple(np.floor(path[0]/STEP).astype(int))].append(path)
    rng = np.random.default_rng(534)
    with FILE.open("wb") as file:
        file.write(struct.pack("<8sII",MAGIC,STEP,len(buckets)))
        file.seek(16+20*len(buckets))
        rows = []
        for (x,y),paths in sorted(buckets.items()):
            guides = np.array(paths)
            tangent = np.gradient(guides,axis=1)
            side = tangent[:,:,::-1]*[1,-1]/np.maximum(.00001,np.linalg.norm(tangent,axis=2,keepdims=True))
            widths = np.linspace(.075,.139,7)*rng.uniform(.94,1.03,(len(paths),7))
            stops = np.array([-1.,-.58,-.12,.54,1.])
            xy = guides[:,:,None,:] + (side*widths[:,:,None])[:,:,None,:]*stops[:,None]
            colors = np.array([[81,61,36,0],[125,89,52,157],[221,178,115,223],[187,140,84,180],[89,60,37,0]])/255
            rgba = np.broadcast_to(colors,(*xy.shape[:-1],4)).copy()
            rgba[:,:,:,:3] *= (rng.integers(93,105,(len(paths),7,1,1))*.01)
            starts = np.arange(len(paths)*35).reshape(-1,7,5)[:,:-1,:-1].ravel()
            indices = starts[:,None]+[0,1,5,5,1,6]
            raw = xy.astype("<f4").tobytes()+rgba.astype("<f4").tobytes()+indices.astype("<i4").tobytes()
            data = zlib.compress(raw,6)
            rows.append((x,y,xy.size//2,indices.size,len(data)))
            file.write(data)
        file.seek(16)
        file.write(np.asarray(rows,"<i4").tobytes())
    print(len(buckets),"cells",FILE.stat().st_size,"bytes")


def segments():
    chunks = []
    with FILE.open("rb") as f:
        version, step, n = struct.unpack("<8sII",f.read(16))
        assert version==MAGIC and step==STEP
        for x,y,v,k,size in np.frombuffer(f.read(n*20),"<i4").reshape(n,5):
            data = zlib.decompress(f.read(size))
            assert len(data)==v*24+k*4
            vertices = np.frombuffer(data,"<f4",v*2).reshape(-1,7,5,2)
            center = .5*(vertices[:,:,0,:]+vertices[:,:,-1,:])
            chunks.append(np.stack((center[:,:-1],center[:,1:]),axis=2).reshape(-1,2,2))
        assert not f.read(1)
    return np.vstack(chunks)


if __name__ == "__main__":
    bake()
    print(len(segments()),"segments")
