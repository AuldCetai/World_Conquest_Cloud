"""Offline setup-map assets; never start a campaign or bake runtime caches.
Run after scenario edits. Runtime uses one <=1280px image and a CPU ID raster.
"""
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
TERRAINS = {"Plains": "#a5b67c", "Hills": "#a59170", "Highlands": "#877d66",
            "Mountains": "#a5a3a0", "Desert": "#dbc797", "Marshland": "#6e9a98", "Savanna": "#b3b577"}

def color(value):
    raw = hashlib.sha256(value.encode()).digest()
    return tuple(70 + x % 140 for x in raw[:3])


def is_water(province):
    return province.get('water', False) or province.get('terrain') in ('Ocean', 'Sea Zone')


def border_edges(world):
    """The same exact shared edges as the runtime; never polygon-part seams."""
    if world.get('borders_binary'):
        ids = sorted(world['provinces'])
        data = (ROOT / world['borders_binary'].removeprefix('res://')).read_bytes()
        for ax, ay, bx, by, left, right in struct.iter_unpack('<6f', data):
            yield (ax, ay, bx, by), ids[int(left)] if left >= 0 else '', ids[int(right)] if right >= 0 else ''
    else:
        for ax, ay, bx, by, left, right in world.get('render_edges', []):
            yield (ax, ay, bx, by), str(left or ''), str(right or '')


def country_exterior_edges(world):
    for coordinates, left, right in border_edges(world):
        a = world['provinces'].get(left, {})
        b = world['provinces'].get(right, {})
        a_water, b_water = not a or is_water(a), not b or is_water(b)
        if a_water and b_water:
            continue
        if a_water != b_water or a.get('owner', 'Neutral') != b.get('owner', 'Neutral'):
            yield coordinates


def country_pick_points(world, picks, rows):
    """Visible pixel centres nearest each capital; tiny erased tags use the list."""
    targets = {}
    for pid, p in world['provinces'].items():
        tag = p.get('owner', 'Neutral')
        if tag == 'Neutral' or is_water(p) or p.get('impassable') or not p.get('habitable', False):
            continue
        if tag not in world['countries'] or not world['countries'][tag].get('playable', True):
            continue
        if tag not in targets or world['countries'][tag].get('capital') == pid:
            targets[tag] = (p['x'] / world['width'] * picks.width, p['y'] / world['height'] * picks.height)
    points, distances = {}, {}
    pixels = picks.get_flattened_data() if hasattr(picks, 'get_flattened_data') else picks.getdata()
    for index, rgb in enumerate(pixels):
        location = rgb[0] + rgb[1] * 256 + rgb[2] * 65536
        if not 0 < location < len(rows):
            continue
        row = rows[location]
        tag = row['owner']
        province = world['provinces'][row['province']]
        if tag not in targets or province.get('impassable') or not province.get('habitable', False):
            continue
        x, y = index % picks.width + .5, index // picks.width + .5
        distance = (x - targets[tag][0]) ** 2 + (y - targets[tag][1]) ** 2
        if distance < distances.get(tag, float('inf')):
            distances[tag] = distance
            points[tag] = [x / picks.width, y / picks.height]
    return points

def prepare(scenario):
    source = ROOT / scenario['map'].removeprefix('res://')
    polygons = ROOT / scenario['polygons'].removeprefix('res://')
    world = json.loads(source.read_text(encoding='utf-8'))
    geometry = json.loads(polygons.read_text(encoding='utf-8'))['polygons']
    scale = min(1280 / world['width'], 720 / world['height'])
    size = (round(world['width'] * scale), round(world['height'] * scale))
    images = {mode: Image.new('RGB', size, '#193443') for mode in ('political', 'terrain', 'religious', 'trade')}
    picks = Image.new('RGB', size)
    pens = {key: ImageDraw.Draw(img) for key, img in images.items()}
    pick = ImageDraw.Draw(picks)
    rows = [None]
    countries = world['countries']
    religion_colors = json.loads((ROOT / 'data/content/religion_colors.json').read_text(encoding='utf-8'))['colors']
    for pid, province in sorted(world['provinces'].items()):
        if is_water(province): continue
        index = len(rows)
        owner = province.get('owner', 'Neutral')
        rows.append({'province': pid, 'owner': owner, 'name': province.get('name', pid)})
        faiths = province.get('demographics', {}).get('religions', {})
        faith = max(faiths, key=faiths.get) if faiths else 'Unknown'
        colors = {'political': countries.get(owner, {}).get('color', '#838c78'),
                  'terrain': TERRAINS.get(province.get('terrain'), '#87958b'),
                  'religious': religion_colors.get(faith, color(faith)), 'trade': color(province.get('resource', 'none'))}
        if isinstance(colors['political'], list):
            colors['political'] = tuple(round(v * 255) for v in colors['political'][:3])
        if province.get('impassable'):
            colors['political'] = '#5c6060'
        for ring in geometry.get(pid, []):
            points = [(x * scale, y * scale) for x, y in ring]
            if len(points) < 3: continue
            for mode in images: pens[mode].polygon(points, fill=colors[mode])
            pick.polygon(points, fill=(index & 255, (index >> 8) & 255, (index >> 16) & 255))
    exterior = list(country_exterior_edges(world))
    for ax, ay, bx, by in exterior:
        for pen in pens.values():
            pen.line((ax * scale, ay * scale, bx * scale, by * scale), fill='#17252b', width=1)
    folder = ROOT / 'assets' / 'campaign_previews' / scenario['id']
    folder.mkdir(parents=True, exist_ok=True)
    for mode, img in images.items(): img.save(folder / (mode + '.png'), optimize=True)
    picks.save(folder / 'pick.png', optimize=True)
    manifest = {'schema': 2, 'size': size, 'border_scope': 'country_exterior',
                'country_border_segments': len(exterior), 'country_points': country_pick_points(world, picks, rows),
                'map_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'polygons_sha256': hashlib.sha256(polygons.read_bytes()).hexdigest(), 'locations': rows}
    (folder / 'index.json').write_text(json.dumps(manifest, separators=(',', ':')), encoding='utf-8')
    print(scenario['id'], size, len(rows) - 1, 'land IDs; RGBA visible texture bytes <=', size[0] * size[1] * 4)
    return manifest['polygons_sha256']

if __name__ == '__main__':
    catalog_path = ROOT / 'data/scenarios/index.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    changed = False
    for entry in catalog['scenarios']:
        if entry.get('ready'):
            digest = prepare(entry)
            if entry.get('geometry_sha256') != digest:
                entry['geometry_sha256'] = digest
                changed = True
    if changed:
        catalog_path.write_text(json.dumps(catalog, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
