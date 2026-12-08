"""Read authored province profiles; geography is resolved offline, never per frame."""
import copy,json,math
from pathlib import Path

_cache={}

def load_profiles(path,scenario,provinces):
    path=Path(path);key=(str(path),path.stat().st_mtime_ns,scenario)
    if key not in _cache:
        payload=json.loads(path.read_text(encoding='utf-8'))
        if payload.get('schema')!=1:raise ValueError('Invalid historical demographics schema')
        profiles=payload['maps'][scenario]
        for province,profile in profiles.items():
            for group in ('cultures','religions'):
                values=profile[group]
                if (not isinstance(values,dict) or not values or
                    any(not isinstance(name,str) or not name or type(value) not in (int,float) or not math.isfinite(value) or value<=0 for name,value in values.items()) or
                    abs(sum(values.values())-100)>1e-6):raise ValueError(f'Invalid historical {group}: {province}')
        _cache.clear();_cache[key]=profiles
    result=_cache[key]
    land={p for p,r in provinces.items() if r[2] not in ('Sea Zone','Ocean')}
    if land-result.keys():raise ValueError('Missing historical province profiles')
    return result

def demographic_parts(profiles,province):
    profile=profiles.get(province)
    return (copy.deepcopy(profile['cultures']),copy.deepcopy(profile['religions'])) if profile else ({},{})
