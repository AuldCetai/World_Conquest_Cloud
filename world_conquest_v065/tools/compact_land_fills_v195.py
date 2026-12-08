"""Compact new cached fill parts; keep province borders and physical support.

Authoring-only: remove internal tessellation vertices left by old clip overlays,
then encode hole-free polygons. No runtime unions, asset changes or new borders.
"""
import copy,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.southern_prototype_v185 import fill_support,dump
from tools.compact_water_v160 import encode_compact
STAGE=ROOT/'validation_current/europe_v195_candidate'

def compact(rings):
 before=fill_support(rings);clean=before.simplify(1e-10,preserve_topology=True);encoded=encode_compact(clean)
 estimate=lambda values:sum(max(0,len(r)-2)for r in values)
 if estimate(encoded)>=estimate(rings):return rings,dict(changed=False,area_error=0.,boundary_error=0.)
 after=fill_support(encoded);area=before.symmetric_difference(after).area
 if area>1e-8:return rings,dict(changed=False,area_error=area,boundary_error=None)
 distance=before.boundary.hausdorff_distance(after.boundary)
 if distance>1e-8:return rings,dict(changed=False,area_error=area,boundary_error=distance)
 return encoded,dict(changed=True,area_error=area,boundary_error=distance)

def main():
 path=STAGE/'maps/world_1400/province_polygons.json';report_path=STAGE/'report.json';report=json.loads(report_path.read_text(encoding='utf-8'));rec=report['maps'][0];assert not rec.get('fill_compaction')
 payload=json.loads(path.read_text(encoding='utf-8'));cache=payload['land_raster_cache'];stats=[];estimate=lambda rs:sum(max(0,len(r)-2)for r in rs)
 total_before=total_after=0;names=rec['all_changed_ids']
 for i,n in enumerate(names):
  original=cache['polygons'][n];new,audit=compact(original);total_before+=estimate(original);total_after+=estimate(new);cache['polygons'][n]=new;stats.append(dict(province=n,**audit))
  if i%100==0:print('Compact fill',i,'/',len(names),flush=True)
 rec['fill_compaction']=dict(changed=sum(q['changed']for q in stats),estimated_triangles_before=total_before,estimated_triangles_after=total_after,maximum_area_error=max(q['area_error']for q in stats if q['changed']),maximum_boundary_error=max(q['boundary_error']for q in stats if q['changed']),area_limit_per_province=1e-8,boundary_limit=1e-8,province_borders_unchanged=True,audits=stats)
 dump(path,payload);dump(report_path,report);print({k:v for k,v in rec['fill_compaction'].items()if k!='audits'},flush=True)

if __name__=='__main__':main()
