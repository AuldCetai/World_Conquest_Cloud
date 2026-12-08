"""Preserve BEFORE cached coastline/lake support during the v228 remesh.
Do not restore authoritative-core slivers into old raster voids: the paired GPU
contract requires the established physical fill footprint to stay unchanged.
"""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.east_v228 import STAGE,MAP
from tools import us_states_v186 as mesh
from tools.regional_mesh_bake import bake
original=mesh.remesh_cache
def exact_source_support(source,*args,**kwargs):
 frozen=dict(source,polygons=dict(source['polygons'])|source['land_raster_cache']['polygons'])
 return original(frozen,*args,**kwargs)
mesh.remesh_cache=exact_source_support
try:bake(ROOT,STAGE,'v228_source_support',map_id=MAP,build_borders=False)
finally:mesh.remesh_cache=original
p=STAGE/'report.json';r=json.loads(p.read_text());r['raster_support_policy']='Retain existing cached coast/lake support; do not restore subpixel authoritative-core slivers. Original unchanged-union and GPU thresholds remain enforced.';p.write_text(json.dumps(r,separators=(',',':'))+'\n')
