"""Install validated regional geography and affected province catalogues."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    m='world_1400';stage=ROOT/'validation_current/north_v224_candidate';report=read(stage/'report.json')
    assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256']
    assert read(ROOT/f'validation_current/focused_tests_v224_{m}.json')['passed']
    assert read(ROOT/f'validation_current/natural_pixels_v224_{m}.json')['passed']
    shutil.copyfile(stage/f'maps/{m}/wc_world_map.txt',ROOT/f'maps/{m}/wc_world_map.txt')
    for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
        live=read(ROOT/'data/scenarios'/name);value=read(stage/'data/scenarios'/name)
        for key,section in live.items():
            if isinstance(section,dict) and m in section and isinstance(value.get(key),dict):section[m]=value[key][m]
        (ROOT/'data/scenarios'/name).write_text(json.dumps(live,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    shutil.copyfile(stage/'data/content/wc_connection_types.json',ROOT/'data/content/wc_connection_types.json')
    shutil.copyfile(stage/f'maps/{m}/province_polygons.json',ROOT/f'maps/{m}/province_polygons.json')
    shutil.copyfile(stage/'report.json',ROOT/f'validation_current/north_v224_{m}.json')
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v223','v224'),encoding='utf-8')
    p=ROOT/'README.txt';s=p.read_text(encoding='utf-8-sig').replace('WORLD CONQUEST - v223 (2026-12-02)','WORLD CONQUEST - v224 (2026-12-02)',1)
    entry='''v224 Northern regional rebuild and oversized province repairs
Six oversized provinces become23; Baltics, Greater Finland, Ruthenia and
northern Russia rebuilt within15% regional growth after these repairs.
Modern country constraints and shared tag-border reconstruction; standardized
IDs, preserved capitals, coasts, impassable terrain and water. Local Areas,
names, demographics, markets and connections updated. Other maps unchanged.
New campaign required. See NORTHERN_REBUILD_V224.txt, VALIDATION_V224.txt.

'''
    s=s.replace('v223 Poland, Balkans and Italy modern-border regional rebuild',entry+'v223 Poland, Balkans and Italy modern-border regional rebuild',1);p.write_text(s,encoding='utf-8')
    p=ROOT/'CHANGELOG.txt';p.write_text('v224 - 2026-12-02\n- Repair six oversized provinces and rebuild Baltics, Greater Finland, Ruthenia\n  and northern Russia with modern borders and shared national-border curves.\n- Preserve old IDs, capital anchors, coasts, water and impassable terrain.\n- Update local province catalogues and connections. New campaign required.\n- See NORTHERN_REBUILD_V224.txt and VALIDATION_V224.txt.\n\n'+p.read_text(encoding='utf-8-sig'),encoding='utf-8')
    p=ROOT/'data/content/wc_map_registry.json';value=read(p)
    for item in value['maps']:
        if item['id']==m:item.update(name='World1400 - Edited baseline (3195 land provinces)',province_count=3711,land_province_count=3195,description='v224: Northern regional organic rebuild and oversized province repairs; historical tags included; coasts and water retained.')
    p.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');print('Installed v224')
if __name__=='__main__':main()
