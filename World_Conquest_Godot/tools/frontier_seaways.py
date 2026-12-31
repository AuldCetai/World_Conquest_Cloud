"""Compile the expanded campaign's merchant chart with existing fleet shaders.

Run python tools/frontier_seaways.py [--check] after the campaign survey.
All navigation, fog-cell lookup and safety audits happen off line.
"""
import argparse
import base64
import hashlib
import json
import struct
import zlib
from pathlib import Path
import tempfile

import numpy as np
import shapely as geo
from scipy.interpolate import CubicSpline

import merchant_seaways as sea
import merchant_fleet as fleet
from ming_survey import project
from prepare_japan_harbors import port_bounds


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/regions/frontier/merchant_fleet.bin'
PASSAGE_INDEX = OUT.with_name('merchant_passages.json')


class Chart(sea.Pilot):
    def __init__(self, data, world):
        # The WKB chart preserves island holes inside the large ocean cells.
        # The simplified render rings cannot be used for pilotage.
        base = data / 'scenarios/japan_1400'
        catalog = data / 'regions/seaways/water_geometry.json.z'
        water = json.loads(zlib.decompress(catalog.read_bytes()))
        assert set(water) == {k for k,p in world['provinces'].items() if p['water']}
        self.ids = list(water)
        self.cells = geo.from_wkb(list(water.values()))
        self.seas = geo.STRtree(self.cells)
        geo.prepare(self.cells)
        self.ocean = geo.union_all(self.cells,grid_size=.0001)
        geo.prepare(self.ocean)
        harbors = sea.read(base/'harbors.json')['harbors']
        tracks = [(base/'fishing_routes.bin').read_bytes()[40:]]
        for layer in world['region_modules']:
            if layer['id'] in ('seaways','bluewater'):
                continue
            chart = sea.read(data.parent / layer['geometry'].removeprefix('res://'))
            harbors.extend(chart.get('harbors', []))
            tracks.extend(base64.b64decode(b) for b in chart.get('fishing_tracks', {}).values())
        self.piers = {p['province']:p['point'] for p in harbors}
        opening = sea.read(data/'content/trade_type_1.json')['japan_opening_harbors']
        self.opening = {k for k in self.piers if opening.get(k) or world['provinces'][k]['buildings'].get('Harbor')}
        hazards = [port_bounds(pier)[0] for pier in harbors]
        for track in np.frombuffer(b''.join(tracks), '<f4').reshape(-1,97,2):
            hazards.append(geo.Polygon(track[:-1]).buffer(1.7,quad_segs=3))
        self.hazards = geo.STRtree(hazards)
        reefs = list(hazards)
        for ring in geo.get_rings(geo.get_parts(self.ocean)):
            points = geo.get_coordinates(ring)
            reefs.extend(geo.LineString(points[i:i+48]) for i in range(0,len(points)-1,47))
        self.reefs = geo.STRtree(reefs)

    def sea_zones(self, xy, station):
        # The two tracks can straddle a zone boundary. Assign visibility
        # on the actual GPU positions after the lateral offsets are baked.
        return [[0.,'']]

    def assign(self, points):
        cells = np.full(len(points),-1,dtype=np.int32)
        for start in range(0,len(points),20000):
            xy = points[start:start+20000]
            i, j = self.seas.query(geo.points(xy))
            valid = geo.intersects_xy(self.cells[j],*xy[i].T)
            cells[start+i[valid]] = j[valid]
        assert cells.min()>=0, ('Shipping sample outside water',points[cells<0][:3])
        return cells

    def smooth(self, name, guides):
        if name in {v[0] for v in sea.VOYAGES}:
            return super().smooth(name, guides)
        # Natural ends prevent overshoot while approaching a quay. The GPU
        # sailing table will resample the result by time under wind.
        pts = project(guides)
        arc = fleet.cumulative(np.linalg.norm(np.diff(pts,axis=0),axis=1))
        spline = CubicSpline(arc,pts,bc_type='natural')
        u = np.linspace(0,arc[-1],1+int(np.ceil(arc[-1]*3)))
        distance = fleet.cumulative(np.linalg.norm(np.diff(spline(u),axis=0),axis=1))
        d = np.linspace(0,distance[-1],1+int(np.ceil(distance[-1]/2.3)))
        return spline(np.interp(d,distance,u)).round(4)


