"""Install tested v221 map/data changes; preserve runtime mechanics and assets."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MAPS=('world_1400','north_america')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
def main():
    reports={};stages={m:ROOT/f'validation_current/cleanup_v221_{m}_candidate' for m in MAPS}
    for m,s in stages.items():
        reports[m]=read(s/'report.json')
        assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==reports[m]['source_sha256']
        assert read(ROOT/f'validation_current/focused_tests_v221_{m}.json')['passed'];assert read(ROOT/f'validation_current/natural_pixels_v221_{m}.json')['passed']
    for m,s in stages.items():
        shutil.copyfile(s/f'maps/{m}/province_polygons.json',ROOT/f'maps/{m}/province_polygons.json')
        p=ROOT/f'maps/{m}/wc_world_map.txt';p.write_text((s/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8-sig').replace('v202 editor export','v221 editor export'),encoding='utf-8')
        shutil.copyfile(s/'report.json',ROOT/f'validation_current/cleanup_v221_{m}.json')
    for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
        p=ROOT/'data/scenarios'/name;live=read(p)
        for m,s in stages.items():
            value=read(s/'data/scenarios'/name)
            for key,section in live.items():
                if isinstance(section,dict) and m in section and isinstance(value.get(key),dict):section[m]=value[key][m]
        write(p,live)
    p=ROOT/'data/content/wc_connection_types.json';value=read(p)
    for m,prefix in (('world_1400','WLD-'),('north_america','NAM-')):
        value={k:v for k,v in value.items() if not k.startswith(prefix)};value.update({k:v for k,v in read(stages[m]/'data/content/wc_connection_types.json').items() if k.startswith(prefix)})
    write(p,value);removed=set().union(*(set(r['removed_ids']) for r in reports.values()))
    p=ROOT/'data/content/wc_location_names.txt';lines=p.read_text(encoding='utf-8-sig').splitlines();p.write_text('\n'.join(l for l in lines if '|' not in l or l.split('|',1)[0].strip() not in removed)+'\n',encoding='utf-8')
    p=ROOT/'data/location_environment_audit.json';environment=read(p)
    for m,r in reports.items():
        for n in r['removed_ids']:environment.get('scenarios',{}).get(m,{}).pop(n,None)
    write(p,environment)
    p=ROOT/'data/content/wc_map_registry.json';registry=read(p)
    for entry in registry['maps']:
        m=entry['id']
        if m not in reports:continue
        entry.update(province_count=reports[m]['counts']['total'],land_province_count=reports[m]['counts']['land'])
        entry['description']='v221: Mainland fragment cleanup; original islands and ownership retained.'
        if m=='world_1400':entry['name']='World1400 - Edited baseline (3114 land provinces)';entry['description']+=' Same-owner microprovince merges and French, Breton and Burgundian national-front reconstruction.'
    write(p,registry)
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v220','v221'),encoding='utf-8')
    p=ROOT/'README.txt';s=p.read_text(encoding='utf-8-sig').replace('WORLD CONQUEST - v220','WORLD CONQUEST - v221',1);s=s.replace('v220 National borders only','''v221 Map cleanup and French/Breton/Burgundian national borders
Audit all maintained maps for overlaps and disconnected mainland pieces.
Transfer15 World and9 North American secondary mainland pieces to same-owner
neighbours; preserve true islands and intentionally grouped impassable terrain.
Merge26 World microprovinces without removing capitals or adding provinces:
World3114 land /3630 locations. Japan and North America counts unchanged.
Rebuild23 shared national fronts involving France, Brittany and Burgundy.
Retain ownership, standardized surviving IDs, coasts, water, gameplay and assets.
Update affected links and data references, preserving authored Area names/IDs.
New campaign required. See MAP_CLEANUP_V221.txt and VALIDATION_V221.txt.

v220 National borders only''',1);p.write_text(s,encoding='utf-8')
    p=ROOT/'CHANGELOG.txt';p.write_text('''v221 - 2026-12-01
- Audit all maintained maps; preserve genuine islands and impassable terrain.
- Transfer15 World /9 North American same-owner mainland fragments; merge26
  World microprovinces. No added provinces; capitals and ownership preserved.
- Rebuild23 French/Breton/Burgundian national fronts, including three Breton
  contacts reconciled at numerical precision. Water and coasts retained.
- Reject hole-filling encodings; preserve authored Area names and update merge
  references, markets and links. No simulation or renderer algorithm changes.
- See MAP_CLEANUP_V221.txt and VALIDATION_V221.txt; new campaign required.

'''+p.read_text(encoding='utf-8-sig'),encoding='utf-8')
    print('Installed v221')
if __name__=='__main__':main()
