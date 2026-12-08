"""Promote the two validated v231 candidates, keeping other campaigns untouched."""
import hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v231 import stage_for
from tools.southward_v216 import dump
MAPS=('world_1400','north_america')
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def main():
 reports={m:read(stage_for(m)/'report.json') for m in MAPS}
 for m,r in reports.items():
  assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==r['source_sha256'],m
  candidate=hashlib.sha256((stage_for(m)/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()
  for evidence in (f'validation_v231_{m}.json',f'pixels_v231_{m}.json'):
   result=read(ROOT/'validation_current'/evidence)
   assert result['passed'] and result['candidate_sha256']==candidate and result['source_sha256']==r['source_sha256'],(m,evidence,'stale or failed validation')
 for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
  value=read(ROOT/'data/scenarios'/name)
  for m in MAPS:
   staged=read(stage_for(m)/'data/scenarios'/name)
   for key,section in value.items():
    if isinstance(section,dict) and m in section and isinstance(staged.get(key),dict):section[m]=staged[key][m]
  dump(ROOT/'data/scenarios'/name,value)
 countries=read(ROOT/'data/countries/wc_country_tags_1400.json')
 for m in MAPS:
  by_tag={c['tag']:c for c in read(stage_for(m)/'data/countries/wc_country_tags_1400.json')['countries']}
  for c in countries['countries']:
   mapped=by_tag[c['tag']].get('capital_provinces',{})
   if m in mapped:c.setdefault('capital_provinces',{})[m]=mapped[m]
   else:c.setdefault('capital_provinces',{}).pop(m,None)
 dump(ROOT/'data/countries/wc_country_tags_1400.json',countries)
 connections=read(ROOT/'data/content/wc_connection_types.json')
 for m,prefix in [('world_1400','WLD-'),('north_america','NAM-')]:
  connections={k:v for k,v in connections.items() if not k.startswith(prefix)}
  connections.update({k:v for k,v in read(stage_for(m)/'data/content/wc_connection_types.json').items() if k.startswith(prefix)})
 dump(ROOT/'data/content/wc_connection_types.json',connections)
 # Retired aliases are not save migrations. Format 79 rejects the old campaign;
 # keep only aliases and geographic-name provenance that still name live IDs.
 aliases=read(ROOT/'data/content/province_id_aliases.json')
 provenance=read(ROOT/'data/scenarios/geographic_names_sources.json')
 provenance['release']='v231'
 for m,r in reports.items():
  active={line.split('|')[0].strip() for line in (stage_for(m)/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8').splitlines() if '|' in line}
  aliases['maps'][m]={k:v for k,v in aliases['maps'][m].items() if v in active}
  records=provenance['maps'][m]['provinces']
  for p in set(records)-active:records.pop(p,None)
  names=read(stage_for(m)/'data/scenarios/province_names.json')['maps'][m]
  for p in r['changed_ids']:
   records[p]={'name':names[p],'source':'v231 regional rebuild; dominant source province geographic name','source_provinces':sorted(r['overlap_areas'][p])}
 dump(ROOT/'data/content/province_id_aliases.json',aliases)
 dump(ROOT/'data/scenarios/geographic_names_sources.json',provenance)
 registry=read(ROOT/'data/content/wc_map_registry.json');counts={}
 for m in MAPS:
  for name in ('wc_world_map.txt','province_polygons.json'):shutil.copyfile(stage_for(m)/f'maps/{m}/{name}',ROOT/f'maps/{m}/{name}')
  dump(ROOT/f'validation_current/rebuild_v231_{m}.json',reports[m])
  lines=[line.split('|') for line in (ROOT/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8').splitlines() if '|' in line and not line.startswith((';','#'))]
  counts[m]=dict(total=len(lines),land=sum(row[1].strip() not in ('Sea Zone','Ocean') for row in lines))
  for item in registry['maps']:
   if item['id']==m:
    item.update(province_count=counts[m]['total'],land_province_count=counts[m]['land'],description='v231 regional organic rebuild; modern/geographic guides, editable national fronts, province-sized high-ground barriers. New campaign required.')
    if m=='world_1400':item['name']=f'World1400 - Edited baseline ({counts[m]["land"]} land provinces)'
 dump(ROOT/'data/content/wc_map_registry.json',registry)
 p=ROOT/'world_conquest_v065_game.py';s=p.read_text(encoding='utf-8').replace('v230.9','v231').replace('SAVE_FORMAT_VERSION = 78','SAVE_FORMAT_VERSION = 79');p.write_text(s,encoding='utf-8')
 baseline=dict(release='v231',save_format=79,new_campaign_required=True,previous_snapshot='World_Conquest_v230_9.zip',maps=counts,sha256={})
 for directory in ('maps','data/scenarios','data/countries','data/content'):
  for p in (ROOT/directory).rglob('*'):
   if p.is_file() and p.suffix in ('.json','.txt'):baseline['sha256'][p.relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
 dump(ROOT/'BASELINE_V231.json',baseline)
 print('Installed v231',counts,flush=True)
if __name__=='__main__':main()