# Geographic navigation marks in east longitude, north latitude. The four
# existing rigs cover short local runs, pale coastal hulls, island traders
# and the larger red-sailed carriers moving between distant anchorages.
VOYAGES = [
    ('aniva', 6071, 294, 1, [(141.75, 46.53), (141.67, 46.25), (141.51, 45.89), (141.47, 45.58)]),
    ('sikhote', 6177, 6207, 1, [(130.989, 42.5492), (131.54, 42.12), (133.56, 42.33), (136.42, 43.48), (139.21, 45.77), (140.94, 47.51), (142.0408, 47.9181)]),
    ('sakhalin', 6207, 6071, 1, [(143.0007, 47.5449), (143.93, 47.48), (144.16, 46.4), (143.45, 45.77), (142.8704, 46.3053)]),
    ('tumen', 785, 6177, 0, [(128.084, 39.7986), (128.719, 39.89), (129.791, 40.5212), (130.5977, 42.1394)]),
    ('bashi', 7224, 683, 2, [(121.78, 18.55), (122.34, 19.1), (122.96, 21.08), (123.51, 23.33), (124.14, 24.12)]),
    ('ilocos', 7266, 7239, 1, [(119.98, 17.1), (119.82, 17.4), (120.31, 18.56), (121.05, 18.77), (121.57, 18.53)]),
    ('manila', 7220, 7222, 2, [(120.5078, 14.3275), (119.76, 14.62), (119.42, 15.46), (119.7012, 16.2949)]),
    ('tondo_cham', 7737, 7220, 3, [(109.49, 13.9401), (110.88, 14.2898), (114.07, 15.1905), (117.2702, 14.9872), (119.4678, 14.1601), (120.5171, 14.1829)]),
    ('mindoro', 7293, 7323, 1, [(120.5541, 14.0466), (120.4753, 13.8541), (120.1791, 13.4267)]),
    ('calamian', 7323, 7326, 2, [(120.16, 13.15), (119.72, 12.76), (119.7939, 12.2289)]),
    ('palawan', 7227, 7234, 1, [(119.7069, 10.8817), (120.3277, 10.3331), (120.1893, 8.3488), (120.6203, 6.9405), (121.0299, 6.1999)]),
    ('sulu', 7234, 7425, 2, [(121.3531, 6.1459), (121.4694, 6.6197), (121.7701, 6.8828)]),
    ('panay', 7227, 7228, 1, [(119.8701, 11.0205), (120.2197, 11.1386), (121.0408, 11.0638), (121.7195, 10.4403), (122.1062, 10.3074)]),
    ('negros', 7228, 7234, 1, [(122.2532, 10.2825), (121.8187, 9.3348), (121.6952, 7.7837), (121.2164, 6.4107)]),
    ('mindanao', 7233, 7425, 2, [(123.82, 7.1), (123.54, 6.63), (122.81, 6.48), (122.356, 6.6941)]),
    ('sugbo', 7229, 7231, 1, [(124.1308, 10.2405), (124.535, 10.3173), (124.7632, 10.0105), (124.9823, 9.5516), (125.3796, 9.2198)]),
    ('bohol', 7231, 7353, 1, [(125.0349, 9.2741), (124.83, 9.39), (124.16, 9.15), (123.79, 9.12)]),
    ('samar', 7335, 7317, 1, [(122.33, 11.94), (122.78, 12.12), (123.04, 11.85), (123.47, 11.83)]),
    ('bicol', 7311, 7377, 1, [(124.6, 13.5), (125.22, 13.22), (125.71, 12.7), (125.67, 12.04)]),
    ('aurora', 7611, 7311, 1, [(122.45, 18.42), (122.78, 16.97), (122.39, 15.3), (123.28, 14.56), (124.59, 14.08)]),
    ('siargao', 7377, 7461, 1, [(125.74, 11.91), (126.26, 10.77), (126.66, 9.83), (126.8, 8.86), (126.63, 8.14)]),
    ('davao', 7461, 7416, 1, [(126.68, 7.92), (126.74, 6.61), (126.42, 5.83), (125.59, 5.24), (124.64, 5.67), (124.18, 6.05)]),
    ('sulu_sea', 7431, 7234, 2, [(119.32, 5.12), (119.69, 5.71), (120.25, 5.75), (120.68, 5.655)]),
    ('tablas', 7226, 7335, 1, [(121.3039, 13.5131), (121.8046, 13.2301), (121.7407, 12.4358), (121.938, 12.0694)]),
    ('van_don', 7653, 7689, 0, [(107.33, 20.56), (106.97, 20.06), (106.65, 19.21), (106.04, 18.63)]),
    ('tonkin', 7650, 1828, 2, [(108.07, 21.22), (108.44, 20.69), (108.45, 19.51)]),
    ('lam_giang', 7689, 7710, 0, [(106.12, 18.48), (106.94, 17.99), (107.99, 17.07), (108.67, 16.47), (108.68, 15.95)]),
    ('cham_coast', 7710, 7737, 2, [(108.85, 15.84), (109.27, 15.37), (109.45, 14.86), (109.43, 14.14)]),
    ('hainan', 7710, 1048, 3, [(108.8665, 16.1033), (109.31, 16.82), (109.13, 17.99)]),
    ('kauthara', 7737, 7743, 0, [(109.5646, 13.7999), (109.61, 13.06), (109.48, 12.34)]),
    ('mekong', 7743, 7767, 2, [(109.46, 12.1599), (109.1498, 11.2104), (108.2908, 10.4684), (107.4043, 10.1112), (106.7293, 9.9657)]),
    ('ca_mau', 7770, 7773, 1, [(106.4668, 9.4195), (106.1, 8.87), (105.29, 8.23), (104.57, 8.57), (104.66, 9.49), (104.63, 9.93)]),
    ('pearl', 1048, 5020, 3, [(109.43, 17.98), (110.72, 18.16), (112.12, 19.58), (113.46, 21.37), (114.0705, 22.0468)]),
    ('luzon', 5020, 7269, 2, [(114.586, 22.139), (115.67, 20.93), (117.58, 19.4), (119.14, 17.5), (119.81, 16.78)]),
    # Coastal exchange between local communities. Outer passages cross
    # to Fujian, the southern Ryukyus and northern Luzon.
    ('taokas', 7965, 8043, 1, [(120.49, 24.62), (120.1, 24.31), (119.93, 23.88), (119.96, 23.49)]),
    ('takau', 8043, 8007, 1, [(119.94, 23.33), (119.84, 23.03), (119.96, 22.72), (120.13, 22.58)]),
    ('tamsui', 7989, 7974, 1, [(120.94, 25.14), (121.11, 25.37), (121.41, 25.45), (121.67, 25.37)]),
    ('kavalan', 7977, 7967, 1, [(121.91, 25.28), (122.21, 25.2), (122.23, 24.95), (122.01, 24.78)]),
    ('amis', 7980, 7971, 1, [(122.01, 24.61), (122.15, 24.28), (121.99, 23.93), (121.68, 23.65)]),
    ('atolan', 8025, 8028, 1, [(121.71, 23.45), (121.69, 23.18), (121.43, 22.92)]),
    ('puyuma', 7972, 8034, 1, [(121.24, 22.7), (121.21, 22.53), (121.05, 22.40)]),
    ('quanzhou', 3360, 7992, 2, [(119.11, 24.84), (119.33, 24.65), (119.76, 24.63), (120.27, 24.73)]),
    ('ishigaki', 8067, 683, 2, [(122.43, 24.91), (122.99, 24.84), (123.36, 24.72), (123.74, 24.54)]),
    ('dawu', 8034, 7224, 1, [(121.08, 22.26), (121.43, 21.67), (122.29, 20.37), (122.03, 19.34), (121.58, 18.84)]),
]



