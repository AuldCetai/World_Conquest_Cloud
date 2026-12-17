"""Precompute the local crown density below the mainland canopy.

Run after prepare_japan_trees.py with NumPy and SciPy. One sample per world
unit. The shader adds edge detail and matches shadow colour to the hillside.
"""
from pathlib import Path
import json
import struct
import zlib

import numpy as np
from scipy.ndimage import gaussian_filter

DATA = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"


def main():
    info = json.loads((DATA / "trees.json").read_text(encoding="utf-8-sig"))
    assert info["record_fields"][:3] == ["x", "y", "radius"]
    _, _, width, height = map(int, info["world_rect"])
    records = np.fromfile(DATA / "trees.bin", "<f4").reshape(info["count"], info["record_floats"])
    x, y, radius = records[:, :3].T
    # Bilinear deposition conserves the sum of crown areas and
    # keeps individual groves aligned with the actual floating point positions.
    x, y = x - .5, y - .5
    totals = np.zeros((height, width), dtype=np.float32)
    for dx in (0, 1):
        for dy in (0, 1):
            ix, iy = np.floor(x).astype(int) + dx, np.floor(y).astype(int) + dy
            weight = (1 - abs(x - ix)) * (1 - abs(y - iy))
            np.add.at(totals, (iy.clip(0, height-1), ix.clip(0, width-1)), weight * radius**2)
    shrubs = gaussian_filter(totals, .83)
    shade = gaussian_filter(totals, 2.45)
    density = np.round(np.clip(.72*shrubs+.28*shade, 0, .38) * (255/.38)).astype(np.uint8)
    body = zlib.compress(density.tobytes(), level=8)
    (DATA / "understory.bin").write_bytes(struct.pack("<III", width, height, info["count"]) + body)
    print(f"{info['count']} trees, {width} x {height} understory, {len(body)} compressed bytes")


if __name__ == "__main__":
    main()
