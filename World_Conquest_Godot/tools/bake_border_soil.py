"""Join the two inland terrain surveys using the same joint as the political map."""
import json,struct
from collections import defaultdict
from pathlib import Path
import numpy as np
import shapely as g

BASE=Path(__file__).resolve().parents[1]/'data'
def load(p): return json.loads((BASE/p).read_bytes())
def bake():
    ps=load('scenarios/japan_1400/campaign_frontier.json')['provinces']
    sets=defaultdict(list)
    districts=defaultdict(set)
    for x,y,u,v,a,b in load('regions/seaways/geometry.json')['render_edges']:
        if not b:continue
        if ps[b].get('region_pack')=='frontier': a,b=b,a
        if ps[a].get('region_pack')!='frontier' or ps[b].get('region_pack')!='ming': continue
        key=ps[a]['frontier_chart']
        sets[key].append(((x,y),(u,v)))
        districts[key].add(b)
    mainland=load('regions/ming/geometry.json')['polygons']
    with (BASE/'regions/frontier/border_soil.bin').open('wb') as out:
        out.write(b'SOIL')
        for key in ['north','vietnam']:
            path=g.MultiLineString(sets[key])
            # Clip the transition to inland surfaces. The outer coast keeps
            # its original animation and no new silhouettes cover the sea.
            district=g.union_all([g.Polygon(p) for i in sorted(districts[key]) for p in mainland[i]],grid_size=.0001)
            near=g.buffer(path,3.8,quad_segs=3)
            far=g.buffer(path,10.5,quad_segs=3)
            bands=[near.intersection(district),g.difference(far,near).intersection(district)]
            data=[]
            tree=g.STRtree(g.get_parts(path))
            for band in bands:
                vertices=g.get_coordinates(g.constrained_delaunay_triangles(band)).reshape(-1,4,2)[:,:3].reshape(-1,2)
                pts=g.points(vertices)
                dist=g.distance(pts,tree.geometries.take(tree.nearest(pts)))
                data.append(np.column_stack((vertices,np.clip((10.5-dist)/6.7,0.,1.))))
            values=np.vstack(data).astype('<f4')
            print(key,len(sets[key]),len(values))
            out.write(struct.pack('<I',len(values)))
            out.write(values.tobytes())
if __name__=='__main__':bake()

