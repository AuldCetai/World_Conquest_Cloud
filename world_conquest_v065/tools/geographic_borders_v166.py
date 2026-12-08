"""Offline geographic references and conservative two-province border edits."""
import json, sys, math, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.australia_testing import geometry_tools,parts,rings
P,box,U=geometry_tools()
from shapely.geometry import LineString,Point,shape
from shapely.ops import split,substring,linemerge


def project(m,lon,lat):
    if m=='japan_1400':return ((lon-128.5)*3000/17.8,(45.8-lat)*2400/16.1)
    x,y=(lon+180)*3000/360,(90-lat)*1620/180
    if m in('north_america','world_1400'):
        c=json.loads((ROOT/'data/regional_georeference.json').read_text(encoding='utf-8')).get(m,dict(x_scale=1,y_scale=1,x_offset=0,y_offset=0))
        return ((x-c['x_offset'])/c['x_scale'],(y-c['y_offset'])/c['y_scale'])
    return x,y


def references():
    """Read-only public GIS inputs; output a small reproducible moddable file."""
    import shapefile,csv
    source=ROOT.parent/'research_v166';features=[]
    reader=shapefile.Reader(str(source/'ne_10m_rivers_lake_centerlines.zip'))
    for sr in reader.iterShapeRecords():
        d=sr.record.as_dict()
        if d['featurecla']!='River' or not d['name'] or 'canal' in d['name'].lower():continue
        japan=129<sr.shape.bbox[0]<146 and 30<sr.shape.bbox[1]<46
        if d['scalerank']>6 and not japan:continue
        g=shape(sr.shape.__geo_interface__)
        for line in parts_lines(g):
            features.append(dict(name=d['name'],kind='river',coordinates=list(line.simplify(.012).coords)))
    reader=shapefile.Reader(str(source/'ne_10m_geography_regions_polys.zip'))
    wanted={'ALPS','PYRENEES','CARPATHIAN MOUNTAINS','HIMALAYAS','HINDU KUSH','CAUCASUS MTS.','ROCKY MOUNTAINS','ANDES'}
    mountains={sr.record.as_dict()['NAME']:shape(sr.shape.__geo_interface__) for sr in reader.iterShapeRecords() if sr.record.as_dict()['NAME'] in wanted}
    samples={name:{} for name in mountains}
    with (ROOT.parent/'research_v104/elevation.csv').open() as f:
        reader=csv.reader(f);next(reader);next(reader)
        for lat,lon,elevation in reader:
            lat,lon,elevation=map(float,(lat,lon,elevation));lon=lon if lon<=180 else lon-360
            if elevation<700:continue
            point=Point(lon,lat)
            for name,region in mountains.items():
                if region.contains(point):
                    key=lon;old=samples[name].get(key)
                    if old is None or elevation>old[0]:samples[name][key]=(elevation,lat)
    for name,values in samples.items():
        coords=[(lon,lat) for lon,(e,lat) in sorted(values.items())]
        # Coarse high-ground axis only: exclude jumps across separate massifs.
        run=[]
        for xy in coords:
            if run and math.dist(run[-1],xy)>2:
                if len(run)>2:features.append(dict(name=name,kind='coarse mountain axis',coordinates=run))
                run=[]
            run.append(xy)
        if len(run)>2:features.append(dict(name=name,kind='coarse mountain axis',coordinates=run))
    result=dict(schema=1,source='Natural Earth 1:10m rivers v5.0 and named physical regions; existing 0.5-degree elevation sample',source_url='https://www.naturalearthdata.com/downloads/10m-physical-vectors/',notes='River positions generalized; mountain axes inferred from high elevation samples within named ranges, NOT surveyed watersheds or historical political borders.',features=features)
    for name in ('ne_10m_rivers_lake_centerlines.zip','ne_10m_geography_regions_polys.zip'):
        result.setdefault('source_sha256',{})[name]=hashlib.sha256((source/name).read_bytes()).hexdigest()
    result['source_sha256']['existing_elevation_0.5_degree.csv']=hashlib.sha256((ROOT.parent/'research_v104/elevation.csv').read_bytes()).hexdigest()
    return result


def parts_lines(g):
    if g.geom_type=='LineString':return [g]
    return [line for part in getattr(g,'geoms',()) for line in parts_lines(part)]


def guide_section(guide,start,end):
    """Shortest directed arc, including a lake ring's closing-coordinate seam."""
    if not guide.is_ring:return substring(guide,start,end)
    length=guide.length
    def forward(a,b):
        if b>=a:return list(substring(guide,a,b).coords)
        return [*list(substring(guide,a,length).coords),*list(substring(guide,0,b).coords)[1:]]
    coords=forward(start,end) if (end-start)%length<=length/2 else list(reversed(forward(end,start)))
    return LineString(coords) if len(coords)>1 else Point(coords[0])


