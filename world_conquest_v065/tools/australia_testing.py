"""Offline Australia supplement for the testing world; World1401 stays untouched.

Uses the project's retained Australia exclusion coastline, not new surveyed data.
Shapely is authoring-only. Tiny detached components under one map-unit squared
stay omitted, matching the maintained coastline cleanup policy.
"""
import csv,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def geometry_tools():
    try:import shapely
    except ImportError:
        sys.path.append(str(ROOT.parent/'research_v104/vendor'));import shapely
    from shapely.geometry import Polygon,box
    from shapely.ops import unary_union
    return Polygon,box,unary_union

def parts(shape):
    if shape.is_empty:return []
    if shape.geom_type=='Polygon':return [shape]
    return [p for child in getattr(shape,'geoms',()) for p in parts(child)]

def hole_free(shape,depth=0):
    _,box,_=geometry_tools();result=[]
    for p in parts(shape):
        if not p.interiors:result.append(p);continue
        assert depth<40
        a,b,c,d=p.bounds
        if c-a>d-b:
            mid=(a+c)/2;rectangles=(box(a,b,mid,d),box(mid,b,c,d))
        else:
            mid=(b+d)/2;rectangles=(box(a,b,c,mid),box(a,mid,c,d))
        for rect in rectangles:result.extend(hole_free(p.intersection(rect),depth+1))
    return result

def rings(shape):return [[list(xy) for xy in p.exterior.coords[:-1]] for p in hole_free(shape) if p.area>1e-9]

def supplement():
    Polygon,box,union=geometry_tools()
    path=ROOT/'data/scenarios/background_exclusions.json'
    source=next(v for v in json.loads(path.read_text())['maps']['world_1401_1350'] if v.get('name')=='Australia')
    original=union([Polygon(r).buffer(0) for r in source['polygons']])
    retained=[p for p in parts(original) if p.area>=1.]
    mainland,tasmania,*islands=sorted(retained,key=lambda p:-p.area)
    from shapely import voronoi_polygons
    from shapely.geometry import MultiPoint,Point
    a,b,c,d=mainland.bounds
    sites={'Central Interior':(.49,.48),'Northwest':(.15,.20),'North':(.50,.10),
           'Northeast':(.85,.24),'Southwest':(.12,.70),'South':(.50,.87),'Southeast':(.85,.70)}
    points={name:Point(a+x*(c-a),b+y*(d-b)) for name,(x,y) in sites.items()}
    cells=list(voronoi_polygons(MultiPoint(list(points.values())),extend_to=box(a-1,b-1,c+1,d+1)).geoms)
    shapes={'Australia '+name:next(cell for cell in cells if cell.covers(point)).intersection(mainland) for name,point in points.items()}
    shapes['Australia Tasmania']=tasmania
    for island in islands:
        target=min(shapes,key=lambda p:shapes[p].distance(island));shapes[target]=union([shapes[target],island])
    assert len(shapes)==8 and all(s.area>0 for s in shapes.values())
    rows={};profiles={}
    default=json.loads((ROOT/'data/scenarios/demographic_rules_1400.json').read_text())['defaults']['Australia']
    for p,s in shapes.items():
        center=s.representative_point();central='Central' in p
        terrain,vegetation=('Desert','Sparse') if central else ('Hills','Forest') if 'Tasmania' in p or 'Southeast' in p else ('Plains','Grassland')
        # Do not introduce sheep/wool production into precolonial Australia.
        good='salt' if central else 'wood' if vegetation=='Forest' else 'food'
        neighbors=[q for q,t in shapes.items() if p!=q and s.boundary.intersection(t.boundary).length>1e-6]
        rows[p]=[p,'Australia',str(round(center.x)),str(round(center.y)),'Neutral',';'.join(sorted(neighbors)),good,terrain,vegetation,'{}','{"tag":"Neutral","since_day":1}','{}',json.dumps(dict(geographic_region='Australia',geography_kind='sparse_testing_district',impassable=False))]
        profiles[p]=dict(**default,rule='Broad retained Australia gameplay profile; not ethnic/faith boundaries')
    return dict(rows=rows,polygons={p:rings(s) for p,s in shapes.items()},profiles=profiles,
                area=sum(s.area for s in shapes.values()),omitted_tiny_area=original.area-sum(s.area for s in shapes.values()),
                coastline_sha256=hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest())

