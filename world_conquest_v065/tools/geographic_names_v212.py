"""Offline geographic display-name assignment. Never changes IDs or map geometry.

GeoNames cities500 supplies local settlements; Natural Earth supplies important
towns and physical/marine features. Modern references name geography, not 1400
ownership. Keep a per-choice audit, including the distance and outside fallback.
"""
import hashlib,json,math,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from functools import lru_cache
import shapefile
from shapely.geometry import Point,Polygon,shape
from shapely import union_all,make_valid
from shapely.strtree import STRtree
from core.map_editor_document import MapDocument

REF=ROOT/'data/scenarios/references'
def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
@lru_cache(maxsize=3)
def reference(m):return json.loads((ROOT/'data/regional_georeference.json').read_text()).get(m,{})
def geographic(m,x,y):
    if m=='japan_1400':return 128.5+x*17.8/3000,45.8-y*16.1/2400
    r=reference(m)
    return (x*r.get('x_scale',1)+r.get('x_offset',0))*360/3000-180,90-(y*r.get('y_scale',1)+r.get('y_offset',0))*180/1620
def project(m,x,y):
    if m=='japan_1400':return (x-128.5)*3000/17.8,(45.8-y)*2400/16.1
    r=reference(m)
    return ((x+180)*3000/360-r.get('x_offset',0))/r.get('x_scale',1),((90-y)*1620/180-r.get('y_offset',0))/r.get('y_scale',1)
def km(a,b):
    x1,y1,x2,y2=map(math.radians,(*a,*b));return 12742*math.asin(min(1,math.sqrt(math.sin((y2-y1)/2)**2+math.cos(y1)*math.cos(y2)*math.sin((x2-x1)/2)**2)))
def sources():
    towns=[]
    with zipfile.ZipFile(REF/'cities500.zip') as z:
        for line in z.read('cities500.txt').decode('utf-8').splitlines():
            c=line.split('\t');towns.append(dict(name=c[2] or c[1],lon=float(c[5]),lat=float(c[4]),population=int(c[14]),source='GeoNames',id=c[0]))
    # Natural Earth's curated capitals win importance ties over small settlements.
    for sr in shapefile.Reader(str(REF/'ne_10m_populated_places_simple.zip')).iterShapeRecords():
        d=sr.record.as_dict();towns.append(dict(name=d['nameascii'] or d['name'],lon=d['longitude'],lat=d['latitude'],population=d['pop_max'],source='Natural Earth towns',id=str(d['ne_id'])))
    physical=[]
    for file,source in [(REF/'ne_10m_geography_regions_polys.zip','Natural Earth regions'),(REF/'ne_10m_geography_regions_points.zip','Natural Earth features'),(REF/'ne_10m_geography_marine_polys.zip','Natural Earth marine')]:
        for sr in shapefile.Reader(str(file)).iterShapeRecords():
            d=sr.record.as_dict();g=make_valid(shape(sr.shape.__geo_interface__));name=d.get('name_en') or d.get('name') or d.get('NAME')
            if name and d.get('FEATURECLA') not in ('Continent','Dragons-be-here'):physical.append((g,dict(name=name.title().replace(' Of ',' of ').replace(' And ',' and ') if name.isupper() else name,source=source,id=str(d.get('ne_id',d.get('NE_ID',name))),kind=d.get('featurecla',d.get('FEATURECLA','feature')))))
    return towns,physical
def assign(document,towns,physical):
    m=document.map_id
    pts=[Point(*project(m,t['lon'],t['lat'])) for t in towns];tree=STRtree(pts)
    features_by_kind={water:[(s,d) for s,d in physical if (d['source']=='Natural Earth marine')==water] for water in (False,True)}
    feature_trees={water:STRtree([s for s,d in pairs]) for water,pairs in features_by_kind.items()}
    # Select feature by true geographic position, not by map-label anchor.
    def choose(g,water=False,blocked=False):
        p=g.representative_point();ll=geographic(m,p.x,p.y);gp=Point(ll)
        features=features_by_kind[water];feature_tree=feature_trees[water]
        containing=[features[int(i)] for i in feature_tree.query(gp,predicate='covered_by')]
        candidates=list(tree.query(g,predicate='covers')) if not water else []
        # Importance inside the polygon first; distance prevents a metropolis
        # outside the province stealing a smaller local town's name.
        if candidates and not blocked:
            i=max(candidates,key=lambda i:(towns[i]['population'],-pts[i].distance(p)))
            t=towns[i];return dict(t,distance_km=round(km(ll,(t['lon'],t['lat'])),2),inside=True)
        if containing and (water or blocked):
            s,d=min(containing,key=lambda pair:pair[0].area)
            return dict(d,distance_km=0,inside=True)
        if water:
            s,d=features[int(feature_tree.nearest(gp))]
            return dict(d,distance_km=round(pair_distance(gp,s),2),inside=False)
        i=int(tree.nearest(p));t=towns[i];distance=km(ll,(t['lon'],t['lat']))
        if distance>100 and features:
            s,d=features[int(feature_tree.nearest(gp))]
            fd=pair_distance(gp,s)
            if fd<distance:return dict(d,distance_km=round(fd,2),inside=False)
        return dict(t,distance_km=round(distance,2),inside=False)
    shapes={p:union_all([make_valid(Polygon(r)) for r in rings]) for p,rings in document.geometry['polygons'].items()}
    provinces={}
    for p in document.rows:
        row=document.full_row(p);props=json.loads(row[12]);provinces[p]=choose(shapes[p],row[1] in ('Sea Zone','Ocean'),props.get('impassable',False))
    areas={}
    for key,a in document.catalogs['areas.json']['maps'][m]['areas'].items():areas[key]=choose(union_all([shapes[p] for p in a['provinces']]))
    return provinces,areas
def pair_distance(p,s):
    from shapely.ops import nearest_points
    q=nearest_points(p,s)[1];return km((p.x,p.y),(q.x,q.y))
def main():
    towns,physical=sources();names=json.loads((ROOT/'data/scenarios/province_names.json').read_text(encoding='utf-8'));areas=json.loads((ROOT/'data/scenarios/areas.json').read_text(encoding='utf-8'))
    audit=dict(schema=1,release='v212',method=__doc__,reference_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in REF.glob('*.zip') if p.name in ('cities500.zip','ne_10m_populated_places_simple.zip','ne_10m_geography_marine_polys.zip','ne_10m_geography_regions_points.zip','ne_10m_geography_regions_polys.zip')},sources=[dict(url='https://download.geonames.org/export/dump/',license='CC BY 4.0',credit='GeoNames'),dict(url='https://www.naturalearthdata.com/downloads/10m-cultural-vectors/',license='Public domain',credit='Natural Earth')],maps={})
    for m in ('world_1400','japan_1400','north_america'):
        d=MapDocument(ROOT/'maps'/m/'wc_world_map.txt');pr,ar=assign(d,towns,physical)
        names['maps'][m]={p:v['name'] for p,v in pr.items()}
        for key,v in ar.items():areas['maps'][m]['areas'][key]['name']=v['name']
        audit['maps'][m]=dict(provinces=pr,areas=ar)
        print(m,len(pr),len(ar),flush=True)
    dump(ROOT/'data/scenarios/province_names.json',names);dump(ROOT/'data/scenarios/areas.json',areas)
    dump(ROOT/'data/scenarios/geographic_names_sources.json',audit)
if __name__=='__main__':main()
