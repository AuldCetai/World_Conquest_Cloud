"""Read existing assets/maps or an explicit display snapshot; never load a game."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from .contracts import Appearance, MapGeometry, Province, Snapshot,Overlay

ROOT = Path(__file__).resolve().parents[1]
MAINTAINED = ('japan_1400', 'north_america', 'world_1400')

def capital_province(map_id, tag, root=ROOT):
    """Resolve scenario-specific capitals from existing catalogs, never UI order."""
    catalog='wc_japan_clans_1400.json' if map_id=='japan_1400' else 'wc_country_tags_1400.json'
    from core.world_configuration import data_directory
    countries=json.loads((data_directory(root/'data')/'countries'/catalog).read_text(encoding='utf-8-sig'))['countries']
    country=next((c for c in countries if c['tag']==tag),None)
    if country is None:raise ValueError('Unknown scenario tag: '+tag)
    capital=country.get('capital_provinces',{}).get(map_id)
    if not capital:raise ValueError('No scenario capital for '+tag)
    return capital

def definitions(root=ROOT):
    from core.world_configuration import data_directory
    data = json.loads((data_directory(root/'data')/'content/wc_map_registry.json').read_text())
    from core.world_configuration import configuration_registry
    data=configuration_registry(data)
    return {d['id']: d for d in data['maps']}

def water_fill_digest(polygons, rows):
    water={p:rings for p,rings in polygons.items() if rows[p][1] in ('Sea Zone','Ocean')}
    return sha256(json.dumps(water,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def water_fill_cache(payload, rows):
    """Ignore an obsolete derived cache after an editor changes water geometry."""
    cache=payload.get('water_raster_cache',{})
    expected={p for p,r in rows.items() if r[1] in ('Sea Zone','Ocean')}
    if set(cache.get('polygons',{}))!=expected:return {}
    if cache.get('source_sha256')!=water_fill_digest(payload['polygons'],rows):return {}
    return cache['polygons']


def land_fill_cache(payload, rows):
    """Use only a complete, source-matched offline land raster guard."""
    cache=payload.get('land_raster_cache',{})
    land={p:rings for p,rings in payload['polygons'].items() if rows[p][1] not in ('Sea Zone','Ocean')}
    if cache.get('schema')!=1 or set(cache.get('polygons',{}))!=set(land):return {}
    digest=sha256(json.dumps(land,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if cache.get('source_sha256')!=digest:return {}
    return cache['polygons']


def load_map(map_id, root=ROOT):
    from core.map_data import read_map_records,read_location_properties
    entry = definitions(root)[map_id]
    path = root/entry['map_file']; polygon_path = path.with_name('province_polygons.json')
    width, height, records = read_map_records(path)
    raw = polygon_path.read_bytes(); payload=json.loads(raw);polygons=payload['polygons']
    by_id = {r[0]: r for r in records};properties=read_location_properties(path)
    if set(polygons) != set(by_id): raise ValueError('Map and polygon province IDs differ')
    provinces = [];water_fills=water_fill_cache(payload,by_id);land_fills=land_fill_cache(payload,by_id)
    for name in sorted(by_id):
        record = by_id[name]
        rings = tuple(tuple((float(x), float(y)) for x, y in ring) for ring in polygons[name])
        if not any(len(r) >= 3 for r in rings): raise ValueError('No polygon: '+name)
        provinces.append(Province(name, record[1], rings, (record[2], record[3]),fill_rings=land_fills.get(name,water_fills.get(name)),label_eligible=not properties.get(name,{}).get("impassable",False)))
    revision = sha256(raw + path.read_bytes()).hexdigest()
    border_rows=None;micro_edges=0
    cache=payload.get('render_borders')
    if cache:
        import base64,zlib
        expected=sha256('\n'.join(sorted(by_id)).encode()).hexdigest()
        if cache.get('schema')!=1 or cache.get('ids_sha256')!=expected:raise ValueError('Stale render border IDs; rebuild display borders')
        border_rows=zlib.decompress(base64.b64decode(cache['data']));micro_edges=cache['suppressed_micro_edges']
        if len(border_rows)!=cache['count']*24:raise ValueError('Invalid render border data')
    geometry = MapGeometry(map_id, (width, height), revision, tuple(provinces),border_rows,micro_edges)
    # Use real catalog colors when present. Missing/modded tags get a stable color.
    colors = {};names={}
    from core.world_configuration import data_directory
    data_root=data_directory(root/'data')
    for catalog in sorted(set(data_root.rglob('*tags*.json')) | {data_root/'countries/wc_japan_clans_1400.json'}):
        if not catalog.is_file(): continue
        data = json.loads(catalog.read_text(encoding='utf-8-sig'))
        for country in data.get('countries', []):
            names[country['tag']]=country.get('short_name') or country['tag']
            if country.get('color', '').startswith('#') and len(country['color']) == 7:
                value = country['color'][1:]
                colors[country['tag']] = tuple(int(value[i:i+2], 16)/255 for i in (0,2,4))
    def color(tag):
        rgb = colors.get(tag)
        if rgb is None:
            rgb = tuple(.25 + value/255*.5 for value in sha256(tag.encode()).digest()[:3])
        return (*rgb, .62 if tag.lower() != 'neutral' else .20)
    appearances = {}
    for p in provinces:
        tag = by_id[p.id][4] or 'Neutral'
        appearances[p.id] = Appearance(tag, tag, color(tag), color(tag))
    return geometry, Snapshot(revision, 0, appearances,country_names=names), root/entry['background_file']

def save_snapshot(path, geometry, snapshot):
    if snapshot.geometry_revision != geometry.revision: raise ValueError('Geometry revision differs')
    data = dict(schema=2, map_id=geometry.map_id, geometry_revision=geometry.revision,
                revision=snapshot.revision, appearances={k: asdict(v) for k,v in snapshot.appearances.items()},
                visibility=dict(snapshot.visibility),overlays=[asdict(o) for o in snapshot.overlays],options=dict(snapshot.options),bindings=dict(snapshot.bindings),inspected=snapshot.inspected,country_names=dict(snapshot.country_names),label_scale=snapshot.label_scale,geographic_labels=dict(snapshot.geographic_labels))
    Path(path).write_text(json.dumps(data, indent=2), encoding='utf-8')

def load_snapshot(path, geometry):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema') not in (1,2) or data.get('map_id') != geometry.map_id or data.get('geometry_revision') != geometry.revision:
        raise ValueError('Snapshot belongs to different geometry')
    if set(data['appearances']) != {p.id for p in geometry.provinces}: raise ValueError('Incomplete snapshot')
    result = {name: Appearance(v['owner'], v['controller'], tuple(v['color']), tuple(v['controller_color']))
              for name,v in data['appearances'].items()}
    return Snapshot(geometry.revision,data['revision'],result,data.get('visibility',{}),tuple(Overlay(**v) for v in data.get('overlays',())),data.get('options',{}),data.get('bindings',{}),data.get('inspected'),data.get('country_names',{}),data.get('label_scale',1.),data.get('geographic_labels',{}))

def initial_observation(geometry,snapshot,tag,root=ROOT):
    """Initial scenario sight via the existing intelligence rules, without simulation."""
    from dataclasses import replace
    from core.intelligence import Intelligence,RegionCatalog
    from core.map_data import read_map_records
    entry=definitions(root)[geometry.map_id]
    _,_,records=read_map_records(root/entry['map_file'])
    territories={p.id:(*p.center,p.kind) for p in geometry.provinces}
    neighbors={r[0]:r[5] for r in records};owners={p:a.owner for p,a in snapshot.appearances.items()}
    from core.world_configuration import data_directory
    config=json.loads((data_directory(root/'data')/'scenarios/regions.json').read_text())['maps'][geometry.map_id]
    catalog=RegionCatalog(config,territories);intel=Intelligence()
    subjects=json.loads((data_directory(root/'data')/'scenarios/subjects.json').read_text()).get('subjects',{})
    intel.update(tag,territories,neighbors,owners,{},[],lambda a,b:False,subjects,catalog,capital_province(geometry.map_id,tag,root),bool(entry.get('terra_incognita',geometry.map_id=='world_1401_1350')))
    intel.observe_ownership(owners,owners)
    appearances={p:a if p in intel.known else Appearance('Unknown','Unknown',(0.,0.,0.,0.),(0.,0.,0.,0.)) for p,a in snapshot.appearances.items()}
    overlays=tuple(Overlay('location:'+p.id,'location',p.id,p.center,layer=10) for p in geometry.provinces if p.id in intel.visible and p.land)
    return replace(snapshot,appearances=appearances,visibility={p:2 if p in intel.visible else 1 if p in intel.known else 0 for p in territories},overlays=overlays)
