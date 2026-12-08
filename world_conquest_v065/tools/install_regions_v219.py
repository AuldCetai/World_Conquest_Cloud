"""Install the independently validated two-map regional candidate."""
import json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    stages={m:ROOT/('validation_current/regions_v219_candidate' if m=='world_1400' else 'validation_current/japan_v219_candidate') for m in ('world_1400','japan_1400')}
    for m in stages:
        t=read(ROOT/f'validation_current/focused_tests_v219_{m}.json');p=read(ROOT/f'validation_current/natural_pixels_v219_{m}.json')
        assert t['passed'] and t['skipped']==0 and p['passed'],m
    for m,stage in stages.items():
        for name in ('province_polygons.json','wc_world_map.txt'):shutil.copyfile(stage/f'maps/{m}/{name}',ROOT/f'maps/{m}/{name}')
        shutil.copyfile(stage/'report.json',ROOT/f'validation_current/regions_v219_{m}.json')
    for name in ('areas.json','regions.json','province_names.json','historical_demographics_1400.json','historical_markets.json'):
        p=ROOT/'data/scenarios'/name;value=read(p)
        for m,stage in stages.items():value['maps'][m]=read(stage/'data/scenarios'/name)['maps'][m]
        p.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    p=ROOT/'data/content/wc_connection_types.json';value=read(p)
    for m,prefix in (('world_1400','WLD-'),('japan_1400','JPN-')):
        value={k:v for k,v in value.items() if not k.startswith(prefix)}
        value.update({k:v for k,v in read(stages[m]/'data/content/wc_connection_types.json').items() if k.startswith(prefix)})
    p.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v218','v219'),encoding='utf-8')
    p=ROOT/'README.txt';s=p.read_text(encoding='utf-8-sig').replace('WORLD CONQUEST - v218','WORLD CONQUEST - v219',1)
    entry='''v219 Russia, Mongolia and Japan regional rebuilding
Rebuild existing provinces across national boundaries while preserving IDs,
counts, owners, capitals, coasts and water. Update Japan on both World and the
standalone campaign. Retain protected terrain and inherited island pieces.
Bake affected geometry offline for the current GPU renderer; runtime simulation
and rendering algorithms are unchanged. Matching before/after images accompany
each regional change. New campaign required. See REGIONAL_REBUILD_V219.txt and
VALIDATION_V219.txt for results, limitations and graphics workload measurements.

'''
    s=s.replace('v218 Regional rebuilding:',entry+'v218 Regional rebuilding:',1);p.write_text(s,encoding='utf-8')
    p=ROOT/'CHANGELOG.txt';p.write_text('''v219 - 2026-12-01
- Regional organic rebuild: World Russia434/Mongolia49/Japan38 provinces and
  standalone Japan460; retain one Russian and33 Japanese coastal topology cases. Preserve standardized IDs, owners and province counts.
- Fit geographic/administrative guides and national fronts jointly; preserve
  inherited island pieces, coastlines, water and protected impassable terrain.
- Reject overlapping partitions and detached peninsulas without a shared-edge
  recipient. Independent geometry, links, cache, GPU and native checks required.
- Update local Areas/names/profiles/market hosts/valid connections. North America
  and gameplay algorithms unchanged. Provide matching before/after images.
- See REGIONAL_REBUILD_V219.txt and VALIDATION_V219.txt; new campaign required.

'''+p.read_text(encoding='utf-8-sig'),encoding='utf-8')
    p=ROOT/'data/content/wc_map_registry.json';value=read(p)
    for m in value['maps']:
        if m['id']=='world_1400':m['description']='v219: Russia, Mongolia and Japan organic regional rebuilding, including shared national fronts; counts, ownership, coastline and water retained.'
        elif m['id']=='japan_1400':m['description']='v219: Organic regional rebuilding with geographic/administrative guides and shared national fronts; original IDs, ownership, coastline and water retained.'
    p.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8');print('Installed v219')
if __name__=='__main__':main()
