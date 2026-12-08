"""Offline ID migration from the retained v208 baseline; never edits vertex arrays."""
import collections
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.province_names import PREFIXES


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def main():
    stage=ROOT/'validation_current/province_ids_v209_candidate';stage.mkdir(exist_ok=True)
    aliases={};records={};names={};original={};changed=[];report={}
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v208.zip') as archive:
        def read(name):return archive.read('World_Conquest_v208/'+name)
        def obj(name):return json.loads(read(name))
        def output(name,value):
            raw=json.dumps(value,separators=(',',':'),ensure_ascii=True).encode() if not isinstance(value,bytes) else value
            previous=read(name) if 'World_Conquest_v208/'+name in archive.namelist() else None
            if raw==previous:return
            path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
            original[name]=hashlib.sha256(previous).hexdigest() if previous is not None else None
            changed.append(name)
        regions=obj('data/scenarios/regions.json');countries=obj('data/countries/wc_country_tags_1400.json')['countries']+obj('data/countries/wc_japan_clans_1400.json')['countries']
        for map_id,prefix in PREFIXES.items():
            rows=[];section=''
            for line in read(f'maps/{map_id}/wc_world_map.txt').decode('utf-8-sig').splitlines():
                if line.strip().startswith('['):section=line.strip()
                elif section=='[territories]' and line.strip() and not line.lstrip().startswith((';','#')):rows.append([p.strip() for p in line.split('|')])
            records[map_id]={row[0]:row for row in rows}
            aliases[map_id]={old:f'{prefix}-{i:06d}' for i,old in enumerate(sorted(records[map_id]),1)}
        combined={k:v for mapping in aliases.values() for k,v in mapping.items()}
        assert len(combined)==sum(map(len,aliases.values())),'Ambiguous old IDs need map-specific handling'
        def remap(value):
            if isinstance(value,str):
                if value in combined:return combined[value]
                if '|' in value:return '|'.join(combined.get(p,p) for p in value.split('|'))
                return value
            if isinstance(value,list):return [remap(v) for v in value]
            if isinstance(value,dict):return {remap(k):remap(v) for k,v in value.items()}
            return value
        for map_id,mapping in aliases.items():
            rows=records[map_id];region_of={p:r['name'] for r in regions['maps'][map_id]['regions'].values() for p in r['provinces']}
            capitals={c.get('capital_provinces',{}).get(map_id):c.get('capital_name','') for c in countries}
            bases={}
            for old,row in rows.items():
                if row[1] in ('Sea Zone','Ocean'):continue
                props=json.loads(row[12]) if len(row)>12 else {}
                base=props.get('mountain_range') or props.get('geographic_region')
                if old.startswith('JP-'):base=re.sub(r'-D\d+$','',old[3:]).replace('-',' ')
                elif not re.search(r'\d',old) and not old.startswith('Impassable '):base=old
                elif map_id in old:
                    label=old.split(map_id,1)[1].strip(' -')
                    label=re.sub(r'\b(?:local|cell)\d+\b','',label)
                    label=re.sub(r'\d+','',label).strip(' -')
                    if label and len(label)>2:base=' '.join(label.split())
                base=base or region_of.get(old,row[1])
                if capitals.get(old) and capitals[old]!='Unknown':base=capitals[old]
                if old.startswith('Impassable '):base=old.removeprefix('Impassable ')
                if props.get('impassable'):base+=' Mountains' if 'mountain' not in base.lower() and row[7]=='Mountains' else ' Wilderness'
                bases[old]=base
            for old,row in rows.items():
                if row[1]=='Ocean':bases[old]='Ocean'
                elif row[1]=='Sea Zone':
                    neighbors=row[5].split(';');land=next((p for p in neighbors if p in bases and rows[p][1] not in ('Sea Zone','Ocean')),None)
                    bases[old]=(region_of.get(land) or (bases.get(land) if land else None) or 'Open Sea')+' Coast'
            groups=collections.defaultdict(list)
            for old,base in bases.items():groups[base].append(old)
            display={}
            for base,group in groups.items():
                group.sort(key=lambda p:(float(rows[p][3]),float(rows[p][2]),p))
                for index,old in enumerate(group,1):display[mapping[old]]=base+(f' {index:02d}' if len(group)>1 else '')
            assert len(set(display.values()))==len(display),'Duplicate display names'
            names[map_id]=display
            path=f'maps/{map_id}/wc_world_map.txt';text=read(path).decode('utf-8-sig');lines=[];section=''
            for line in text.splitlines():
                if line.strip().startswith('['):section=line.strip()
                if section=='[territories]' and line.strip() and not line.lstrip().startswith((';','#','[')):
                    row=[p.strip() for p in line.split('|')];row[0]=mapping[row[0]];row[5]=';'.join(mapping[p] for p in row[5].split(';') if p);line=' | '.join(row)
                lines.append(line)
            output(path,('\n'.join(lines)+'\n').encode())
            path=f'maps/{map_id}/province_polygons.json';payload=obj(path)
            valid={}
            for kind,water in [('land',False),('water',True)]:
                subset={p:rings for p,rings in payload['polygons'].items() if (rows[p][1] in ('Sea Zone','Ocean'))==water}
                cache=payload.get(kind+'_raster_cache',{})
                valid[kind]=set(cache.get('polygons',{}))==set(subset) and cache.get('source_sha256')==digest(subset)
            # ID order is preserved, so the retained border buffer's float indices
            # and all vertex/raster arrays stay byte-for-byte unchanged.
            assert [mapping[p] for p in sorted(rows)]==sorted(mapping.values())
            payload=remap(payload)
            for kind,water in [('land',False),('water',True)]:
                if valid[kind]:payload[kind+'_raster_cache']['source_sha256']=digest({mapping[p]:payload['polygons'][mapping[p]] for p in rows if (rows[p][1] in ('Sea Zone','Ocean'))==water})
            if 'render_borders' in payload:payload['render_borders']['ids_sha256']=hashlib.sha256('\n'.join(sorted(mapping.values())).encode()).hexdigest()
            output(path,payload)
            prov=f'maps/{map_id}/provenance.json'
            if 'World_Conquest_v208/'+prov in archive.namelist():output(prov,remap(obj(prov)))
            report[map_id]=dict(locations=len(rows),land=sum(row[1] not in ('Sea Zone','Ocean') for row in rows.values()),
                geometry_coordinates_and_border_buffer_unchanged=True,valid_raster_caches_preserved=valid,
                examples=list(display.items())[:5])
            del payload
        catalogs=['data/scenarios/'+n for n in ('regions.json','areas.json','historical_demographics_1400.json','historical_markets.json','subjects.json','japan_1400.json')]
        catalogs+=['data/countries/'+n for n in ('wc_country_tags_1400.json','wc_japan_clans_1400.json','capital_reference_1400.json')]
        catalogs+=['data/content/wc_connection_types.json','data/content/wc_content.json']
        for name in catalogs:
            before=obj(name);after=remap(before)
            if after!=before:output(name,after)
        output('data/content/province_id_aliases.json',dict(schema=1,source='v208',maps=aliases))
        output('data/scenarios/province_names.json',dict(schema=1,policy='Geographic display names; numbers distinguish neighboring districts. Internal IDs stay stable.',maps=names))
    # Preflight the entire transaction before replacing any live file.
    for name in changed:
        path=ROOT/name;newhash=hashlib.sha256((stage/name).read_bytes()).hexdigest()
        assert not path.exists() if original[name] is None else hashlib.sha256(path.read_bytes()).hexdigest() in (original[name],newhash),name
    for name in changed:
        target=ROOT/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((stage/name).read_bytes())
    result=dict(release='v209',maps=report,changed_files=changed,source_sha256=original,assets_untouched=True)
    (ROOT/'validation_current/province_ids_v209.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