# Coastal pilot stations, in longitude and latitude. Riverine centres use a
# harbour in their own market. Turns, hulls and sight cells are audited below.
PASSAGES = [
    ('zhejiang',3988,2872,2,[(122.05,29.52),(122.14,29.29),(122.03,28.86),(121.82,28.33)]),
    ('min_yue',3360,3716,2,[(118.96,24.65),(118.58,24.16),(117.71,23.5),(116.51,22.61),(115.76,22.54)]),
    ('champa',5708,7737,3,[(109.69,17.75),(111.05,17.23),(110.55,15.53),(109.79,14.26)]),
    ('pahang',7743,12633,3,[(109.78,12.11),(109.14,10.45),(107.1,8.35),(105.02,6.42),(103.76,4.24)]),
    ('khmer_gulf',7773,12515,1,[(104.43,10.04),(103.68,9.78),(102.68,10.77),(101.79,12.21)]),
    ('siam',12496,11031,2,[(100.73,12.77),(100.53,11.28),(100.65,9.24),(101.23,7.19)]),
    ('arakan',11970,11017,1,[(91.55,22.29),(91.42,21.6),(91.86,20.72),(92.68,20.14)]),
    ('irrawaddy',12349,12691,2,[(96.32,16.22),(96.19,14.01),(95.73,11.21),(96.15,8.05),(97.27,5.49)]),
    ('bengal',11998,12697,3,[(88.68,21.41),(89.29,18.38),(90.73,14.7),(91.45,10.67),(92.58,7.22),(95.13,5.89)]),
    ('pasai',12691,11030,2,[(97.46,5.39),(98.4,5.29),(99.63,4.42),(100.94,3.04),(101.99,2.1)]),
    ('karimata',12960,13517,3,[(104.39,1.34),(105.81,1.17),(107.76,-.07),(108.49,-1.47),(109.08,-3.56),(110.58,-5.58),(111.94,-6.57)]),
    ('sunda',12908,13486,2,[(106.12,-3.76),(106.55,-4.23),(106.89,-5.25),(106.86,-5.91)]),
    ('clove',13475,13590,3,[(123.39,-4.79),(124.93,-4.19),(125.61,-3.18),(126.2,-2.68),(126.51,-1.74),(126.65,.21),(127.09,.79)]),
    ('makassar',13405,13325,2,[(119.16,-5.28),(118.29,-4.57),(117.28,-2.72),(116.59,-1.93)]),
    ('sabah',13002,7434,2,[(118.43,5.94),(118.86,6.52),(119.63,6.84),(120.48,6.59)]),
    ('natuna',12653,12988,2,[(103.79,3.21),(106.88,4.27),(109.97,4.51),(113.08,5.07),(114.82,5.27)]),
    ('tenasserim',12373,12548,1,[(97.45,15.77),(97.48,14.62),(97.35,12.98),(97.29,11.95),(98.08,11.08)]),
    ('kedah',11029,12634,1,[(100.03,5.65),(99.98,5.12),(100.33,4.42),(100.63,3.68)]),
    ('patani',11031,12625,1,[(101.43,7.14),(102.18,6.85),(103.18,6.16),(103.62,4.79)]),
    ('riau',11030,12664,1,[(102.25,2.01),(102.58,1.83),(102.84,1.62)]),
    ('gulf_of_martaban',12349,12301,1,[(96.47,16.33),(96.78,16.34),(96.95,16.59),(97.03,16.89)]),
    ('banda',13590,13621,2,[(127.14,.6),(126.89,-1.01),(127.52,-2.11),(130.12,-2.45),(131.49,-3.3),(130.26,-4.41)]),
    ('madura',13481,13405,2,[(113.58,-6.69),(115.54,-6.14),(117.29,-6.12),(119.12,-5.62)]),
    ('flores',13405,13475,2,[(119.16,-5.79),(120.11,-6.68),(121.89,-6.67),(123.17,-5.88),(123.38,-5.08)]),
    ('java_sea',13486,13516,1,[(107.04,-5.83),(108.73,-5.81),(110.35,-5.95),(111.41,-6.56)]),
    ('hainan_east',1356,1176,1,[(111.23,19.74),(111.27,19.44),(110.99,18.86),(110.71,18.62)]),
    ('ningbo',1580,3988,2,[(122.03,31.12),(122.83,30.68),(122.78,29.94),(122.34,29.51)]),
    ('fuzhou_coast',3892,1007,2,[(120.88,27.39),(120.91,27.13),(120.66,26.68),(120.06,26.06)]),
    ('canton',3716,5020,1,[(115.59,22.43),(115.31,22.32),(114.88,22.38),(114.56,22.33)]),
    ('rakhine',11017,12274,1,[(92.78,19.74),(93.36,18.94),(93.81,17.79),(94.33,17.1)]),
    ('lamuri',12697,12720,2,[(94.99,5.55),(94.82,5.15),(95.12,4.35),(95.95,3.82),(96.51,3.49)]),
    ('santubong',13116,12988,1,[(110.48,2.01),(110.83,3.09),(112.91,4.59),(114.66,5.09)]),
]

