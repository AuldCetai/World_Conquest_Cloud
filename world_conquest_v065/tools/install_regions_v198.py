"""Install only a verified v198 candidate; source data hashes guard manual edits."""
import hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
STAGE=ROOT/'validation_current/regions_v198_candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 baseline=json.loads((ROOT/'BASELINE_V197.json').read_text(encoding='utf-8'))
 for mid in ('world_1400','north_america'):
  check=json.loads((ROOT/f'validation_current/natural_pixels_v198_{mid}.json').read_text(encoding='utf-8'));assert check['passed']
 paths=[p for folder in ('maps','data') for p in (STAGE/folder).rglob('*') if p.is_file()]
 for p in paths:
  rel=p.relative_to(STAGE).as_posix()
  if rel in baseline['sha256']:assert sha(ROOT/rel)==baseline['sha256'][rel],f'Source changed since v197: {rel}'
 for p in paths:
  dest=ROOT/p.relative_to(STAGE);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
 report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
 shutil.copy2(STAGE/'report.json',ROOT/'validation_current/regions_v198.json')
 registry_path=ROOT/'data/content/wc_map_registry.json';registry=json.loads(registry_path.read_text(encoding='utf-8'))
 for rec in report['maps']:
  path=ROOT/f"maps/{rec['map']}/wc_world_map.txt";text=path.read_text(encoding='utf-8').replace('v197 editor export','v198 editor export');path.write_text(text,encoding='utf-8')
  rows=[line.split('|') for line in text.splitlines() if '|' in line and not line.lstrip().startswith((';','#'))]
  land=sum(r[1].strip() not in ('Sea Zone','Ocean') for r in rows);rec['total_locations']=len(rows);rec['land_locations']=land
  entry=next(m for m in registry['maps'] if m['id']==rec['map']);entry.update(province_count=len(rows),land_province_count=land,description='v198: Organic regional rebuild with modern country guides and preserved historical fronts; Alaska interior, Central America, Germany/Balkans and Eastern Europe. World Iceland consolidated to four. All water and impassable footprints retained.')
  if rec['map']=='world_1400':entry['name']=f'World 1400 - Edited baseline ({land} land provinces)'
 registry_path.write_text(json.dumps(registry,separators=(',',':'))+'\n',encoding='utf-8')
 (ROOT/'validation_current/regions_v198.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
 (ROOT/'data/scenarios/regional_rebuild_198.json').write_text(json.dumps(dict(release='v198',source_baseline='v197',references=['https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/','https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/'],maps=[{k:r[k] for k in ('map','before','after','area_error','owner_front_error','plan','land_locations','total_locations','austria','geographic_fits')} for r in report['maps']]),indent=2)+'\n',encoding='utf-8')
 for name in ('world_conquest_v065_game.py','core/world_editor_ui.py','core/map_editor_document.py'):
  p=ROOT/name;s=p.read_text(encoding='utf-8-sig').replace('v197','v198')
  if name=='world_conquest_v065_game.py':s=s.replace('SAVE_FORMAT_VERSION = 72','SAVE_FORMAT_VERSION = 73')
  p.write_text(s,encoding='utf-8')
 print([(r['map'],r['land_locations'],r['total_locations']) for r in report['maps']])
if __name__=='__main__':main()
