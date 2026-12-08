import json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path('.').resolve()))
from tools.regional_mesh_bake import bake
from tools.southward_v216 import dump
root=Path('.').resolve();base=root/'validation_current/cleanup_v221_world_1400_candidate';patch=root/'validation_current/breton_v221_candidate';bake(base,patch,'v221',map_id='world_1400');a=json.loads((base/'report.json').read_text());b=json.loads((patch/'report.json').read_text());a['national_fronts']['cartographic_fits']+=b['national_fronts']['cartographic_fits'];a['premerge_changed_ids']=sorted(set(a['premerge_changed_ids'])|set(b['changed_ids']));a['changed_ids']=sorted(set(a['changed_ids'])|set(b['changed_ids']));a['states'].update(dict.fromkeys(b['changed_ids'],'France'));a['bret_precision']=1e-9;a['borders']=b['borders'];a['breton_fill_components']=b['fill_components'];shutil.copyfile(patch/'maps/world_1400/province_polygons.json',base/'maps/world_1400/province_polygons.json');dump(base/'report.json',a);print('Final Breton reconstruction merged into cleanup candidate',flush=True)