# Replace the old horizon placeholders with operating Ming ports. Terminals
# share open water with the original pilot marks, except the Taiwan Strait
# which now turns north toward the southern Fujian coast.
def passages():
    for name,start,end,kind,way in sea.VOYAGES:
        if name == 'shandong':
            end = 1952
            way = way[:-1] + [(-976,1278)]
        elif name == 'jeju':
            start = 1372
        elif name == 'taiwan_strait':
            end = 3360
            way = way[:-1]+[(-1420,3083),(-1551,3103)]
        elif name == 'fujian':
            end = 3892
        yield name,start,end,kind,way
    yield from VOYAGES
    yield from PASSAGES


def build(world, chart):
    rows = [chart.route(*v) for v in passages()]
    for r in rows[len(rows)-len(PASSAGES):]:
        assert {r['from'],r['to']} <= chart.opening, r['id']
    sea.divide_channels(rows)
    max_turn = 0.
    for row in rows:
        path = np.asarray(row['points'])[:,:2]
        bearing = np.unwrap(np.arctan2(*np.diff(path,axis=0).T[::-1]))
        turn = np.degrees(np.abs(np.diff(bearing))).max()
        max_turn = max(max_turn,turn)
        assert turn < 9 and row['width'] >= 9, (row['id'],turn,row['width'])
        for key,index in [('from',0),('to',-1)]:
            # Moor outside the bay in narrow or island-studded approaches.
            distance = np.linalg.norm(path[index]-chart.piers[row[key]])
            assert distance <= 120, (row['id'],row[key],distance)
    print(f'Maximum turn {max_turn:.2f} degrees')
    # The original compiler takes two paths. Keep the Japan campaign and
    # its existing lane definitions untouched by staging its inputs.
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        base = Path(tmp)
        local = base/'data/scenarios/japan_1400'
        local.mkdir(parents=True)
        index = {k:{'water':p['water']} for k,p in world['provinces'].items()}
        stub = dict(provinces=index,region_modules=world['region_modules'])
        (local/'campaign.json').write_text(json.dumps(stub),encoding='utf8')
        original = fleet.ROOT, fleet.SRC
        try:
            fleet.ROOT, fleet.SRC = base, base/'routes.json'
            fleet.SRC.write_text(json.dumps(dict(schema=1,routes=rows)),encoding='utf8')
            return bind(chart,world,*fleet.compile_fleet())
        finally:
            fleet.ROOT, fleet.SRC = original


