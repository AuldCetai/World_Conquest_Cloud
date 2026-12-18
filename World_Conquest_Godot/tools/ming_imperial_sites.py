"""Fit the schematic public works to the final roads, channels and districts.
Run after ming_campaign.py. Requires Shapely 2.1 or later and NumPy.
"""
import math
import sys
import numpy as np
import shapely as g
from ming_survey import OUT, read, save, project

# Anchor, preferred district, surveyed river and downstream bank (+1 right).
WORKS = [
    ('yard', 'Longjiang Shipyard', (118.73,32.10), 992, 0, 1),
    ('grain', "Grand Canal · Huai'an", (119.09,33.61), 1011, 5, 1),
    ('wharf', 'Grand Canal · Guazhou', (119.40,32.25), 1012, 0, -1),
    ('depot', 'Grand Canal · Dezhou', (116.31,37.45), 1084, 32, 0),
    ('tide', 'Qiantang Sea Wall', (120.14,30.23), 1008, 18, -1),
    ('weir', 'Dujiangyan Headworks', (103.61,31.0), 1058, 37, 1),
    ('lock', 'Lingqu Canal', (110.68,25.61), 2778, 42, -1)
]


def collect():
    mod = read(OUT/'geometry.json')
    rivers = read(OUT/'water.json')['rivers']
    cells = {key:g.MultiPolygon([g.Polygon(ring) for ring in rings])
             for key,rings in mod['polygons'].items()}
    sites = read(OUT/'precincts.json')['sites']
    hard = [g.Point(x,y).buffer(r+.15) for x,y,r in read(OUT/'annexes.json')]
    hard.extend(g.Point(x,y).buffer(r+.22) for x,y,r in
                (town['site'] for town in mod['towns'].values()))
    for fort in mod['fort_sites'].values():
        hard.append(g.Point(fort['point']).buffer(fort['radius']*math.sqrt(2)+.18))
        if len(fort['path'])>1:
            hard.append(g.LineString(fort['path']).buffer(.22))
    for site in sites:
        hard.append(g.Point(site['at']).buffer(site['radius']+.25))
        hard.append(g.LineString([site['at'],site['road']]).buffer(.18))
    for dock in mod['harbors']:
        hard.append(g.Point(dock['point']).buffer(dock['scale']*10))
        if len(dock['connector'])>1:
            hard.append(g.LineString(dock['connector']).buffer(.24))
    roads = {key:g.LineString(line) for key,line in mod['march_routes'].items()}
    blocking = g.STRtree(hard + [r.buffer(.44) for r in roads.values()])
    obstacles = g.STRtree(hard+[g.LineString(r['points']).buffer(r['width']*.50+.15) for r in rivers]
                           +[g.Polygon(lake['rings'][0]) for lake in read(OUT/'water.json')['lakes']])
    road_index = g.STRtree([r for k,r in roads.items() if k.split('|') not in mod['ferries']])
    records = []
    for kind, title, ll, seat, index, side in WORKS:
        preferred = 'JPN-%06d'%seat
        line = g.LineString(rivers[index]['points'])
        bank = rivers[index]['width']*.50
        target = g.Point(project(ll))
        viable = [k for k in cells if cells[k].distance(target)<32.]
        ref = line.project(target)
        choices = []
        for chain in np.arange(max(3.0,ref-35.),min(ref+35.,line.length-3.),.4):
            q = np.array(line.interpolate(chain).coords[0])
            v = np.array(line.interpolate(chain+2.6).coords[0])-line.interpolate(chain-2.6).coords[0]
            v /= np.linalg.norm(v)
            for sign in ([side] if side else [-1,1]):
                t = v*sign
                n = np.array([-t[1],t[0]])
                p = q+n*bank
                for scale in [1.32,1.18,1.,.88,.75,.6,.48]:
                    # The drawings are local tangent frames with a shallow
                    # apron on the waterside. Keep the land footprint dry.
                    def xy(x,y):return p+scale*(x*t+y*n)
                    rect = g.Polygon([xy(x,y) for x,y in
                        [(-6.3,-.48),(6.3,-.48),(6.3,7.45),(-6.3,7.45)]])
                    if len(blocking.query(rect,predicate='intersects')):continue
                    center = g.Point(xy(0,3.55))
                    pid = next((k for k in viable if cells[k].contains(center)),None)
                    if pid is None:continue
                    extent = cells[pid].intersection(rect).area/rect.area
                    if extent < .81: continue
                    arc = g.LineString([xy(-5.3,.52),xy(5.3,.52)])
                    if arc.distance(line)<bank-.02:continue
                    offsets = np.array([line.distance(g.Point(xy(x,0)))-bank for x in [-5,-3,3,5]])
                    if np.max(abs(offsets))>.50*scale:continue
                    score = 42*scale-abs(chain-ref)-6*np.sum(abs(offsets))+14*extent+10*(pid==preferred)
                    choices.append((score,dict(kind=kind,title=title,province=pid,
                        origin=p.round(4).tolist(),angle=round(math.atan2(t[1],t[0]),6),
                        scale=scale,at=xy(0,3.55).round(4).tolist(),direction=sign)))
                    break
        if not choices: raise ValueError('Check bank clearance for '+title)
        record = max(choices,key=lambda c:c[0])[1]
        # A landward service path ends at an actual road. Prefer a short
        # crossing-free diagonal and never bridge a second channel.
        center = np.array(record['origin'])
        a = record['angle']
        t = np.array([math.cos(a),math.sin(a)])
        n = np.array([-t[1],t[0]])
        access = {'weir':[(-3.5,5.84),(-3.55,4.35)],'lock':[(-1.35,6.98)],
                  'tide':[(-3.2,2.7),(3.17,2.55)]}.get(kind,[(0,6.45),(-4.1,6.27),(4.1,6.27),(-5.3,3.8),(5.3,3.8)])
        links=[]
        near_land=g.coverage_union_all([cells[key] for key in cells if cells[key].distance(g.Point(center))<22.])
        for x,y in access:
            p=center+(t*x+n*y)*record['scale']
            q=g.Point(p)
            for idx in road_index.query(q.buffer(18.)):
                route=g.shortest_line(q,road_index.geometries[idx])
                direction = np.array(route.coords[-1])-p
                if direction@n<(-.1 if kind=='lock' else -1.):continue
                if len(obstacles.query(route.buffer(.16),predicate='intersects')):continue
                if not near_land.covers(route):continue
                links.append((route.length,np.round(g.get_coordinates(route),4).tolist()))
        if links: record['path']=min(links)[1]
        records.append(record)
        print(title,record['province'],record['scale'],record.get('path'))
    # Jubao gate straddles the capital's south road. Require that the
    # carriageway and the central arch line up before fitting the wall wings.
    pid='JPN-000992'
    choices=[]
    for key in ['JPN-000992|JPN-003851','JPN-000992|JPN-004690']:
        way=roads[key]
        local=g.STRtree(hard+[r.buffer(.4) for k,r in roads.items() if k!=key]+
                        [g.LineString(rivers[0]['points']).buffer(1.95)])
        for travel in np.arange(9.,19.,.10):
            q=np.array(way.interpolate(travel).coords[0])
            v=np.array(way.interpolate(travel+2.5).coords[0])-way.interpolate(travel-2.5).coords[0]
            v/=np.linalg.norm(v)
            t=np.array([v[1],-v[0]])
            for scale in [1.1,1,.9,.8,.7,.6,.5,.45,.4,.35]:
                rect=g.Polygon([q+scale*(t*x+v*y) for x,y in
                                [(-2.2,-2.9),(2.2,-2.9),(2.2,2.9),(-2.2,2.9)]])
                if not cells[pid].covers(rect) or len(local.query(rect,predicate='intersects')):continue
                choices.append((scale*15-travel,dict(kind='gate',title='Jubao Gate',province=pid,
                    origin=q.round(4).tolist(),at=q.round(4).tolist(),
                    angle=round(math.atan2(t[1],t[0]),6),scale=scale)))
                break
    records.insert(1,max(choices,key=lambda c:c[0])[1])
    print(records[1])
    return records


if __name__ == '__main__':
    data={'sites':collect()}
    path=OUT/'imperial_sites.json'
    if '--check' in sys.argv:
        assert data==read(path),'Imperial works need to be refitted'
    else:
        save(path,data)
