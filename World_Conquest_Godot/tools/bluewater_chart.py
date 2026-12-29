"""Add the ocean chart to an unmodified v295 setup. Offline only.
Usage: python tools/bluewater_chart.py --base PATH_TO_V295 --countries ne_10m_admin_0_countries.zip
Requires Shapely 2.1, NumPy and pyshp. No GIS dependency is shipped to the player.
"""
from pathlib import Path
import argparse, copy, hashlib, json, zlib
from collections import defaultdict
import numpy as np
import shapely as g
import shapefile
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
REG = Path('data/regions')
PACK = REG/'bluewater'
CAMPAIGN = Path('data/scenarios/japan_1400/campaign_frontier.json')
RECT = [-7600,-5580,21600,25600]
OLD = g.box(-7600,-5580,10900,6410)
FRAME = g.box(-7600,-5580,14000,20020)
EXPANSION = FRAME.difference(OLD)
SCALE = np.array([3000/17.8,-2400/16.1])
CENTRE = np.array([128.5,45.8])
def project(p): return (np.asarray(p)-CENTRE)*SCALE
def unproject(p): return np.asarray(p)/SCALE+CENTRE
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p): return json.loads(p.read_bytes())
def encode(d): return json.dumps(d,ensure_ascii=False,separators=(',',':')).encode('utf-8')
def save(p, data):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(encode(data)+b'\r\n')

def polygons(geom, cutoff=0):
    return [p for p in g.get_parts(geom) if p.geom_type=='Polygon' and p.area>cutoff]

def rings(geom):
    return [g.get_coordinates(p.exterior).round(4).tolist()[:-1] for p in polygons(geom)]

def triangles(geom):
    t=g.constrained_delaunay_triangles(geom)
    assert abs(t.area-geom.area)<0.02
    return g.get_coordinates(t).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist()

def survey(archive):
    # Clip each side of the antimeridian before projecting, including the
    # Antarctic mainland (a single polygon which spans both hemispheres).
    pieces=[]
    left,bottom=unproject([-7600,20020])
    right,top=unproject([14000,-5580])
    cuts=[(g.box(left,bottom,180,top),0),(g.box(-180,bottom,right-360,top),360)]
    with shapefile.Reader(str(archive)) as source:
        for record in source.iterShapes():
            feature=shape(record.__geo_interface__)
            for mask,wrap in cuts:
                if not g.intersects(g.envelope(feature),mask):continue
                if not feature.is_valid:feature=g.make_valid(feature)
                for land in polygons(feature):
                    if not g.intersects(g.envelope(land),mask):continue
                    for part in polygons(land.intersection(mask)):
                        piece=g.transform(g.Polygon(part.exterior),lambda x:project(x+[wrap,0]))
                        if piece.area>1 and piece.intersects(EXPANSION):
                            pieces.append(piece)
    land=g.union_all(pieces,grid_size=.0001).intersection(EXPANSION)
    # Mainland and archipelagos get different tolerances. Retain the small
    # atolls, but do not spend a draw call or a simulation actor per island.
    coast=[]
    for p in polygons(land,1.3):
        q=g.Polygon(p.exterior)
        tol=.84 if q.area>100000 else .45 if q.area>400 else .20
        # Lock frame endpoints. A generic simplifier would trim the end of
        # Borneo's long straight cut and open a slit at the survey seam.
        if q.bounds[1]==6410 or q.bounds[0]==10900:
            pts=g.get_coordinates(q.exterior)[:-1]
            fixed=np.where((pts[:,1]==6410)|(pts[:,0]==10900))[0]
            paths=[]
            for a,b in zip(fixed,np.roll(fixed,-1)):
                part=pts[a:b+1] if a<b else np.vstack([pts[a:],pts[:b+1]])
                paths.append(g.get_coordinates(g.LineString(part).simplify(tol))[:-1])
            if paths and sum(map(len,paths))>=3:
                reduced=g.Polygon(np.vstack(paths))
                if reduced.is_valid:q=reduced
            coast.append(q)
        else:coast.append(q.simplify(tol))
    merged=g.set_precision(g.union_all(coast,grid_size=.0001),.0001)
    return g.union_all([g.Polygon(p.exterior) for p in polygons(merged,1.3)],grid_size=.0001)

