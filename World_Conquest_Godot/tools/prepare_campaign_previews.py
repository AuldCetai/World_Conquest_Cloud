"""Offline setup-map assets; never start a campaign or bake runtime caches.
Run after scenario edits. Japan also has a close-up border overlay and label anchors.
"""
import argparse
import colorsys
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
TERRAINS = {"Plains": "#a5b67c", "Hills": "#a59170", "Highlands": "#877d66",
            "Mountains": "#a5a3a0", "Desert": "#dbc797", "Marshland": "#6e9a98", "Savanna": "#b3b577"}

def color(value):
    raw = hashlib.sha256(value.encode()).digest()
    return tuple(70 + x % 140 for x in raw[:3])


def is_water(province):
    return province.get('water', False) or province.get('terrain') in ('Ocean', 'Sea Zone')


def world_rect(world):
    """Old background dimensions stay fixed even when the playable map grows."""
    return world.get('world_rect', [0, 0, world['width'], world['height']])


def add_regions(world, geometry):
    """Validate the same regional sources used to load a live campaign."""
    for module in world.get('region_modules', []):
        source = ROOT / module['geometry'].removeprefix('res://')
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != module['sha256']:
            raise ValueError(f'Stale region geometry: {source}')
        region = json.loads(data)
        duplicate = geometry.keys() & region['polygons'].keys()
        if duplicate:
            raise ValueError(f'Duplicate region polygons in {source}: {sorted(duplicate)}')
        geometry.update(region['polygons'])
        world.setdefault('render_edges', []).extend(region.get('render_edges', []))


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
    left, top, width, height = world_rect(world)
    for pid, p in world['provinces'].items():
        tag = p.get('owner', 'Neutral')
        if tag == 'Neutral' or is_water(p) or p.get('impassable') or not p.get('habitable', False):
            continue
        if tag not in world['countries'] or not world['countries'][tag].get('playable', True):
            continue
        if tag not in targets or world['countries'][tag].get('capital') == pid:
            targets[tag] = ((p['x'] - left) / width * picks.width, (p['y'] - top) / height * picks.height)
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


def japan_palette(world):
    """Keep campaign colours wherever adjacent holdings already read distinctly."""
    countries = world['countries']
    adjacent = {tag: set() for tag in countries}
    for _, left, right in border_edges(world):
        a = world['provinces'].get(left, {}).get('owner')
        b = world['provinces'].get(right, {}).get('owner')
        if a in adjacent and b in adjacent and a != b:
            adjacent[a].add(b)
            adjacent[b].add(a)
    # Pick a permanent colour once per country. Neighbours need more separation
    # because the campaign blends their tints with the same underlying soil.
    alternatives = [tuple(round(c * 255) for c in colorsys.hls_to_rgb(h / 36, l, .56))
                    for l in (.51, .63, .39, .70) for h in range(36)]
    palette = {}
    def distance(a, b):
        return sum(w * (x - y) ** 2 for x, y, w in zip(a, b, (1, 1.4, .8)))
    for tag in sorted(countries, key=lambda t: (t != 'Neutral', -len(adjacent[t]), t)):
        base = ImageColor.getrgb(countries[tag]['color'])
        if countries[tag].get('region_pack') == 'ming':
            # A common red/ochre palette ties the commands to the court.
            continue
        neighbors = [palette[t] for t in adjacent[tag] if t in palette and t != 'Neutral']
        def rank(candidate):
            contrast = min((distance(candidate, other) for other in neighbors), default=255**2)
            distinct = min((distance(candidate, other) for other in palette.values()), default=255**2)
            return max(0, 112**2 - contrast), max(0, 14**2 - distinct), distance(candidate, base)
        palette[tag] = min([base, *alternatives], key=rank)
    palette.update({tag:ImageColor.getrgb(c['color']) for tag,c in countries.items() if c.get('region_pack')=='ming'})
    return palette


