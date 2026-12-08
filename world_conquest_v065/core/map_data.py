"""Pure map-file parsing helpers extracted during v057 architectural cleanup."""
from pathlib import Path
from math import isfinite


def is_sea_zone(territories, province):
    record=territories.get(province)
    return isinstance(record,(tuple,list)) and len(record)>2 and record[2] in ('Sea Zone', 'Ocean')


def parse_location_coordinates(continent, x_text, y_text):
    coordinate=float if continent in ('Sea Zone', 'Ocean') else int
    x,y=coordinate(x_text),coordinate(y_text)
    if not isfinite(x) or not isfinite(y):raise ValueError('Nonfinite location coordinates')
    return x,y


def read_map_records(map_path):
    """Parse a World Conquest map file into dimensions and normalized records."""
    path = Path(map_path)
    if not path.is_file():
        raise FileNotFoundError(f"Map file not found: {path}")
    width = height = None
    records = []
    section = None
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            continue
        if section == "map":
            if "=" not in line:
                raise ValueError(f"Invalid map setting on line {line_number}: {line}")
            key, value = (part.strip() for part in line.split("=", 1))
            if key.lower() == "width": width = int(value)
            elif key.lower() == "height": height = int(value)
        elif section == "territories":
            parts = [part.strip() for part in line.split("|")]
            if len(parts) not in (6,7,9,12,13):
                raise ValueError(f"Invalid territory entry on line {line_number}; expected six, seven, nine, twelve or thirteen fields")
            name, continent, x_text, y_text, owner, neighbors = parts[:6]
            if not name or not continent:
                raise ValueError(f"Missing name or continent on line {line_number}")
            x,y=parse_location_coordinates(continent,x_text,y_text)
            records.append((name, continent, x, y, owner, tuple(
                item.strip() for item in neighbors.split(";") if item.strip())))
    if width is None or height is None or width < 200 or height < 200:
        raise ValueError("Map width and height must both be present and at least 200")
    if not records:
        raise ValueError("No territories were found in the selected map file")
    names = [record[0] for record in records]
    if len(names) != len(set(names)):
        raise ValueError("Map contains duplicate territory names")
    properties=read_location_properties(path)
    blocked={p for p,v in properties.items() if v.get('impassable')}
    valid = set(names)
    for name, _, _, _, _, neighbors in records:
        if name in blocked and neighbors:raise ValueError('Impassable province has connections: '+name)
        for neighbor in neighbors:
            if neighbor in blocked:raise ValueError('Connection enters impassable province: '+neighbor)
            if neighbor not in valid:
                raise ValueError(f"Territory '{name}' refers to unknown neighbor '{neighbor}'")
            if neighbor == name:
                raise ValueError(f"Territory '{name}' cannot be connected to itself")
    return width, height, records


def read_produced_goods(map_path):
    from core.goods_market import NATURAL_GOODS
    result={};section=None;properties=read_location_properties(map_path)
    for raw in Path(map_path).read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if line.startswith('['):section=line.lower();continue
        if section!='[territories]' or not line or line.startswith((';','#')):continue
        fields=[v.strip() for v in line.split('|')]
        if len(fields) not in (6,7,9,12,13):continue
        good=fields[6] if len(fields)>=7 else ('none' if fields[1] in ('Sea Zone', 'Ocean') else 'food')
        if good=='horses':good='livestock'  # Legacy authoring token; current files use livestock.
        if good=='trade':good='spices'  # Frozen campaign files retain their original spelling.
        empty_land=any(properties.get(fields[0],{}).get(k) for k in ('impassable','uninhabited'))
        if good not in (*NATURAL_GOODS,'none') or (fields[1] not in ('Sea Zone', 'Ocean') and good=='none' and not empty_land):raise ValueError(f'Invalid produced good for {fields[0]}')
        result[fields[0]]=good
    return result


def read_owner_tags(map_path, known_tags):
    """Return unique recognized non-neutral owner tags in file order."""
    _, _, records = read_map_records(map_path)
    known = set(known_tags)
    result = []
    for record in records:
        tag = record[4]
        if tag and tag.lower() != "neutral" and tag in known and tag not in result:
            result.append(tag)
    return result


def read_location_environments(map_path):
    from core.location_environment import TERRAIN_TRAVEL,VEGETATION_TRAVEL
    result={};section=False
    for raw in Path(map_path).read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if line.startswith('['):section=line.lower()=='[territories]';continue
        if not section or not line or line.startswith((';','#')):continue
        fields=[v.strip() for v in line.split('|')]
        if len(fields) not in (6,7,9,12,13):raise ValueError('Invalid location fields')
        terrain,vegetation=fields[7:9] if len(fields)>=9 else (('Ocean','None') if fields[1] in ('Sea Zone', 'Ocean') else ('Plains','Grassland'))
        if terrain not in TERRAIN_TRAVEL or vegetation not in VEGETATION_TRAVEL:raise ValueError(f'Invalid environment for {fields[0]}')
        result[fields[0]]=(terrain,vegetation)
    return result


def read_location_properties(map_path):
    """Optional thirteen-field location JSON; older/frozen location rows unchanged."""
    import json
    result={};section=False
    for raw in Path(map_path).read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if line.startswith('['):section=line.lower()=='[territories]';continue
        if not section or not line or line.startswith((';','#')):continue
        fields=[s.strip() for s in line.split('|')]
        properties=json.loads(fields[12]) if len(fields)==13 else {}
        if not isinstance(properties,dict) or any(k in properties and type(properties[k]) is not bool for k in ('impassable','uninhabited')):
            raise ValueError('Invalid location properties: '+fields[0])
        if 'population_1444' in properties and (type(properties['population_1444']) is not int or properties['population_1444']<0 or fields[1] in ('Sea Zone','Ocean')):
            raise ValueError('Invalid reference population: '+fields[0])
        if properties.get('impassable'):
            if fields[1] in ('Sea Zone','Ocean') or fields[4]!='Neutral' or fields[6]!='none':
                raise ValueError('Impassable land must be neutral and unproductive: '+fields[0])
            if len(fields)>=12 and (json.loads(fields[9]) or json.loads(fields[11]) or json.loads(fields[10]).get('tag')!='Neutral'):
                raise ValueError('Impassable land cannot have national titles: '+fields[0])
        if properties.get('uninhabited'):
            if fields[1] in ('Sea Zone','Ocean') or fields[4]!='Neutral' or fields[6]!='none':
                raise ValueError('Uninhabited land must be neutral and unproductive: '+fields[0])
            if json.loads(fields[9]) or json.loads(fields[11]) or json.loads(fields[10]).get('tag')!='Neutral':
                raise ValueError('Uninhabited land cannot have national titles: '+fields[0])
        result[fields[0]]=properties
    return result
