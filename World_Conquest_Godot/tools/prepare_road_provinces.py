"""Clip unchanged Japan road strips to actual provinces, retaining curved UVs.

Offline pipeline using requirements-import.txt. No changes to roads.json or
simulation. The compact render cache is deterministic and separately hashed.
"""
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
import shapely
from shapely.geometry import Polygon
import mapbox_earcut

ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/'data/scenarios/japan_1400'


def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def triangles(roads,padding):
    result=[];uvs=[];caps={}
    for row in roads['edges']:
        points=np.asarray(row['points'],dtype=float)
        keep=np.r_[True,np.sum(np.diff(points,axis=0)**2,axis=1)>1e-8]
        points=points[keep]
        if len(points)<2:continue
        radius=row['width_map_units']*.5+padding
        delta=np.diff(points,axis=0);delta/=np.linalg.norm(delta,axis=1)[:,None]
        before=np.vstack((delta[0],delta));after=np.vstack((delta,delta[-1]))
        tangent=before+after
        lengths=np.linalg.norm(tangent,axis=1)
        tangent[lengths<.001]=after[lengths<.001]
        tangent/=np.linalg.norm(tangent,axis=1)[:,None]
        normal=np.column_stack((-tangent[:,1],tangent[:,0]))*radius
        sides=np.stack((points-normal,points+normal),axis=1)
        for i in range(1,len(points)):
            a,b,c,d=sides[i-1,0],sides[i-1,1],sides[i,0],sides[i,1]
            result.extend(([a,b,c],[c,b,d]));uvs.extend(([-1,0,1,0,-1,0,0],[-1,0,1,0,1,0,0]))
        for p in (points[0],points[-1]):caps[tuple(p)]=max(radius,caps.get(tuple(p),0))
    for p,radius in sorted(caps.items()):
        point=np.array(p)
        for i in range(8):
            a=np.array([np.cos(i*np.pi/4),np.sin(i*np.pi/4)])
            b=np.array([np.cos((i+1)*np.pi/4),np.sin((i+1)*np.pi/4)])
            result.append([point,point+a*radius,point+b*radius]);uvs.append([0,0,a[0],a[1],b[0],b[1],1])
    tri=np.asarray(result)
    uv=np.asarray(uvs)
    a,b=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]
    nonzero=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>1e-12
    return tri[nonzero],uv[nonzero]


def polygon_parts(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    return [p for child in getattr(g,'geoms',[]) for p in polygon_parts(child)]


def clip(tri,uv,shapes):
    geoms=shapely.polygons(tri)
    index=shapely.STRtree(shapes)
    pairs=index.query(geoms,predicate='intersects')
    by_triangle=[[] for _ in tri]
    for t,p in pairs.T:by_triangle[t].append(int(p))
    chunks=[];lost=0.;crossed=0
    for t,candidates in enumerate(by_triangle):
        if len(candidates)==1 and shapes[candidates[0]].covers(geoms[t]):
            p=candidates[0]
            chunks.append(np.column_stack((tri[t],uv[t,:6].reshape(3,2),np.full(3,p),np.full(3,uv[t,6]))))
            continue
        crossed+=1
        remaining=geoms[t]
        origin=tri[t,0]
        matrix=np.column_stack((tri[t,1]-origin,tri[t,2]-origin))
        inverse=np.linalg.inv(matrix)
        original_uv=uv[t,:6].reshape(3,2)
        for p in sorted(candidates):
            section=remaining.intersection(shapes[p])
            for poly in polygon_parts(section):
                if poly.area<1e-12:continue
                rings=[np.asarray(poly.exterior.coords)[:-1]]+[np.asarray(r.coords)[:-1] for r in poly.interiors]
                vertices=np.vstack(rings)
                ends=np.cumsum([len(r) for r in rings],dtype=np.uint32)
                indices=mapbox_earcut.triangulate_float64(vertices,ends)
                if not len(indices):continue
                weights=(vertices-origin)@inverse.T
                interpolated=original_uv[0]+weights[:,0:1]*(original_uv[1]-original_uv[0])+weights[:,1:2]*(original_uv[2]-original_uv[0])
                records=np.column_stack((vertices,interpolated,np.full(len(vertices),p),np.full(len(vertices),uv[t,6])))
                chunks.append(records[indices])
            remaining=remaining.difference(shapes[p])
            if remaining.is_empty:break
        lost+=remaining.area
    records=np.concatenate(chunks).astype('<f4')
    # Clipping may leave sub-pixel slivers whose vertices become collinear
    # after the actual renderer's Float32 rounding. Never ship null triangles.
    groups=records.reshape(-1,3,6)
    a=groups[:,1,:2].astype(float)-groups[:,0,:2]
    b=groups[:,2,:2].astype(float)-groups[:,0,:2]
    valid=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>1e-9
    records=groups[valid].reshape(-1,6)
    unique,indices=np.unique(records,axis=0,return_inverse=True)
    return unique.astype('<f4'),indices.astype('<u4'),{'clipped_source_triangles':crossed,'outside_province_area':lost,'source_triangles':len(tri)}


def main():
    roads=load(SCENARIO/'roads.json');world=load(SCENARIO/'map.json');raw=load(SCENARIO/'polygons.json')['polygons']
    ids=sorted(pid for pid in raw if not world['provinces'].get(pid,{}).get('water',False))
    shapes=[shapely.union_all([shapely.make_valid(Polygon(r)) for r in raw[pid] if len(r)>2]) for pid in ids]
    binary=bytearray(b'WRPV'+struct.pack('<I',1));meshes=[]
    for name,padding in [('shoulders',.06),('surface',0.)]:
        tri,uv=triangles(roads,padding)
        vertices,indices,qa=clip(tri,uv,shapes)
        offset=len(binary)
        binary+=struct.pack('<II',len(vertices),len(indices))+vertices.tobytes()+indices.tobytes()
        meshes.append({'name':name,'offset':offset,'vertices':len(vertices),'indices':len(indices),**qa})
    target=SCENARIO/'road_provinces.bin';target.write_bytes(binary)
    metadata={'schema':1,'map_id':'japan_1400','binary':'res://data/scenarios/japan_1400/road_provinces.bin','binary_sha256':sha(target),'province_ids':ids,'record_floats':6,'record_fields':['x','y','u','v','province_index','round_cap'],'meshes':meshes,'paved_threshold':6,'source_sha256':{name:sha(SCENARIO/name) for name in ['roads.json','polygons.json','map.json']},'method':'Original bounded curved strip/cap triangles clipped to raw province polygons; interpolated original UV; stable ID overlap tie break.'}
    metadata['road_count']=len(roads['edges'])
    metadata['point_count']=sum(len(e['points']) for e in roads['edges'])
    (SCENARIO/'road_provinces.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps({'bytes':len(binary),'meshes':meshes,'provinces':len(ids)}))


if __name__=='__main__':main()
