import sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v198 import STAGE,dump,MapDocument
from core.editor_boundaries import cached_segments
from core.areas import repair_document_areas,AreaCatalog
from core.intelligence import RegionCatalog
from core.editor_memberships import validate_market_catalog
from core.editor_map_modes import starting_markets
catalogs={p.name:json.loads(p.read_text(encoding='utf-8')) for p in (STAGE/'data/scenarios').glob('*.json')};report=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
for rec in report['maps']:
    d=MapDocument(STAGE/f"maps/{rec['map']}/wc_world_map.txt");d.catalogs=catalogs
    edges=[tuple(m) for m in cached_segments(d).values() if len(m)==2 and all(d.rows[p][1] not in ('Sea Zone','Ocean') for p in m)]
    repair_document_areas(d,edges,preserve_links=False)
    territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in d.rows.items()};regions=RegionCatalog(d.catalogs['regions.json']['maps'][d.map_id],territories);areas=AreaCatalog(d.catalogs['areas.json']['maps'][d.map_id],regions,territories)
    validate_market_catalog(d);markets=starting_markets(d);rec.update(areas=len(areas.areas),market_centres=len(markets.hubs),area_exceptions=sum(len(a['provinces'])<3 for a in areas.areas.values()))
    for key in ('district_of_columbia','coastal_extension'):rec.pop(key,None)
    from tools.regional_rebuild_v187 import SOURCE
    rec['source_url']='https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/'
    rec['source_sha256']=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    rec['coast_policy']='Original physical coast, water and impassable footprints retained; modern-country registration slivers explicitly recorded.'
    rec['plan']['actual']={label:sum(state.split('|')[0]==label for state in rec['states'].values()) for label in rec['plan']['before']}
    dump(STAGE/f"{d.map_id}_report.json",rec);print(d.map_id,'Area/Market catalogs verified',flush=True)
countries_path=STAGE/'data/countries/wc_country_tags_1400.json'
countries=json.loads(countries_path.read_text(encoding='utf-8'))
for country in countries['countries']:
    if country['tag']=='BSTR':country.update(capital_coordinates=[48.88,12.57],capital_name='Straubing')
dump(countries_path,countries)
for name,data in catalogs.items():dump(STAGE/'data/scenarios'/name,data)
dump(STAGE/'report.json',report)