def bind(chart, world, blob, header):
    n, ni = header['vertices'], header['indices']
    payload = bytearray(blob[12+struct.unpack_from('<I',blob,8)[0]:])
    vertices = np.frombuffer(payload,'<f4',count=2*n).reshape(-1,2)
    colors = np.frombuffer(payload,'<f4',count=4*n,offset=16*n).reshape(-1,4)
    tracks = np.frombuffer(payload,'<f4',offset=32*n+4*ni).reshape(-1,4)
    cells = chart.assign(np.vstack([vertices,tracks[:,:2]]))
    used, indices = np.unique(cells,return_inverse=True)
    assert len(used)<256
    colors[:,1] = (indices[:n]+1)/255.
    tracks[:,3] = indices[n:]+1+np.modf(tracks[:,3])[0]
    for route in header['routes']:
        a,b = (world['provinces'][route[k]]['market'] for k in ('from','to'))
        assert a in world['market_centres'] and b in world['market_centres']
        route['pair'] = '|'.join(sorted((a,b))) if a!=b else ''
    header.update(seas=['']+[chart.ids[i] for i in used],sea_divisor=255,
                  sha256=hashlib.sha256(payload).hexdigest())
    meta = json.dumps(header,separators=(',',':'),ensure_ascii=True).encode()
    return b'WCFLEET1'+struct.pack('<I',len(meta))+meta+payload, header


