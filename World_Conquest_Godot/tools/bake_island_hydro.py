"""Generate optional inland waters for offshore island scenery.

Use local Natural Earth 1:10m Lakes and Rivers + Lake Centerlines archives.
Rebuild with Python 3, Shapely 2.1, NumPy and pyshp. Terrain, fog and
campaign location data are read-only. Water shapes are purely decorative.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import zlib

import numpy as np
import shapely as g

from bake_island_relief import REG, polygons

OUTPUT = REG/'bluewater/island_hydro.bin'
HEADER = struct.Struct('<4s5I')


def water_mask(path=OUTPUT):
    """Reserved riverbank/lake footprint in world coordinates for object bakers."""
    raw = Path(path).read_bytes()
    magic,bank,shelf,water,reserved,packed = HEADER.unpack_from(raw)
    assert magic == b'HYD1'
    mask = g.from_wkb(zlib.decompress(raw[-reserved:]))
    g.prepare(mask)
    return mask


def project(data):
    return (data-np.array([128.5,45.8]))*np.array([3000/17.8,-2400/16.1])


def rounded(lines):
    q = g.get_coordinates(g.simplify(lines,.51))
    for _ in range(2):
        p = .785*q[:-1]+.215*q[1:]
        t = .215*q[:-1]+.785*q[1:]
        q = np.vstack((q[:1],np.stack((p,t),axis=1).reshape(-1,2),q[-1:]))
    return g.LineString(q)


def fillets(geometry, inland, threshold):
    """Round kinks after joining rivers. Preserve the rim around estuaries,
    the small Taupo outlet patches and the tapered source of each stream."""
    def rounded_ring(ring):
        q = np.asarray(ring.coords)[:-1]
        movable = g.contains_xy(inland,q[:,0],q[:,1])
        movable &= np.sum((q-[8015.3,12595.2])**2,axis=1)>1.5**2
        # A pair of joined strips can leave a tiny dent on the outside
        # bend. Collapse only isolated, sub-texel steps before rounding.
        ahead,back = np.roll(q,-1,axis=0),np.roll(q,1,axis=0)
        short = np.sum((ahead-q)**2,axis=1)<.46**2
        tiny = short & np.roll(short,1) & movable
        tiny &= np.sum((q-.5*(ahead+back))**2,axis=1)<.15**2
        keep = ~tiny | np.roll(tiny,1) | np.roll(tiny,-1)
        if keep.sum()>=3:
            q,movable = q[keep],movable[keep]
        delta = np.roll(q,-1,axis=0)-q
        length = np.linalg.norm(delta,axis=1)
        leave = delta/np.maximum(length,.0001)[:,None]
        enter = np.roll(leave,1,axis=0)
        cos = (enter*leave).sum(axis=1)
        angle = np.arctan2(enter[:,0]*leave[:,1]-enter[:,1]*leave[:,0],cos)
        turn = np.abs(np.degrees(angle))
        # Cap each tangent before its neighbour and within roughly a map
        # unit of the bend. Very sharp convex tips cap source streams.
        tangent = np.minimum(.39*np.minimum(length,np.roll(length,1)),1.08)
        active = (turn>=threshold)&(turn<159.)&(tangent>.13)
        active &= movable
        if not active.any():return q
        spans = []
        start = 0
        for i in np.flatnonzero(active):
            # Circle tangent to both adjoining segments. Its arc replaces
            # only the corner. Neighbouring reaches retain their bearings.
            c = q[i]+tangent[i]*(leave[i]-enter[i])/(1.-cos[i])
            x,y = q[i]-tangent[i]*enter[i]-c
            steps = max(2,int(np.ceil(turn[i]/28.)))
            t = np.linspace(0.,angle[i],steps+1)
            arc = c+np.column_stack((x*np.cos(t)-y*np.sin(t),x*np.sin(t)+y*np.cos(t)))
            spans.extend((q[start:i],arc))
            start = i+1
        return np.concatenate(spans+[q[start:]])

    out = []
    for polygon in g.get_parts(g.get_parts(geometry)):
        if polygon.geom_type!="Polygon":continue
        shell = rounded_ring(polygon.exterior)
        holes = [rounded_ring(ring) for ring in polygon.interiors]
        shape = g.Polygon(shell,holes)
        out.append(shape if shape.is_valid else polygon)
    return g.union_all(out,grid_size=.003)


def survey(folder,land):
    import shapefile
    from shapely.geometry import shape
    lakes,streams,lines = [],[],[]
    labels = set()
    tree = g.STRtree(land)
    for rivers,filename in enumerate(('ne_10m_lakes.zip','ne_10m_rivers_lake_centerlines.zip')):
        with shapefile.Reader(str(folder/filename)) as src:
            for rec in src.iterShapeRecords(bbox=[91,-49,180,17]):
                info = rec.record.as_dict()
                if info['featurecla'] != ('River' if rivers else 'Lake'): continue
                if info.get('dam_name') or info.get('year',-99)>1400: continue
                feature = g.transform(shape(rec.shape.__geo_interface__),project)
                if feature.is_empty:continue
                for index in tree.query(feature,predicate='intersects'):
                    selected = feature.intersection(land[index])
                    for geom in g.get_parts(selected):
                        if rivers and geom.geom_type=='LineString' and geom.length>12.:
                            width = np.clip(.51+.12*(9.-info['scalerank']),.41,1.34)
                            line = rounded(geom)
                            lines.append((line,width,index))
                            streams.append(line.buffer(width,quad_segs=2).simplify(.096))
                        elif not rivers and geom.geom_type=='Polygon' and geom.area>6.:
                            lakes.append(geom.simplify(.28))
                        else:continue
                        labels.add(info['name'])
    print('Features',len(lakes),'lakes',len(streams),'streams',sorted(labels),flush=True)
    mask = g.union_all(land,grid_size=.003)
    water = g.intersection(g.union_all(lakes+streams,grid_size=.003),mask,grid_size=.003)
    bank = g.intersection(water.buffer(.68,quad_segs=2).simplify(.126),mask,grid_size=.003)
    # The reserved banks above are deliberately wider than the final
    # channels. Narrow the isolated source end, leaving the full discharge
    # width at coastlines, lake entries and junctions with other rivers.
    hydro = g.STRtree(streams+lakes)
    channels = []
    for i,(line,width,index) in enumerate(lines):
        xy = g.get_coordinates(g.segmentize(line,2.4))
        # Bring tidal cuts and simplified estuaries to the same coast as
        # the relief. The original, wider bank still clips every endpoint.
        for end in (0,-1):
            spot = g.Point(xy[end])
            to_sea = g.shortest_line(spot,land[index].boundary)
            if to_sea.length <= 1.35:
                p,q = np.array(to_sea.coords)
                toward = q-p if to_sea.length>.001 else xy[end]-xy[1 if end==0 else -2]
                xy[end] = q + toward*.44/max(np.linalg.norm(toward),.001)
        along = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
        radius = width*(.785+.126*np.sin(along/18.)+.061*np.cos(along/6.))
        for end,length in [(0,along),(-1,along[-1]-along)]:
            source = g.Point(xy[end])
            if source.distance(land[index].boundary)<3.:continue
            if len(hydro.query(source,predicate='dwithin',distance=2.))>1:continue
            radius *= .046+.954*np.clip(length/min(17.,.46*along[-1]),0.,1.)**.62
        if np.all((xy[:,0]<-5900)&(xy[:,1]>4800)&(xy[:,1]<5114)): radius *= 1.57
        tangent = np.gradient(xy,axis=0)
        normal = tangent[:,::-1]*np.array([-1.,1.])
        normal *= (radius/np.maximum(np.linalg.norm(normal,axis=1),.001))[:,None]
        shape2 = g.Polygon(np.vstack((xy+normal,(xy-normal)[::-1])))
        if not shape2.is_valid:shape2=shape2.buffer(0)
        channels.append(shape2.simplify(.083))
    basins = g.union_all(lakes).buffer(-.83,quad_segs=3).buffer(.83,quad_segs=3)
    detailed = g.union_all(channels+[basins],grid_size=.003)
    water = g.intersection(detailed,bank,grid_size=.003)
    # Only the rendered layers change. The original, wider bank still
    # clips every layer and remains the exact footprint used by vegetation.
    inland = mask.buffer(-2.2,quad_segs=2)
    g.prepare(inland)
    water = g.intersection(fillets(water,inland,31.),bank,grid_size=.003)
    soft = water.buffer(.59,quad_segs=2).simplify(.115)
    soft = g.intersection(fillets(soft,inland,42.),bank,grid_size=.003)
    deep = basins.buffer(-.83,quad_segs=2).simplify(.19)
    # A clip can also return shared edge lines. Keep only the polygonal
    # part of the channel when clipping the deep-water fill.
    deep = g.intersection(fillets(deep,inland,34.),water.buffer(0),grid_size=.003)
    return soft,water,deep,bank


def triangles(geom):
    mesh = g.constrained_delaunay_triangles(geom)
    xy = g.get_coordinates(mesh).reshape(-1,4,2)[:,:3].reshape(-1,2)
    return np.asarray(xy,dtype='<f4')


def bake(folder):
    raw = [(REG/r/'unknown_lands.json').read_text(encoding='utf-8-sig').strip()
           for r in ('frontier','bluewater')]
    hashes = b''.join(hashlib.sha256(text.encode()).digest() for text in raw)
    # Coast strips on continents merge into the unknown interior. Keep
    # rivers to whole islands so no outlet appears at the fog boundary.
    land = [p for p in polygons(raw) if 1200.<p.area<3000000.]
    bank,shelf,deep,footprint = survey(folder,land)
    reserved = zlib.compress(g.to_wkb(footprint),7)
    layers = [triangles(feature) for feature in (bank,shelf,deep)]
    data = zlib.compress(b''.join(group.tobytes() for group in layers),5)
    counts = [len(v) for v in layers]
    header = HEADER.pack(b'HYD1',*counts,len(reserved),len(data))
    OUTPUT.write_bytes(header+hashes+data+reserved)
    assert footprint.is_valid and g.equals(footprint,water_mask())
    print('Layer vertices',counts,'file size',OUTPUT.stat().st_size)


if __name__ == '__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('references',type=Path)
    bake(args.parse_args().references)
