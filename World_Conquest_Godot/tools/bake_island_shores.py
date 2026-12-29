"""Author compact island stands and surf strips against the two coastline masks.

Run after bake_island_relief.py with Python, NumPy and Shapely 2.1.
Only the viewed patches are decompressed in the game. The GPU gets the final
instance transforms, with no placement or polygon tests per camera move.
"""
import json
import hashlib
import struct
import zlib
import numpy as np
import shapely as g
from wave_shelf import western_coast, inland_mask
from bake_island_relief import REG, OUTPUT, load_sampler, polygons, noise, smooth

CELL = 128
FILE = REG / 'bluewater/island_shores.bin'
RNG = np.random.default_rng(1400073)



def shape_spits(poly,water):
    """Repair backtracks in exposed coastline surveys. Preserve open
    channels. Keep the span, spine and area of hair-thin northern bars."""
    q = np.asarray(poly.exterior.coords)[:-1]
    d = np.roll(q,-1,axis=0)-q
    lengths = np.linalg.norm(d,axis=1)
    u = d/np.maximum(lengths[:,None],1e-10)
    incoming,after = np.roll(u,1,axis=0),np.roll(u,-1,axis=0)
    turn = (incoming*u).sum(axis=1)
    tight = turn < -.8192
    backtrack = tight & np.roll(tight,-1) & ((incoming*after).sum(axis=1)>.8192) & (lengths<3.)
    # Also catch short Z bends where the return is oblique. They look
    # like a small saw tooth even after each vertex is rounded separately.
    backtrack |= (lengths<1.65) & (turn<-.46) & (np.roll(turn,-1)<-.46) & ((incoming*after).sum(axis=1)>.72)
    if backtrack.any():
        ids = np.flatnonzero(backtrack)
        hits,_ = water.query(g.linestrings(np.stack([q[ids],q[ids]+d[ids]],axis=1)),
                             predicate='dwithin',distance=3.)
        backtrack[ids[hits]] = False
        backtrack &= ~np.roll(backtrack,1)
    bar = poly.area<112. and q[:,1].max()<0 and poly.area/poly.length<.66
    if not bar and not backtrack.any() and turn.min()>-.988: return poly
    # Subpixel sand spits: sample cross-sections along the long axis.
    # Moving a little width from the middle to the tips removes raster
    # dropout. Elliptical end caps, rather than a straight cut, close them.
    if bar:
        centre = np.asarray(poly.centroid.coords)[0]
        axis = np.linalg.eigh((q-centre).T@(q-centre))[1][:,-1]
        perp = axis[::-1]*(-1.,1.)
        s,t = (q-centre)@axis,(q-centre)@perp
        if np.ptp(s)>5*np.ptp(t):
            count = max(10,int(np.ptp(s)*.66))
            r = np.linspace(s.min()+.001,s.max()-.001,count)
            courses = centre + r[:,None]*axis
            cuts = g.linestrings(np.stack([courses-100.*perp,courses+100.*perp],axis=1))
            sections = g.intersection(cuts,poly)
            if np.all(g.get_type_id(sections)==1):
                mid = (g.get_coordinates(g.centroid(sections))-centre)@perp
                width = .55*g.length(sections)+.45*poly.area/np.ptp(s)
                for _ in range(2):
                    mid[1:-1] = (mid[:-2]+2.*mid[1:-1]+mid[2:])*.25
                    width[1:-1] = (width[:-2]+2.*width[1:-1]+width[2:])*.25
                # Meandering shoals need a shared displacement on both
                # banks. Two independent perturbations would pinch them off.
                x,y = courses.T
                taper = np.sin(np.linspace(0.,np.pi,count))
                mid += taper*(.44*noise(x/7.,y/7.)+.18*noise(y/3.8,x/3.8))
                width *= 1.+.27*noise(x/3.4,y/3.4)
                for k in range(2):
                    spine = courses+mid[:,None]*perp
                    delta = width[:,None]*perp*.5
                    shape = g.Polygon(np.vstack([spine+delta,(spine-delta)[::-1]]))
                    width *= poly.area/shape.area
                if shape.is_valid and g.hausdorff_distance(shape,poly)<1.15: return shape
    if len(q)<5: return poly
    if poly.bounds[0]<=-7599.9 and poly.bounds[1]<0: return poly
    q[backtrack] += .5*d[backtrack]
    # Remove near-zero-area spurs only if they form a hairpin on a large
    # coast. Preserve other narrow bays and steep headlands.
    spike = (turn<-.99996)&(poly.area>1500.)&~backtrack&(q[:,1]<0.)
    keep = ~(np.roll(backtrack,1)|spike)
    if not keep.all() and keep.sum()>=4:
        trial = g.Polygon(q[keep],poly.interiors)
        if trial.is_valid and abs(trial.area-poly.area)<.024*poly.area: return trial
    return poly