def old_seas(base):
    f=base/REG/'seaways/water_geometry.json.z'
    return {i:g.from_wkb(w) for i,w in json.loads(zlib.decompress(f.read_bytes())).items()}

def join_coast(land,water):
    # Reuse the exact coastal endpoints where the previous survey ended.
    old=g.union_all([water['JPN-008068'],water['JPN-008069']])
    for edge,axis,fixed in ((g.LineString([(-7600,6410),(10900,6410)]),0,6410),
                            (g.LineString([(10900,-5580),(10900,6410)]),1,10900)):
        shore=edge.difference(old)
        actual=land.intersection(edge)
        def ends(parts):
            return sorted(x for p in g.get_parts(g.line_merge(parts)) if p.length>.0001
                          for x in (p.bounds[axis],p.bounds[axis+2]))
        targets,arriving=ends(shore),ends(actual)
        # One small inlet was omitted on the previous scale. Pull the
        # unmatched tip just inside the chart instead of drawing a flat cut.
        extras=[v for v in arriving if min(abs(t-v) for t in targets)>1.]
        if extras:
            def ease(xy):
                s=xy.copy()
                for b in extras:
                    idx=(abs(xy[:,1-axis]-fixed)<.00001)&(abs(xy[:,axis]-b)<.00001)
                    s[idx,1-axis]=fixed+.6
                return s
            land=g.set_precision(g.transform(land,ease),.0001)
            arriving=ends(land.intersection(edge))
        print("join",fixed,targets,arriving,flush=True)
        assert len(targets)==len(arriving)
        assert max(abs(a-b) for a,b in zip(targets,arriving))<6
        def match(xy):
            s=xy.copy()
            for a,b in zip(targets,arriving):
                idx=(abs(xy[:,1-axis]-fixed)<.00001)&(abs(xy[:,axis]-b)<.00001)
                s[idx,axis]=a
            return s
        land=g.set_precision(g.transform(land,match),.0001)
        assert land.is_valid
        assert shore.symmetric_difference(land.intersection(edge)).length<.002
    # Round protruding corners without shifting the registered frame or
    # closing narrow channels. Reject self intersections and area outliers.
    smooth=[]
    for p in polygons(land):
        xy=g.get_coordinates(p.exterior)[:-1]
        a=np.roll(xy,1,axis=0)-xy
        b=np.roll(xy,-1,axis=0)-xy
        na=np.linalg.norm(a,axis=1)
        nb=np.linalg.norm(b,axis=1)
        dist=np.minimum(1.7,.255*np.minimum(na,nb))
        hold=(np.isin(xy[:,0],[-7600,10900,14000])|np.isin(xy[:,1],[-5580,6410,20020]))
        bend=(a*b).sum(axis=1)/np.maximum(na*nb,.000001)
        use=(~hold)&(dist>.33)&(bend>-.978)
        if not np.any(use):
            smooth.append(p)
            continue
        v=np.stack([xy+a*(dist/na)[:,None],xy+b*(dist/nb)[:,None]],axis=1)
        v[~use,0]=xy[~use]
        q=g.Polygon(v[np.stack([np.ones(len(use),dtype=bool),use],axis=1)])
        smooth.append(q if q.is_valid and abs(q.area-p.area)<p.area*.018 else p)
    result=g.union_all(smooth,grid_size=.0001)
    assert result.is_valid and len(polygons(result))==len(smooth)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',required=True,type=Path)
    parser.add_argument('--countries',type=Path)
    parser.add_argument('--coast-only',action='store_true')
    args=parser.parse_args()
    base=args.base.resolve()
    campaign=load(base/CAMPAIGN)
    assert campaign['world_rect']==[-7600,-5580,18500,11990]
    water=old_seas(base)
    if args.countries:
        land=join_coast(survey(args.countries),water)
        assert abs(land.intersection(OLD).area)<.0001
        print("Land",len(polygons(land)),g.get_num_coordinates(land),land.area)
        save(ROOT/PACK/'unknown_lands.json',dict(schema=1,bounds=RECT,rings=rings(land),
            triangles=triangles(land),source_sha256=digest(args.countries)))
    else:
        land=g.union_all([g.Polygon(r) for r in load(ROOT/PACK/'unknown_lands.json')['rings']],grid_size=.0001)
    if args.coast_only:return
    publish(base,campaign,land,water)


