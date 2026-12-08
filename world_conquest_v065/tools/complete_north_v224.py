"""Complete v224 shared fronts after the initial cohort partition; no scope exemptions."""
import copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.north_v224 import STAGE,MAP,mesh,repair_fragments,exact_pack
from tools.validate_north_v224 import rows
from tools.southward_v216 import dump
from core.map_editor_document import MapDocument
from shapely.geometry import Point
from tools import national_only_v220 as national,regional_rebuild_v219 as support

def main():
 d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');oldrows=copy.deepcopy(d.rows);original=d.geometry
 d.rows=rows(STAGE/f'maps/{MAP}/wc_world_map.txt');d.geometry=json.loads((STAGE/f'maps/{MAP}/province_polygons.json').read_text(encoding='utf-8'));a=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
 assert not a.get('cohort_front_completion'),'Already completed'
 for k in d.catalogs:d.catalogs[k]=json.loads((STAGE/'data/scenarios'/k).read_text(encoding='utf-8'))
 zones={c:mesh.geometry(v) for c,v in a['modern_domains'].items()};saved=national.replace_front
 limits=[(Point(*map(float,d.rows[p][2:4])),mesh.geometry(original['polygons'][parent]).area/len(ids)*1.65) for parent,ids in a['repair_cohorts'].items() for p in ids]
 def constrain(x,y,line,guide,anchors,*args,**kw):
  out=saved(x,y,line,guide,anchors,*args,**kw)
  if out is None:return None
  for source,target in zip((x,y),out[0]):
   if len(mesh.parts(target))>len(mesh.parts(source)) or (source.area<180 and target.area>180):return None
   if any(source.covers(anchor) and target.area>limit for anchor,limit in limits):return None
   candidates=[c for c,z in zones.items() if source.difference(z).area<1e-7]
   if candidates and not any(target.difference(zones[c]).area<1e-7 for c in candidates):return None
  return out
 national.replace_front=constrain
 try:
  old=a['national_fronts'];exclude=[e['provinces'] for e in old['geographic_fits']+old['cartographic_fits']];allocation=a['allocation_states']
  extra=national.rebuild(d,selected=a['selected_ids'],precision=1e-9,exclude_pairs=exclude,pair_filter=lambda p,q:d.rows[p][4]!=d.rows[q][4] or (p in allocation and q in allocation and allocation[p]!=allocation[q]))
 finally:national.replace_front=saved
 old['cartographic_fits'].extend(extra['cartographic_fits']);old['changed_ids']=sorted(set(old['changed_ids'])|set(extra['changed_ids']));changed=set(a['changed_ids'])|set(extra['changed_ids']);added=changed-set(a['changed_ids'])
 a.update(changed_ids=sorted(changed),original_ids=sorted(set(a['original_ids'])|added),front_neighbours=sorted(set(a['front_neighbours'])|added),bake_groups=[sorted(changed)],cohort_front_completion=extra)
 for p in added:a['states'][p]='Front neighbour'
 repair_fragments(d,a,original)
 for p,ids in a['repair_cohorts'].items():assert max(mesh.geometry(d.geometry['polygons'][q]).area for q in ids)<=mesh.geometry(original['polygons'][p]).area/len(ids)*1.65
 support.STAGE=STAGE;shapes={p:mesh.geometry(v) for p,v in d.geometry['polygons'].items()};support.update_links(d,oldrows,changed,shapes,a,original);support.update_catalogs(d,oldrows,changed,shapes,a,release='v224');d.validate()
 dump(STAGE/f'maps/{MAP}/province_polygons.json',d.geometry);(STAGE/f'maps/{MAP}/wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(STAGE/'report.json',a)
 for k,v in d.catalogs.items():dump(STAGE/'data/scenarios'/k,v)
 print('Cohort-edge completion:',len(extra['cartographic_fits']),'additional chains; total',len(old['cartographic_fits']),flush=True)
if __name__=='__main__':main()
