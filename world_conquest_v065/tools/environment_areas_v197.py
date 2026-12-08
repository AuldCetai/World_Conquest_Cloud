"""Offline environment assignments, connected Area partitions and historical hubs."""
import sys,json,math,random,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_editor_document import MapDocument
from core.editor_boundaries import cached_segments
from core.editor_map_modes import market_color

REFERENCES=json.loads((ROOT/'data/regional_georeference.json').read_text())

def coordinates(d,row):
    x,y=map(float,row[2:4])
    if d.map_id=='japan_1400':return 128.5+x/3000*17.8,45.8-y/2400*16.1
    ref=REFERENCES[d.map_id]
    return (x*ref['x_scale']+ref['x_offset'])/3000*360-180,90-(y*ref['y_scale']+ref['y_offset'])/9

from core.areas import partition

CENTRES=[('Spiro',-94.57,35.24),('Casas Grandes',-107.95,30.37),('London',-.13,51.5),('Bruges',3.22,51.21),('Paris',2.35,48.86),('Lubeck',10.69,53.87),('Venice',12.34,45.44),('Genoa',8.94,44.4),('Barcelona',2.17,41.38),('Lisbon',-9.14,38.72),('Seville',-5.99,37.39),('Cologne',6.96,50.94),('Krakow',19.94,50.06),('Buda',19.04,47.5),('Constantinople',28.98,41.01),('Novgorod',31.28,58.52),('Kiev',30.52,50.45),('Bergen',5.32,60.39),('Stockholm',18.07,59.33),('Cairo',31.24,30.04),('Tunis',10.18,36.8),('Fez',-5,34.03),('Timbuktu',-3,16.77),('Gao',-.04,16.27),('Kano',8.52,12),('Kilwa',39.52,-8.96),('Aden',45.03,12.79),('Hormuz',56.46,27.06),('Damascus',36.29,33.51),('Baghdad',44.36,33.32),('Tabriz',46.29,38.08),('Samarkand',66.98,39.65),('Delhi',77.21,28.61),('Cambay',72.62,22.31),('Calicut',75.78,11.26),('Bengal-Sonargaon',90.6,23.65),('Vijayanagara',76.46,15.34),('Malacca',102.25,2.19),('Pasai',97.2,5.13),('Ayutthaya',100.57,14.35),('Pegu',96.48,17.34),('Angkor',103.87,13.41),('Quanzhou',118.59,24.87),('Guangzhou',113.26,23.13),('Hangzhou',120.15,30.27),('Nanjing',118.8,32.06),('Beijing',116.4,39.9),('Kaesong',126.55,37.97),('Kyoto',135.77,35.01),('Hakata',130.4,33.59),('Tosaminato',140.35,41.05),('Tenochtitlan',-99.13,19.43),('Cholula',-98.3,19.06),('Mayapan',-89.46,20.63),('Cuzco',-71.97,-13.52)]

def fit_centres(document,centres):
    from tools.australia_testing import geometry_tools
    Polygon,_,union=geometry_tools()
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    names=[p for p,r in document.rows.items() if r[1] not in ('Ocean','Sea Zone') and not json.loads(r[12]).get('impassable') and not json.loads(r[12]).get('uninhabited')]
    shapes=[union([Polygon(r).buffer(0) for r in document.geometry['polygons'][p]]) for p in names];tree=STRtree(shapes);used={h['province'] for h in centres if h.get('placement')=='manually moved in editor' and h['province'] in document.rows}
    for hub in centres:
        if hub.get('placement')=='manually moved in editor' and hub['province'] in document.rows:continue
        lon,lat=hub['coordinates']
        if document.map_id=='japan_1400':point=Point((lon-128.5)/17.8*3000,(45.8-lat)/16.1*2400)
        else:
            ref=REFERENCES[document.map_id];point=Point(((lon+180)/360*3000-ref['x_offset'])/ref['x_scale'],((90-lat)*9-ref['y_offset'])/ref['y_scale'])
        hits=[int(i) for i in tree.query(point) if names[int(i)] not in used and shapes[int(i)].covers(point)]
        if hits:i=min(hits,key=lambda i:point.distance(Point(*map(float,document.rows[names[i]][2:4]))));placement='contains historical point'
        else:i=min((i for i in range(len(names)) if names[i] not in used),key=lambda i:shapes[i].distance(point));placement='nearest maintained land footprint'
        hub.update(province=names[i],placement=placement,offset_map_units=round(shapes[i].distance(point),5));used.add(names[i])

