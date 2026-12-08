"""Independent v208 inverse comparison of all migrated map/catalog structures."""
import gc
import hashlib
import json
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_data import read_map_records
from core.country_data import load_country_definitions,capital_province_for_map
from core.province_names import PREFIXES,load_names
from renderer_next.source import land_fill_cache,water_fill_cache


def main():
    aliases=json.loads((ROOT/'data/content/province_id_aliases.json').read_text(encoding='utf-8'))['maps']
    inverse={v:k for mapping in aliases.values() for k,v in mapping.items()};report={}
    def restore(value):
        if isinstance(value,str):
            if value in inverse:return inverse[value]
            if '|' in value:return '|'.join(inverse.get(p,p) for p in value.split('|'))
            return value
        if isinstance(value,list):
            if value and type(value[0]) in (int,float):return value
            return [restore(v) for v in value]
        if isinstance(value,dict):return {restore(k):restore(v) for k,v in value.items()}
        return value
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v208.zip') as archive:
        def old(name):return json.loads(archive.read('World_Conquest_v208/'+name))
        manifest=json.loads((ROOT/'validation_current/province_ids_v209.json').read_text(encoding='utf-8'))
        for map_id in PREFIXES:
            relative=f'maps/{map_id}/wc_world_map.txt';records=read_map_records(ROOT/relative)[2];by_id={r[0]:r for r in records}
            current={}
            for line in (ROOT/relative).read_text(encoding='utf-8').splitlines():
                if ' | ' in line:
                    row=[v.strip() for v in line.split('|')];current[inverse[row[0]]]=[inverse[row[0]],*row[1:5],';'.join(inverse[p] for p in row[5].split(';') if p),*row[6:]]
            original={}
            for line in archive.read('World_Conquest_v208/'+relative).decode().splitlines():
                if ' | ' in line:
                    row=[v.strip() for v in line.split('|')];original[row[0]]=row
            assert current==original,(map_id,'Changed map fields')
            relative=f'maps/{map_id}/province_polygons.json'
            before=old(relative);after=json.loads((ROOT/relative).read_text(encoding='utf-8'));recovered=restore(after)
            for kind in ('land','water'):
                if kind+'_raster_cache' in before:recovered[kind+'_raster_cache']['source_sha256']=before[kind+'_raster_cache']['source_sha256']
            if 'render_borders' in before:recovered['render_borders']['ids_sha256']=before['render_borders']['ids_sha256']
            assert recovered==before,(map_id,'Geometry or cache changed')
            assert land_fill_cache(after,by_id) and water_fill_cache(after,by_id)
            assert set(load_names(ROOT/'data',map_id))==set(by_id)
            report[map_id]=dict(locations=len(records),inverse_map_equal=True,all_geometry_and_cached_raster_arrays_equal=True,
                border_indices_and_buffer_equal=True,current_land_water_caches_valid=True,all_display_names_present=True)
            del before,after,recovered;gc.collect()
        for name in manifest['changed_files']:
            if name.startswith('maps/') and not name.endswith('provenance.json'):continue
            if name in ('data/content/province_id_aliases.json','data/scenarios/province_names.json'):continue
            assert restore(json.loads((ROOT/name).read_text(encoding='utf-8')))==old(name),name
    capitals_checked=0; preexisting_capital_mismatches=[]
    for filename in ('wc_country_tags_1400.json','wc_japan_clans_1400.json'):
        _,countries=load_country_definitions(ROOT/'data/countries'/filename)
        for map_id in PREFIXES:
            path=ROOT/f'maps/{map_id}/wc_world_map.txt';owners={r[0]:r[4] for r in read_map_records(path)[2]}
            for country in countries:
                capital=capital_province_for_map(country,path)
                if capital in owners:
                    if owners[capital]!=country['tag']:
                        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v208.zip') as archive:
                            rows=archive.read(f'World_Conquest_v208/maps/{map_id}/wc_world_map.txt').decode().splitlines()
                        previous={r[0].strip():r[4].strip() for line in rows if ' | ' in line for r in [line.split('|')]}
                        assert previous[inverse[capital]]==owners[capital],(map_id,country['tag'],capital)
                        preexisting_capital_mismatches.append([map_id,country['tag'],capital,owners[capital]])
                    capitals_checked+=1
    result=dict(release='v209',passed=True,maps=report,active_catalogs_inverse_equal=True,capital_reference_checks=capitals_checked,preexisting_capital_mismatches=preexisting_capital_mismatches)
    (ROOT/'validation_current/province_integrity_v209.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
