"""Reproject the public Mapzen elevation tiles to the game's Japan rectangle.

The prepared elevation is included with the game. Only rebuilding this source
raster uses the network. A pixel stores metres above sea level plus 12000.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import math
from pathlib import Path
import time
import urllib.request

import numpy as np
from PIL import Image

ZOOM = 8
WEST, SOUTH, EAST, NORTH = 128.5, 29.7, 146.3, 45.8
TILE = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium"
ROOT = Path(__file__).resolve().parents[1]


def fetch(cache, key):
    x, y = key
    path = cache / f"{ZOOM}-{x}-{y}.png"
    if path.exists():
        raw = path.read_bytes()
    else:
        for attempt in range(3):
            try:
                with urllib.request.urlopen(f"{TILE}/{ZOOM}/{x}/{y}.png", timeout=22) as reply:
                    raw = reply.read()
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(1 + attempt)
        path.write_bytes(raw)
    with Image.open(io.BytesIO(raw)) as im:
        if im.size != (256, 256):
            raise ValueError(f"Unexpected elevation tile dimensions for {key}")
        rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    return key, rgb[:,:,0] * 256 + rgb[:,:,1] + rgb[:,:,2]/256 - 32768, hashlib.sha256(raw).hexdigest()


def main(cache):
    cache.mkdir(parents=True, exist_ok=True)
    w, h = 4096, 3277
    degrees = NORTH - (np.arange(h) + .5) * (NORTH-SOUTH) / h
    scale = 256 * 2**ZOOM
    sx = (WEST + (np.arange(w)+.5)*(EAST-WEST)/w + 180) * scale / 360 - .5
    sy = (1 - np.arcsinh(np.tan(np.deg2rad(degrees)))/math.pi) * scale / 2 - .5
    left, right = int(sx[0])//256, (int(sx[-1])+1)//256
    top, bottom = int(sy[0])//256, (int(sy[-1])+1)//256
    keys = [(x,y) for x in range(left,right+1) for y in range(top,bottom+1)]
    source = np.empty(((bottom-top+1)*256,(right-left+1)*256), np.float32)
    hashes = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for (x,y), elev, digest in pool.map(lambda key: fetch(cache,key), keys):
            px, py = (x-left)*256, (y-top)*256
            source[py:py+256,px:px+256] = elev
            hashes[f"{x}/{y}"] = digest
    # One coastal source cell by Toyama reads 18,111 m. Reject elevations
    # outside this region's physical range before bilinear interpolation.
    spikes = np.argwhere(source > 3900)
    for cy,cx in spikes:
        area = source[max(0,cy-2):cy+3,max(0,cx-2):cx+3]
        source[cy,cx] = np.median(area[area <= 3900])
    sx -= left*256
    sy -= top*256
    ix, iy = sx.astype(int), sy.astype(int)
    fx, fy = (sx-ix).astype(np.float32), (sy-iy).astype(np.float32)
    result = np.empty((h,w), np.uint16)
    for row in range(h):
        a = source[iy[row],ix]*(1-fx) + source[iy[row],ix+1]*fx
        b = source[iy[row]+1,ix]*(1-fx) + source[iy[row]+1,ix+1]*fx
        result[row] = np.rint(a*(1-fy[row]) + b*fy[row] + 12000).clip(0,65535).astype(np.uint16)
    out = ROOT/"data/scenarios/japan_1400/source_geography"
    image = ROOT/"Assets/source_geography/japan_dem_z8.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(result).save(image, optimize=True)
    meta = {"source":"Mapzen Terrain Tiles, public AWS Open Data", "registry":"https://registry.opendata.aws/terrain-tiles/",
            "attribution":"Global SRTM and GMTED2010 data courtesy of the U.S. Geological Survey. Global ETOPO1 data from NOAA. Terrain tiles processed by Mapzen.",
            "attribution_url":"https://github.com/tilezen/joerd/blob/master/docs/attribution.md",
            "tile_template":TILE+"/{z}/{x}/{y}.png","zoom":ZOOM,"wsen":[WEST,SOUTH,EAST,NORTH],
            "dimensions":[w,h],"encoding":"uint16, metres above sea level + 12000; pixel centres on the game projection",
            "outlier_cells_replaced_by_local_median":len(spikes),
            "sha256":hashlib.sha256(image.read_bytes()).hexdigest(),"tile_sha256":hashes}
    (out/"japan_dem_source.json").write_text(json.dumps(meta,indent=2))
    print(len(keys), "tiles,", image.stat().st_size, "bytes; elevation extremes", int(result.min())-12000, int(result.max())-12000)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    main(parser.parse_args().cache)
