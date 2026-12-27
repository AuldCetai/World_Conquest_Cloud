"""Draw real source polygons for before/after geography evidence, not AI art."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from prepare_campaign_previews import add_regions, border_edges
from rebuild_administrative_areas import ROOT, CHART, read


def render(world, geometry, mode, output, north_only=False):
    size = (1800, 1100)
    image = Image.new('RGB', size, '#172e3b')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 20)
    box = (-7450, -5450, 10800, 1270) if north_only else tuple(world['world_rect'])
    if not north_only:
        box = (box[0], box[1], box[0]+box[2], box[1]+box[3])
    scale = min((size[0]-40)/(box[2]-box[0]), (size[1]-100)/(box[3]-box[1]))
    def project(xy):
        return (round(20+(xy[0]-box[0])*scale), round(65+(xy[1]-box[1])*scale))
    palette = {'Forest':'#426e4d', 'Tundra':'#b3c5c6', 'Sparse':'#c4ba91', 'Jungle':'#25543a',
               'Farmlands':'#cfb26b', 'Grassland':'#9fb96b', 'Shrubland':'#8d9f72'}
    for key, p in world['provinces'].items():
        if p.get('water'):
            continue
        if north_only and p.get('frontier_chart') != 'north':
            continue
        color = p.get('region_color', '#596579') if mode == 'Regions' else p.get('area_color', '#596579') if mode == 'Areas' else palette.get(p.get('vegetation'), '#9ca3af')
        for ring in geometry.get(key, []):
            draw.polygon([project(xy) for xy in ring], fill=color)
    # Exact shared edges, including region/area boundaries; no part seams.
    for edge, a, b in border_edges(world):
        if a not in world['provinces'] or b not in world['provinces']:
            continue
        pa, pb = world['provinces'][a], world['provinces'][b]
        if pa.get('water') or pb.get('water'):
            continue
        field = 'region' if mode == 'Regions' else 'area'
        if mode == 'Vegetation' or pa.get(field) != pb.get(field):
            draw.line([project(edge[:2]), project(edge[2:])], fill='#354750', width=1)
    draw.rectangle((0, 0, size[0], 48), fill='#202935')
    draw.text((20, 12), f'{mode} | {output.stem} | actual province polygons, offline view', fill='white', font=font)
    if mode == 'Vegetation':
        draw.rectangle((size[0]-245, 70, size[0]-210, 95), fill=palette['Tundra'])
        draw.text((size[0]-200, 70), 'Tundra', fill='white', font=font)
    image.save(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, type=Path)
    args = parser.parse_args()
    before, after = read(args.before), read(CHART)
    entry = next(s for s in read(ROOT/'data/scenarios/index.json')['scenarios'] if s['id']=='japan_1400')
    geometry = read(ROOT/entry['polygons'].removeprefix('res://'))['polygons']
    add_regions(before, geometry)
    # Both maps use byte-identical geometry, but share the complete border list.
    after['render_edges'] = before['render_edges']
    for mode in ('Regions', 'Areas', 'Vegetation'):
        for label, world in [('before', before), ('after', after)]:
            render(world, geometry, mode, ROOT/f'reports/v286_{mode.lower()}_{label}.png', mode != 'Areas')
