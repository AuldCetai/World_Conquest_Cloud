from core.tactical_visuals import TacticalCanvasLayer,tactical_contacts
from core.marker_layout import layout_markers
"""Load renderer definitions without starting the game or opening its setup UI."""
import ast
import json
import logging
import tempfile
import time
from pathlib import Path
from core.province_canvas_items import ProvinceCanvasItems
from core.province_raster_tiles import ProvinceTileCache, prepare_tiles, draw_tiles, build_local_tiles
from core.province_refresh import apply_and_acknowledge
from core.movement_visuals import MovementCanvasLayer
from core.movement import entry_permission
from core.regiments import FORMATIONS,REGIMENT_SIZE,army_men,army_morale,format_men
from core.country_borders import CountryBorderLayer
from core.army_commands import ArmySelection, ArmySelectionLayer, command_availability
from core.province_changes import ProvinceChangeFeed, ChangeTrackedDict

SOURCE = Path(__file__).resolve().parents[1] / 'world_conquest_v065_game.py'


class Value:
    def __init__(self, value): self.value = value
    def get(self): return self.value


def renderer_fixture(canvas, zoom=1):
    temporary = tempfile.TemporaryDirectory()
    folder = Path(temporary.name)
    polygons = {'A': [[[10, 10], [50, 10], [50, 50], [10, 50]]],
                'B': [[[55, 10], [95, 10], [95, 50], [55, 50]]]}
    (folder / 'province_polygons.json').write_text(json.dumps({'polygons': polygons}))
    map_file = folder / 'map.txt'
    map_file.write_text('test map')
    names = ('_raise_visible_capital_names','_province_relief','_atlas_revision','_prepare_map_labels','map_observed_owner','map_observed_controller','impassable_provinces','_movement_flag_photo','_prepare_army_layout','_refresh_tactical_overlays','_refresh_country_borders','_refresh_army_selection','_draw_army_plaque','_bind_province_change_feed','_province_layout_signature','_province_map_visible_state', '_track_dirty_provinces', '_incremental_map_signature',
        '_incremental_army_signature', '_map_persistent_layers_valid', '_map_asset_revision', '_map_global_invalidation_key',
        '_restore_map_overlay_order', '_refresh_movement_overlays', '_refresh_province_army',
        '_refresh_dirty_provinces', '_province_raster_colors', '_simplified_flag_pattern', '_draw_mini_national_flag',
        '_draw_army_marker', '_draw_pending_movement_arrows', '_get_rasterized_province_layer',
        '_draw_map_impl', 'refresh_province_highlights', '_map_option', '_map_detail_level',
        '_boost_hex_saturation', '_owner_marker_color', '_get_background_photo')
    names+=('_record_army_aggregate_change',)
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    stats = dict(calls=0, full_redraws=0, fast_path_calls=0, army_overlay_refreshes=0,
        canvas_clear_all_calls=0, background_canvas_creations=0, raster_canvas_creations=0,
        dirty_count_last=0, dirty_count_peak=0, geometry_cache_hits=0, raster_cache_hits=0,
        partial_refreshes=0, partial_provinces=0, partial_failures=0, partial_ms=0)
    env = dict(TACTICAL_CANVAS_LAYER=TacticalCanvasLayer(),tactical_contacts=tactical_contacts,layout_markers=layout_markers,FORMATIONS=FORMATIONS,REGIMENT_SIZE=REGIMENT_SIZE,army_men=army_men,army_morale=army_morale,format_men=format_men,COUNTRY_BORDER_LAYER=CountryBorderLayer(),entry_permission=entry_permission,command_availability=command_availability,ARMY_SELECTION=ArmySelection(),ARMY_SELECTION_LAYER=ArmySelectionLayer(),Path=Path, json=json, logging=logging, time=time, canvas=canvas,
        PROVINCE_CANVAS_ITEMS=ProvinceCanvasItems(),MOVEMENT_CANVAS_LAYER=MovementCanvasLayer(),turn_number=1, PROVINCE_TILE_CACHE=ProvinceTileCache(),
        prepare_tiles=prepare_tiles, draw_tiles=draw_tiles, build_local_tiles=build_local_tiles,
        apply_and_acknowledge=apply_and_acknowledge,ProvinceChangeFeed=ProvinceChangeFeed,
        ChangeTrackedDict=ChangeTrackedDict,PROVINCE_CHANGE_FEED=ProvinceChangeFeed(),
        _MAP_RENDER_STATS=stats, _render_stage_mark=lambda name: None,province_explored=lambda p:True,
        WIDTH=120, HEIGHT=90, MAP_ZOOM=zoom, MAP_PAN_X=3, MAP_PAN_Y=4,
        MAP_FILE=map_file, WORLD_BACKGROUND_FILE=folder/'absent.png', FLAGS_DIR=folder/'flags',
        WORLD_BACKGROUND_BASE=None, WORLD_BACKGROUND_PHOTO=None, WORLD_BACKGROUND_RESIZED_CACHE={},
        map_mode_var=Value('Political'), map_labels_var=Value(True), map_armies_var=Value(True),
        map_borders_var=Value(True), map_capitals_var=Value(True),
        TERRITORIES={'A': (30, 30, 'Europe'), 'B': (75, 30, 'Europe')},
        territory_owner={'A': 1, 'B': 1}, territory_controller={'A': 1, 'B': 1},
        territory_economy={}, armies={'A': 3, 'B': 2}, pending_movement_orders=[],
        PLAYER_NAMES=['Neutral', 'Red', 'Green'], COLORS=['#858585', '#ff0000', '#00ff00'],
        COUNTRY_BY_INDEX={}, CONTINENT_COLORS={name: '#ffffff' for name in ('North America', 'South America', 'Europe', 'Africa', 'Asia', 'Australia')},
        PLAYER=1, selected='A', inspected_territory='A',
        CONNECTIONS=[], MAP_ZOOM_LEVELS=(0.25, 0.5, 1, 2, 4),
        ensure_economy_state=lambda: None, _dominant=lambda mapping: 'Unknown',
        capital_locations_on_map=lambda: [], 
        _map_visible_bounds=lambda: (0, 0, 120, 90),
        location_display_name=lambda name: name,
        _polygon_owner_fill=lambda province, neutral: '#ff0000')
    env['territory_center'] = lambda name: env['TERRITORIES'][name][:2]
    env['territory_map_color'] = lambda name, mode: env['COLORS'][env['territory_owner'][name]]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec'), env)
    return env, temporary
