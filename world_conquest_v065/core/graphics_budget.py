"""Validated restart-time graphics profiles; no simulation settings."""
import json,os
from pathlib import Path

_data=json.loads((Path(__file__).resolve().parents[1]/'data/content/graphics_budget.json').read_text())
PROFILE=os.environ.get('WC_GRAPHICS_PROFILE',_data['default_profile'])
if PROFILE not in _data['profiles']:raise ValueError('Unknown WC_GRAPHICS_PROFILE')
BUDGET={**_data['defaults'],**_data['profiles'][PROFILE]}
if any(type(v) is not int or v<(0 if k in ('camera_padding','camera_safety') else 1) or v>4096 for k,v in BUDGET.items()):raise ValueError('Invalid graphics budget')
if BUDGET['camera_safety']>BUDGET['camera_padding'] or (BUDGET['camera_padding'] and BUDGET['camera_safety']==BUDGET['camera_padding']):raise ValueError('Camera safety must be smaller than padding')
