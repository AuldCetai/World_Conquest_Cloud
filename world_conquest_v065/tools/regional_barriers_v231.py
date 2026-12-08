"""Conservative whole-province high-ground screen for v231 candidates."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import shapely
from shapely.strtree import STRtree
from tools.regional_rebuild_v231 import stage_for,is_land,blocked
from tools.us_states_v186 import geometry
from tools.validate_regional_rebuild_v231 import read_rows
from tools.southward_v216 import dump

def screen(map_id,apply=False):
 stage=stage_for(map_id);report=json.loads((stage/'report.json').read_text(encoding='utf-8'));rows=read_rows(stage/f'maps/{map_id}/wc_world_map.txt');payload=json.loads((stage/f'maps/{map_id}/province_polygons.json').read_text(encoding='utf-8'))
 names=sorted(report['modern_country_of']);shapes=[geometry(payload['polygons'][p]) for p in names];tree=STRtree(shapes)
 samples=np.loadtxt(ROOT/'data/scenarios/references/elevation_0_5_degree.csv',delimiter=',',skiprows=2);lat,lon,height=samples.T;lon=np.where(lon>180,lon-360,lon)
 ref=json.loads((ROOT/'data/regional_georeference.json').read_text())[map_id]
 x=((lon+180)*3000/360-ref['x_offset'])/ref['x_scale'];y=((90-lat)*1620/180-ref['y_offset'])/ref['y_scale']
 matches=tree.query(shapely.points(x,y),predicate='intersects');values={p:[] for p in names}
 for point,index in matches.T:values[names[int(index)]].append(float(height[point]))
 records=[]
 for i,p in enumerate(names):
  v=values[p]
  if not v:continue
  records.append(dict(province=p,region=report['states'][p].split('@')[0],area=shapes[i].area,mean=sum(v)/len(v),maximum=max(v),above1500=sum(h>=1500 for h in v)/len(v),samples=len(v)))
 dump(stage/'elevation_screen.json',records)
 if not apply:
  print(json.dumps(sorted(records,key=lambda v:-v['mean'])[:20],indent=2));return
 countries=json.loads((stage/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'));markets=json.loads((stage/'data/scenarios/historical_markets.json').read_text(encoding='utf-8'))
 protected={c.get('capital_provinces',{}).get(map_id) for c in countries['countries']}|{h['province'] for h in markets['maps'][map_id]}
 added=report.get('new_impassable',[])
 # Recover an existing staged barrier when resuming from a raster checkpoint;
 # never create a second barrier just because an older report omitted its audit.
 existing={v['province'] for v in added}
 for v in records:
  row=rows[v['province']];props=json.loads(row[12])
  if blocked(row) and str(props.get('source','')).startswith(report['release']+' ') and v['province'] not in existing:
   local=[q['area'] for q in records if q['region']==v['region']]
   added.append(dict(**v,minimum_normal_area=float(np.median(local))*.65,alternate_routes_preserved=True,resumed_existing_barrier=True))
 for region in report['budgets']:
  if any(v['region']==region for v in added):continue
  local=[v for v in records if v['region']==region]
  if not local:continue
  median=float(np.median([v['area'] for v in local]))
  for v in sorted(local,key=lambda v:-v['mean']):
   p=v['province'];row=rows[p]
   if p in protected or row[4]!='Neutral' or blocked(row) or v['samples']<3 or v['maximum']<2400 or v['mean']<1300 or v['above1500']<.5 or v['area']<median*.65:continue
   allowed={q for q,r in rows.items() if q!=p and is_land(r) and not blocked(r)}
   neighbors=set(filter(None,row[5].split(';')))&allowed
   if len(neighbors)<2:continue
   seen={min(neighbors)};todo=list(seen)
   while todo:
    for q in set(filter(None,rows[todo.pop()][5].split(';')))&allowed-seen:seen.add(q);todo.append(q)
   if not neighbors<=seen:continue
   row[5]='';row[6]='none';row[7]='Mountains';row[9]='{}';row[11]='{}';row[10]='{"tag":"Neutral","since_day":1}'
   props=json.loads(row[12]);props.update(impassable=True,uninhabited=True,geography_kind='high_massif',source=report['release']+' whole-province elevation screen; no surveyed ridge claim; alternate land routes retained');row[12]=json.dumps(props,separators=(',',':'))
   for q,r in rows.items():r[5]=';'.join(n for n in filter(None,r[5].split(';')) if n!=p)
   markets.setdefault('assignments',{}).setdefault(map_id,{})[p]=None
   added.append(dict(**v,minimum_normal_area=median*.65,alternate_routes_preserved=True));break
 report['new_impassable']=added
 (stage/f'maps/{map_id}/wc_world_map.txt').write_text('\n'.join(['; World Conquest map editor export','[map]',f'width = {payload["width"]}',f'height = {payload["height"]}','[territories]']+[' | '.join(v) for v in rows.values()])+'\n',encoding='utf-8')
 metadata=json.loads((stage/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));ids={v['province'] for v in added}
 dump(stage/'data/content/wc_connection_types.json',{k:v for k,v in metadata.items() if not set(k.split('|'))&ids});dump(stage/'data/scenarios/historical_markets.json',markets);dump(stage/'report.json',report)
 print('Whole-province barriers',map_id,added,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--map',default='world_1400');p.add_argument('--apply',action='store_true');a=p.parse_args();screen(a.map,a.apply)