def replace_pair(a,b,shared,guide,centres,max_shift):
    """Split the unchanged union; shared endpoints keep third neighbours fixed."""
    coords=list(shared.coords);start,end=Point(coords[0]),Point(coords[-1])
    s,t=guide.project(start),guide.project(end)
    distance=min(abs(t-s),guide.length-abs(t-s)) if guide.is_ring else abs(t-s)
    if distance<shared.length*.65 or distance>shared.length*1.8:return None
    section=guide_section(guide,s,t)
    if section.geom_type!='LineString':return None
    if section.hausdorff_distance(shared)>max_shift:return None
    candidate=LineString([coords[0],*list(section.coords),coords[-1]])
    if not candidate.is_simple or candidate.length>shared.length*1.9:return None
    combined=U([a,b]);cs=list(candidate.coords)
    # Extend slightly to avoid GEOS touching-endpoint rounding ambiguity.
    def extend(p,q):
        d=math.dist(p,q)
        return (p[0]+(p[0]-q[0])/d*.000001,p[1]+(p[1]-q[1])/d*.000001) if d else p
    cs[0]=extend(cs[0],cs[1]);cs[-1]=extend(cs[-1],cs[-2])
    try:pieces=parts(split(combined,LineString(cs)))
    except ValueError:return None
    if len(pieces)!=2:return None
    own=[]
    for point in centres:
        found=[p for p in pieces if p.contains(point)]
        if len(found)!=1:return None
        own.append(found[0])
    if own[0].equals(own[1]):return None
    if any(not p.is_valid for p in own):return None
    if combined.symmetric_difference(U(own)).area>1e-6:return None
    if min(p.area for p in own)<min(a.area,b.area)*.65:return None
    # No excessive transfer, precision repair or new point contacts.
    transferred=a.symmetric_difference(own[0]).area
    if transferred<.03 or transferred>min(a.area,b.area)*.35:return None
    return own,transferred


def naturalize(d,features,limit=14,excluded=(),pair_filter=None,pack=None):
    from shapely.strtree import STRtree
    excluded=set(excluded)
    names=[n for n,r in d.rows.items() if n not in excluded and r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable')]
    shapes={n:U([P(r).buffer(0) for r in d.geometry['polygons'][n]]) for n in names}
    guides=[];meta=[]
    for f in features:
        coords=[project(d.map_id,*xy) for xy in f['coordinates']]
        g=LineString(coords)
        if g.intersects(box(0,0,d.width,d.height)):guides.append(g);meta.append(f)
    tree=STRtree(guides);used=set();changes=[]
    max_shift=3.0 if d.map_id.startswith('world') else 18. if d.map_id=='japan_1400' else 9.
    for n in names:
        if n in used:continue
        a=shapes[n]
        for q in filter(None,d.rows[n][5].split(';')):
            if q<=n or q not in shapes or q in used:continue
            if pair_filter is not None and not pair_filter(n,q):continue
            b=shapes[q]
            shared=a.boundary.intersection(b.boundary)
            lines=parts_lines(shared)
            if not lines:continue
            shared=linemerge(lines) if len(lines)>1 else lines[0]
            lines=sorted(parts_lines(shared),key=lambda l:-l.length)
            for line in lines[:1]:
                if line.length<4 or not line.is_simple:continue
                for i in tree.query(line.buffer(max_shift)):
                    guide=guides[int(i)]
                    centres=[Point(*map(float,d.rows[p][2:4])) for p in (n,q)]
                    if not a.contains(centres[0]) or not b.contains(centres[1]):continue
                    outcome=replace_pair(a,b,line,guide,centres,max_shift)
                    if outcome is None:continue
                    own,area=outcome
                    for p,s in zip((n,q),own):d.geometry['polygons'][p]=(pack or rings)(s)
                    changes.append(dict(provinces=[n,q],feature=meta[int(i)]['name'],kind=meta[int(i)]['kind'],transferred_area=area,max_shift=max_shift))
                    used.update((n,q));break
                if n in used:break
            if n in used:break
        if len(changes)>=limit:break
    return changes

if __name__=='__main__':
    out=ROOT/'data/scenarios/geographic_border_guides.json'
    if '--candidates' in sys.argv:
        from core.map_editor_document import MapDocument
        features=json.loads(out.read_text(encoding='utf-8'))['features']
        for m in ('world_1400','world_1401_1350','japan_1400','north_america'):
            d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')
            changes=naturalize(d,features)
            folder=ROOT/'validation_current/geographic_v166_candidates'/m
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'province_polygons.json').write_text(json.dumps(d.geometry,separators=(',',':'))+'\n',encoding='utf-8')
            (folder/'changes.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            print(m,len(changes),flush=True)
    else:
        out.write_text(json.dumps(references(),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
