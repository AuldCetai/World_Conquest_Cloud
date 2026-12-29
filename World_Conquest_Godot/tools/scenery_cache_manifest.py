"""Dependency preflight for authored scenery. Standard-library only.

Builders refresh only the groups they generated. A check never repairs files or
marks stale assets current. Private editor configurations are checked in Godot.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path('data/regions/scenery_cache_manifest.json')
CAMPAIGN = Path('data/scenarios/japan_1400/campaign_frontier.json')
BASE = Path('data/scenarios/japan_1400')
# Only these v289 Git blobs have a different terminal newline from the builder.
# Mirror map/scenery_cache_validator.gd and leave all stored hashes byte-exact.
TERMINAL_EOL_FILES = {
    (BASE/'polygons_current.json').as_posix(), (BASE/'map.json').as_posix(),
    (BASE/'harbors.json').as_posix(), 'data/regions/ryukyu/scenery.json',
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local(root, path):
    relative = Path(path.removeprefix('res://'))
    target = (root/relative).resolve()
    if relative.is_absolute() or '..' in relative.parts or not target.is_relative_to(root.resolve()):
        raise ValueError(f'Unsafe scenery dependency: {path}')
    return target


def matches_hash(root, relative, expected, hashes):
    target = local(root, relative)
    if relative not in hashes:
        hashes[relative] = sha(target) if target.is_file() else ''
    if not hashes[relative]:
        return False
    if hashes[relative] == expected:
        return True
    if relative not in TERMINAL_EOL_FILES:
        return False
    key = (relative, 'terminal_eol')
    if key not in hashes:
        data = target.read_bytes()
        if len(data) < 2 or not data.endswith(b'\n'):
            return False
        crlf = data.endswith(b'\r\n')
        body = data[:-2] if crlf else data[:-1]
        if not body or body.endswith((b'\r', b'\n')):
            return False
        swapped = body + (b'\n' if crlf else b'\r\n')
        hashes[key] = hashlib.sha256(swapped).hexdigest()
    return hashes[key] == expected


def definitions(root):
    campaign = read(root/CAMPAIGN)
    geometry = [p['geometry'].removeprefix('res://') for p in campaign['region_modules']]
    offshore = []
    if campaign.get('ocean_expansion_version') == 1:
        offshore = ['data/regions/frontier/unknown_lands.json'] + [
            'data/regions/bluewater/' + file for file in (
                'unknown_lands.json', 'continental_shelf.bin', 'island_silhouette.bin',
                'island_relief.bin', 'island_hydro.bin', 'island_shores.bin', 'ocean_life.bin')]
    if campaign.get('southern_expansion_version'):
        offshore.extend(['data/regions/frontier/road_joins.json','data/regions/frontier/border_soil.bin',
                         'data/regions/ming/road_alignment.bin'])
    roads = read(root/BASE/'road_provinces.json')
    road_sources = [(BASE/name).as_posix() for name in roads['source_sha256']]
    return {
        'regional_scenery': {'inputs': [CAMPAIGN.as_posix(), (BASE/'polygons_current.json').as_posix(),
                                      *geometry, *offshore, 'data/regions/ming/roads.bin', 'data/regions/ryukyu/scenery.json'],
                             'outputs': ['data/regions/visual_scenery.json', 'data/regions/ming/carts.bin'],
                             'repair': 'Run tools/rebuild_visual_scenery.py --apply --snapshot <outside-folder> after final map edits.'},
        'overland_markets': {'inputs': [CAMPAIGN.as_posix(), *geometry],
                             'outputs': ['data/regions/frontier/overland.bin'],
                             'repair': 'Run tools/frontier_land_trade.py after final map edits.'},
        'merchant_shipping': {'inputs': geometry, 'outputs': ['data/regions/frontier/merchant_fleet.bin'],
                              'repair': 'Rebind fleet sight cells with tools/remap_fleet_zones.py as part of the regional rebuild.'},
        'japan_roads': {'inputs': road_sources,
                        'outputs': [(BASE/'road_provinces.json').as_posix(), (BASE/'road_provinces.bin').as_posix()],
                        'repair': 'Run tools/prepare_road_provinces.py after editing base Japanese roads.'},
        'japan_harbors': {'inputs': [(BASE/name).as_posix() for name in
                                   ['map.json', 'polygons.json', 'roads.json', 'rivers.json']],
                          'outputs': [(BASE/'harbors.json').as_posix()],
                          'repair': 'Run tools/prepare_japan_harbors.py after changing the Japanese shoreline or access roads.'},
    }


def verify_embedded(root, name):
    campaign = read(root/CAMPAIGN)
    packs = {p['id']: sha(local(root, p['geometry'])) for p in campaign['region_modules']}
    if name == 'regional_scenery':
        if campaign.get('ocean_expansion_version') == 1:
            masked = [(root / 'data/regions' / r / 'unknown_lands.json').read_bytes()
                      for r in ('frontier', 'bluewater')]
            normalized = b''.join(hashlib.sha256(b.strip()).digest() for b in masked)
            original = b''.join(hashlib.sha256(b).digest() for b in masked)
            folder = root / 'data/regions/bluewater'
            relief = hashlib.sha256((folder / 'island_relief.bin').read_bytes()).digest()
            for asset, magic, offset, expected in (
                ('continental_shelf.bin', b'SHF2', 36, normalized),
                ('island_relief.bin', b'ISL1', 32, normalized),
                ('island_hydro.bin', b'HYD1', 24, normalized),
                ('island_silhouette.bin', b'ISG2', 32, original),
                ('island_shores.bin', b'PAL1', 12, relief),
                ('ocean_life.bin', b'WCLIFE01', 8, b'')):
                with (folder / asset).open('rb') as f:
                    header = f.read(offset + len(expected))
                if not header.startswith(magic) or header[offset:] != expected:
                    raise ValueError(f'Stale {asset}. See data/regions/bluewater/README.md')
        document = read(root/'data/regions/visual_scenery.json')
        if document.get('campaign_sha256') != sha(root/CAMPAIGN):
            raise ValueError('Scenery sidecar was not built from the current campaign')
        for key, pack in document['packs'].items():
            if pack['geometry_sha256'] != packs.get(key):
                raise ValueError(f'Stale scenery pack: {key}')
        traffic = document['packs']['ming']['land_traffic']
        if sha(local(root, traffic['path'])) != traffic['sha256'] or sha(root/'data/regions/ming/roads.bin') != traffic['roads_sha256']:
            raise ValueError('Stale or corrupt Chinese cart routes')
    elif name == 'overland_markets':
        raw = (root/'data/regions/frontier/overland.bin').read_bytes()
        if raw[:8] != b'WCLAND01' or raw[20:52].hex() != packs['frontier']:
            raise ValueError('Stale overland market chart')
    elif name == 'merchant_shipping':
        raw = (root/'data/regions/frontier/merchant_fleet.bin').read_bytes()
        if raw[:8] != b'WCFLEET1':
            raise ValueError('Invalid fleet header')
        size = struct.unpack_from('<I', raw, 8)[0]
        info = json.loads(raw[12:12+size])
        if info['regions'] != packs or hashlib.sha256(raw[12+size:]).hexdigest() != info['sha256']:
            raise ValueError('Stale or corrupt merchant shipping')
    elif name == 'japan_roads':
        info = read(root/BASE/'road_provinces.json')
        hashes = {}
        if any(not matches_hash(root, (BASE/path).as_posix(), value, hashes)
               for path, value in info['source_sha256'].items()):
            raise ValueError('Stale Japanese road sources')
        if sha(local(root, info['binary'])) != info['binary_sha256']:
            raise ValueError('Corrupt Japanese road cache')


def refresh(root=ROOT, groups=(), initialize=False):
    root = Path(root).resolve()
    path = root/MANIFEST
    specs = definitions(root)
    if initialize:
        if path.exists():
            raise ValueError('Manifest already exists; use the relevant builder to refresh its group')
        document = {'schema': 1, 'map_id': 'japan_1400', 'authored_map': 'res://'+CAMPAIGN.as_posix(), 'groups': {}}
        groups = tuple(specs)
    else:
        if not path.exists():
            return  # Historical/isolated builder inputs have no current manifest.
        document = read(path)
    # Validate all requested artifacts before publishing any new fingerprints.
    for name in groups:
        if name not in specs:
            raise ValueError(f'Unknown scenery group: {name}')
        verify_embedded(root, name)
    for name in groups:
        spec = specs[name]
        document['groups'][name] = {kind: {p: sha(local(root, p)) for p in spec[kind]} for kind in ('inputs', 'outputs')}
        document['groups'][name]['repair'] = spec['repair']
    temp = path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(document, indent=2)+'\n', encoding='utf-8')
    temp.replace(path)


def check(root=ROOT):
    root = Path(root).resolve()
    path = root/MANIFEST
    if not path.exists():
        return [{'group': 'manifest', 'message': 'Missing scenery dependency manifest'}]
    document = read(path)
    if document.get('schema') != 1 or document.get('map_id') != 'japan_1400':
        return [{'group': 'manifest', 'message': 'Unsupported scenery dependency manifest'}]
    result = []
    hashes = {}
    for name, spec in definitions(root).items():
        group = document.get('groups', {}).get(name, {})
        for kind in ('inputs', 'outputs'):
            if set(group.get(kind, {})) != set(spec[kind]):
                result.append({'group': name, 'message': f'Dependency coverage changed: {kind}', 'repair': spec['repair']})
            for file, expected in group.get(kind, {}).items():
                if not matches_hash(root, file, expected, hashes):
                    result.append({'group': name, 'message': f'{kind} changed or missing: {file}', 'repair': spec['repair']})
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initialize', action='store_true', help='One-time registration of the validated current setup')
    args = parser.parse_args()
    try:
        if args.initialize:
            refresh(initialize=True)
        issues = check()
        print(json.dumps({'ok': not issues, 'issues': issues}, indent=2))
        raise SystemExit(1 if issues else 0)
    except (ValueError, KeyError, OSError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
        raise SystemExit(1)
