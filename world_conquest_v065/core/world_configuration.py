"""Explicit editor configuration launch; built-in files are never overwritten."""
import json,os
from pathlib import Path
def active_configuration():
    value=os.environ.get('WC_WORLD_CONFIGURATION')
    if not value:return None
    path=Path(value).resolve();data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema')!=1:raise ValueError('Unsupported world configuration')
    if data.get('base_map') not in ('japan_1400','north_america','world_1400'):raise ValueError('Unknown configuration base map')
    map_path=(path.parent/data['map_file']).resolve()
    if not map_path.is_relative_to(path.parent) or not map_path.is_file():raise ValueError('Invalid configuration map')
    if map_path.parent.name!=data['base_map']:raise ValueError('Configuration map directory must match base map')
    return path.parent,data
def data_directory(default):
    active=active_configuration()
    return active[0]/'data' if active else Path(default)
def configuration_registry(registry):
    active=active_configuration()
    if active:
        folder,manifest=active
        for entry in registry['maps']:
            if entry['id']==manifest['base_map']:entry['map_file']=str((folder/manifest['map_file']).resolve())
    return registry