def round_coast(poly, water=None, ease=True):
    """Fit tangent arcs at angular corners, keeping frame edges, straits,
    river mouths and the playable frontier tied to the same chart."""
    q = np.asarray(poly.exterior.coords)[:-1]
    incoming,outgoing = q-np.roll(q,1,axis=0),np.roll(q,-1,axis=0)-q
    la,lb = np.linalg.norm(incoming,axis=1),np.linalg.norm(outgoing,axis=1)
    u = incoming/np.maximum(la[:,None],1e-10)
    v = outgoing/np.maximum(lb[:,None],1e-10)
    turn = np.arctan2(u[:,0]*v[:,1]-u[:,1]*v[:,0],(u*v).sum(axis=1))
    angle = np.abs(turn)
    x,y = q.T
    valid = (x > -7599.99)&(y > -5579.99)&(x < 13999.99)&(y < 20019.99)
    water_edge = np.zeros(len(q),bool)
    if poly.bounds[0]<=-7599.9 and poly.bounds[1]<0:
        sea = western_coast(q)
        valid &= sea & np.roll(sea,1)
    if water is not None and 1200.<poly.area<3e6:
        hits,_ = water.query(g.linestrings(np.stack([q,q+outgoing],axis=1)),
                             predicate='dwithin',distance=2.8)
        water_edge[hits] = True
    mouth = water_edge | np.roll(water_edge,1)
    # Ease closely-spaced survey teeth before laying down tangent arcs.
    # Work in distances along each ring, not raw vertex counts. Avoid
    # touching frame cuts and the original river mouth geometry.
    arc = np.r_[0.,np.cumsum(lb)]
    loop = np.vstack((q,q[0]))
    def position(delta):
        t = (arc[:-1]+delta)%arc[-1]
        return np.column_stack([np.interp(t,arc,loop[:,k]) for k in (0,1)])
    span = min(1.05,poly.area/poly.length*.32)
    weight = smooth((angle-.43)/1.16)*.51*(1.-smooth((angle-2.27)/.78))
    weight *= valid & ~mouth
    weight *= ~np.roll(mouth,-1) & ~np.roll(mouth,1)
    shift = weight[:,None]*((position(-span)+position(span))*.5-q) if ease else np.zeros_like(q)
    cap = (lb<.44)&(la>.55)&(np.roll(lb,-1)>.55)&(turn*np.roll(turn,-1)>0)
    cap &= np.abs(turn+np.roll(turn,-1))>2.65
    cap &= valid & np.roll(valid,-1) & ~mouth & ~np.roll(mouth,-1)
    # Keep a readable, round cap on long narrow spits at full zoom.
    gauge = min(.48,1.88*poly.area/poly.length)
    extension = v*np.maximum(0.,(gauge-lb)*.5)[:,None]
    shift[cap] = -extension[cap]
    shift[np.roll(cap,1)] = np.roll(extension,1,axis=0)[np.roll(cap,1)]
    q = q+shift
    incoming,outgoing = q-np.roll(q,1,axis=0),np.roll(q,-1,axis=0)-q
    la,lb = np.linalg.norm(incoming,axis=1),np.linalg.norm(outgoing,axis=1)
    u = incoming/np.maximum(la[:,None],1e-10)
    v = outgoing/np.maximum(lb[:,None],1e-10)
    turn = np.arctan2(u[:,0]*v[:,1]-u[:,1]*v[:,0],(u*v).sum(axis=1))
    angle = np.abs(turn)
    # A single long triangular tip can be narrower than a pixel.
    # Split its apex into two shoulders, leaving the same centreline.
    needles = (angle>2.91)&(np.minimum(la,lb)>3.)&valid&~mouth
    if needles.any() and ease and poly.area<2.e5:
        replacement = []
        for j in range(len(q)):
            if not needles[j]:
                replacement.append(q[j])
                continue
            axis = u[j]-v[j]
            axis /= np.linalg.norm(axis)
            side = np.array([-axis[1],axis[0]])*np.sign(turn[j])
            reach = min(3.,.4*min(la[j],lb[j]))
            replacement.extend([q[j]-u[j]*reach-side*.12,q[j]-side*.24,
                                q[j]+side*.24,q[j]+v[j]*reach+side*.12])
        shape = g.Polygon(replacement,poly.interiors)
        if shape.is_valid and abs(shape.area-poly.area)<.026*poly.area:
            curved = round_coast(shape,water,False)
            if abs(curved.area-poly.area)<.035*poly.area: return curved
    # A shorter trim rather than reverting a whole small island to sharp
    # polygons keeps coves recognizable. Limit deviation even on hairpins.
    width = np.minimum(np.minimum(la,lb)*.449,3.8)
    width = np.minimum(width,(1.24-np.linalg.norm(shift,axis=1))/np.maximum(.05,np.tan(angle*.25)))
    use = valid & (width>.056) & (angle>.29)
    old_width = np.minimum(np.minimum(la,lb)*.34,2.4)
    legacy = mouth & valid & (old_width>.19) & (np.sin(angle*.5)**2>.047)
    use = (use & ~mouth) | legacy
    width = np.where(mouth,old_width,width)*use
    radius = np.abs(width/np.where(use,np.tan(.5*turn),1.))
    # A microscopic radius at a needle tip should stay above float32 noise.
    use &= (radius>.007)|legacy
    width *= use
    count = np.where(use,np.clip(np.ceil(angle/.335),2,9),0).astype(int)
    count[legacy] = 3
    normal = u[:,::-1]*(-1.,1.)
    def fit(strength,erosion):
        size = np.where(legacy,1.,strength)*width
        start = q-u*size[:,None]
        stop = q+v*size[:,None]
        link = np.roll(start,-1,axis=0)-stop
        length = np.linalg.norm(link,axis=1)
        # Long surveyed strides, especially in the high latitudes, get
        # low-amplitude erosion anchored to world space. Keep end tangents.
        exposed = (valid | np.roll(valid,-1)) & ~water_edge
        steps = np.where(exposed & (length>6.4),np.ceil(length/3.6),1).astype(int)
        jumps = steps+count
        a = np.repeat(np.arange(len(jumps)),jumps)
        offset = np.arange(len(a))+(jumps-jumps.cumsum())[a]
        points = start[a].copy()
        corner = (offset>0)&(offset<=count[a])
        i = a[corner]
        f = offset[corner]/count[i]
        rad = size[i]/np.tan(.5*turn[i])
        rot = turn[i]*f
        points[corner] += (u[i]*(np.sin(rot)*rad)[:,None]+normal[i]*((1.-np.cos(rot))*rad)[:,None])
        keep = legacy[i]
        if keep.any():
            j = i[keep]
            t = f[keep,None]
            points[np.flatnonzero(corner)[keep]] = q[j]+size[j,None]*((t*t)*v[j]-((1.-t)**2)*u[j])
        segment = offset>count[a]
        i = a[segment]
        if len(i):
            t = (offset[segment]-count[i])/steps[i]
            p = stop[i]+link[i]*t[:,None]
            x,y = p.T
            jitter = .72*noise(x/16.,y/15.)+.38*noise(x/7.,y/7.)+.135*noise(y/3.8,x/4.)
            envelope = np.minimum(1.,np.minimum(t,1.-t)*length[i]/5.)
            offset_amt = erosion*strength*np.minimum(.94,length[i]*.026)*smooth(envelope)*jitter
            points[segment] = p+v[i,::-1]*(-1.,1.)*offset_amt[:,None]
        return g.Polygon(points,poly.interiors)
    for strength in [1.,.72,.5,.32,.16]:
        for erosion in [1.,.18,0.]:
            trial = fit(strength,erosion)
            if trial.is_valid and abs(trial.area-poly.area)<.035*poly.area:
                return trial
    return round_coast(poly,water,False) if ease else poly


