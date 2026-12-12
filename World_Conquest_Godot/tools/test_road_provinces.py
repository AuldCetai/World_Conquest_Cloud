"""Independent geometry QA for the province-clipped retained road cache."""
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
import shapely
from shapely.geometry import Polygon

ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/'data/scenarios/japan_1400'


def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))


def main():
    checks=[]
    def check(value,message):
        checks.append((bool(value),message))
        if not value:print('FAIL',message)
    config=load(SCENARIO/'road_provinces.json')
    raw=load(SCENARIO/'polygons.json')['polygons']
    blob=(SCENARIO/'road_provinces.bin').read_bytes()
    check(blob[:8]==b'WRPV\x01\x00\x00\x00','binary schema')
    check(hashlib.sha256(blob).hexdigest()==config['binary_sha256'],'binary digest')
    for name,value in config['source_sha256'].items():
        check(hashlib.sha256((SCENARIO/name).read_bytes()).hexdigest()==value,'source digest '+name)
    shapes=[shapely.union_all([shapely.make_valid(Polygon(r)) for r in raw[pid] if len(r)>2]) for pid in config['province_ids']]
    totals={}
    for section in config['meshes']:
        n,m=struct.unpack_from('<II',blob,section['offset'])
        rows=np.frombuffer(blob,dtype='<f4',count=n*6,offset=section['offset']+8).reshape(-1,6)
        indices=np.frombuffer(blob,dtype='<u4',count=m,offset=section['offset']+8+n*24)
        check(np.isfinite(rows).all() and indices.max()<n,'finite vertices and valid indices '+section['name'])
        triangles=rows[indices].reshape(-1,3,6)
        province=triangles[:,:,4].astype(int)
        check(np.all(province==province[:,0,None]),'every triangle has one actual province '+section['name'])
        check(np.all((province>=0)&(province<len(shapes))),'all province indices valid '+section['name'])
        cross=triangles[:,1,:2].astype(float)-triangles[:,0,:2];other=triangles[:,2,:2].astype(float)-triangles[:,0,:2]
        areas=np.abs(cross[:,0]*other[:,1]-cross[:,1]*other[:,0])*.5
        check(np.all(areas>0),'all rendered triangles nondegenerate '+section['name'])
        # Float32 coordinates can move boundary vertices by ~0.00012 world unit.
        geometries=shapely.polygons(triangles[:,:,:2].astype(float))
        own=np.asarray([shapes[i].buffer(.0003) for i in province[:,0]],dtype=object)
        check(np.all(shapely.covers(own,geometries)),'entire road width follows its province, including crossings '+section['name'])
        uv=rows[:,2:4]
        cap=rows[:,5]>0
        check(np.all(np.abs(uv[~cap,0])<=1.00001) and np.all(np.linalg.norm(uv[cap],axis=1)<=1.00001),'original curved strip and cap UV bounds '+section['name'])
        check(section['outside_province_area']<.002,'only microscopic source fragments outside raw land were clipped '+section['name'])
        totals[section['name']]={'vertices':n,'triangles':m//3,'area':float(areas.sum())}
    result={'checks':len(checks),'passed':sum(v for v,_ in checks),'failures':[s for v,s in checks if not v],'meshes':totals}
    print(json.dumps(result));return not result['failures']


if __name__=='__main__':raise SystemExit(0 if main() else 1)
