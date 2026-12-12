"""Reproducible, strictly nadir Japanese settlement atlas (Pillow + NumPy).

No perspective projection, facades, trees, bushes, perimeter walls or old sprite
inputs exist in this generator. All buildings are textured 2D roof plans.
Run from any directory; see --help for output/material/preview overrides.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
CELL = 256
SS = 4
BASE_SEED = 20261212
STAGES = (0, 3, 6, 10)
COUNTS = {"town": (4, 9, 17, 29), "capital": (7, 15, 28, 43)}


def transform(point, center, angle):
    x, y = point
    c, s = math.cos(angle), math.sin(angle)
    return center[0] + x*c-y*s, center[1] + x*s+y*c


def points_scaled(points):
    return [(round(x*SS), round(y*SS)) for x, y in points]


def distance_segment(point, a, b):
    px, py = point
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = max(0., min(1., ((px-a[0])*dx+(py-a[1])*dy)/max(1e-8, dx*dx+dy*dy)))
    q = a[0]+t*dx, a[1]+t*dy
    return math.dist(point, q), q, math.atan2(dy, dx)


def smooth(points, subdivisions=6):
    result = []
    for i in range(len(points)-1):
        a = points[max(0, i-1)]
        b, c = points[i], points[i+1]
        d = points[min(len(points)-1, i+2)]
        for step in range(subdivisions):
            t = step/subdivisions
            result.append(tuple(.5*((2*b[k])+(-a[k]+c[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(-a[k]+3*b[k]-3*c[k]+d[k])*t*t*t) for k in (0, 1)))
    return result + [points[-1]]


def plan(seed, category):
    rng = random.Random(BASE_SEED+seed*1009+(40003 if category == "capital" else 0))
    angle = math.radians((-21, 37, -67, 76)[seed] + rng.uniform(-8, 8))
    center = (128+rng.uniform(-7, 7), 128+rng.uniform(-6, 6))
    local_trunk = [(rng.uniform(-5, 5)+math.sin(t*.04)*5, t) for t in range(-90, 91, 18)]
    roads = [{"points": smooth([transform(p, center, angle) for p in local_trunk]), "width": 3.8, "stage": 0}]
    for index, (t, sign) in enumerate(((-42, -1), (-18, 1), (23, -1), (48, 1), (-64, 1), (65, -1))):
        length = rng.uniform(38, 70)
        start = (math.sin(t*.04)*5, t)
        bend = rng.uniform(-15, 14)
        local = [start, (sign*length*.4, t+bend*.55), (sign*length*.76, t+bend), (sign*length, t+bend+rng.uniform(-9, 9))]
        roads.append({"points": smooth([transform(p, center, angle) for p in local]), "width": rng.uniform(2.2, 3.0), "stage": 0 if index < 2 else 1 if index < 4 else 2})
    # A short side spur produces a different branching network for every seed.
    spur_base = roads[1+(seed % 4)]["points"][12]
    spur_end = (spur_base[0]+rng.uniform(-23, 23), spur_base[1]+rng.choice((-1, 1))*rng.uniform(23, 37))
    roads.append({"points": smooth([spur_base, ((spur_base[0]+spur_end[0])/2+7, (spur_base[1]+spur_end[1])/2), spur_end]), "width": 1.8, "stage": 2})
    all_segments = [(a, b) for road in roads for a, b in zip(road["points"], road["points"][1:])]
    main_position = transform((-19, -6), center, angle)
    buildings = [{"id": 0, "x": main_position[0], "y": main_position[1], "w": 23 if category == "capital" else 18,
                  "h": 16 if category == "capital" else 12, "angle": math.degrees(angle)+rng.uniform(-5, 5),
                  "material": "tile", "special": category, "seed": rng.randrange(1 << 30), "radius": 21 if category == "capital" else 13}]
    candidates = []
    for unused in range(2600):
        r = 102*math.sqrt(rng.random())
        theta = rng.uniform(0, math.tau)
        p = center[0]+r*math.cos(theta), center[1]+r*math.sin(theta)
        nearest = min((distance_segment(p, a, b) for a, b in all_segments), key=lambda q: q[0])
        if not 10.5 < nearest[0] < 30.0:
            continue
        w, h = rng.uniform(10.0, 17.0), rng.uniform(7.5, 11.2)
        rad = math.hypot(w, h)*.5+1.6
        if min(p) < 14+rad or max(p) > CELL-14-rad:
            continue
        candidates.append((r+rng.uniform(-11, 11), p, nearest, w, h, rad, rng.randrange(1 << 30)))
    candidates.sort(key=lambda c: c[0])
    for score, p, nearest, w, h, radius, build_seed in candidates:
        if any(math.dist(p, (b["x"], b["y"])) < radius+b["radius"] for b in buildings):
            continue
        index = len(buildings)
        material_rng = random.Random(build_seed)
        tiled = material_rng.random() < (.75 if category == "capital" else .42)
        material = "tile" if tiled else "thatch" if material_rng.random() < .9 else "shingle"
        buildings.append({"id": index, "x": p[0], "y": p[1], "w": w, "h": h,
                          "angle": math.degrees(nearest[2])+material_rng.uniform(-9, 9), "material": material,
                          "special": "", "seed": build_seed, "radius": radius, "road_point": nearest[1]})
        if len(buildings) == COUNTS[category][-1]:
            break
    if len(buildings) < COUNTS[category][-1]:
        raise RuntimeError(f"Not enough non-overlapping roof plots for {category}/{seed}: {len(buildings)}")
    fields = []
    for side in (-1, 1):
        origin = transform((side*rng.uniform(47, 66), rng.uniform(-27, 38)), center, angle)
        for index in range(3 if category == "town" else 2):
            fields.append({"center": (origin[0]+index*rng.uniform(7, 11), origin[1]+index*rng.uniform(7, 10)),
                           "w": rng.uniform(17, 24), "h": rng.uniform(11, 17), "angle": angle+rng.uniform(-.18, .18),
                           "seed": rng.randrange(1 << 30), "wet": rng.random() < .67})
    return {"seed": seed, "category": category, "center": center, "angle": angle, "roads": roads, "buildings": buildings, "fields": fields}


class Materials:
    def __init__(self, path):
        source = Image.open(path).convert("RGB")
        w, h = source.size
        self.images = {}
        for name, (x, y) in {"tile": (0, 0), "thatch": (1, 0), "earth": (0, 1), "shingle": (1, 1)}.items():
            crop = source.crop((x*w//2+6, y*h//2+6, (x+1)*w//2-6, (y+1)*h//2-6))
            if name == "thatch":
                crop = ImageEnhance.Color(crop).enhance(.58)
                crop = ImageEnhance.Brightness(crop).enhance(.86)
            elif name == "tile":
                crop = ImageEnhance.Color(crop).enhance(.70)
                crop = ImageEnhance.Brightness(crop).enhance(1.13)
            self.images[name] = crop

    def sample(self, name, size, seed, factor=6):
        rng = random.Random(seed)
        material = self.images[name]
        w, h = material.size
        repeated = Image.new("RGB", (w*3, h*3))
        for y in range(3):
            for x in range(3):
                repeated.paste(material, (x*w, y*h))
        x, y = rng.randrange(w), rng.randrange(h)
        cw = min(w*2, max(8, round(size[0]/SS*factor)))
        ch = min(h*2, max(8, round(size[1]/SS*factor)))
        return repeated.crop((x, y, x+cw, y+ch)).resize(size, Image.Resampling.LANCZOS)


def polygon_mask(size, points):
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon(points_scaled(points), fill=255)
    return mask


def draw_roof(canvas, material, building, offset=(0., 0.), ratio=1., special=False):
    w, h = building["w"]*ratio, building["h"]*ratio
    margin = 3
    size = (round((w+margin*2)*SS), round((h+margin*2)*SS))
    roof = Image.new("RGBA", size)
    kind, seed = building["material"], building["seed"]
    texture = material.sample(kind, size, seed)
    mask = polygon_mask(size, [(margin, margin), (margin+w, margin), (margin+w, margin+h), (margin, margin+h)])
    shadow = mask.filter(ImageFilter.GaussianBlur(.42*SS))
    shadow_layer = Image.new("RGBA", size, (25, 24, 21, 0))
    shadow_layer.putalpha(shadow.point(lambda a: round(a*.24)))
    roof.alpha_composite(shadow_layer, (0, round(.58*SS)))
    a, b, c, d = (margin, margin), (margin+w, margin), (margin+w, margin+h), (margin, margin+h)
    ridge_a, ridge_b = (margin+w*.20, margin+h*.50), (margin+w*.80, margin+h*.50)
    for polygon, brightness, rotated in (([a, b, ridge_b, ridge_a], 1.08, False),
                                         ([d, c, ridge_b, ridge_a], .86, False),
                                         ([a, d, ridge_a], .95, True), ([b, c, ridge_b], .99, True)):
        pane = texture.transpose(Image.Transpose.ROTATE_90).resize(size) if rotated else texture
        pane = ImageEnhance.Brightness(pane).enhance(brightness).convert("RGBA")
        pane.putalpha(polygon_mask(size, polygon))
        roof.alpha_composite(pane)
    pen = ImageDraw.Draw(roof)
    eave = (39, 43, 42, 235) if kind == "tile" else (66, 55, 39, 230)
    high = (157, 164, 161, 185) if kind == "tile" else (183, 162, 119, 190)
    pen.line(points_scaled([a, b, c, d, a]), fill=eave, width=max(1, round(.45*SS)))
    for corner, ridge in ((a, ridge_a), (d, ridge_a), (b, ridge_b), (c, ridge_b)):
        pen.line(points_scaled([corner, ridge]), fill=eave, width=max(1, round(.35*SS)))
    pen.line(points_scaled([ridge_a, ridge_b]), fill=eave, width=max(2, round(.95*SS)))
    pen.line(points_scaled([(ridge_a[0], ridge_a[1]-.12), (ridge_b[0], ridge_b[1]-.12)]), fill=high, width=max(1, round(.32*SS)))
    for i in range(max(2, round(w*.42))):
        x = ridge_a[0]+(ridge_b[0]-ridge_a[0])*i/max(1, round(w*.42)-1)
        pen.line(points_scaled([(x, ridge_a[1]-.48), (x, ridge_a[1]+.48)]), fill=high, width=1)
    if special:
        # Raised ridge ornaments are shown solely as their horizontal footprint.
        for x in (ridge_a[0], ridge_b[0]):
            pen.line(points_scaled([(x-.65, ridge_a[1]-1.15), (x+.65, ridge_a[1]+1.15)]), fill=eave, width=max(2, round(.5*SS)))
    angle = building["angle"]
    roof = roof.rotate(-angle, Image.Resampling.BICUBIC, expand=True)
    center = transform(offset, (building["x"], building["y"]), math.radians(angle))
    canvas.alpha_composite(roof, (round(center[0]*SS-roof.width/2), round(center[1]*SS-roof.height/2)))


def field(canvas, material, record, growth):
    rng = random.Random(record["seed"])
    w, h = record["w"], record["h"]
    center, angle = record["center"], record["angle"]
    corners = [transform(p, center, angle) for p in ((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2))]
    mask = polygon_mask(canvas.size, corners)
    earth = material.sample("earth", canvas.size, record["seed"], factor=1).convert("RGBA")
    wash = Image.new("RGBA", canvas.size, (85, 112, 91, 190) if record["wet"] else (148, 135, 98, 185))
    earth = Image.blend(earth, wash, .65)
    earth.putalpha(mask.point(lambda a: round(a*.78*growth)))
    canvas.alpha_composite(earth)
    pen = ImageDraw.Draw(canvas)
    # Fine straight planting rows describe rice paddies, never tree/bush clumps.
    for row in np.arange(-h/2+1.4, h/2, 2.0):
        endpoints = [transform((-w/2+.8, float(row)), center, angle), transform((w/2-.8, float(row)), center, angle)]
        pen.line(points_scaled(endpoints), fill=(76, 110, 75, round(165*growth)), width=max(1, round(.35*SS)))
    pen.line(points_scaled(corners+[corners[0]]), fill=(121, 106, 73, round(160*growth)), width=max(1, round(.50*SS)))


def render(material, blueprint, stage):
    canvas = Image.new("RGBA", (CELL*SS, CELL*SS))
    center, category = blueprint["center"], blueprint["category"]
    radius = (48, 66, 85, 110)[stage]
    for record in blueprint["fields"]:
        distance = math.dist(record["center"], center)
        growth = max(0., min(1., (radius+25-distance)/18))
        if growth:
            field(canvas, material, record, growth)
    road_mask = Image.new("L", canvas.size)
    pen = ImageDraw.Draw(road_mask)
    for road in blueprint["roads"]:
        if road["stage"] > stage:
            continue
        chain = []
        for point in road["points"]:
            if math.dist(point, center) <= radius:
                chain.append(point)
            elif len(chain) > 1:
                pen.line(points_scaled(chain), fill=177, width=round(road["width"]*SS), joint="curve")
                chain = []
        if len(chain) > 1:
            pen.line(points_scaled(chain), fill=177, width=round(road["width"]*SS), joint="curve")
    visible = blueprint["buildings"][:COUNTS[category][stage]]
    for building in visible:
        if "road_point" in building:
            pen.line(points_scaled([(building["x"], building["y"]), building["road_point"]]), fill=150, width=round(1.35*SS))
    main = blueprint["buildings"][0]
    court = [transform(p, (main["x"], main["y"]), math.radians(main["angle"])) for p in ((-15,-13),(16,-12),(19,16),(-18,17))]
    pen.polygon(points_scaled(court), fill=115)
    road_mask = road_mask.filter(ImageFilter.GaussianBlur(.38*SS))
    road_texture = material.sample("earth", canvas.size, BASE_SEED+blueprint["seed"], factor=1).convert("RGBA")
    road_texture = ImageEnhance.Color(road_texture).enhance(.62)
    road_texture.putalpha(road_mask)
    canvas.alpha_composite(road_texture)
    # Reeds, ceramic vats and small rectangular storage stacks are plan-view
    # courtyard props. There are deliberately no perimeter fences or walls.
    props = ImageDraw.Draw(canvas)
    for index in range(1+stage*2):
        p = transform((11+(index % 2)*3, -9+index*2.7), (main["x"], main["y"]), math.radians(main["angle"]))
        r = .55*SS
        props.ellipse((p[0]*SS-r,p[1]*SS-r,p[0]*SS+r,p[1]*SS+r), fill=(111, 97, 73, 195), outline=(79,72,58,210), width=1)
    for building in visible:
        draw_roof(canvas, material, building, special=building["id"] == 0)
        if building["id"] == 0 and category == "capital":
            # Detached roof wings around an open courtyard, not a walled city.
            wing = dict(building, w=6.5, h=12.0, seed=building["seed"]+19)
            draw_roof(canvas, material, wing, offset=(-13.5, 9.0))
            draw_roof(canvas, material, wing, offset=(13.5, 9.0))
    return canvas.resize((CELL, CELL), Image.Resampling.LANCZOS)


def preview(atlas, path):
    image = Image.new("RGB", (atlas.width+184, atlas.height+52), "#d8dcc7")
    image.paste(atlas, (184, 52), atlas)
    pen = ImageDraw.Draw(image)
    for col, stage in enumerate(STAGES):
        pen.text((184+col*CELL+16, 16), f"Development {stage}+", fill="#24312d")
    for row in range(8):
        pen.text((12, 52+row*CELL+CELL//2), f"seed {row//2} / {'town' if row%2 == 0 else 'capital'}", fill="#24312d")
        pen.line((184, 52+row*CELL, image.width, 52+row*CELL), fill="#b7bead")
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--materials", type=Path, default=ROOT/"tools/art_sources/japanese_settlement_materials.jpg")
    parser.add_argument("--output", type=Path, default=ROOT/"assets/graphics_lab/settlements_topdown.png")
    parser.add_argument("--metadata", type=Path, help="Optional detailed blueprint report for an external QA directory")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    material = Materials(args.materials)
    atlas = Image.new("RGBA", (CELL*4, CELL*8))
    cells = []
    for seed in range(4):
        for category_index, category in enumerate(("town", "capital")):
            blueprint = plan(seed, category)
            row = seed*2+category_index
            for stage in range(4):
                cell = render(material, blueprint, stage)
                atlas.paste(cell, (stage*CELL, row*CELL))
                count = COUNTS[category][stage]
                cells.append({"row": row, "column": stage, "seed": seed, "category": category,
                              "development_min": STAGES[stage], "buildings": count,
                              "stable_roof_plans": [{k: b[k] for k in ("id", "x", "y", "w", "h", "angle", "material")} for b in blueprint["buildings"][:count]]})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(args.output, optimize=True)
    metadata = {"format": "japanese-nadir-atlas-1", "projection": "vertical_orthographic_nadir", "cell_size": CELL,
                "columns": 4, "rows": 8, "development_thresholds": list(STAGES), "seed": BASE_SEED,
                "trees": False, "bushes": False, "sidewalls": False, "perimeter_walls": False,
                "source_materials_sha256": hashlib.sha256(args.materials.read_bytes()).hexdigest(),
                "atlas_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(), "cells": cells}
    if args.metadata:
        args.metadata.parent.mkdir(parents=True, exist_ok=True)
        args.metadata.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.preview:
        preview(atlas, args.preview)
    print(f"Saved {args.output}: {atlas.width}x{atlas.height} RGBA, {CELL}px cells, 4x8; {len(cells)} stable-growth cells")


if __name__ == "__main__":
    main()
