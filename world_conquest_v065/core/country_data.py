"""Country-tag data validation independent of the Tkinter application."""
import json
import re
from pathlib import Path

REQUIRED_COUNTRY_FIELDS = ("name", "primary_culture", "starting_ruler", "capital_name", "capital_province")


def load_country_definitions(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Country tag file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    countries = data.get("countries") if isinstance(data, dict) else None
    if not isinstance(countries, list) or not countries:
        raise ValueError("The country tag file must contain a non-empty 'countries' list.")
    seen = set()
    for country in countries:
        if not isinstance(country, dict):
            raise ValueError("Each country tag entry must be an object.")
        tag = country.get("tag", "")
        if not isinstance(tag, str) or not re.fullmatch(r"[A-Z0-9]{4}", tag):
            raise ValueError(f"Invalid tag {tag!r}: tags must be exactly four uppercase letters/digits.")
        if tag in seen:
            raise ValueError(f"Duplicate country tag: {tag}")
        seen.add(tag)
        if 'short_name' in country and (not isinstance(country['short_name'],str) or not country['short_name'].strip() or len(country['short_name'])>80):
            raise ValueError('Invalid country short_name: '+tag)
        for field in REQUIRED_COUNTRY_FIELDS:
            if not isinstance(country.get(field), str) or not country[field].strip():
                raise ValueError(f"Country {tag} is missing required field '{field}'.")
    return data, countries


def capital_province_for_map(country,map_path):
    """Resolve scenario-specific IDs; explicit null means country absent there."""
    scenario=Path(map_path).parent.name
    if country.get('scenario_only') and scenario not in country['scenario_only'] and scenario not in country.get('capital_provinces',{}):return ''
    mapped=country.get('capital_provinces',{})
    if scenario in mapped:return mapped[scenario] or ''
    return str(country.get('capital_province',''))


def saved_country_order(settings,countries,selected_tag):
    """Restore numeric nation indexes independently of changed starting borders."""
    known=[country['tag'] for country in countries]
    saved=settings.get('indexed_country_tags')
    if (not isinstance(saved,list) or len(saved)!=len(known) or
            set(saved)!=set(known) or len(set(saved))!=len(saved) or saved[0]!=selected_tag):
        raise ValueError('Invalid saved country index order')
    return saved[:]


def countries_for_scenario(base,regional,map_path,event_tags=()):
    """Regional tags are selectable only in their scenario or explicitly activated by events."""
    scenario=Path(map_path).parent.name
    local=[c for c in regional if scenario in c.get('scenario_only',[])]
    result=local if local else [c for c in base if not c.get('scenario_only') or scenario in c['scenario_only']]
    known={c['tag'] for c in result}
    for country in [*base,*regional]:
        if country['tag'] in event_tags and country['tag'] not in known:result.append(country);known.add(country['tag'])
    return result
