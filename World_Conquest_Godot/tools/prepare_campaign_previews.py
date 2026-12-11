"""Offline setup-map assets; never start a campaign or bake runtime caches.
Run after scenario edits. Runtime uses one <=1280px image and a CPU ID raster.
"""
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
TERRAINS = {"Plains": "#a5b67c", "Hills": "#a59170", "Highlands": "#877d66",
            "Mountains": "#a5a3a0", "Desert": "#dbc797", "Marshland": "#6e9a98", "Savanna": "#b3b577"}

def color(value):
    raw = hashlib.sha256(value.encode()).digest()
    return tuple(70 + x % 140 for x in raw[:3])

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
        if province.get('water'): continue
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
            for mode in images: pens[mode].polygon(points, fill=colors[mode], outline='#3e4a46')
            pick.polygon(points, fill=(index & 255, (index >> 8) & 255, (index >> 16) & 255))
    folder = ROOT / 'assets' / 'campaign_previews' / scenario['id']
    folder.mkdir(parents=True, exist_ok=True)
    for mode, img in images.items(): img.save(folder / (mode + '.png'), optimize=True)
    picks.save(folder / 'pick.png', optimize=True)
    manifest = {'schema': 1, 'size': size, 'map_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'polygons_sha256': hashlib.sha256(polygons.read_bytes()).hexdigest(), 'locations': rows}
    (folder / 'index.json').write_text(json.dumps(manifest, separators=(',', ':')), encoding='utf-8')
    print(scenario['id'], size, len(rows) - 1, 'land IDs; RGBA visible texture bytes <=', size[0] * size[1] * 4)

if __name__ == '__main__':
    for entry in json.loads((ROOT / 'data/scenarios/index.json').read_text(encoding='utf-8'))['scenarios']:
        if entry.get('ready'): prepare(entry)
