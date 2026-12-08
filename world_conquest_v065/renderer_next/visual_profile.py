"""Bounded retained-map graphics profiles; no simulation settings."""
import json
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
@lru_cache(maxsize=1)
def profiles():return json.loads((ROOT/'data/content/visual_profiles.json').read_text())
def profile(name='Office'):
 return dict(profiles().get(name,profiles()['Office']))
def border_lod(geometry):
 import numpy as np
 path=ROOT/'assets/graphics_lab'/f'{geometry.map_id}_border_lod.npz'
 if not path.is_file():return None
 with np.load(path,allow_pickle=False) as data:
  if str(data['revision'])!=geometry.revision:return None
  rows=np.array(data['rows'],dtype='f4')
 if rows.ndim!=2 or rows.shape[1]!=6 or not np.isfinite(rows).all():raise ValueError('Invalid graphics border LOD')
 return rows
