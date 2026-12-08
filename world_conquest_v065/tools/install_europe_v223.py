"""Install validated regional geography and affected province catalogues."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    m='world_1400';stage=ROOT/'validation_current/europe_v223_candidate';report=read(stage/'report.json')
    assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256']
    assert read(ROOT/f'validation_current/focused_tests_v223_{m}.json')['passed']
    assert read(ROOT/f'validation_current/natural_pixels_v223_{m}.json')['passed']
    shutil.copyfile(stage/f'maps/{m}/wc_world_map.txt',ROOT/f'maps/{m}/wc_world_map.txt')
    for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
        live=read(ROOT/'data/scenarios'/name);value=read(stage/'data/scenarios'/name)
        for key,section in live.items():
            if isinstance(section,dict) and m in section and isinstance(value.get(key),dict):section[m]=value[key][m]
        (ROOT/'data/scenarios'/name).write_text(json.dumps(live,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    shutil.copyfile(stage/'data/content/wc_connection_types.json',ROOT/'data/content/wc_connection_types.json')
    shutil.copyfile(stage/f'maps/{m}/province_polygons.json',ROOT/f'maps/{m}/province_polygons.json')
    shutil.copyfile(stage/'report.json',ROOT/f'validation_current/europe_v223_{m}.json')
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v222','v223'),encoding='utf-8')
    p=ROOT/'README.txt';s=p.read_text(encoding='utf-8-sig').replace('WORLD CONQUEST - v222 (2026-12-02)','WORLD CONQUEST - v223 (2026-12-02)',1)
    entry='''v223 Poland, Balkans and Italy modern-border regional rebuild
Poland40 ->40; Balkans81 ->98; Italy37 ->43; adjoining66 retain count.
Joint organic rebuilding includes historical tag outlines and modern country
edge constraints. Retain all existing IDs; add23 standardized WLD IDs.
World3158 land /3674 locations. Preserve capitals, coasts, water and impassable
terrain. Update local names, Areas, Regions, markets, demographics and links.
Modern borders guide geometry, not1400 ownership. Below-resolution Vatican,
San Marino and Malta stay grouped with Italy; Monaco with France.
No runtime engine changes. Other maps unchanged. New campaign required.
Before/after images and focused validation:EUROPE_REBUILD_V223.txt,
VALIDATION_V223.txt.

'''
    s=s.replace('v222 Germany regional rebuild',entry+'v222 Germany regional rebuild',1);p.write_text(s,encoding='utf-8')
    p=ROOT/'CHANGELOG.txt';p.write_text('''v223 - 2026-12-02
- Organic regional rebuild:Poland40 ->40, Balkans81 ->98, Italy37 ->43.
  Include66 adjoining provinces at unchanged count;23 new standardized IDs.
- Constrain provinces to modern country edges while rebuilding historical tag
  boundaries. Reconcile border fragments instead of creating microprovinces.
- Preserve coast/water, impassable terrain, capital IDs and historical tags;
  update connections, local names, demographics, Areas and market memberships.
- World3158 land /3674 total. Other maps and runtime algorithms unchanged.
- New campaign required. See EUROPE_REBUILD_V223.txt, VALIDATION_V223.txt.

'''+p.read_text(encoding='utf-8-sig'),encoding='utf-8')
    p=ROOT/'data/content/wc_map_registry.json';value=read(p)
    for item in value['maps']:
        if item['id']==m:item.update(name='World1400 - Edited baseline (3158 land provinces)',province_count=3674,land_province_count=3158,description='v223: Poland/Balkans/Italy modern-border organic rebuild; historical tags included; coasts and water retained.')
    p.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');print('Installed v223')
if __name__=='__main__':main()
