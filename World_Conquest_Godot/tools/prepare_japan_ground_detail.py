"""Deterministic, seamless cartographic soil/gravel/low-grass micro material.

Run from the existing game project:
  python tools/prepare_japan_ground_detail.py
  python tools/prepare_japan_ground_detail.py --check

Requires numpy and Pillow only. This creates original procedural material,
not measured geology or individual trees. Macro DEM/biome geography is never
modified. RGBA are DATA: soil height, stone coverage, grass, directional relief.
Periodic noise and wrapped stamps make opposite tile edges continuous.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SEED = 2501400


def periodic_noise(rng, size, sigma):
    frequency = np.fft.fftfreq(size)
    kernel = np.exp(-2 * np.pi**2 * sigma**2 *
                    (frequency[:, None]**2 + frequency[None, :]**2))
    values = np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * kernel).real
    return (values - values.mean()) / max(values.std(), 1e-9)


def stamp(target, center, radii, angle, strength=1.0, exponent=1.0):
    size = target.shape[0]
    radius = int(np.ceil(max(radii))) + 2
    x = np.arange(int(center[0]) - radius, int(center[0]) + radius + 1)
    y = np.arange(int(center[1]) - radius, int(center[1]) + radius + 1)
    dx, dy = np.meshgrid(x - center[0], y - center[1])
    cosine, sine = np.cos(angle), np.sin(angle)
    u = (dx * cosine + dy * sine) / radii[0]
    v = (-dx * sine + dy * cosine) / radii[1]
    shape = np.maximum(0.0, 1.0 - u * u - v * v)**exponent * strength
    indices = np.ix_(y % size, x % size)
    target[indices] = np.maximum(target[indices], shape)


def generate(size=1024, seed=SEED):
    rng = np.random.default_rng(seed)
    scale = size / 1024
    soil = sum(weight * periodic_noise(rng, size, sigma * scale)
               for weight, sigma in [(0.40, 0.8), (0.32, 3.2), (0.21, 12), (0.16, 48)])
    soil = np.clip(0.5 + soil * 0.22, 0, 1)
    stone = np.zeros((size, size), dtype=np.float64)
    for i in range(1600):
        radius = rng.uniform(1.0, 5.5) if i < 1540 else rng.uniform(6.0, 18.0)
        stamp(stone, rng.uniform(0, size, 2),
              (radius * scale, radius * rng.uniform(.45, .9) * scale),
              rng.uniform(0, np.pi), rng.uniform(.65, 1), rng.uniform(.45, .9))
    grass = np.zeros_like(stone)
    patches = periodic_noise(rng, size, 42 * scale)
    for _ in range(7000):
        center = rng.uniform(0, size, 2)
        if patches[int(center[1]) % size, int(center[0]) % size] < -.25:
            continue
        stamp(grass, center, (rng.uniform(2.0, 10.0) * scale,
                              rng.uniform(.65, 1.4) * scale),
              rng.uniform(0, np.pi), rng.uniform(.5, 1), 1.5)
    grass *= 1 - np.clip(stone * 1.7, 0, 1)
    height = soil * .18 + stone * .8 + grass * .05
    dx = np.roll(height, -1, 1) - np.roll(height, 1, 1)
    dy = np.roll(height, -1, 0) - np.roll(height, 1, 0)
    lighting = np.clip(.5 + (-dx * .65 - dy * .76) * 3.0, .05, .95)
    pixels = np.rint(np.stack([soil, stone, grass, lighting], axis=-1) * 255).astype(np.uint8)
    return Image.fromarray(pixels, "RGBA")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=ROOT)
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.size < 256 or args.size > 2048:
        parser.error("--size must be between 256 and 2048")
    output = args.project / "Assets/terrain/ground_micro_detail.png"
    metadata = args.project / "data/scenarios/japan_1400/ground_detail.json"
    image = generate(args.size, args.seed)
    if args.check:
        existing = Image.open(output).convert("RGBA")
        if existing.size != image.size or not np.array_equal(np.asarray(existing), np.asarray(image)):
            raise ValueError("Stored micro material is not the deterministic generated image")
    else:
        image.save(output, optimize=True, compress_level=9)
    manifest = {
        "schema": 1,
        "texture": "res://Assets/terrain/ground_micro_detail.png",
        "land_mask": "res://Assets/terrain/japan_1400_land_coverage.png",
        "biome_mask": "res://Assets/terrain/japan_1400_landscape_mask.png",
        "world_tile_units": 16.0,
        "strength": 1.0,
        "seed": args.seed,
        "pixel_size": [args.size, args.size],
        "channels": {"r": "soil height", "g": "stone coverage", "b": "low vegetation", "a": "directional micro relief"},
        "color_space": "linear data; no alpha-border rewriting",
        "texture_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "notes": "Original periodic synthetic material, no individual tree crowns. Only material UVs are warped; DEM and geographic masks remain unchanged.",
    }
    encoded = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if metadata.read_text(encoding="utf-8-sig") != encoded:
            raise ValueError("Stored micro-material manifest differs")
    else:
        metadata.write_text(encoded, encoding="utf-8")
    print(json.dumps({"checked": args.check, "size": image.size, "sha256": manifest["texture_sha256"],
                      "png_bytes": output.stat().st_size, "source_rgba_mip_mib": args.size**2 * 4 * (4/3) / 1048576}, indent=2))


if __name__ == "__main__":
    main()
