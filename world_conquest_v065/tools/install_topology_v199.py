"""Install the verified v199 candidate without overwriting changed source data."""
import json,hashlib,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.topology_repair_v199 import STAGE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 b=json.loads((ROOT/'BASELINE_V198.json').read_text(encoding='utf-8'));checks=json.loads((ROOT/'validation_current/focused_tests_v199.json').read_text());assert checks['passed']
 for mid in ('world_1400','north_america','japan_1400'):
  check=json.loads((ROOT/f'validation_current/natural_pixels_v199_{mid}.json').read_text(encoding='utf-8'));assert check['passed'] and not check['measurement_only'] and check['views']>0
 paths=[p for folder in ('maps','data') for p in (STAGE/folder).rglob('*') if p.is_file()]
 for p in paths:
  rel=p.relative_to(STAGE).as_posix()
  if rel in b['sha256']:assert sha(ROOT/rel)==b['sha256'][rel],f'Source changed since v198: {rel}'
 for p in paths:
  dest=ROOT/p.relative_to(STAGE);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
 report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'));registry_path=ROOT/'data/content/wc_map_registry.json';registry=json.loads(registry_path.read_text(encoding='utf-8'))
 for r in report['maps']:
  path=ROOT/f"maps/{r['map']}/wc_world_map.txt";text=path.read_text(encoding='utf-8').replace('v198 editor export','v199 editor export');path.write_text(text,encoding='utf-8')
  rows=[line.split('|') for line in text.splitlines() if '|' in line and not line.lstrip().startswith((';','#'))];count=sum(v[1].strip() not in ('Sea Zone','Ocean') for v in rows);r.update(land_locations=count,total_locations=len(rows))
  entry=next(m for m in registry['maps'] if m['id']==r['map']);entry.update(province_count=len(rows),land_province_count=count,description='v199: Repair disconnected land fragments and thin administrative slivers; preserve physical islands and existing routes. World and North America Alaska10; World Inner Austria extends to Trieste. All sea geometry retained.')
  if r['map']=='world_1400':entry['name']=f'World 1400 - Edited baseline ({count} land provinces)'
 (ROOT/'validation_current/regions_v199.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');registry_path.write_text(json.dumps(registry,separators=(',',':'))+'\n',encoding='utf-8')
 summary=dict(release='v199',baseline='v198',sources=['https://www.habsburger.net/en/chapter/fraternal-strife-and-territorial-partitioning','https://www.aeiou.at/aeiou.encyclop.i/i524193.htm;internal&action=_setlanguage.action?LANGUAGE=en'],maps=[dict(map=r['map'],land=r['land_locations'],total=r['total_locations'],alaska_ids=r['alaska_ids'],fragment_transfers=len(r['fragments']['transfers']),micro_merges=r['micro_merges'],legacy_routes_restored=r['legacy_routes_restored']) for r in report['maps']]);(ROOT/'data/scenarios/topology_repair_199.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
 for name in ('world_conquest_v065_game.py','core/world_editor_ui.py','core/map_editor_document.py'):
  p=ROOT/name;s=p.read_text(encoding='utf-8-sig').replace('v198','v199')
  if name=='world_conquest_v065_game.py':s=s.replace('SAVE_FORMAT_VERSION = 73','SAVE_FORMAT_VERSION = 74')
  p.write_text(s,encoding='utf-8')
 print([(r['map'],r['land_locations'],r['total_locations']) for r in report['maps']])
if __name__=='__main__':main()