def japan_label_sites(picks, rows, targets, field, reduction):
    """Interior points across provinces or entire holdings, including islands."""
    small = picks.resize((picks.width // reduction, picks.height // reduction), Image.Resampling.NEAREST)
    w, h = small.size
    owners = [None if not row else row[field] for row in rows]
    pixels = small.get_flattened_data() if hasattr(small, 'get_flattened_data') else small.getdata()
    tags = [owners[r + 256 * g + 65536 * b] for r, g, b in pixels]
    # Two passes give the Chebyshev distance to a pixel outside the holding.
    radius = [0] * len(tags)
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            i = y * w + x
            tag = tags[i]
            if tag in targets and all(tags[i + d] == tag for d in (-1, 1, -w, w, -w-1, -w+1, w-1, w+1)):
                radius[i] = 1 + min(radius[i+d] for d in (-1, -w-1, -w, -w+1))
    for i in reversed(range(w + 1, len(tags) - w - 1)):
        if radius[i]:
            radius[i] = min(radius[i], 1 + min(radius[i+d] for d in (1, w-1, w, w+1)))
    cells = {tag: {} for tag in targets}
    for i, tag in enumerate(tags):
        if tag not in cells:
            continue
        x, y = i % w, i // w
        cell = x // 5, y // 5
        previous = cells[tag].get(cell)
        if previous is None or radius[i] > radius[previous]:
            cells[tag][cell] = i
    result = {}
    for tag, capital in targets.items():
        sites = [[round((i % w + .5) / w, 6), round((i // w + .5) / h, 6), round(radius[i] / w, 6)]
                 for i in cells[tag].values()]
        sites.sort(key=lambda s: (-s[2], (s[0]-capital[0])**2 + (s[1]-capital[1])**2))
        if field == 'owner':
            result[tag] = sites + [[*capital, 0]]
        elif sites:
            result[tag] = sites[:10]
    return result

def selector_basis(world):
    pkeys=('owner','name','x','y','terrain','resource','water','habitable','impassable')
    ckeys=('name','short_name','color','capital','capital_province','region_pack','playable')
    return {'provinces':{k:{**{f:p[f] for f in pkeys if f in p},'religions':p.get('demographics',{}).get('religions',{})} for k,p in world['provinces'].items()},
            'countries':{k:{f:c[f] for f in ckeys if f in c} for k,c in world['countries'].items()},
            'world_rect':world_rect(world)}


def prepare(scenario):
    source = ROOT / scenario['map'].removeprefix('res://')
    polygons = ROOT / scenario['polygons'].removeprefix('res://')
    world = json.loads(source.read_text(encoding='utf-8'))
    geometry = json.loads(polygons.read_text(encoding='utf-8'))['polygons']
    add_regions(world, geometry)
    left, top, width, height = world_rect(world)
    # Keep the original pixels per unit for Japan's small provinces.
    scale = min(1280 / world['width'], 720 / world['height'])
    japan = scenario['id'] == 'japan_1400'
    if japan:
        scale = min(scale * 2, (5120 if width > 12000 else 4096) / width)
    if world.get('southern_expansion_version'):
        scale = min(scale, 4800 / max(width, height))
    palette = japan_palette(world) if japan else {}
    size = (round(width * scale), round(height * scale))
    def project(x, y):
        return (x - left) * scale, (y - top) * scale

    images = {mode: Image.new('RGB', size, '#193443') for mode in ('political', 'terrain', 'religious', 'trade')}
    picks = Image.new('RGB', size)
    pens = {key: ImageDraw.Draw(img) for key, img in images.items()}
    if any(m['id']=='korea' for m in world.get('region_modules',[])):
        # Draw on every visible map mode. The hit map stays empty here.
        mask='ming' if any(m['id']=='ming' for m in world['region_modules']) else 'korea'
        if any(m['id']=='frontier' for m in world['region_modules']): mask='frontier'
        unknown=json.loads((ROOT/'data/regions'/mask/'unknown_lands.json').read_bytes())
        for ring in unknown['rings']:
            points=[project(x,y) for x,y in ring]
            for pen in pens.values():pen.polygon(points,fill='#030507')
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
        if owner in palette:
            colors['political'] = palette[owner]
        if province.get('impassable'):
            colors['political'] = '#5c6060'
        for ring in geometry.get(pid, []):
            points = [project(x, y) for x, y in ring]
            if len(points) < 3: continue
            for mode in images: pens[mode].polygon(points, fill=colors[mode])
            pick.polygon(points, fill=(index & 255, (index >> 8) & 255, (index >> 16) & 255))
    exterior = list(country_exterior_edges(world))
    for ax, ay, bx, by in exterior:
        for pen in pens.values():
            pen.line((project(ax, ay), project(bx, by)), fill='#17252b', width=1)
    folder = ROOT / 'Assets' / 'campaign_previews' / scenario['id']
    folder.mkdir(parents=True, exist_ok=True)
    for mode, img in images.items(): img.save(folder / (mode + '.png'), optimize=True)
    picks.save(folder / 'pick.png', optimize=True)
    manifest = {'schema': 2, 'size': size, 'border_scope': 'country_exterior',
                'country_border_segments': len(exterior), 'country_points': country_pick_points(world, picks, rows),
                'selector_basis': selector_basis(world),
                'map_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'polygons_sha256': hashlib.sha256(polygons.read_bytes()).hexdigest(), 'locations': rows}
    if japan:
        manifest['world_rect'] = world_rect(world)
        # The live renderer reads the same small table without loading this
        # preview's labels or raster, and without overwriting country records.
        colors = {tag: '#%02x%02x%02x' % rgb for tag, rgb in palette.items()}
        (folder / 'country_colors.json').write_text(
            json.dumps({'colors': colors}, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        manifest['label_sites'] = japan_label_sites(picks, rows, manifest['country_points'], 'owner', 4)
        centers = {p['id']: ((p['x'] - left) / width, (p['y'] - top) / height)
                   for p in world['provinces'].values() if not is_water(p) and p.get('habitable')}
        manifest['province_label_sites'] = japan_label_sites(picks, rows, centers, 'province', 2)
        lines = Image.new('RGBA', size, (0, 0, 0, 0))
        borders = ImageDraw.Draw(lines)
        for (ax, ay, bx, by), first, second in border_edges(world):
            a, b = world['provinces'].get(first, {}), world['provinces'].get(second, {})
            if first != second and a and b and not is_water(a) and not is_water(b) and a.get('owner') == b.get('owner'):
                borders.line((project(ax, ay), project(bx, by)), fill=(31, 43, 48, 85))
        lines.save(folder / 'province_borders.png', optimize=True)
    (folder / 'index.json').write_text(json.dumps(manifest, separators=(',', ':')), encoding='utf-8')
    print(scenario['id'], size, len(rows) - 1, 'land IDs; RGBA visible texture bytes <=', size[0] * size[1] * 4)
    return manifest['polygons_sha256']

if __name__ == '__main__':
    catalog_path = ROOT / 'data/scenarios/index.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', choices=[s['id'] for s in catalog['scenarios'] if s.get('ready')],
                        help='Bake this atlas only, leaving the shared scenario catalog unchanged.')
    selected = parser.parse_args().scenario
    changed = False
    for entry in catalog['scenarios']:
        if entry.get('ready') and (selected is None or entry['id'] == selected):
            digest = prepare(entry)
            if selected is None and entry.get('geometry_sha256') != digest:
                entry['geometry_sha256'] = digest
                changed = True
    if changed:
        catalog_path.write_text(json.dumps(catalog, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
