"""Offline before/after affiliation figures from retained map polygons."""
import argparse
import hashlib
import csv
import json
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw
from frontier_demographics import ROOT, CAMPAIGN, read, dominant
from prepare_campaign_previews import add_regions


def culture_color(name):
    return tuple(60 + x % 160 for x in hashlib.sha256(name.encode()).digest()[:3])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'.gdignore').touch()
    before, after = read(args.before), read(CAMPAIGN)
    geometry = read(ROOT/'data/scenarios/japan_1400/polygons.json')['polygons']
    add_regions(after, geometry)
    colors = read(ROOT/'data/content/religion_colors.json')['colors']
    # Keep the older broad Islam label visually comparable to its new Sunni label.
    colors.setdefault('Islam', colors['Sunni Islam'])
    with (args.output/'changes.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['id', 'name', 'chart', 'cultures_before', 'cultures_after',
                         'religions_before', 'religions_after'])
        for key, p in after['provinces'].items():
            if p.get('region_pack') != 'frontier':
                continue
            old = before['provinces'][key]['demographics']
            fresh = p['demographics']
            if old == fresh:
                continue
            writer.writerow([key, p['name'], p['frontier_chart'],
                             *[json.dumps(d[k], ensure_ascii=False, sort_keys=True)
                               for k in ['cultures', 'religions'] for d in [old, fresh]]])
    for chart in ['north', 'philippines', 'vietnam', 'taiwan']:
        ids = sorted(k for k, p in after['provinces'].items() if p.get('frontier_chart') == chart)
        points = [xy for key in ids for ring in geometry[key] for xy in ring]
        left, top = min(p[0] for p in points), min(p[1] for p in points)
        width = max(p[0] for p in points)-left
        height = max(p[1] for p in points)-top
        scale = min(760/width, 420/height)
        image = Image.new('RGB', (1600, 1120), '#122833')
        pen = ImageDraw.Draw(image)
        pen.text((20, 12), f'{chart.upper()}: 1400 affiliation estimates - actual polygons, offline data view', fill='white')
        for column, (state, label) in enumerate([(before, 'BEFORE'), (after, 'AFTER')]):
            for row, kind in enumerate(['cultures', 'religions']):
                ox = 20 + column*800 + (760-width*scale)/2
                oy = 75 + row*510 + (420-height*scale)/2
                counts = Counter()
                mixed = 0
                pen.text((20+column*800, 45+row*510), f'{kind.title()} / {label}', fill='white')
                for key in ids:
                    shares = state['provinces'][key]['demographics'][kind]
                    mixed += len(shares) > 1
                    name = dominant(shares)
                    counts[name] += 1
                    if kind == 'cultures':
                        ink = tuple(round(sum(culture_color(k)[i]*v/100 for k, v in shares.items())) for i in range(3))
                    else:
                        ink = colors.get(name, '#999999')
                    for ring in geometry[key]:
                        pen.polygon([(ox+(x-left)*scale, oy+(y-top)*scale) for x, y in ring], fill=ink, outline='#243942')
                pen.text((20+column*800, 505+row*510), f'{len(ids)} provinces; {mixed} with mixed {kind}.', fill='white')
                if kind == 'religions':
                    for i, (name, count) in enumerate(counts.most_common(8)):
                        x, y = 20+column*800+(i%2)*390, 1030+(i//2)*18
                        pen.rectangle((x, y, x+12, y+12), fill=colors.get(name, '#999999'))
                        pen.text((x+18, y), f'{name} ({count})', fill='white')
        image.save(args.output/(chart+'_before_after.png'))
    print('Saved four regional before/after figures:', args.output)


if __name__ == '__main__':
    main()