def integrate_water(rows,polygons,extra,origins,config):
    """Subtract restored land, add narrow coastal sea cells, rebuild affected links."""
    Polygon,box,union=geometry_tools()
    from shapely.strtree import STRtree
    land=union([Polygon(r) for rs in extra['polygons'].values() for r in rs])
    coast=land.buffer(10.,join_style=1).difference(land)
    occupied=land.union(coast);a,b,c,d=occupied.bounds;changed=set();removed=set()
    for p,row in list(rows.items()):
        if row[1] not in ('Ocean','Sea Zone'):continue
        shape=union([Polygon(r).buffer(0) for r in polygons[p] if len(r)>=3])
        if not shape.intersects(occupied):continue
        remainder=shape.difference(occupied);changed.add(p)
        if remainder.area<1e-8:
            removed.add(p);del rows[p];del polygons[p];origins.pop(p,None);continue
        polygons[p]=rings(remainder);center=remainder.representative_point()
        row[2:4]=[str(center.x),str(center.y)]
    serial=0;seas=[]
    for y in range(int(b)//90*90,int(d)+90,90):
        for x in range(int(a)//90*90,int(c)+90,90):
            # Each connected water part gets its own location; decomposition
            # rings remain internal filled parts, never artificial coast borders.
            for shape in parts(coast.intersection(box(x,y,x+90,y+90))):
                if shape.area<1e-7:continue
                serial+=1;p=f'Coastal Sea Australia {serial:03d}';seas.append(p);center=shape.representative_point()
                rows[p]=[p,'Sea Zone',str(center.x),str(center.y),'Neutral','','none','Ocean','None','{}','{"tag":"Neutral","since_day":1}','{}','{}']
                polygons[p]=rings(shape);origins[p]=['Australia coastal supplement'];changed.add(p)
    changed.update(extra['rows'])
    adjacency={p:{q for q in row[5].split(';') if q in rows and q!=p} for p,row in rows.items()}
    for p in changed:
        if p not in rows:continue
        for q in list(adjacency[p]):adjacency[q].discard(p)
        adjacency[p].clear()
    names=list(rows);shapes=[union([Polygon(r).buffer(0) for r in polygons[p] if len(r)>=3]) for p in names]
    tree=STRtree(shapes);lookup=dict(zip(names,shapes))
    for p in changed-removed:
        shape=lookup[p]
        for index in tree.query(shape.buffer(.00001)):
            q=names[int(index)]
            if p!=q and shape.boundary.intersection(lookup[q].boundary).length>1e-6:
                adjacency[p].add(q);adjacency[q].add(p)
    for p,row in rows.items():row[5]=';'.join(sorted(adjacency[p]))
    for values in config.get('initial_known_water',{}).values():values[:]=[p for p in values if p in rows]
    config.setdefault('initial_known_water',{})['Australia']=seas
    return dict(coastal_seas=seas,removed_water=sorted(removed),clipped_water=sorted(changed-set(seas)-set(extra['rows'])-removed),
                restored_land_area=extra['area'],omitted_tiny_area=extra['omitted_tiny_area'],coastline_sha256=extra['coastline_sha256'])

def background():
    """Paint only the restored land onto a separate copy; reuse source world pixels."""
    from PIL import Image,ImageDraw
    from PIL.PngImagePlugin import PngInfo
    from core.background_pyramid import build_pyramid
    Image.MAX_IMAGE_PIXELS=160_000_000
    extra=supplement();source=ROOT/'assets/backgrounds/world_1401_1350_background.png'
    target=ROOT/'assets/backgrounds/world_1400_testing_background.png'
    image=Image.open(source).convert('RGB');sx,sy=image.width/3000,image.height/1620
    # Existing local elevation sample, already used for maintained-world relief.
    grid={}
    with (ROOT.parent/'research_v104/elevation.csv').open() as stream:
        reader=csv.reader(stream);next(reader);next(reader)
        for lat,lon,height in reader:grid[(round(float(lat)*2),round(float(lon)*2)%720)]=int(height)
    relief=Image.new('RGB',(720,361));pixels=[]
    stops=[(0,(60,83,68)),(300,(76,94,71)),(1000,(107,109,83)),(2500,(139,133,109)),(4500,(179,176,161))]
    for y in range(361):
        for x in range(720):
            z=max(0,grid.get((180-y,(x+360)%720),0));color=stops[-1][1]
            for (a,ca),(b,cb) in zip(stops,stops[1:]):
                if z<=b:color=tuple(round(u+(v-u)*(z-a)/(b-a)) for u,v in zip(ca,cb));break
            lon=x/2-180;lat=90-y/2
            clamp=lambda value:max(0.,min(1.,value))
            warmth=.6*clamp((lon-110)/8)*clamp((142-lon)/10)*clamp((lat+37)/8)*clamp((-14-lat)/8)
            color=tuple(round(u*(1-warmth)+v*warmth) for u,v in zip(color,(158,143,105)))
            pixels.append(color)
    relief.putdata(pixels)
    points=[xy for rs in extra['polygons'].values() for ring in rs for xy in ring]
    a,b,c,d=min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)
    left,top,right,bottom=int(a*sx)-2,int(b*sy)-2,int(c*sx)+3,int(d*sy)+3
    mask=Image.new('L',(right-left,bottom-top));draw=ImageDraw.Draw(mask)
    for rs in extra['polygons'].values():
        for ring in rs:draw.polygon([(x*sx-left,y*sy-top) for x,y in ring],fill=255)
    crop=relief.resize(mask.size,Image.Resampling.BICUBIC,box=(left/image.width*720,top/image.height*360,right/image.width*720,bottom/image.height*360))
    image.paste(crop,(left,top),mask);draw=ImageDraw.Draw(image)
    # Coastline only: province cuts remain renderer-owned, never baked lines.
    Polygon,_,union=geometry_tools();land=union([Polygon(r) for rs in extra['polygons'].values() for r in rs])
    for part in parts(land):draw.line([(x*sx,y*sy) for x,y in part.exterior.coords],fill='#8a9c8a',width=2,joint='curve')
    metadata=PngInfo();metadata.add_text('wc_exclusions_baked','1');metadata.add_text('wc_logical_size','3000,1620')
    image.save(target,pnginfo=metadata);image.resize((1500,810),Image.Resampling.LANCZOS).save(ROOT/'validation_current/australia_background_v149.png')
    image.close()
    folder=target.parent/'tiles'/target.stem
    manifest=build_pyramid(target,folder,(3000,1620))
    manifest.update(source_background_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),australia_coastline_sha256=extra['coastline_sha256'])
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return target

if __name__=='__main__':background()