OUTER='JPN-008069'
# Basin anchors in geographical longitude (continued through 180) and latitude.
# A common smooth distortion gives both sides of each chart line identical nodes.
PILOTS=[
 ('Bay of Bengal',[
  ('Bengal Fan',86,14),('Ganges Delta Roads',89,20),('Arakan Coast',92,18),
  ('Coco Channel',92,14),('Great Channel',93,6),('Eastern Indian Passage',87,6)]),
 ('Andaman Sea',[
  ('Gulf of Martaban',96.6,15.2),('Mergui Archipelago',97,11.8),('Ten Degree Channel',94,10),
  ('Nicobar Passage',96.5,7.2),('Malacca Strait',100,4)]),
 ('Indian Ocean',[
  ('Equatorial Countercurrent',88,0),('Nias Passage',96,1),('Mentawai Channel',99,-4),
  ('Sunda Approach',104,-7.8),('Christmas Island Passage',105,-12),('Cocos Basin',95,-13),
  ('Wharton Basin',87,-9),('Ninety East Ridge',89,-20),('Gascoyne Basin',107,-21),
  ('Exmouth Plateau',111,-19),('Perth Basin',108,-32),('Broken Ridge',95,-31),
  ('Western Australian Basin',87,-34),('Naturaliste Plateau',110,-38),
  ('Great Australian Bight',129,-35.5),('Spencer Gulf Approach',135,-36.4),
  ('Recherche Archipelago',122,-35.4),('Bass Strait',146,-39.4)]),
 ('Indonesian Seas',[
  ('Karimata Strait',107,-2),('Java Sea',112,-5.7),('Bali Sea',116,-7.6),
  ('Makassar Strait',118,0),('Celebes Sea',123,1.8),('Molucca Sea',126.5,.4),
  ('Halmahera Sea',129.5,-.4),('Flores Sea',121,-7),('Banda Sea',128,-5.1),
  ('Seram Sea',130.5,-2.8),('Savu Sea',122,-10),('Lombok Approach',115,-13),
  ('Timor Sea',126.6,-12),('Arafura Sea',136,-9),('Torres Strait',142,-10.53),
  ('Gulf of Carpentaria',139,-15)]),
 ('Pacific Ocean',[
  ('Western Caroline Basin',136,3),('Yap Passage',139,6.6),
  ('Admiralty Passage',145,-.6),('Bismarck Sea',149,-4),('Solomon Sea',153,-8),
  ('Louisiade Passage',153,-12),('New Britain Passage',155,-4),('Eastern Caroline Basin',153,4),
  ('Pohnpei Passage',159,6.4),('Equatorial Pacific',165,0),('Marshall Passage',171,8),
  ('Gilbert Passage',175,.3),('Marcus Island Approach',160,23),('Wake Passage',168,18),
  ('Emperor Seamounts',173,41),('Western Subarctic Gyre',174,47),
  ('Shatsky Rise',168,33),('Central Pacific Basin',177,26),('North Pacific Current',185,41),
  ('Date Line Passage',181,13),('Phoenix Passage',190,-2),('Line Islands',201,2),
  ('Northern Equatorial Current',198,12),('East Pacific Gyre',208,9),
  ('Central Equatorial Current',186,5),('Eastern Equatorial Passage',209,-3),
  ('Samoan Passage',188,-14),('Tuvalu Reaches',179,-7),('Tokelau Passage',190,-7),
  ('Cook Islands',201,-19),('Society Islands',209,-17),('Austral Basin',206,-28),
  ('Tonga Trench',188,-22),('Kermadec Passage',184,-30),('Hikurangi Plateau',183,-40),
  ('Chatham Rise',186,-44),('South Pacific Gyre',196,-32),('Eastern Austral Passage',208,-39),
  ('Southeast Pacific',196,-44)]),
 ('North Pacific',[
  ('Eastern Aleutian Basin',199,50),('Kodiak Passage',209,54),
  ('Gulf of Alaska',210,59),('Alaska Current',205,47),('Northwest Seamount Chain',198,38),
  ('Eastern North Pacific',209,37),('Pacific Convergence',192,32)]),
 ('Bering Sea',[
  ('Unimak Pass',195,54.4),('Bristol Bay',198.7,57),('Eastern Bering Shelf',194,60),
  ('Alaskan North Slope',198,74),('Eastern Arctic Basin',207,80)]),
 ('Hawaiian Islands',[
  ('Midway Atoll',182,28.4),('Hawaiian Ridge',190,25.2),('Kauai Channel',200.8,21.6),
  ('Oahu Roads',202.1,21),('Alenuihaha Channel',203.8,20.5),('Hawaii Passage',205.6,19.5),
  ('Windward Islands',205,24),('Hawaiian Lee',199,18.3),('Eastern Hawaiian Basin',210,22)]),
 ('Coral Sea',[
  ('Great Barrier Reef',147,-17),('Queensland Plateau',151,-18),
  ('Chesterfield Plateau',159,-19),('Solomon Passage',162,-10),('Santa Cruz Islands',167,-11),
  ('Vanuatu Passage',168,-17),('New Caledonia Basin',164,-24),('Fiji Passage',178,-18)]),
 ('Tasman Sea',[
  ('East Australian Current',155,-28),('Lord Howe Rise',162,-32),('Norfolk Ridge',170,-30),
  ('Tasman Basin',157,-39),('Cook Strait Approach',172,-41),('South Tasman Rise',147,-46),
  ('Fiordland Approach',165,-46),('Auckland Islands',166,-51)]),
 ('Southern Ocean',[
  ('Southeast Indian Ridge',90,-44),('Amsterdam Passage',101,-44),('South Indian Basin',117,-45),
  ('South Australian Basin',132,-46),('Indian Polar Front',88,-55),('Kerguelen Plateau',98,-56),
  ('Australian Antarctic Basin',111,-55),('South Indian Drift',124,-54),('South Tasman Basin',138,-55),
  ('Macquarie Ridge',157,-55),('Campbell Plateau',174,-53),('Antipodes Passage',183,-51),
  ('South Pacific Current',196,-55),('Pacific Polar Front',208,-52),
  ('Davis Sea',91,-63),('Mawson Sea',105,-63),('Shackleton Ice Front',115,-64),
  ('Sabrina Coast',122,-63),('Porpoise Bay',130,-64),('Adelie Coast',140,-63),
  ('Dumont d Urville Sea',146,-64),('George V Coast',154,-65),('Balleny Islands',164,-64),
  ('Somov Sea',169,-68),('Pacific Antarctic Ridge',181,-63),('Amundsen Basin Approach',199,-63),
  ('Southern Ice Drift',209,-65)]),
 ('Ross Sea',[
  ('Cape Adare',173,-71),('Ross Gyre',184,-71),('Eastern Ross Shelf',198,-73),
  ('Ross Ice Front',181,-77),('McMurdo Approach',169,-76),('Edward VII Peninsula',203,-75)])]

