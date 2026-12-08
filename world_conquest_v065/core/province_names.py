"""Separate display names and stable province IDs; optional old-save ID migration."""
import json
import re

PREFIXES={'world_1400':'WLD','japan_1400':'JPN','north_america':'NAM'}


def next_id(ids,map_id):
    prefix=PREFIXES.get(map_id,'PRV')
    numbers=[int(p[len(prefix)+1:]) for p in ids if re.fullmatch(prefix+r'-\d{6}',p)]
    return f'{prefix}-{max(numbers,default=0)+1:06d}'


def load_names(data_dir,map_id=None):
    path=data_dir/'scenarios/province_names.json'
    if not path.is_file():return {}
    maps=json.loads(path.read_text(encoding='utf-8')).get('maps',{})
    return maps.get(map_id,{}) if map_id is not None else {p:name for names in maps.values() for p,name in names.items()}


def migrate_save_ids(state,current_ids,map_id,data_dir):
    owners=state.get('territory_owner',{})
    if not isinstance(owners,dict) or set(owners)==set(current_ids):return state
    path=data_dir/'content/province_id_aliases.json'
    if not path.is_file():return state
    mapping=json.loads(path.read_text(encoding='utf-8')).get('maps',{}).get(map_id,{})
    if set(owners)!=set(mapping) or set(mapping.values())!=set(current_ids):return state
    # Jobs and production receipts contain colon-delimited province IDs. Match
    # whole fields only, never arbitrary substrings in names, logs or RNG state.
    pattern=re.compile(r'(?<![^:|])(?:'+'|'.join(re.escape(k) for k in sorted(mapping,key=len,reverse=True))+r')(?=[:|]|$)')
    def text(value):
        if value in mapping:return mapping[value]
        return pattern.sub(lambda match:mapping[match.group()],value) if ':' in value or '|' in value else value
    def convert(value):
        if isinstance(value,str):return text(value)
        if isinstance(value,list):return [convert(v) for v in value]
        if isinstance(value,dict):return {text(k):convert(v) for k,v in value.items()}
        return value
    return convert(state)
