"""Install validated national-only geometry; never rewrite province records."""
import hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.national_only_v220 import stage_for
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    for m in ('world_1400','japan_1400'):
        stage=stage_for(m);report=read(stage/'report.json')
        assert hashlib.sha256((ROOT/f'maps/{m}/province_polygons.json').read_bytes()).hexdigest()==report['source_sha256']
        assert read(ROOT/f'validation_current/focused_tests_v220_{m}.json')['passed']
        assert read(ROOT/f'validation_current/natural_pixels_v220_{m}.json')['passed']
    for m in ('world_1400','japan_1400'):
        stage=stage_for(m);shutil.copyfile(stage/f'maps/{m}/province_polygons.json',ROOT/f'maps/{m}/province_polygons.json');shutil.copyfile(stage/'report.json',ROOT/f'validation_current/national_v220_{m}.json')
    p=ROOT/'world_conquest_v065_game.py';p.write_text(p.read_text(encoding='utf-8-sig').replace('v219','v220'),encoding='utf-8')
    p=ROOT/'README.txt';s=p.read_text(encoding='utf-8-sig').replace('WORLD CONQUEST - v219','WORLD CONQUEST - v220',1)
    entry='''v220 National borders only
Reconstruct shared borders between different owners on World and Japan without
remeshing province interiors. Internal same-owner borders, IDs, province records,
connections, coastlines, water and all gameplay systems remain unchanged.
Bake affected retained geometry offline for the current GPU renderer. Matching
before/after images are supplied. Some unsafe/short/inexact contacts are retained;
this is not a claim that every angular national segment has been eliminated.
New campaign required. See NATIONAL_FRONTS_V220.txt and VALIDATION_V220.txt.

'''
    s=s.replace('v219 Russia, Mongolia',entry+'v219 Russia, Mongolia',1);p.write_text(s,encoding='utf-8')
    p=ROOT/'CHANGELOG.txt';p.write_text('''v220 - 2026-12-01
- Reconstruct national shared chains only, removing inherited staircase corners
  before bounded irregularity instead of adding small offsets to the old path.
- Preserve internal same-owner borders, province records, ownership, IDs, links,
  coastlines, water and assets. No runtime renderer/simulation changes.
- Reject unsafe topology/cache changes; retain their source geometry. Add focused
  independent internal-border checks, paired GPU checks and before/after images.
- See NATIONAL_FRONTS_V220.txt and VALIDATION_V220.txt. New campaign required.

'''+p.read_text(encoding='utf-8-sig'),encoding='utf-8')
    p=ROOT/'data/content/wc_map_registry.json';value=read(p)
    for item in value['maps']:
        if item['id'] in ('world_1400','japan_1400'):item['description']='v220: National-border-only reconstruction; internal province borders, ownership, IDs, coastlines and water preserved.'
    p.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8');print('Installed v220')
if __name__=='__main__':main()