def divide(land,water):
    # The detached Bay of Bengal belonged to the old catch-all ocean. Only
    # cut beyond the original fleet and coast belt, leaving every port intact.
    body=water[OUTER]
    bay=next(q for q in polygons(body) if q.contains(g.Point(project((90,15)))))
    # An irregular seam east of the nautical survey. Clip with a common line.
    seam=[(191,69),(190.7,62),(182,54),(166,47),(163,39),(169,34),
          (164,29),(154,26),(149,13),(141,11),(132,5.2),(126,4.0),(124,1)]
    cutline=g.LineString(project(seam))
    # Smooth the line while retaining the common endpoints.
    for _ in range(3):
        a=g.get_coordinates(cutline)
        cutline=g.LineString(np.vstack([a[:1],np.stack([.75*a[:-1]+.25*a[1:],.25*a[:-1]+.75*a[1:]],axis=1).reshape(-1,2),a[-1:]]))
    mask=g.Polygon([*cutline.coords,(14500,7000),(14500,-3250)])
    cut=g.union(bay,body.intersection(mask),grid_size=.0001)
    # Keep narrow legacy inlets with their parent rather than slicing them
    # at the survey line. Only the two large basins need new subdivisions.
    cut=g.union_all([part for part in polygons(cut) if part.area>500 or part.intersects(EXPANSION)],grid_size=.0001)
    remain=g.difference(body,cut,grid_size=.0001)
    assert remain.contains(g.Point(6464.2323,1657.6154))
    domain=g.union(g.difference(EXPANSION,land,grid_size=.0001),cut,grid_size=.0001)
    # Discard one-dimensional remnants of prior clipping.
    domain=g.MultiPolygon(polygons(domain))
    seeds={}
    for basin,locations in PILOTS:
        for name,lon,lat in locations:
            xy=g.Point(project((lon,lat)))
            if not domain.contains(xy) or domain.boundary.distance(xy)<.5:
                from shapely.ops import nearest_points
                xy=nearest_points(xy,domain.buffer(-2))[1]
                if xy.distance(g.Point(project((lon,lat))))>180:
                    raise ValueError(f'Off course: {name}')
            assert name not in seeds
            seeds[name]=(basin,xy)
    pts=g.MultiPoint([point for _,point in seeds.values()])
    vor=g.voronoi_polygons(pts,extend_to=FRAME,ordered=True)
    def warp(xy):
        x,y=xy.T
        return xy+np.column_stack([34*np.sin(y/237.2)+19*np.sin(y/121.3+x/359.),32*np.sin(x/318.1)+16*np.cos(y/417.+x/119.)])
    parts=[]
    for name,p in zip(seeds,vor.geoms):
        q=g.set_precision(g.transform(g.segmentize(p.intersection(FRAME.buffer(300)),60),warp),.0001)
        if q.is_empty:continue
        for bit in polygons(q.intersection(domain)):
            parts.append((name,bit))
    # Join disconnected pieces to the actual neighbouring zone with the
    # longest shared shore. No hopping across an island or a corner.
    spatial=g.STRtree([p for _,p in parts])
    assigned={}
    for i,(name,bit) in enumerate(parts):
        if bit.covers(seeds[name][1]): assigned[i]=name
    from heapq import heappush,heappop
    queue=[]
    def visit(i):
        p=parts[i][1]
        for j in spatial.query(p,predicate='intersects'):
            if j in assigned:continue
            width=p.intersection(parts[j][1]).length
            if width>.001:heappush(queue,(-width,i,int(j)))
    for i in assigned:visit(i)
    while queue:
        size,i,j=heappop(queue)
        if j in assigned:continue
        assigned[j]=assigned[i]
        visit(j)
    groups=defaultdict(list)
    for i,(name,p) in enumerate(parts):
        if i not in assigned:
            # A handful of coves share the same ocean just outside the
            # chart. Bind these edge slivers without creating a travel edge.
            assert p.intersects(FRAME.boundary) and p.area<500, (p.area,p.bounds)
            near=min(assigned,key=lambda j:p.distance(parts[j][1]))
            assigned[i]=assigned[near]
        groups[assigned[i]].append(p)
    water[OUTER]=g.MultiPolygon(polygons(remain))
    assert water[OUTER].is_valid
    new={}
    markers={}
    for i,(name,(basin,pivot)) in enumerate(seeds.items()):
        assert groups.get(name),name
        cell=g.union_all(groups[name],grid_size=.0001)
        assert cell.is_valid and cell.geom_type in ('Polygon','MultiPolygon'),(name,cell.geom_type)
        chosen=pivot if cell.contains(pivot) else cell.representative_point()
        k=f'JPN-{10000+i:06d}'
        markers[k]=(name,basin,chosen)
        new[k]=cell
    print('area',domain.area,'pieces',len(parts),'cells',len(new),'orphan area',round(domain.area-sum(q.area for q in new.values()),3),flush=True)
    return new,markers,domain