def round_spit_caps(poly, water):
    """Retain the course of a narrow sandbar but roll its last few pixels
    into a rounded end. A point finer than a pixel flickers during a pan."""
    q = np.asarray(poly.exterior.coords)[:-1]
    loop = np.vstack((q,q[0]))
    arc = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(loop,axis=0),axis=1))]
    total = arc[-1]
    def at(t):
        return np.stack([np.interp(t%total,arc,loop[:,k]) for k in (0,1)],axis=-1)
    def unit(v):
        return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)
    def score(step):
        return (unit(at(arc[:-1]-step)-q)*unit(at(arc[:-1]+step)-q)).sum(axis=1)
    tip = score(.25)
    spikes = (tip>.862)&(score(1.)>.865)
    if not spikes.any() or total<7.: return poly
    if poly.bounds[0]<=-7599.9 and poly.bounds[1]<0:
        sea = western_coast(q)
        spikes &= sea & np.roll(sea,1)
    if not spikes.any():return poly
    change = {}
    keep = np.ones(len(q),bool)
    ids = np.flatnonzero(spikes)
    for i in ids[np.argsort(-tip[ids])]:
        if not keep[i]:continue
        point = q[i]
        if (point[0]<-7594 or point[0]>13994 or point[1]<-5574 or point[1]>20014):continue
        if len(water.query(g.Point(point),predicate='dwithin',distance=4.)):continue
        t = arc[i]
        base = 1.65 if poly.area>10. else .71
        offsets = (arc[:-1]-t+total*.5)%total-total*.5
        near = np.abs(offsets)<base
        if not keep[near].all():continue
        a,b = at(t-base),at(t+base)
        axis = unit((a+b)*.5-point)
        side = axis[::-1]*(-1.,1.)
        if (a-b)@side<0: side = -side
        radius = min(.182,.078+poly.area*.002)
        phi = np.linspace(0.,np.pi,10)[:,None]
        cap = point + radius*(1.-np.sin(phi))*axis+radius*np.cos(phi)*side
        # A low, windward shoulder varies the width of the shoal.
        left = (a+cap[0])*.5 + side*radius*.135
        right = (b+cap[-1])*.5 - side*radius*.29
        keys = np.linspace(-base,base,len(cap)+4)+t
        change[i] = (keys,np.vstack((a,left,cap,right,b)))
        keep[near] = False
    if not change: return poly
    points = np.vstack([q[keep]]+[p for _,p in change.values()])
    order = np.concatenate([arc[:-1][keep]]+[t for t,_ in change.values()])%total
    trial = g.Polygon(points[np.argsort(order)],poly.interiors)
    if trial.is_valid and abs(trial.area-poly.area)<.035*poly.area:return trial
    return poly


