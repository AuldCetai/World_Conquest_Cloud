"""Install validated regional geography and affected province catalogues."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    m='world_1400';stage=ROOT/'validation_current/east_v228_candidate';report=read(stage/'report.json')
    assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256']
    assert read(ROOT/f'validation_current/focused_tests_v228_{m}.json')['passed']
    assert read(ROOT/f'validation_current/natural_pixels_v228_{m}.json')['passed']
    shutil.copyfile(stage/f'maps/{m}/wc_world_map.txt',ROOT/f'maps/{m}/wc_world_map.txt')
    for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
        live=read(ROOT/'data/scenarios'/name);value=read(stage/'data/scenarios'/name)
        for key,section in live.items():
            if isinstance(section,dict) and m in section and isinstance(value.get(key),dict):section[m]=value[key][m]
        (ROOT/'data/scenarios'/name).write_text(json.dumps(live,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    shutil.copyfile(stage/'data/content/wc_connection_types.json',ROOT/'data/content/wc_connection_types.json')
    shutil.copyfile(stage/f'maps/{m}/province_polygons.json',ROOT/f'maps/{m}/province_polygons.json')
    shutil.copyfile(stage/'report.json',ROOT/f'validation_current/east_v228_{m}.json')
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v227','v228'),encoding='utf-8')
    for name in ('data/countries/wc_country_tags_1400.json','data/content/wc_flag_assets.json','assets/flags/countries/GORY.png'):
        shutil.copyfile(stage/name,ROOT/name)
    p=ROOT/'data/content/wc_map_registry.json';value=read(p)
    rows=[line.split('|') for line in (ROOT/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8').splitlines() if '|' in line and not line.startswith((';','#'))]
    total=len(rows);land=sum(r[1].strip() not in ('Sea Zone','Ocean') for r in rows)
    for item in value['maps']:
        if item['id']==m:item.update(name=f'World1400 - Edited baseline ({land} land provinces)',province_count=total,land_province_count=land,description='v228: Kazakhstan, Mongolia, Korea and Russian Far East regional rebuild; shared national borders, geographic guides, dormant Goryeo cores; coasts/water retained.')
    p.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');print('Installed v228',land,total)
if __name__=='__main__':main()