def adjacency(new,water):
    # Chart only genuine water frontiers. Clipped coastlines never become
    # a water-to-land bridge. No link is inferred from a single corner.
    all_shapes={**new,**water}
    bounds=g.STRtree(list(all_shapes.values()))
    ids=list(all_shapes)
    links=defaultdict(set)
    edges=[]
    for i,cell in new.items():
        for idx in sorted(bounds.query(cell)):
            j=ids[idx]
            if j in new and i>=j:continue
            if j not in new and all_shapes[j].bounds[2]<6500 and j!=OUTER:continue
            lines=g.intersection(cell.boundary,all_shapes[j].boundary,grid_size=.0001)
            if lines.length<1:continue
            links[i].add(j)
            links[j].add(i)
            for path in g.get_parts(lines):
                if path.geom_type!='LineString':continue
                q=g.get_coordinates(path).round(4).tolist()
                edges.extend([*a,*b,i,j] for a,b in zip(q,q[1:]) if a!=b)
    reached=set(water)
    todo=list(reached)
    while todo:
        here=todo.pop()
        for n in links[here]-reached:reached.add(n);todo.append(n)
    assert reached==set(all_shapes),sorted(set(new)-reached)
    return links,edges

def publish(base,campaign,land,water):
    import scenery_cache_manifest as cache
    from remap_fleet_zones import rebind
    assert ROOT!=base and campaign['province_setup_revision']==291
    assert len(campaign['provinces'])==8059
    new,seeds,domain=divide(land,water)
    links,edges=adjacency(new,water)
    union=g.union_all(list(new.values()),grid_size=.0001)
    assert abs(sum(p.area for p in new.values())-union.area)<.1
    assert domain.symmetric_difference(union).area<.25
    print('old links',[(i,len(links[i])) for i in water if links[i]],flush=True)
    old=campaign['provinces']
    labels={v['name'] for v in old.values() if v['water']}
    for k in water:
        old[k]['neighbors'].extend(sorted(links[k]))
    for k,p in new.items():
        name,basin,pivot=seeds[k]
        entry=copy.deepcopy(old['JPN-009657'])
        if name in labels:name+=' Offshore'
        assert name not in labels
        labels.add(name)
        entry.update(id=k,name=name,neighbors=sorted(links[k]),region_pack='bluewater',
                     x=round(pivot.x,4),y=round(pivot.y,4),latitude=round(unproject(pivot.coords[0])[1],6),
                     region='Pacific Ocean' if basin not in ('Bay of Bengal','Andaman Sea','Indian Ocean','Ross Sea','Southern Ocean') else
                         ('Indian Ocean' if basin in ('Bay of Bengal','Andaman Sea') else 'Southern Ocean' if basin=='Ross Sea' else basin),
                     sea_basin=basin)
        old[k]=entry
    # Rebuild just the one open ocean cell, keeping every original coast,
    # sea ID and fleet track. Original hulls and movement data stay intact.
    ocean=water[OUTER]
    legacy=load(base/REG/'seaways/geometry.json')
    legacy['polygons'][OUTER]=rings(ocean)
    legacy['triangles'][OUTER]=triangles(ocean)
    # Update the owner of the previous outer edges transferred to open
    # seas. Their original nodes and all land-facing edges are immutable.
    ledger=[]
    g.prepare(ocean)
    g.prepare(union)
    shoreline=ocean.boundary
    g.prepare(shoreline)
    for a,b,c,d,i,j in legacy['render_edges']:
        if OUTER in (i,j):
            if i==OUTER and not j:
                if a==c==10900 or b==d==6410:continue
                if not g.dwithin(shoreline,g.Point((a+c)*.5,(b+d)*.5),.001):continue
            if j and old[i]['water'] and old[j]['water']:
                mid=g.Point((a+c)*.5,(b+d)*.5)
                if not g.intersects_xy(ocean,mid.x,mid.y) and g.intersects_xy(union,mid.x,mid.y):continue
        ledger.append([a,b,c,d,i,j])
    legacy['render_edges']=ledger
    # Keep one WKB catalogue for future naval surveys and fleet rebinding.
    wkb=ROOT/REG/'seaways/water_geometry.json.z'
    wkb.write_bytes(zlib.compress(encode({i:g.to_wkb(p,hex=True) for i,p in {**water,**new}.items()}),6))
    legacy['water_geometry']['sha256']=digest(wkb)
    save(ROOT/REG/'seaways/geometry.json',legacy)
    geo=dict(schema=1,id='bluewater',polygons={k:rings(p) for k,p in new.items()},
        triangles={k:triangles(p) for k,p in new.items()},render_edges=edges)
    save(ROOT/PACK/'geometry.json',geo)
    campaign['ocean_expansion_version']=1
    campaign['region_modules'].append(dict(id='bluewater',label='Ocean passages',
        geometry='res://data/regions/bluewater/geometry.json'))
    packs={}
    for pack in campaign['region_modules']:
        sha=digest(ROOT/pack['geometry'].removeprefix('res://'))
        if pack['id'] not in ('seaways','bluewater'):assert pack['sha256']==sha
        packs[pack['id']]=pack['sha256']=sha
    campaign['world_rect']=RECT
    (ROOT/CAMPAIGN).write_bytes(json.dumps(campaign,ensure_ascii=True,separators=(',',':')).encode()+b'\r\n')
    index=Path('data/scenarios/index.json')
    index_data=load(base/index)
    next(s for s in index_data['scenarios'] if s['id']=='japan_1400')['locations']=len(old)
    save(ROOT/index,index_data)
    # The selector is a crop of the inhabited campaign. Do not squeeze its
    # effective resolution to include thousands of km of unselectable sea.
    atlas=Path('Assets/campaign_previews/japan_1400/index.json')
    preview=load(base/atlas)
    assert preview['map_sha256']==digest(base/CAMPAIGN)
    preview.update(map_sha256=digest(ROOT/CAMPAIGN),world_rect=[-7600,-5580,18500,11990])
    save(ROOT/atlas,preview)
    relative=REG/'visual_scenery.json'
    body=(base/relative).read_bytes()
    assert body.count(digest(base/CAMPAIGN).encode())==1
    (ROOT/relative).write_bytes(body.replace(digest(base/CAMPAIGN).encode(),digest(ROOT/CAMPAIGN).encode()))
    fleet=REG/'frontier/merchant_fleet.bin'
    (ROOT/fleet).write_bytes((base/fleet).read_bytes())
    print('shipping',rebind(ROOT/fleet,{**water,**new},{},packs),flush=True)
    cache.refresh(ROOT,('regional_scenery','overland_markets'))
    assert not cache.check(ROOT),cache.check(ROOT)
    print("Published",len(old),"locations",len(edges),"lines",sum(bool(v) for v in links.values()),"seas touched",flush=True)

if __name__=='__main__':main()
