"""Explicit distinct religion colors, shared by map and legend."""
import json,hashlib,colorsys
from functools import lru_cache
from pathlib import Path
@lru_cache(maxsize=1)
def religion_colors():
    values=json.loads((Path(__file__).resolve().parents[1]/'data/content/religion_colors.json').read_text())['colors']
    if len(set(c.lower() for c in values.values()))!=len(values):raise ValueError('Duplicate religion colors')
    return values
def religion_color(name):
    if name in religion_colors():return religion_colors()[name]
    hue=int.from_bytes(hashlib.sha256(str(name).encode()).digest()[:4],'big')/2**32
    return '#%02x%02x%02x'%tuple(round(v*255) for v in colorsys.hsv_to_rgb(hue,.6,.8))
