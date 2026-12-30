"""Offline shared drawing cache. Does not edit provinces, rings or adjacency."""
import hashlib, json, struct, sys, zlib
from collections import defaultdict
from pathlib import Path
import numpy as np
import shapely as g
from regional_density_rebuild import boundaries
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_bytes())
def main():
    w=read(ROOT/'data/scenarios/japan_1400/campaign_frontier.json')
    source=ROOT/'data/scenarios/japan_1400/polygons_current.json'
    raw=read(source).get('polygons',{})
    original_rows=[]
    sources={str(source.relative_to(ROOT)):hashlib.sha256(source.read_bytes()).hexdigest()}
    for spec in w['region_modules']:
        path=ROOT/spec['geometry'].removeprefix('res://');book=read(path)
        original_rows.extend(book.get('render_edges',[]))
        raw.update(book.get('polygons',{}));sources[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    cells={}
    for id,rings in raw.items():
        if id not in w['provinces']:continue
        pieces=[g.Polygon(r) for r in rings if len(r)>=3]
        shape=g.union_all([g.make_valid(p) for p in pieces])
        if not shape.is_empty:cells[id]=shape
    assert set(cells)==set(w['provinces']),(len(cells),len(w['provinces']))
    print('Loaded',len(cells),'unchanged province outlines',flush=True)
    rows,_=boundaries(cells)
    original_count=len(rows)
    grouped=defaultdict(list)
    for r in rows:grouped[(r[4],r[5])].append([r[:2],r[2:4]])
    rows=[]
    for pair,segments in grouped.items():
        merged=g.line_merge(g.MultiLineString(segments))
        for line in g.get_parts(merged):
            points=np.asarray(g.simplify(line,.01,preserve_topology=False).coords)
            rows.extend([*a,*b,*pair] for a,b in zip(points,points[1:]) if np.linalg.norm(b-a)>.00001)
    interfaces=[r for r in rows if r[5] and not w['provinces'][r[4]].get('water') and not w['provinces'][r[5]].get('water') and w['provinces'][r[4]].get('region_pack','japan')!=w['provinces'][r[5]].get('region_pack','japan')]
    tree=g.STRtree([g.LineString([r[:2],r[2:4]]) for r in interfaces])
    kept=[];removed=0
    for begin in range(0,len(original_rows),10000):
        batch=original_rows[begin:begin+10000]
        lines=g.linestrings(np.asarray([[[r[0],r[1]],[r[2],r[3]]] for r in batch]))
        hits=tree.query(lines,predicate='dwithin',distance=.02);near=defaultdict(list)
        for i,j in zip(*hits):near[int(i)].append(int(j))
        for i,r in enumerate(batch):
            cross=bool(r[5]) and not w['provinces'][r[4]].get('water') and not w['provinces'][r[5]].get('water') and w['provinces'][r[4]].get('region_pack','japan')!=w['provinces'][r[5]].get('region_pack','japan')
            overlap=False
            if i in near:
                clip=g.union_all(g.buffer(tree.geometries[near[i]],.012))
                overlap=g.length(g.intersection(lines[i],clip))>=g.length(lines[i])*.5
            if cross or overlap:removed+=1
            else:kept.append(r)
    rows=kept+interfaces
    print('Repair only interfaces:',len(interfaces),'replacing',removed,'old records',flush=True)
    print('Retained drawing segments' ,len(rows),'from',original_count,flush=True)
    ids=list(cells);index={id:i for i,id in enumerate(ids)}
    packed=np.asarray([[*r[:4],index[r[4]],index.get(r[5],-1)] for r in rows],dtype='<f4').tobytes()
    dest=ROOT/'data/regions/shared_borders_v298.bin.z';dest.write_bytes(zlib.compress(packed,6))
    manifest={'version':1,'ids':ids,'count':len(rows),'uncompressed_bytes':len(packed),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'sources':sources}
    (ROOT/'data/regions/shared_borders_v298.json').write_text(json.dumps(manifest,separators=(',',':'))+'\n')
    cross=sum(bool(r[5]) and w['provinces'][r[4]].get('region_pack','japan')!=w['provinces'][r[5]].get('region_pack','japan') for r in rows)
    summary={'locations':len(cells),'drawing_segments':len(rows),'cross_generation_segments':cross,'previous_segments':len(original_rows),'replaced_interface_segments':removed,'new_interface_segments':len(interfaces),'unsimplified_segments':original_count,'drawing_tolerance_map_units':.01,'maximum_deviation_at_16x_pixels':.16,'geometry_changed':False,'connections_changed':False,'compressed_bytes':dest.stat().st_size}
    (ROOT/'reports/v298_border_cache.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary,flush=True)
if __name__=='__main__':main()