def passage_index(rows,provinces):
    entries=[]
    for row in rows:
        meta={k:row[k] for k in ('id','from','to')}
        meta['origin']=provinces[meta['from']]['market']
        meta['destination']=provinces[meta['to']]['market']
        entries.append(json.dumps(meta, separators=(',',':')))
    return '[\n  '+',\n  '.join(entries)+'\n]\n'

def check(chart, blob, header):
    n = 2*len(header['routes'])
    samples = np.frombuffer(blob[-n*header['columns']*16:],dtype='<f4').reshape(n,header['columns'],4)
    lines = geo.linestrings(samples[:,:,:2])
    assert geo.is_simple(lines).all()
    assert geo.contains(chart.ocean,lines).all()
    assert chart.hazards.query(lines,predicate='intersects').size==0
    coast = min(chart.widths(row[:,:2]).min() for row in samples)
    passing = min(a.distance(b) for a,b in zip(lines[::2],lines[1::2]))
    # Only neighbouring routes need an exact pairwise distance check.
    lane = geo.STRtree(lines)
    i,j = lane.query(lines,predicate='dwithin',distance=22.)
    near = i//2 < j//2
    separation = geo.distance(lines[i[near]],lines[j[near]]).min(initial=22.)
    print(f'{n//2} passages, {n} tracks. Clearance {coast:.2f}, passing {passing:.2f}, other routes {separation:.2f}')
    assert coast>5.3 and passing>6.8 and separation>11.
    assert samples[:,:,2].min()>=0 and samples[:,:,2].max()<=1
    assert np.rint(samples[:,:,3]).max()<len(header['seas'])
    assert all(r['from'] in chart.piers and r['to'] in chart.piers for r in header['routes'])
    print(f"{len(header['seas'])-1} water cells, {header['vertices']} ribbon vertices, {len(blob)} bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    world = sea.read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json')
    chart = Chart(ROOT/'data',world)
    blob, header = build(world,chart)
    check(chart,blob,header)
    index = passage_index(header['routes'],world['provinces']).encode()
    if args.check:
        if PASSAGE_INDEX.read_bytes()!=index:
            raise ValueError('Rebuild frontier/merchant_passages.json')
        if OUT.read_bytes()!=blob:
            raise ValueError('Rebuild frontier/merchant_fleet.bin')
    else:
        OUT.write_bytes(blob)
        PASSAGE_INDEX.write_bytes(index)
        from scenery_cache_manifest import refresh
        refresh(ROOT, ('merchant_shipping',))


if __name__ == '__main__':
    main()