def smooth_and_pack(polys, raw):
    from bake_island_hydro import water_mask
    water = g.STRtree(g.get_parts(water_mask()))
    rounded = []
    for p in polys:
        cleaned = shape_spits(p,water)
        curved = round_coast(cleaned,water)
        if abs(curved.area-p.area)>.035*p.area:
            curved = round_coast(p,water)
        rolled = round_spit_caps(curved,water)
        rounded.append(rolled if abs(rolled.area-p.area)<.035*p.area else curved)
    for i, j in g.STRtree(rounded).query(rounded,predicate='intersects').T:
        if i!=j:
            rounded[i],rounded[j] = polys[i],polys[j]
    # Also retain the far western/northern masks which do not get artwork.
    old = [g.Polygon(r) for r in json.loads(raw[0])['rings']]
    outside = [p for p in old if inland_mask(p)]
    all_land = g.MultiPolygon(rounded+outside)
    # Triangulate at the same precision as the eventual CanvasItem.
    # Otherwise fine necks can invert on export to float32.
    all_land = g.remove_repeated_points(g.transform(all_land,lambda p:p.astype('<f4').astype(float)))
    assert all_land.is_valid, g.is_valid_reason(all_land)
    tris = g.constrained_delaunay_triangles(all_land)
    assert abs(all_land.area-tris.area)<.003
    vertices = g.get_coordinates(tris).reshape(-1,4,2)[:,:3].astype('<f4')
    # Each batch has its own bounds for automatic CanvasItem culling.
    centre = np.floor(vertices.mean(axis=1)/1792).astype(int)
    tile = centre[:,0]+centre[:,1]*100
    order = np.argsort(tile,kind='stable')
    vertices = vertices[order]
    spans = np.diff(np.r_[0,np.flatnonzero(np.diff(tile[order]))+1,len(tile)])*3
    rings = [np.asarray(p.exterior.coords,dtype='<f4')[:-1] for p in all_land.geoms]
    # Serialize the picking grid once, avoiding half a million temporary
    # Godot Arrays and JSON Variants on the critical campaign startup path.
    low = np.floor(vertices.min(axis=1)/CELL).astype(int)
    high = np.floor(vertices.max(axis=1)/CELL).astype(int)
    span = high-low+1
    n = span[:,0]*span[:,1]
    tri = np.repeat(np.arange(len(n)),n)
    offset = np.arange(len(tri)) - np.repeat(n.cumsum()-n,n)
    cell = low[tri] + np.column_stack([offset%span[tri,0],offset//span[tri,0]])
    order = np.argsort(cell[:,0]+cell[:,1]*1000,kind='stable')
    head = np.r_[True,np.any(cell[order][1:]!=cell[order][:-1],axis=1)]
    breaks = np.flatnonzero(head)
    grid = np.column_stack([cell[order[head]],breaks,np.diff(np.r_[breaks,len(order)])]).astype('<i4')
    folder = REG/'bluewater'
    blob = b''.join([spans.astype("<i4").tobytes(), vertices.tobytes(), np.asarray(list(map(len,rings)),dtype='<i4').tobytes(),
                     np.vstack(rings).tobytes(),grid.tobytes(),(tri[order]*3+2).astype('<i4').tobytes()])
    info = struct.pack('<4s7I',b'ISG2',len(vertices)*3,len(rings),sum(map(len,rings)),len(grid),len(tri),CELL,len(spans))
    digest = b''.join(hashlib.sha256((REG/r/'unknown_lands.json').read_bytes()).digest()
                      for r in ('frontier','bluewater'))
    (folder/'island_silhouette.bin').write_bytes(info+digest+zlib.compress(blob,4))
    print('Land envelope',len(rounded),len(vertices),'triangles',len(grid),'pick cells',flush=True)
    return rounded

def edges(polys):
    """Match every vertex of the true ocean boundary, including the date line."""
    result = []
    for p in polys:
        q = np.asarray(g.orient_polygons(p).exterior.coords)[:-1]
        a = np.roll(q, -1, axis=0)
        valid = np.ones(len(q), bool)
        for k,pos in ((0,-7600),(0,14000),(1,-5580),(1,20020)):
            valid &= (q[:,k]!=pos)|(a[:,k]!=pos)
        if p.bounds[0]<=-7599.9 and p.bounds[1]<0:
            valid &= western_coast(q)
        d = a-q
        # Bisectors keep endpoints shared. Limit the offset at coves and
        # headlands to prevent long wedges or triangles across a narrow inlet.
        ds = np.linalg.norm(d,axis=1)
        n = d[:,[1,0]] * (1.,-1.) / np.maximum(ds[:,None],1e-8)
        m = n+np.roll(n,1,axis=0)
        scale = np.linalg.norm(m,axis=1)
        width = np.clip(np.minimum(ds,np.roll(ds,1))*.72,1.08,4.1)
        m *= (width/np.maximum(scale,.25))[:,None]
        # No imaginary swell normal from the frame or an inland border.
        end = ~valid & np.roll(valid,1)
        start = valid & ~np.roll(valid,1)
        m[end] = np.roll(n,1,axis=0)[end]*width[end,None]
        m[start] = n[start]*width[start,None]
        # Bound both diagonals in coves. Even a very short inside arc can
        # invert the outer rail and draw the transparent strip twice.
        def cross(x,y):
            return x[:,0]*y[:,1] - x[:,1]*y[:,0]
        other = np.roll(m,-1,axis=0)
        bend = cross(other,m)
        tight = valid & (bend>1e-10)
        before,after = np.ones_like(ds),np.ones_like(ds)
        before[tight] = -.86*cross(d,other)[tight]/bend[tight]
        after[tight] = -.86*cross(d,m)[tight]/bend[tight]
        m *= np.clip(np.minimum(before,np.roll(after,1)),0.,1.)[:,None]
        result.append(np.column_stack([q,a,q+m,np.roll(q+m,-1,axis=0)])[valid & (ds>.00001)])
    return np.vstack(result)


def short_strips(segments):
    """Split both rails together so a 48-unit streaming apron covers each strip."""
    rails = segments.reshape(-1,2,2,2)
    span = rails[:,:,1] - rails[:,:,0]
    count = np.maximum(1,np.ceil(np.linalg.norm(span,axis=2).max(axis=1)/32.).astype(int))
    split = np.repeat(np.arange(len(count)),count)
    index = np.arange(len(split)) + (count-count.cumsum())[split]
    frac = (index[:,None] + np.array([0.,1.]))/count[split,None]
    return (rails[split,:,:1] + span[split,:,None]*frac[:,None,:,None]).reshape(-1,8)


def surf_mesh(strips):
    """Choose the stable diagonal after float32 export. Keep the two
    endpoints of adjoining strips identical when a tiny cove pinches."""
    a,b,c,d = strips.reshape(-1,4,2).astype('<f4').astype(float).transpose(1,0,2)
    def signed(u,v):
        return u[:,0]*v[:,1]-u[:,1]*v[:,0]
    def key(x):
        return np.array(x,order='C',dtype='<f4').view('<i8').reshape(-1)
    for _ in range(6):
        flip = (signed(b-a,d-a)>=0) | (signed(d-a,c-a)>=0)
        both = flip & ((signed(b-a,c-a)>=0) | (signed(d-b,c-b)>=0))
        if not both.any(): break
        affected = np.r_[key(a[both]),key(b[both])]
        for base,tip in [(a,c),(b,d)]:
            hit = np.isin(key(base),affected)
            tip[hit] = (.5*(tip[hit]+base[hit])).astype('<f4')
    else:
        raise ValueError("Degenerate surf strip")
    tri = np.stack([a,b,d,a,d,c],axis=1)
    tri[flip] = np.stack([a[flip],b[flip],c[flip],b[flip],d[flip],c[flip]],axis=1)
    return tri.reshape(-1,12)


def instances(polys):
    """Clusters of woodland interspersed with palms, headlands and scree."""
    from bake_island_hydro import water_mask
    reserved = water_mask()
    banks = g.STRtree(g.get_parts(reserved))
    water = reserved.buffer(.86)
    g.prepare(water)
    sample = load_sampler()
    # Match the exact single-precision positions consumed by the renderer.
    land = g.MultiPolygon([g.Polygon(np.asarray(p.exterior.coords,dtype='<f4')) for p in polys])
    g.prepare(land)
    # Include the chart frame and political frontiers in the clearance test.
    boundary = [np.asarray(p.exterior.coords) for p in land.geoms]
    segments = np.vstack([np.stack([b[:-1],b[1:]],axis=1) for b in boundary])
    coast = g.STRtree(g.linestrings(segments))
    records = []
    # Thin the candidate grid with the terrain before placing individual clumps.
    for y0 in range(-2790,15500,432):
        xp,yp = np.meshgrid(np.arange(-7595,13996,5.),np.arange(y0,y0+432,4.5))
        x = xp.ravel()+RNG.uniform(-2.5,2.5,xp.size)
        y = yp.ravel()+RNG.uniform(-2.25,2.25,yp.size)
        d,h,b,v = sample(x,y)
        fold = noise(x/16.,y/15.) + .42*noise(y/6.,x/8.)
        ok = (d>-.3)&(v>.81)&((b+.29*fold>.44)|(d<6)|(h>.58))
        x,y = x[ok], y[ok]
        if not len(x):continue
        n = RNG.integers(3,10,len(x))
        count = n.sum()
        x = np.repeat(x,n)+RNG.normal(0,1.32,count)
        y = np.repeat(y,n)+RNG.normal(0,1.32,count)
        d,h,b,v = sample(x,y)
        lat = np.abs(45.8-y*16.1/2400)
        warm = (lat<26.) & (h<.40)
        r = RNG.random(count)
        size = np.clip(RNG.normal(.57,.158,count),.24,.89)
        palm = warm & (d<13.) & (r<(.66-.036*d))
        rock = (~palm)&((h>.67)|((d<3.6)&(r>.38))|(lat>58.)|((h>.53)&(b<.31)))
        conifer = (lat+29*h>44.) | (h>.59)
        species = np.where(rock,3,np.where(palm,2,conifer.astype(int)))
        size *= np.where(rock,.67,np.where(palm,1.36,1.))
        # Never spawn vegetation in the submerged part of a low-resolution
        # distance sample. Respect the taper into the continental veil.
        ok = (d>size+.29)&(v>.87)&(rock|palm|((b>.315)&(lat<60.)))
        ok &= g.contains_xy(land,x,y) & ~g.intersects_xy(water,x,y)
        for lon,lat,radius in [(204.39,19.475,6.6),(204.42,19.82,7.),(204.13,19.69,5.),
                               (204.71,19.42,6.5),(203.75,20.71,7.)]:
            u,v = (lon-128.5)*3000/17.8,(45.8-lat)*2400/16.1
            if abs(y0-v)<550:ok &= (x-u)**2+(y-v)**2>radius**2
        if not ok.any(): continue
        x,y,h,b,size,species = (a[ok] for a in (x,y,h,b,size,species))
        phase = RNG.integers(0,128,len(x)) / 128.
        # Constant affine matrices. Scale and orientation are resolved in
        # the vertex shader so rotations do not inflate the stored buffer.
        row = np.zeros((len(x),12),'<f4')
        row[:,[0,5]]=1.
        row[:,3]=np.round(x*64.)/64.
        row[:,7]=np.round(y*64.)/64.
        row[:,8]=np.round(size*32.)/32.
        row[:,9]=species
        row[:,10]=phase
        row[:,11]=np.round(b*16.)/16.
        # Quantization can move a crown very slightly across a narrow inlet.
        px,py = row[:,3],row[:,7]
        keep = g.contains_xy(land,px,py) & ~g.intersects_xy(water,px,py)
        # The largest palms can exceed the fixed bank gutter. Leave room
        # for the complete radius and the wind displacement at the tips.
        near = np.flatnonzero(keep & (row[:,8]*1.055>.85))
        blocked,_ = banks.query(g.points(px[near],py[near]),predicate='dwithin',
                                distance=row[near,8]*1.055)
        keep[near[blocked]] = False
        shore = np.flatnonzero(keep)
        blocked,_ = coast.query(g.points(px[shore],py[shore]),predicate='dwithin',
                                distance=row[shore,8]*1.055)
        keep[shore[blocked]]=False
        records.append(row[keep])
    data = np.vstack(records)
    # Keep one instance per quantized anchor, even between sampling bands.
    keys = (data[:,3]*64).astype(np.int64) + (data[:,7]*64).astype(np.int64)*2097152
    data = data[np.sort(np.unique(keys,return_index=True)[1])]
    print('Island objects',len(data),'by kind',np.bincount(data[:,9].astype(int)),flush=True)
    # Rocks lie on the soil below the canopy. For trees keep south-facing
    # foreground boughs in front, with a stable order across rebuilds.
    return data[np.lexsort((data[:,7],data[:,9]!=3))]


def chunks(array,cols):
    xy = np.floor(array[:,cols]/CELL).astype(int)
    key = xy[:,0] + xy[:,1] * 1000
    idx = np.argsort(key,kind='stable')
    data = array[idx]
    breaks = np.r_[0,np.flatnonzero(np.diff(key[idx]))+1,len(data)]
    for a,b in zip(breaks[:-1],breaks[1:]):
        x,y=xy[idx[a]]
        yield x,y,data[a:b]


def bake():
    raw = [(REG/r/'unknown_lands.json').read_text(encoding='utf-8-sig').strip()
           for r in ('frontier','bluewater')]
    polys = smooth_and_pack(polygons(raw),raw)
    strips = surf_mesh(short_strips(edges(polys)))
    print('Shore segments',len(strips),flush=True)
    points = instances(polys)
    payload = bytearray()
    headers = bytearray()
    for layer,group in enumerate([chunks(points,[3,7]),chunks(strips,[0,1])]):
        for x,y,rows in group:
            if layer == 0:
                blob = rows.tobytes()
            else:
                # The last vertex coordinate is distance from land (0..1).
                pts = rows.reshape(-1,6,2)
                uv = np.zeros_like(pts)
                uv[:,[2,4,5],0]=1.
                blob = np.vstack([pts.reshape(-1,2),uv.reshape(-1,2)]).astype('<f4').tobytes()
            page = zlib.compress(blob,4)
            headers.extend(struct.pack('<6i',x,y,layer,len(payload),len(page),len(blob)))
            payload.extend(page)
    file_header = struct.pack('<4s2I',b'PAL1',CELL,len(headers)//24)
    FILE.write_bytes(file_header+hashlib.sha256(OUTPUT.read_bytes()).digest()+headers+payload)
    print('Shore pack',len(headers)//24,'pages',FILE.stat().st_size,'bytes')


if __name__ == '__main__':
    bake()
