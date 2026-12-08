"""Install validated regional geography and affected province catalogues."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    m='world_1400';stage=ROOT/'validation_current/german_v222_candidate';report=read(stage/'report.json')
    assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256']
    assert read(ROOT/f'validation_current/focused_tests_v222_{m}.json')['passed']
    assert read(ROOT/f'validation_current/natural_pixels_v222_{m}.json')['passed']
    shutil.copyfile(stage/f'maps/{m}/wc_world_map.txt',ROOT/f'maps/{m}/wc_world_map.txt')
    for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
        live=read(ROOT/'data/scenarios'/name);value=read(stage/'data/scenarios'/name)
        for key,section in live.items():
            if isinstance(section,dict) and m in section and isinstance(value.get(key),dict):section[m]=value[key][m]
        (ROOT/'data/scenarios'/name).write_text(json.dumps(live,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    shutil.copyfile(stage/'data/content/wc_connection_types.json',ROOT/'data/content/wc_connection_types.json')
    shutil.copyfile(stage/f'maps/{m}/province_polygons.json',ROOT/f'maps/{m}/province_polygons.json')
    shutil.copyfile(stage/'report.json',ROOT/f'validation_current/german_v222_{m}.json')
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v221','v222'),encoding='utf-8')
    p=ROOT/'README.txt';s=p.read_text(encoding='utf-8-sig').replace('WORLD CONQUEST - v221 (2026-12-01)','WORLD CONQUEST - v222 (2026-12-02)',1)
    entry='''v222 Germany regional rebuild and Low Countries national borders
Rebuild Germany from68 to89 provinces (+21,30.9%) using joint organic cells,
with national outlines rebuilt on both sides. Low Countries count stays11.
Modern masks define selection, not ownership; current historical tags retained.
All68 German IDs survive;21 new standardized WLD IDs. World3135 land /3651
locations. Preserve capitals, coasts, islands, water and impassable terrain.
Update local Areas, geography names, markets, demographics and connections.
No runtime simulation or rendering algorithm changes. Other maps unchanged.
New campaign required. Matching before/after diagrams and focused GPU/native
validation: see GERMAN_FRONTS_V222.txt and VALIDATION_V222.txt.

'''
    s=s.replace('v221 Map cleanup',entry+'v221 Map cleanup',1);p.write_text(s,encoding='utf-8')
    p=ROOT/'CHANGELOG.txt';p.write_text('''v222 - 2026-12-02
- Organic regional Germany rebuild:68 ->89 provinces (+30.9%); retain all
  original IDs and allocate21 standardized WLD IDs. Low Countries retain11.
- Include national boundaries on both sides; geographic guides take precedence.
- Update affected Areas, names, demographics, market memberships and links.
  Preserve coasts, water, islands, impassable terrain, tags and capitals.
- World3135 land /3651 locations. Other maps and runtime algorithms unchanged.
- New campaign required. See GERMAN_FRONTS_V222.txt and VALIDATION_V222.txt.

'''+p.read_text(encoding='utf-8-sig'),encoding='utf-8')
    p=ROOT/'data/content/wc_map_registry.json';value=read(p)
    for item in value['maps']:
        if item['id']==m:item.update(name='World1400 - Edited baseline (3135 land provinces)',province_count=3651,land_province_count=3135,description='v222: Germany68 ->89 organic regional rebuild; Low Countries national fronts; coasts and water retained.')
    p.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');print('Installed v222')
if __name__=='__main__':main()