def main():
    area_payload={'schema':1,'notes':'3-5 connected land provinces per Area, nested under one Region. Adjacency uses physical shared boundaries or existing land links; coastal island links through a shared sea zone where necessary. Undersized isolated/topological exceptions explicit; no movement connections added.','maps':{}}
    markets={'schema':1,'notes':'Approximate late medieval exchange centres, not exclusive national markets. Graph distance catchments cross borders. Remote unserved land has no invented capital market. National participation ledgers retain separate goods/treasuries. Reach in map-coordinate units. Malacca represents its emerging c1400 entrepot.','sources':['https://www.metmuseum.org/es/essays/venices-principal-muslim-trading-partners-the-mamluks-the-ottomans-and-the-safavids','https://whc.unesco.org/en/list/119/','https://whc.unesco.org/en/list/144','https://www.oerproject.com/en/oer-materials/oer-media/html-articles/ap-world-history/unit2/indian-ocean-trade-routes','https://japansociety.org/news/japans-medieval-age-the-kamakura-muromachi-periods/','https://whc.unesco.org/en/list/560/','https://www.okhistory.org/about/report'],'maps':{}}
    report={}
    for mid in ('world_1400','north_america','japan_1400'):
        d=MapDocument(ROOT/'maps'/mid/'wc_world_map.txt');changes=[]
        for p,raw in d.rows.items():
            row=d.full_row(p);props=json.loads(row[12])
            if row[1] in ('Ocean','Sea Zone') or props.get('impassable') or props.get('uninhabited'):continue
            lon,lat=coordinates(d,row);before=row[7:9][:]
            marsh=row[8]=='Wetland' and row[7] not in ('Mountains','Highlands')
            marsh=marsh or (row[7]=='Plains' and ((-83<lon<-80 and 25<lat<27) or (29<lon<33 and 6<lat<10) or (-59<lon<-55 and -21<lat<-16) or (24<lon<30 and 51<lat<53)))
            savanna=(row[7]=='Plains' and row[8] in ('Grassland','Sparse','Shrubland') and ((-18<lon<40 and -23<lat<15) or (-55<lon<-43 and -23<lat<-8)))
            farms=(row[6] in ('food','fruit') and row[7]=='Plains' and row[4]!='Neutral' and ((-10<lon<40 and 36<lat<57) or (68<lon<93 and 20<lat<31) or (103<lon<122 and 20<lat<40) or (128<lon<142 and 31<lat<39) or (29<lon<33 and 24<lat<32) or (mid=='japan_1400')))
            if marsh:row[7]='Marshland'
            elif savanna:row[7]='Savanna'
            elif farms:row[8]='Farmlands'
            if row[7:9]!=before:changes.append({'province':p,'before':before,'after':row[7:9]});d.rows[p]=row
        if changes:
            original=d.path.read_text(encoding='utf-8-sig').splitlines();changed={c['province'] for c in changes}
            d.path.write_text('\n'.join(' | '.join(d.rows[l.split('|')[0].strip()]) if '|' in l and l.split('|')[0].strip() in changed else l for l in original)+'\n',encoding='utf-8')
        land={p for p,r in d.rows.items() if r[1] not in ('Ocean','Sea Zone')};graph={p:set() for p in land}
        for p in land:graph[p].update(q for q in d.rows[p][5].split(';') if q in land)
        for members in (cached_segments(d) or {}).values():
            members=set(members)&land
            for p in members:graph[p].update(members-{p})
        for p,r in d.rows.items():
            if r[1]!='Sea Zone':continue
            ns=set(r[5].split(';'))&land
            for q in ns:graph[q].update(ns-{q})
        regions=d.catalogs['regions.json']['maps'][mid]['regions'];areas={};exceptions=[]
        for key,region in regions.items():
            nodes=set(region['provinces'])&land
            groups=partition(nodes,{p:graph[p]&nodes for p in nodes})
            for i,group in enumerate(sorted(groups,key=lambda g:min(g)),1):
                aid=f'{key}-{i:03d}';seen={group[0]};todo=[group[0]];links=[]
                while todo:
                    p=todo.pop()
                    for q in sorted(graph[p]&set(group)-seen):seen.add(q);todo.append(q);links.append([p,q])
                a=dict(name=f"{region['name']} {i:03d}",region=key,color=market_color(aid),provinces=sorted(group),links=links)
                if len(group)<3:a['exception']='Isolated or graph-constrained remainder within this Region';exceptions.append(aid)
                areas[aid]=a
        area_payload['maps'][mid]={'areas':areas}
        centres=[];used=set()
        for name,lon,lat in CENTRES:
            candidates=[p for p in land if not json.loads(d.rows[p][12]).get('impassable') and not json.loads(d.rows[p][12]).get('uninhabited') and p not in used]
            def dist(p):
                x,y=coordinates(d,d.rows[p]);return ((x-lon)*math.cos(math.radians(lat)))**2+(y-lat)**2
            p=min(candidates,key=dist)
            if dist(p)>16:continue
            used.add(p);centres.append(dict(id=name.lower(),name=name,province=p,coordinates=[lon,lat]))
        fit_centres(d,centres)
        markets['maps'][mid]=centres
        report[mid]=dict(environment_changes=changes,areas=len(areas),size_distribution=dict(collections.Counter(len(a['provinces']) for a in areas.values())),exceptions=exceptions,centres=len(centres))
        print(mid,len(changes),'environment changes',len(areas),'areas',report[mid]['size_distribution'],len(centres),'hubs',flush=True)
    for name,payload in [('areas.json',area_payload),('historical_markets.json',markets)]:
        (ROOT/'data/scenarios'/name).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'validation_current/environment_areas_markets_v197.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
