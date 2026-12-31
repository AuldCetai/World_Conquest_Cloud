class_name WCWorldMap
extends Control
const MapData = preload("res://map/map_data.gd")
const LoadBudget = preload("res://map/map_load_budget.gd")
const SeaPassage = preload("res://map/passage.gd")
const WhalePod = preload("res://map/japan_whales.gd")
const RyukyuScenery = preload("res://map/ryukyu_scenery.gd")
const WeatherLayer = preload("res://map/weather_layer.gd")
const TabletopFrame = preload("res://map/tabletop_frame.gd")
## Godot visual adapter for the existing v235 scenario. No simulation rules live
## here. The inspector exposes independent background/fill/border/fog/overlay nodes.

var _resource_originals: Dictionary = {}
var _resource_data_id: int = 0

signal province_selected(province_id: String)
## Japan can route a click through army, battle and work markers to the land below.
var selecting_diplomacy := Callable()
signal recruitment_selected(province_id: String)
signal construction_selected(province_id: String)
signal province_hovered(province_id: String)
signal province_context_requested(province_id: String)
signal road_context_requested(province_id: String, road_province: String)
signal province_diplomacy_requested(province_id: String)
signal battle_selected(province_id: String)
signal siege_selected(province_id: String)
signal army_selected(army_id: String)
signal armies_box_selected(ids: Array[String], additive: bool)
signal view_changed(zoom_value: float, offset_value: Vector2)
signal presentation_changed
signal ownership_patched(ids: PackedStringArray)
signal scenario_loaded(province_count: int)
signal load_failed(message: String)

@export var minimum_zoom := 1.0
@export var maximum_zoom := 16.0:
	get:
		return MapData.max_zoom_for(str(data.scenario.get("id", "")), maximum_zoom) if data != null else maximum_zoom
@export var wheel_zoom_factor := 1.18
@export var keyboard_pan_speed := 650.0
@export var show_country_names := true
@export var show_locations := true
@export var show_capitals := true
@export var show_armies := true
@export var show_preview := true:
	set(enabled):
		show_preview = enabled
		if not enabled and _preview != null: _preview.cancel()

var allow_scenery_warnings := false # Editor repair preview only; play remains strict.
var data: MapData
var zoom := 1.0
var offset := Vector2.ZERO
var selected_province := ""
var hovered_province := ""
var player_tag := ""
var _territory_snapshot: Dictionary = {}
var _scenery_snapshot: Array = []
var _drag_button := 0
var _press_position := Vector2.ZERO
var _drag_distance := 0.0
var _context_diplomacy := false
var _selection_end := Vector2.ZERO
var _selection_additive := false
var _fitted := false
var _previous_size := Vector2.ZERO
var _japan := false
var _ambient: Dictionary = {}
var borders_only := false
var _saved_borders := true
var _passage: SeaPassage
var _whales: WhalePod
var _ryukyu: RyukyuScenery
var _korea: Node2D
var _korean_rivers: Node2D
var _frontier_relief: Node2D
var _frontier_towns: Node2D
var _frontier_life: Node2D
var _frontier_trade: Node2D
var _ming_relief: Node2D
var _ming_water: Node2D
var _ming_towns: Node2D
var _ming_heritage: Node2D
var _korean_fields: Node2D
var _groves: Node2D
var _merchant_seas: Node2D
var _terra_incognita: MeshInstance2D
var _islands: MeshInstance2D
var _ice_label: Node2D
var _island_hydro: Node2D
var _shore: Node2D
var _ocean_life: Node2D
var _weather: WeatherLayer
var _tabletop: TabletopFrame
var weather_enabled := true
var visual_effects_enabled := true
var _preview: PanelContainer
var _applied_zoom := -1.0
var _hover_after_pan: Timer
var _pan_cadence := 0.0
var _last_pan_delta := 0.0
var _prior_pan_delta := 0.0

@onready var world: Node2D = $World
@onready var background_layer: Node2D = $World/Background
@onready var political_layer: Node2D = $World/PoliticalFills
@onready var mountains: Node2D = $World/Mountains
@onready var landscape_layer: Node2D = $World/Landscape
@onready var countryside: Node2D = $World/Countryside
@onready var carts: MultiMeshInstance2D = $World/Carts
@onready var road_layer: Node2D = $World/IntercityRoads
@onready var bridge_layer: Node2D = $World/Bridges
@onready var harbor_layer: Node2D = $World/Harbors
@onready var mines: Node2D = $World/Mines
@onready var waterworks: Node2D = $World/Waterworks
@onready var tree_layer: Node2D = $World/Trees
@onready var atmosphere_layer: Node2D = $World/Atmosphere
@onready var building_layer = $World/BuildingDistricts
@onready var forts = $World/Forts
@onready var border_layer: Node2D = $World/Borders
@onready var highlight_layer: Node2D = $World/Highlights
@onready var fog_layer: Node2D = $World/Fog
@onready var overlay_layer: Control = $Overlays

func _ready() -> void:
	if not InputMap.has_action("wc_pan_left"): preload("res://ui/keybindings.gd").install()
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_ALL
	resized.connect(_on_resized)
	mouse_exited.connect(_clear_hover)
	get_window().focus_exited.connect(_cancel_map_input)
	_previous_size = size

# One slow day, a dialog or a shader upload should not teleport the view.
# Smooth the time step, never the input vector. A held key follows sustained
# FPS changes, while release and direction changes still take effect at once.
func _pan_step_time(delta: float) -> float:
	if delta <= 0.0: return 0.0
	if _pan_cadence <= 0.0:
		_pan_cadence = delta
		_last_pan_delta = delta
		_prior_pan_delta = delta
	# A single missed refresh followed by a short frame used to change
	# the next several pan steps. Use the middle interval of the last three.
	var typical := clampf(delta, minf(_prior_pan_delta, _last_pan_delta), maxf(_prior_pan_delta, _last_pan_delta))
	_prior_pan_delta = _last_pan_delta
	_last_pan_delta = delta
	_pan_cadence = lerpf(_pan_cadence, minf(typical, _pan_cadence * 2.0), .25)
	return _pan_cadence

func _process(delta: float) -> void:
	var step_time := _pan_step_time(delta)
	# Physical keys keep the familiar WASD layout independent of text input.
	# Read them first: idle maps do no focus/modal traversal every frame.
	var direction := Vector2(
		float(Input.is_action_pressed("wc_pan_right")) - float(Input.is_action_pressed("wc_pan_left")),
		float(Input.is_action_pressed("wc_pan_down")) - float(Input.is_action_pressed("wc_pan_up")))
	if direction == Vector2.ZERO or delta <= 0.0:
		return
	for modifier in [KEY_SHIFT, KEY_CTRL, KEY_ALT, KEY_META]:
		if Input.is_key_pressed(modifier):
			return
	if not _keyboard_pan_allowed():
		return
	# Offset is measured in screen pixels, so panning speed is independent of
	# zoom and diagonal movement has the same speed as a single direction.
	_pan(-direction.normalized() * keyboard_pan_speed * step_time)

func visible_map_rect() -> Rect2:
	var area := Rect2(Vector2.ZERO,size)
	if _japan:
		for key in ["inspector","army_inspector","diplomacy_inspector"]:
			if not has_meta(key): continue
			var panel := get_meta(key) as Control
			if not is_instance_valid(panel) or not panel.is_visible_in_tree() or panel.get_viewport() != get_viewport(): continue
			var edge := (get_global_transform().affine_inverse() * panel.get_global_transform()).origin.x
			if edge >= size.x * .25 and edge < area.size.x:
				area.size.x = edge
	return area

func _bounded_offset(next: Vector2) -> Vector2:
	if not _japan: return next
	# Both long drags and zooming over the desk must leave land reachable.
	var free := visible_map_rect().size
	var margin := free.min(data.world_rect.size * zoom) * .28
	return next.clamp(margin-data.world_rect.end*zoom,free-margin-data.world_rect.position*zoom)

func _pan(step: Vector2) -> void:
	var next := _bounded_offset(offset + step)
	if next == offset: return
	offset = next
	_fitted = false
	_apply_camera()

func _cancel_map_input() -> void:
	if not _japan: return
	_drag_button = 0
	_context_diplomacy = false
	_update_box()
	_clear_hover()

func _refresh_pointer() -> void:
	if not _japan or not is_visible_in_tree() or not get_window().has_focus() or _drag_button != 0: return
	if get_viewport().gui_get_hovered_control() != self: return
	_track_pointer(get_local_mouse_position())

func _has_project_badges() -> bool:
	return _japan and not borders_only and (not overlay_layer.recruitment.sites.is_empty() or overlay_layer.construction.enabled(overlay_layer))

func hover_target(point: Vector2) -> String:
	if _tabletop != null and not _tabletop.inner_rect.has_point(screen_to_world(point)): return ""
	if _japan and not borders_only:
		var training: String = overlay_layer.recruitment.pick(overlay_layer, point)
		if not training.is_empty(): return training
		var project: String = overlay_layer.construction.pick(overlay_layer, point)
		if not project.is_empty(): return project
	return get_province_at_screen(point)

func _track_pointer(point: Vector2) -> void:
	if borders_only: return
	var id := hover_target(point)
	if id != hovered_province:
		if _has_project_badges(): overlay_layer.queue_redraw()
		hovered_province = id
		highlight_layer.hovered_id = "" if _offshore(id) else id
		highlight_layer.queue_redraw()
		province_hovered.emit(id)
	if _japan and show_preview:
		_preview.track(id,point)

func _keyboard_pan_allowed() -> bool:
	if data == null or not is_visible_in_tree() or size.x <= 0.0 or size.y <= 0.0:
		return false
	var window := get_window()
	if window == null or not window.has_focus():
		return false
	var viewport := get_viewport()
	var focused := viewport.gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit:
		return false
	# Native child dialogs take the parent window's focus. Embedded dialogs
	# share its OS window: inspect only that viewport's small subwindow list,
	# never the thousands of province mesh nodes.
	for child: Window in viewport.get_embedded_subwindows():
		if child.visible and (child.exclusive or child.has_focus()):
			return false
	return true

func load_scenario(map_path: String, polygon_path: String, catalog: Dictionary = {}) -> bool:
	var candidate := read_scenario(map_path, polygon_path, catalog)
	if candidate == null: return false
	install_scenario(candidate)
	return true

# Validate the replacement before changing either the live map or the native game.
func read_scenario(map_path: String, polygon_path: String, catalog: Dictionary = {}) -> MapData:
	var candidate := MapData.new()
	if not candidate.load_files(map_path, polygon_path, true, catalog, allow_scenery_warnings):
		var message := "\n".join(candidate.errors)
		if message.is_empty():
			message = "The original scenario contains no usable province geometry."
		load_failed.emit(message)
		push_error(message)
		return null
	return candidate

func install_scenario(candidate: MapData) -> void:
	_begin_scenario(candidate)
	political_layer.configure(data)
	border_layer.configure(data)
	highlight_layer.configure(data, border_layer)
	overlay_layer.configure(self, data)
	_finish_scenario()

func prepare_scenario(candidate: MapData, budget: LoadBudget) -> void:
	_begin_scenario(candidate)
	await political_layer.configure(data, budget)
	if budget.cancelled:
		return
	await border_layer.configure(data, budget)
	if budget.cancelled:
		return
	highlight_layer.configure(data, border_layer)
	await overlay_layer.configure(self, data, budget)
	if not budget.cancelled:
		_finish_scenario()

func _begin_scenario(candidate: MapData) -> void:
	if borders_only: set_borders_only(false)
	for layer: Node2D in [_korea,_korean_rivers,_korean_fields,_terra_incognita,_islands,_shore,_ocean_life,_island_hydro,_groves,_merchant_seas,_ming_relief,_ming_water,_ming_towns,_ming_heritage,_frontier_relief,_frontier_towns,_frontier_life,_frontier_trade]:
		if layer != null:
			world.remove_child(layer)
			layer.queue_free()
	_korea = null
	_korean_rivers = null
	_frontier_relief = null
	_frontier_towns = null
	_frontier_life = null
	_frontier_trade = null
	_ming_relief = null
	_ming_water = null
	_ming_towns = null
	_ming_heritage = null
	_korean_fields = null
	_groves = null
	_merchant_seas = null
	_terra_incognita = null
	_islands = null
	_ice_label = null
	_island_hydro = null
	_shore = null
	_ocean_life = null
	if _weather != null:
		world.remove_child(_weather)
		_weather.queue_free()
		_weather = null
	if _ryukyu != null:
		world.remove_child(_ryukyu)
		_ryukyu.queue_free()
		_ryukyu = null
	if _whales != null:
		world.remove_child(_whales)
		_whales.queue_free()
		_whales = null
	if _passage != null:
		world.remove_child(_passage)
		_passage.queue_free()
		_passage = null
	data = candidate
	# Fog needs Japan's packed triangles before the political layer releases them.
	fog_layer.border_index = border_layer
	fog_layer.configure(data)
	_applied_zoom = -1.0
	_japan = data.scenario.get("id","") == "japan_1400"
	if _japan:
		if _tabletop == null:
			_tabletop = TabletopFrame.new()
			add_child(_tabletop)
		_tabletop.configure(data.world_rect)
	elif _tabletop != null:
		remove_child(_tabletop)
		_tabletop.queue_free()
		_tabletop = null
	if _preview != null:
		_preview.cancel()
		_hover_after_pan.stop()
	if _japan and _preview == null:
		_preview = preload("res://map/japan_province_preview.gd").new()
		add_child(_preview)
		_hover_after_pan = Timer.new()
		_hover_after_pan.one_shot = true
		_hover_after_pan.wait_time = .09
		_hover_after_pan.timeout.connect(_refresh_pointer)
		add_child(_hover_after_pan)
	building_layer.configure(data)
	_territory_snapshot.clear()
	_scenery_snapshot = []
	_ambient = preload("res://map/ambient_scenery_data.gd").load_for(data)
	mountains.configure(data)
	landscape_layer.configure(data)
	waterworks.configure(data)
	forts.configure(data,waterworks.clearance)
	mines.configure(data,waterworks.clearance)
	countryside.configure(data,waterworks.clearance)
	carts.configure(data,_ambient)
	if not data.modules.is_empty():
		_ambient = _ambient.duplicate()
		_ambient["world_rect"] = data.world_rect
		_ambient["region_ids"] = data.modules.map(func(region: Dictionary): return str(region.id))
		for key in ["bird_flights","whale_pods"]:
			var routes: Array = _ambient.get(key,[]).duplicate()
			for region: Dictionary in data.modules:
				routes.append_array(region.get(key,[]))
			_ambient[key] = routes
	road_layer.configure(data)
	bridge_layer.configure(data)
	harbor_layer.configure(data)
	if "frontier" in _ambient.get("region_ids",[]):
		_frontier_relief = load("res://map/frontier_relief.gd").new()
		world.add_child(_frontier_relief)
		world.move_child(_frontier_relief,political_layer.get_index())
		_frontier_relief.configure(data)
		_frontier_towns = load("res://map/frontier_hamlets.gd").new()
		world.add_child(_frontier_towns)
		world.move_child(_frontier_towns,harbor_layer.get_index())
		_frontier_towns.configure(data)
		_frontier_life = load("res://map/frontier_life.gd").new()
		world.add_child(_frontier_life)
		world.move_child(_frontier_life,harbor_layer.get_index())
		_frontier_life.configure(data)
		_frontier_trade = load("res://map/frontier_trade.gd").new()
		world.add_child(_frontier_trade)
		world.move_child(_frontier_trade,border_layer.get_index())
		_frontier_trade.configure(data)
	if "ming" in _ambient.get("region_ids",[]):
		_ming_relief = load("res://map/ming_relief.gd").new()
		world.add_child(_ming_relief)
		# The exact northern land mesh masks the raster survey's fringe.
		var terrain_slot: int = _frontier_relief.get_index() if _frontier_relief != null else political_layer.get_index()
		world.move_child(_ming_relief,terrain_slot)
		_ming_relief.configure(data)
		_ming_water = load("res://map/ming_water.gd").new()
		world.add_child(_ming_water)
		world.move_child(_ming_water,landscape_layer.get_index()+1)
		_ming_water.configure(data)
		_ming_towns = load("res://map/ming_towns.gd").new()
		world.add_child(_ming_towns)
		world.move_child(_ming_towns,harbor_layer.get_index())
		_ming_towns.configure(data)
		road_layer.bind_ming(_ming_towns)
		_ming_heritage = load("res://map/ming_heritage.gd").new()
		world.add_child(_ming_heritage)
		world.move_child(_ming_heritage,harbor_layer.get_index())
		_ming_heritage.configure(data)
	if "korea" in _ambient.get("region_ids",[]):
		_korean_rivers = preload("res://map/korea_rivers.gd").new()
		world.add_child(_korean_rivers)
		world.move_child(_korean_rivers,landscape_layer.get_index()+1)
		_korean_rivers.configure(data)
		_korean_fields = load("res://map/korea_relief_fields.gd").new()
		world.add_child(_korean_fields)
		world.move_child(_korean_fields,countryside.get_index())
		_korean_fields.configure(data)
		_korea = preload("res://map/korea_architecture.gd").new()
		_korea.harbors = harbor_layer
		world.add_child(_korea)
		world.move_child(_korea,harbor_layer.get_index()+1)
		_korea.setup(data)
		_groves = preload("res://map/korea_groves.gd").new()
		world.add_child(_groves)
		world.move_child(_groves,tree_layer.get_index()+1)
		_groves.setup(data)
		_merchant_seas = preload("res://map/merchant_seaways.gd").new()
		world.add_child(_merchant_seas)
		world.move_child(_merchant_seas,atmosphere_layer.get_index()+1)
		_merchant_seas.setup(data)
	# Regional towns carry their own road surfaces. Traffic must be above those
	# ribbons, while remaining below borders, fog and tactical overlays.
	world.move_child(carts,border_layer.get_index()-1)
	var clearings := {}
	if "ryukyu" in _ambient.get("region_ids",[]):
		_ryukyu = RyukyuScenery.new()
		_ryukyu.clearance = waterworks.clearance
		world.add_child(_ryukyu)
		# Tuck gate footpaths under the public road, like the mine tracks.
		world.move_child(_ryukyu,road_layer.get_index())
		clearings["ryukyu"] = _ryukyu.setup(data)
	tree_layer.configure(data,waterworks.clearance,clearings)
	atmosphere_layer.configure(data,_ambient)
	if landscape_layer.base_texture != null:
		# Replace the Japan illustration reference instead of retaining two
		# full-map backgrounds. Analytical colours remain opaque as before.
		data.background = landscape_layer.base_texture
	background_layer.configure(data, landscape_layer.base_texture)
	if _japan:
		_weather = WeatherLayer.new()
		world.add_child(_weather)
		world.move_child(_weather,border_layer.get_index())
		_weather.setup(data,weather_enabled)
	political_layer.natural_background = landscape_layer.base_texture
	if not data.uncharted_vertices.is_empty():
		# Always retain the dark veil underneath unplayable geography.
		# All scenic additions remain independent of discovery and picking.
		_terra_incognita = MeshInstance2D.new()
		_terra_incognita.name = "TerraIncognita"
		var surface := ArrayMesh.new()
		if data.island_batches.is_empty():
			var arrays := []
			arrays.resize(Mesh.ARRAY_MAX)
			arrays[Mesh.ARRAY_VERTEX] = data.uncharted_vertices
			surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
			_terra_incognita.mesh = surface
		var ink := ShaderMaterial.new()
		ink.shader = preload("res://map/korea_unknown.gdshader")
		ink.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
		var frame := data.uncharted_bounds
		if data.scenario.has("ocean_expansion_version"):
			# Polar land continues beneath the table rim.
			frame = frame.grow(260.0)
		ink.set_shader_parameter("extent",Vector4(frame.position.x,frame.position.y,frame.end.x,frame.end.y))
		_terra_incognita.material = ink
		world.add_child(_terra_incognita)
		if _japan and data.scenario.get("ocean_expansion_version",0) == 1:
			_islands = preload("res://map/island_relief.gd").new()
			_shore = preload("res://map/island_shores.gd").new()
			_ocean_life = preload("res://map/ocean_life.gd").new()
			_island_hydro = preload("res://map/island_hydro.gd").new()
			for layer: Node2D in [_ocean_life,_terra_incognita,_islands,_island_hydro,_shore]:
				if layer != _terra_incognita: world.add_child(layer)
				# The island survey is now the ground below roads and political tints.
				var underlay: bool = data.scenario.has("southern_expansion_version")
				world.move_child(layer, _ming_relief.get_index() if underlay and _ming_relief != null else _weather.get_index())
			_islands.configure(data,surface)
			if not data.island_batches.is_empty():
				# Both materials share each vertex buffer. Canvas culling now
				# rejects invisible islands instead of drawing two full atlases.
				var cursor := 0
				var pieces := []
				pieces.resize(Mesh.ARRAY_MAX)
				for span in data.island_batches:
					pieces[Mesh.ARRAY_VERTEX] = data.uncharted_vertices.slice(cursor,cursor+span)
					var section := ArrayMesh.new()
					section.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,pieces,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
					for parent: MeshInstance2D in [_terra_incognita,_islands]:
						if parent.material == null: continue
						var piece := MeshInstance2D.new()
						piece.mesh = section
						piece.material = parent.material
						parent.add_child(piece)
					cursor += span
			_ice_label = preload("res://map/penguinland.gd").new()
			_islands.add_child(_ice_label)
			_island_hydro.configure(data)
			_shore.configure(_terra_incognita)
			_ocean_life.configure(data)
	_set_scenery_mode(political_layer.mode)

func _set_scenery_mode(mode: String) -> void:
	background_layer.set_map_mode(mode)
	landscape_layer.set_map_mode(mode)
	if _korean_rivers != null: _korean_rivers.set_map_mode(mode)
	if _ming_water != null: _ming_water.set_map_mode(mode)
	_balance_atlas(mode)
	mines.set_camera(zoom, offset, size, mode)
	mountains.set_camera(zoom, offset, size, mode)
	countryside.set_camera(zoom, offset, size, mode)
	carts.set_view(visual_effects_enabled, zoom, mode)
	road_layer.set_map_mode(mode)
	bridge_layer.set_map_mode(mode)
	harbor_layer.set_map_mode(mode)
	waterworks.set_map_mode(mode)
	tree_layer.set_map_mode(mode)
	atmosphere_layer.set_map_mode(mode)
	_set_passage_view(mode)
	border_layer.set_physical_coast(atmosphere_layer.visible and atmosphere_layer.has_natural_shoreline())

func _balance_atlas(mode: String) -> void:
	# Keep analytical palettes and occupied hatching legible. The landscape
	# self tint fades its old flat patterns only, never its river children.
	var ink: float = background_layer.atlas_weight
	var reveal := 0.25 if mode == "Political" else (0.15 if mode == "Provinces" else 0.0)
	if mode == "Terrain": reveal = 0.32
	political_layer.modulate.a = 1.0 - ink * reveal
	if _japan:
		landscape_layer.self_modulate.a = (.84 if mode == "Terrain" else .72) * (1.0 - ink)

func _set_passage_view(mode: String) -> void:
	for layer in [_ming_water, _merchant_seas, _ryukyu, _korea, _frontier_trade, _frontier_towns,
			background_layer._regions, _ming_relief, _frontier_relief]:
		if is_instance_valid(layer): layer.set_motion_enabled(visual_effects_enabled)
	if not _japan and _ambient.is_empty(): return
	if _weather != null: _weather.set_view(zoom,offset,size,mode)
	if _islands != null:
		var region_view := Rect2(-offset/zoom,size/zoom)
		_islands.update_camera(region_view,zoom)
		_ice_label.set_chart(region_view,zoom)
		_island_hydro.update_camera(region_view,zoom)
		_shore.set_camera(region_view,zoom,mode,visual_effects_enabled)
		_ocean_life.set_motion_enabled(visual_effects_enabled and show_locations and mode in _shore.NATURAL)
		_ocean_life.update_camera(region_view,zoom)
	if _ryukyu != null: _ryukyu.set_camera(zoom,offset,size,mode)
	if _korean_fields != null: _korean_fields.set_camera(zoom,offset,size,mode)
	if _frontier_towns != null: _frontier_towns.set_camera(zoom,offset,size,mode if show_locations else "")
	if _frontier_life != null: _frontier_life.set_camera(zoom,offset,size,mode if show_locations and visual_effects_enabled else "")
	if _frontier_trade != null: _frontier_trade.set_camera(zoom,offset,size,mode)
	if _ming_relief != null: _ming_relief.set_camera(zoom,offset,size,mode)
	if _ming_water != null: _ming_water.set_camera(zoom,offset,size,mode if show_locations else "")
	if _ming_towns != null: _ming_towns.set_camera(zoom,offset,size,mode if show_locations else "")
	if _ming_heritage != null: _ming_heritage.set_camera(zoom,offset,size,mode if show_locations else "")
	if _groves != null: _groves.set_camera(zoom,offset,size,mode)
	if _merchant_seas != null: _merchant_seas.set_view(zoom,mode)
	if _korea != null: _korea.set_camera(zoom,offset,size,mode if show_locations else "")
	if not visual_effects_enabled:
		for layer in [_whales, _passage, _frontier_life]:
			if is_instance_valid(layer):
				layer.hide()
				layer.process_mode = Node.PROCESS_MODE_DISABLED
		return
	for layer in [_whales, _passage, _frontier_life]:
		if is_instance_valid(layer): layer.process_mode = Node.PROCESS_MODE_INHERIT
	if _whales == null:
		_whales = WhalePod.new()
		world.add_child(_whales)
		world.move_child(_whales,atmosphere_layer.get_index()+1)
		_whales.setup(data.map_size,_ambient)
	_whales.set_camera(zoom,offset,size,mode)
	# Keep the strategic map light. Flight and mist layers sit beneath the
	# political outlines, fog of war, and the interactive markers.
	if _passage == null:
		if not SeaPassage.in_range(zoom,mode): return
		_passage = SeaPassage.new()
		world.add_child(_passage)
		world.move_child(_passage,border_layer.get_index())
		_passage.setup(data.map_size,_ambient)
	_passage.set_camera(zoom,offset,size,mode)

func _finish_scenario() -> void:
	_refresh_overlay_options()
	selected_province = ""
	hovered_province = ""
	fit_map()
	scenario_loaded.emit(data.province_ids.size())

func _board_fit() -> Rect2:
	var free := visible_map_rect()
	var middle := free.get_center()
	# Keep the board centred unless a side panel or the minimap covers it.
	if has_meta("minimap"):
		var mini := get_meta("minimap") as Control
		if is_instance_valid(mini) and mini.is_visible_in_tree() and mini.get_viewport() == get_viewport():
			var edge := (get_global_transform().affine_inverse() * mini.get_global_transform()).origin.x
			if edge >= size.x * .25: free.size.x = minf(edge, free.size.x)
	var extent := _tabletop.outer_rect.size
	var ratio := free.size / extent
	var fitted := extent * minf(ratio.x, ratio.y)
	middle.x = minf(middle.x, free.end.x - fitted.x * .5)
	return Rect2(middle - fitted * .475, fitted * .95)

func _zoom_floor() -> float:
	if _tabletop == null or size.x < 1.0 or size.y < 1.0:
		return minimum_zoom
	return minf(minimum_zoom, _board_fit().size.x / _tabletop.outer_rect.size.x)

func fit_map() -> void:
	if data == null:
		return
	# Containers may assign their final size one frame after scene readiness.
	# Retain the fit request so the first resize still frames the whole map.
	_fitted = true
	if size.x < 1.0 or size.y < 1.0:
		return
	if _tabletop != null:
		var target := _board_fit()
		zoom = minf(target.size.x / _tabletop.outer_rect.size.x, maximum_zoom)
		offset = target.get_center() - data.world_rect.get_center() * zoom
	else:
		zoom = clampf(minf(size.x / data.world_rect.size.x, size.y / data.world_rect.size.y) * 0.97, minimum_zoom, maximum_zoom)
		offset = size * .5 - data.world_rect.get_center() * zoom
	_apply_camera()

func world_to_screen(point: Vector2) -> Vector2:
	return point * zoom + offset

func screen_to_world(point: Vector2) -> Vector2:
	return (point - offset) / maxf(zoom, 0.0001)

func zoom_at(screen_point: Vector2, factor: float) -> void:
	var floor_zoom := _zoom_floor()
	var next_zoom := clampf(zoom * factor, floor_zoom, maximum_zoom)
	if _tabletop != null and factor < 1.0 and next_zoom == floor_zoom:
		if not _fitted or zoom != floor_zoom: fit_map()
		return
	if _japan and next_zoom == zoom: return
	var anchor := screen_to_world(screen_point)
	if _tabletop != null and not data.world_rect.has_point(anchor):
		anchor = anchor.clamp(data.world_rect.position, data.world_rect.end)
		screen_point = world_to_screen(anchor)
	zoom = next_zoom
	offset = _bounded_offset(screen_point - anchor * zoom)
	_fitted = false
	_apply_camera()

func zoom_in() -> void:
	zoom_at(visible_map_rect().get_center(), wheel_zoom_factor)

func zoom_out() -> void:
	zoom_at(visible_map_rect().get_center(), 1.0 / wheel_zoom_factor)

func focus_province(id: String, target_zoom: float = -1.0) -> void:
	if data == null or not data.centers.has(id):
		return
	focus_position(data.centers[id],target_zoom)

func focus_position(point: Vector2, target_zoom: float = -1.0) -> void:
	if target_zoom > 0.0:
		zoom = clampf(target_zoom, _zoom_floor(), maximum_zoom)
	offset = visible_map_rect().get_center() - point * zoom
	_fitted = false
	_apply_camera()

func show_waterworks(id: String) -> void:
	if not _japan or not waterworks.has_site(id): return
	var area := visible_map_rect()
	var bounds: Rect2 = waterworks.site_bounds(id)
	var fit := minf(area.size.x/bounds.size.x, area.size.y/bounds.size.y)
	zoom = clampf(minf(maxf(zoom,18.0),fit),_zoom_floor(),maximum_zoom)
	offset = area.get_center() - bounds.get_center() * zoom
	_fitted = false
	_apply_camera()
	mines.preview("")
	waterworks.preview(id)


func show_mine(id: String) -> void:
	if not _japan or not mines.has_site(id) or data.owner(id)!=player_tag: return
	waterworks.preview("")
	zoom = maximum_zoom
	offset = visible_map_rect().get_center() - mines.center(id) * zoom
	_fitted = false
	_apply_camera()
	mines.preview(id)

func set_selected_province(id: String) -> void:
	if _japan and selected_province != id:
		waterworks.preview("")
		mines.preview("")
	selected_province = id if data != null and data.provinces.has(id) else ""
	highlight_layer.selected_id = selected_province
	highlight_layer.queue_redraw()
	if _has_project_badges(): overlay_layer.queue_redraw()

func preferred_borders() -> bool:
	return _saved_borders if borders_only else border_layer.visible

func set_borders_only(enabled: bool) -> void:
	if not _japan or borders_only == enabled: return
	if enabled: _saved_borders = border_layer.visible
	borders_only = enabled
	_cancel_map_input()
	# Leave the selected thematic data, campaign fog and player preferences
	# intact. The scenery uses its natural colours for the duration.
	political_layer.visible = not enabled
	highlight_layer.visible = not enabled
	border_layer.visible = enabled or _saved_borders
	border_layer.set_provinces_only(enabled)
	overlay_layer.borders_only = enabled
	overlay_layer.set_process(not enabled and overlay_layer.marches.is_running())
	overlay_layer.army_markers.invalidate()
	var mode: String = "Political" if enabled else political_layer.mode
	_set_scenery_mode(mode)
	overlay_layer.set_label_mode(mode)
	_refresh_overlay_options()
	if not enabled: _hover_after_pan.start()

func set_map_mode(mode: String, values: Dictionary = {}) -> void:
	mode = preload("res://map/map_modes.gd").canonical(mode)
	if borders_only: set_borders_only(false)
	# A daily thematic palette is independent of the scenery and labels.
	# Updating colours does not require resubmitting the camera to every layer.
	if overlay_layer.label_mode != mode: overlay_layer.set_label_mode(mode)
	var normalized := "Terrain" if mode.to_lower() == "terrain" else mode
	if political_layer.mode == normalized:
		var previous: Dictionary = political_layer.mode_values
		if is_same(values, previous) or values == previous:
			return
		var changed := PackedStringArray()
		for id: String in values:
			if values[id] != previous.get(id):
				changed.append(id)
		for id: String in previous:
			if not values.has(id):
				changed.append(id)
		political_layer.mode_values = values
		political_layer.refresh(changed)
		return
	_set_scenery_mode(normalized)
	building_layer.set_display(show_locations, normalized)
	political_layer.mode = normalized
	political_layer.mode_values = values
	political_layer.refresh()

func set_province_control(id: String, owner_tag: String, controller_tag: String = "") -> void:
	if data == null or not data.provinces.has(id):
		return
	apply_state({"territory_owner": {id: owner_tag},
		"territory_controller": {id: owner_tag if controller_tag.is_empty() else controller_tag}})

func set_armies(records: Array) -> void:
	if overlay_layer.armies == records:
		return
	# Main marks selected armies in its state array in place. Keep an independent
	# retained copy so the next comparison can detect those selection changes.
	overlay_layer.armies = records.duplicate(true)
	# Draw and every pick request the layout lazily. Coalesce army, tactical
	# and camera updates in the same frame before placing any labels.
	overlay_layer.army_markers.invalidate()
	if _japan and _preview.visible:
		# Do not leave a tooltip on top of a newly arrived army.
		if not overlay_layer.pick_army(_preview._point).is_empty(): _preview.cancel()
	overlay_layer.queue_redraw()

func apply_state(state: Dictionary) -> void:
	if data == null:
		return
	if _resource_data_id != data.get_instance_id():
		_resource_originals.clear()
		_resource_data_id = data.get_instance_id()
	var resource_changes := PackedStringArray()
	var overrides: Dictionary = state.get("resource_overrides",{})
	for id: String in _resource_originals.keys():
		if not overrides.has(id):
			if data.provinces.has(id):
				data.provinces[id].resource = _resource_originals[id]
				resource_changes.append(id)
			_resource_originals.erase(id)
	for id: String in overrides:
		if data.provinces.has(id):
			if not _resource_originals.has(id): _resource_originals[id] = data.provinces[id].get("resource", "")
			if data.provinces[id].get("resource", "") != overrides[id]: resource_changes.append(id)
			data.provinces[id].resource = overrides[id]
	if not resource_changes.is_empty():
		overlay_layer.build_economic_markers()
		overlay_layer.queue_redraw()
		if political_layer.mode == "Trade goods": political_layer.refresh(resource_changes)
	if _weather != null: _weather.apply_snapshot(state)
	if _frontier_relief != null and state.has("date"): _frontier_relief.set_month(state.date.month)
	var changed: Dictionary = {}
	var owners_changed := false
	var renamed := false
	var transfers := PackedStringArray()
	var capitals_changed := false
	var development_changed := false
	var visibility_changed := false
	for field: String in ["territory_owner", "territory_controller"]:
		var records: Dictionary = state.get(field, {})
		var prior: Variant = _territory_snapshot.get(field)
		if records.is_empty() or is_same(prior, records):
			continue
		var update_rows := records
		var bases: Dictionary = state.get("_patch_base", {})
		if bases.has(field) and is_same(bases[field], prior) and records.size() == data.province_ids.size():
			update_rows = state.map_delta[field]
		elif prior == records:
			_territory_snapshot[field] = records
			continue
		if records.size() == data.province_ids.size():
			_territory_snapshot[field] = records
		else:
			_territory_snapshot.erase(field)
		var property := "owner" if field == "territory_owner" else "controller"
		for id: Variant in update_rows:
			var key := str(id)
			if data.set_province_control(key, property, str(records[id])):
				changed[key] = true
				if property == "owner":
					owners_changed = true
					if not is_same(update_rows, records): transfers.append(key)
	var province_state: Dictionary = state.get("provinces", {})
	if not province_state.is_empty():
		_territory_snapshot.clear()
	for id: Variant in province_state:
		if data.provinces.has(str(id)) and province_state[id] is Dictionary:
			for field: String in ["owner", "controller"]:
				if province_state[id].has(field) and data.set_province_control(str(id), field, str(province_state[id][field])):
					changed[str(id)] = true
					owners_changed = owners_changed or field == "owner"
	# A framed reply never mutates its layers in place. Retain the native
	# references so reuse_map takes constant time even on the full Ming map.
	# Editor and unframed snapshots still need defensive copies.
	var framed := state.has("map_frame")
	if state.get("visibility") is Dictionary and not is_same(data.visibility, state.visibility):
		visibility_changed = data.visibility != state.visibility
		if framed or visibility_changed:
			data.visibility = state.visibility if framed else state.visibility.duplicate()
		if visibility_changed: overlay_layer.army_markers.invalidate()
	if state.has("player_tag"):
		if player_tag != str(state["player_tag"]):
			player_tag = str(state["player_tag"])
			overlay_layer.player_tag = player_tag
			overlay_layer.queue_redraw()
	if state.get("armies") is Array:
		set_armies(state["armies"])
	var training_changed: bool = _japan and overlay_layer.recruitment.update(overlay_layer, state)
	var projects_changed: bool = _japan and overlay_layer.construction.update(overlay_layer, state)
	if training_changed or (projects_changed and zoom >= overlay_layer.construction.MIN_ZOOM):
		overlay_layer.queue_redraw()
	if state.has("settlement_development") and not is_same(overlay_layer.settlement_development, state.settlement_development):
		development_changed = overlay_layer.settlement_development != state.settlement_development
		if framed or development_changed:
			overlay_layer.settlement_development = state.settlement_development if framed else state.settlement_development.duplicate()
	if state.has("settlement_layout_seed") and overlay_layer.settlement_layout_seed != int(state.settlement_layout_seed):
		overlay_layer.settlement_layout_seed = int(state.settlement_layout_seed)
		development_changed = true
	if state.has("map_markers") and not is_same(overlay_layer.tactical_records, state.map_markers):
		var pins_changed: bool = overlay_layer.tactical_records != state.map_markers
		if framed or pins_changed:
			overlay_layer.tactical_records = state.map_markers if framed else state.map_markers.duplicate(true)
		if pins_changed:
			overlay_layer.army_markers.invalidate()
			overlay_layer.queue_redraw()
	for tag: String in state.get("countries", {}):
		var country: Dictionary = state.countries[tag]
		if not data.countries.has(tag):
			data.countries[tag] = country.duplicate(true)
			owners_changed = true
			renamed = true
		for field: String in ["name","short_name","formed_color"]:
			if data.countries.has(tag) and country.has(field) and data.countries[tag].get(field,"")!=country[field]:
				data.countries[tag][field] = country[field]
				owners_changed = true
				renamed = true
		if data.countries.has(tag) and country.has("capital") and data.countries[tag].get("capital", "") != country.capital:
			data.countries[tag]["capital"] = country.capital
			capitals_changed = true
	if renamed:
		political_layer.refresh()
	elif not changed.is_empty():
		political_layer.refresh(PackedStringArray(changed.keys()))
		highlight_layer.queue_redraw()
	# A transfer in an acknowledged patch never changes map geometry. A
	# change to fog, country metadata or an editor snapshot still rebases.
	var local := framed and not transfers.is_empty() and province_state.is_empty() and not visibility_changed and not renamed
	if local:
		ownership_patched.emit(transfers)
		border_layer.patch_owners(transfers)
		overlay_layer.update_country_owners(transfers)
		# A new colony can change from a camp to a village without a building or development update.
		if _frontier_towns != null and not development_changed:
			_frontier_towns.apply_snapshot(state, overlay_layer.settlement_development, changed)
		overlay_layer.queue_redraw()
		for id: String in transfers:
			if mines.is_previewing(id): mines.apply_snapshot(state, true)
			if waterworks.is_previewing(id): waterworks.apply_snapshot(state, true)
	else:
		if owners_changed or visibility_changed:
			presentation_changed.emit()
		if owners_changed:
			border_layer.rebuild()
			overlay_layer.rebuild_country_centers()
	if visibility_changed:
		fog_layer.queue_redraw()
	var roads_changed: bool = _japan and data.update_road_settlements(state, transfers, owners_changed)
	if roads_changed and _frontier_trade != null: _frontier_trade.refresh_settlements()
	var traffic_changed := false
	if _merchant_seas != null and state.has("historic_lanes") and data.historic_lanes != state.historic_lanes:
		data.historic_lanes = state.historic_lanes if framed else state.historic_lanes.duplicate()
		traffic_changed = true
	_apply_scenery(state,visibility_changed or roads_changed,owners_changed and not local,development_changed)
	if traffic_changed: _merchant_seas.refresh(data,harbor_layer.levels,true)
	if _japan and _preview.visible:
		if visibility_changed or not changed.is_empty() or training_changed or projects_changed:
			_preview.show_at(_preview._id, _preview._point)
		elif development_changed or owners_changed:
			_preview.refresh()
	var resized: bool = overlay_layer.compact_towns != forts.compact_towns
	if resized: overlay_layer.compact_towns = forts.compact_towns
	var seats_changed: bool = owners_changed and (not local or overlay_layer.affects_capitals(transfers))
	if seats_changed or visibility_changed or capitals_changed or development_changed or resized:
		overlay_layer.rebuild_markers()
		overlay_layer.queue_redraw()

func _apply_scenery(state: Dictionary, sight: bool, ownership: bool, development: bool) -> void:
	if sight: carts.refresh_sight()
	# The canal can change with the year even if the building ledger is stable.
	if _ming_heritage != null: _ming_heritage.apply_state(state)
	# All Japanese layers consume the same immutable public snapshot.
	# Compare the building ledger just once on unchanged simulation ticks.
	# Partial editor updates and observer changes always reach the layers.
	if _japan and state.has_all(["player_tag","visibility","settlement_buildings","settlement_development","road_upgrades","mine_limits"]):
		var current := [player_tag,state.road_upgrades,state.mine_limits,state.settlement_buildings]
		var previous := _scenery_snapshot
		_scenery_snapshot = current
		if not sight and not ownership and not development and previous.size() == 4 and previous[0] == player_tag:
			var bases: Dictionary = state.get("_patch_base", {})
			# A road order and completed buildings can share a day. Each layer
			# can still use its own patch if both bases are acknowledged.
			var same_roads := is_same(previous[1], current[1])
			var same_buildings := is_same(previous[3], current[3])
			if (is_same(previous[2], current[2])
					and (same_roads or is_same(previous[1], bases.get("road_upgrades")))
					and (same_buildings or is_same(previous[3], bases.get("settlement_buildings")))):
				var roads: Dictionary = {} if same_roads else state.map_delta.road_upgrades
				if not same_roads: road_layer.apply_snapshot(state, false)
				if not same_buildings:
					_apply_building_changes(state, previous[3], state.map_delta.settlement_buildings, roads)
				elif not same_roads:
					bridge_layer.apply_changes(state, roads, {})
				return
			if current == previous: return
	else:
		_scenery_snapshot = []
	road_layer.apply_snapshot(state, sight)
	bridge_layer.apply_snapshot(state, sight)
	harbor_layer.apply_snapshot(state, sight)
	if _merchant_seas != null: _merchant_seas.refresh(data,harbor_layer.levels,sight)
	waterworks.apply_snapshot(state, sight)
	mines.apply_snapshot(state, sight or ownership)
	forts.apply_snapshot(state,overlay_layer.settlement_development)
	if _frontier_towns != null: _frontier_towns.apply_snapshot(state,overlay_layer.settlement_development)
	if _frontier_life != null: _frontier_life.apply_snapshot(state,overlay_layer.settlement_development)
	if _korea != null: _korea.apply_snapshot(state,overlay_layer.settlement_development)
	building_layer.apply_snapshot(state, sight)

# Market and AI work is staggered, so small building changes arrive often.
# A district upgrade only invalidates layers which actually use that field.
func _apply_building_changes(state: Dictionary, old: Dictionary, changes: Dictionary, roads: Dictionary) -> void:
	var changed := {}
	var lanes := {}
	var korea := false
	var frontier := false
	var districts := false
	for id: String in changes:
		var before: Dictionary = old.get(id, {})
		var after: Dictionary = state.settlement_buildings.get(id, {})
		if before.is_empty() != after.is_empty(): lanes[id] = true
		var region: String = data.provinces.get(id, {}).get("region_pack", "")
		korea = korea or region == "korea"
		frontier = frontier or region in ["frontier","southern"]
		districts = districts or region not in ["korea", "ming","frontier","southern"]
		for kind: String in ["Harbor", "Artificial Island", "Dutch Settlement", "River Dam", "Irrigated Rice", "Mine", "Fort"]:
			if before.get(kind, 0) != after.get(kind, 0):
				changed[kind] = true
	if not lanes.is_empty() or not roads.is_empty(): bridge_layer.apply_changes(state, roads, lanes)
	if changed.has("Harbor") or changed.has("Artificial Island") or changed.has("Dutch Settlement"):
		harbor_layer.apply_snapshot(state, false)
		if _merchant_seas != null: _merchant_seas.refresh(data, harbor_layer.levels, false)
	if changed.has("River Dam") or changed.has("Irrigated Rice"): waterworks.apply_snapshot(state, false, changes)
	if changed.has("Mine"): mines.apply_snapshot(state, false, changes)
	if changed.has("Fort"): forts.apply_snapshot(state, overlay_layer.settlement_development, changes)
	if frontier and _frontier_towns != null: _frontier_towns.apply_snapshot(state, overlay_layer.settlement_development, changes)
	if frontier and _frontier_life != null: _frontier_life.apply_snapshot(state, overlay_layer.settlement_development, changes)
	if korea and _korea != null: _korea.apply_snapshot(state, overlay_layer.settlement_development, changes)
	if districts: building_layer.apply_snapshot(state, false, changes)

func set_display_options(options: Dictionary) -> void:
	for key: String in ["show_country_names", "show_locations", "show_capitals", "show_armies"]:
		if options.has(key):
			set(key, bool(options[key]))
	if options.has("show_borders"):
		_saved_borders = bool(options["show_borders"])
		border_layer.visible = borders_only or _saved_borders
	_refresh_overlay_options()

func _offshore(id: String) -> bool:
	return _japan and not id.is_empty() and data != null and (data.provinces.get(id,{}).get("region_pack") == "bluewater" or (id == "JPN-008069" and data.scenario.has("ocean_expansion_version")))

func get_province_at_screen(point: Vector2) -> String:
	# Land keeps priority over overlapping coast polygons; charted water is inspectable.
	return data.pick(screen_to_world(point), true) if data != null else ""

func get_debug_stats() -> Dictionary:
	return {"provinces": data.province_ids.size() if data != null else 0,
		"meshes": political_layer.province_meshes.size(), "invalid_fill_parts": political_layer.invalid_parts,
		"original_border_segments": border_layer.segment_count(), "zoom": zoom, "offset": offset,
		"binary_geometry": data.binary_geometry if data != null else false,
		"outline_points": data.outline_point_count if data != null else 0,
		"triangle_vertices": data.triangle_vertex_count if data != null else 0,
		"country_label_layout_ms": float(overlay_layer.country_label_layout_us) / 1000.0,
		"country_label_jobs": overlay_layer.country_layout_jobs,
		"label_outline_cache": overlay_layer._label_rings.size(),
		"label_outline_mib": float(overlay_layer.label_outline_bytes) / (1024.0 * 1024.0),
		"selected": selected_province, "hovered": hovered_province}

func _refresh_state_layers() -> void:
	political_layer.refresh()
	border_layer.rebuild()
	fog_layer.queue_redraw()
	overlay_layer.rebuild_country_centers()
	overlay_layer.rebuild_markers()
	overlay_layer.queue_redraw()
	highlight_layer.queue_redraw()

func refresh_after_metadata_edit() -> void:
	# The editor may replace the underlying dictionaries before notifying us.
	# Explicitly invalidate retained appearance and metadata dependent markers.
	_territory_snapshot.clear()
	_scenery_snapshot = []
	overlay_layer.army_markers.invalidate()
	overlay_layer.invalidate_static_labels()
	_refresh_state_layers()

func _refresh_overlay_options() -> void:
	if _ocean_life != null:
		_ocean_life.set_motion_enabled(visual_effects_enabled and show_locations and landscape_layer.mode in _shore.NATURAL)
	if _korea != null: _korea.set_camera(zoom,offset,size,landscape_layer.mode if show_locations else "")
	if _frontier_towns != null: _frontier_towns.set_camera(zoom,offset,size,landscape_layer.mode if show_locations else "")
	if _frontier_life != null: _frontier_life.set_camera(zoom,offset,size,landscape_layer.mode if show_locations and visual_effects_enabled else "")
	if _frontier_trade != null: _frontier_trade.set_camera(zoom,offset,size,landscape_layer.mode)
	if _ming_towns != null: _ming_towns.set_camera(zoom,offset,size,landscape_layer.mode if show_locations else "")
	if _ming_heritage != null: _ming_heritage.set_camera(zoom,offset,size,landscape_layer.mode if show_locations else "")
	if _ming_water != null: _ming_water.set_camera(zoom,offset,size,landscape_layer.mode if show_locations else "")
	building_layer.set_display(show_locations, "Political" if borders_only else political_layer.mode)
	forts.set_view(zoom,show_locations)
	for key: String in ["show_country_names", "show_locations", "show_capitals", "show_armies"]:
		overlay_layer.set(key, get(key))
	overlay_layer.player_tag = player_tag
	overlay_layer.update_camera()
	overlay_layer.queue_redraw()

func set_japan_canopy(enabled: bool) -> void:
	tree_layer.set_canopy(enabled)
	countryside.set_canopy(enabled)

func set_visual_effects_enabled(enabled: bool) -> void:
	visual_effects_enabled = enabled
	if not is_node_ready(): return
	harbor_layer.set_motion_enabled(enabled)
	building_layer.set_motion_enabled(enabled)
	carts.set_view(enabled, zoom, political_layer.mode)
	atmosphere_layer.set_wave_preview(enabled)
	_set_passage_view(political_layer.mode)

func set_weather_enabled(active: bool) -> void:
	weather_enabled = active
	if _weather != null: _weather.set_enabled(active)

func set_closeup(active: bool) -> void:
	const Detail = preload("res://map/japan_closeup.gd")
	if Detail.enabled == active: return
	Detail.enabled = active
	if not _japan: return
	_applied_zoom = -1.0
	overlay_layer.army_markers.invalidate()
	_apply_camera()

func toggle_closeup() -> bool:
	const Detail = preload("res://map/japan_closeup.gd")
	if not _japan: return false
	set_closeup(not Detail.enabled)
	return Detail.enabled

func _apply_camera() -> void:
	world.position = offset
	if _japan: building_layer.set_camera(zoom, offset, size)
	if _japan:
		_clear_hover()
		if _drag_button == 0: _hover_after_pan.start()
	if not _japan or _applied_zoom != zoom:
		_applied_zoom = zoom
		world.scale = Vector2.ONE * zoom
		background_layer.set_view_zoom(zoom)
		landscape_layer.set_view_zoom(zoom)
		if _korean_rivers != null: _korean_rivers.set_view_zoom(zoom)
		if _frontier_relief != null: _frontier_relief.set_zoom(zoom)
		if _ming_water != null: _ming_water.set_view_zoom(zoom)
		_balance_atlas(landscape_layer.mode)
		road_layer.set_zoom(zoom)
		bridge_layer.set_zoom(zoom)
		carts.set_view(visual_effects_enabled, zoom, landscape_layer.mode)
		harbor_layer.set_zoom(zoom)
		waterworks.set_zoom(zoom)
		forts.set_view(zoom,show_locations)
		building_layer.set_smoke_zoom(zoom)
		atmosphere_layer.set_zoom(zoom)
		border_layer.view_zoom = zoom
		highlight_layer.view_zoom = zoom
		highlight_layer.queue_redraw()
	mines.set_camera(zoom, offset, size, landscape_layer.mode)
	mountains.set_camera(zoom, offset, size, landscape_layer.mode)
	tree_layer.set_camera(zoom, offset, size)
	countryside.set_camera(zoom, offset, size, landscape_layer.mode)
	_set_passage_view(landscape_layer.mode)
	if _tabletop != null: _tabletop.set_camera(world.transform, size)
	overlay_layer.update_camera()
	overlay_layer.queue_redraw()
	view_changed.emit(zoom, offset)

func _gui_input(event: InputEvent) -> void:
	if data == null:
		return
	if event is InputEventMouseButton:
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			var steps := clampf(event.factor,.02,4.0) if _japan and event.factor > 0 else 1.0
			var wheel := pow(wheel_zoom_factor,steps)
			zoom_at(event.position, wheel if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / wheel)
			accept_event()
		elif event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE]:
			if event.pressed:
				grab_focus()
				if _japan: _clear_hover()
				_drag_button = event.button_index
				_press_position = event.position
				_drag_distance = 0.0
				_context_diplomacy = event.shift_pressed
				_selection_additive = event.ctrl_pressed
				_selection_end = event.position
			else:
				if event.button_index != _drag_button:
					return
				if _drag_distance < 5.0 and (_tabletop == null or _tabletop.inner_rect.has_point(screen_to_world(event.position))):
					var id := get_province_at_screen(event.position)
					# Ocean passages retain their hover information, but a click
					# must not replace a land selection or dispatch an army.
					if _offshore(id): id = ""
					if event.button_index == MOUSE_BUTTON_LEFT:
						if _japan and selecting_diplomacy.is_valid() and selecting_diplomacy.call():
							if not id.is_empty(): province_selected.emit(id)
							_drag_button = 0
							accept_event()
							return
						var battle_id: String = overlay_layer.pick_battle(event.position)
						if not battle_id.is_empty():
							battle_selected.emit(battle_id); _drag_button = 0; accept_event(); return
						var siege_id: String = overlay_layer.pick_siege(event.position)
						if not siege_id.is_empty():
							siege_selected.emit(siege_id); _drag_button=0; accept_event(); return
						var army_id: String = overlay_layer.pick_army(event.position)
						if not army_id.is_empty():
							army_selected.emit(army_id)
						else:
							var training: String = "" if borders_only else overlay_layer.recruitment.pick(overlay_layer, event.position)
							var project: String = "" if borders_only else overlay_layer.construction.pick(overlay_layer, event.position)
							if not training.is_empty(): id = training
							elif not project.is_empty(): id = project
							if not _japan or not id.is_empty():
								set_selected_province(id)
								if not training.is_empty() and not recruitment_selected.get_connections().is_empty():
									recruitment_selected.emit(id)
								elif not project.is_empty() and not construction_selected.get_connections().is_empty():
									construction_selected.emit(id)
								else:
									province_selected.emit(id)
					elif event.button_index == MOUSE_BUTTON_RIGHT and not id.is_empty():
						if _context_diplomacy or event.shift_pressed:
							province_diplomacy_requested.emit(id)
						else:
							var road := ""
							if data.scenario.get("id","") == "japan_1400":
								road = road_layer.road_at(screen_to_world(event.position),5.0 / zoom)
							if road.is_empty():
								province_context_requested.emit(id)
							else:
								# Near a border the pointer and the road can be in different provinces.
								road_context_requested.emit(id,road)
				elif _drag_distance >= 5.0 and _drag_button == MOUSE_BUTTON_LEFT and not borders_only:
					_finish_army_box(event.position)
				_drag_button = 0
				_update_box()
				if _japan: _hover_after_pan.start()
			accept_event()
	elif event is InputEventMouseMotion:
		if _drag_button != 0:
			var was_dragging := _drag_distance >= 5.0
			_drag_distance = maxf(_drag_distance, event.position.distance_to(_press_position))
			_selection_end = event.position
			if _drag_button == MOUSE_BUTTON_LEFT and not borders_only:
				_update_box()
			elif _drag_distance >= 5.0:
				_pan(event.relative if was_dragging else event.position - _press_position)
			accept_event()
		else:
			if _japan: _hover_after_pan.stop()
			_track_pointer(event.position)
	elif event is InputEventKey and event.pressed and not event.echo:
		if preload("res://ui/keybindings.gd").matches(event, "fit"):
			fit_map()
			accept_event()

func _clear_hover() -> void:
	if _preview != null:
		_preview.cancel()
		_hover_after_pan.stop()
	if not hovered_province.is_empty():
		if _has_project_badges(): overlay_layer.queue_redraw()
		hovered_province = ""
		highlight_layer.hovered_id = ""
		highlight_layer.queue_redraw()
		province_hovered.emit("")

func _on_resized() -> void:
	if data != null:
		if _fitted:
			fit_map()
		else:
			offset += (size - _previous_size) / 2.0
			_apply_camera()
	_previous_size = size

func armies_in_box(rect: Rect2) -> Array[String]:
	var ids: Array[String] = []
	overlay_layer.refresh_army_layout()
	for record: Dictionary in overlay_layer.army_hit_boxes:
		if str(record.get("owner", "")) != player_tag: continue
		if rect.intersects(record.rect): ids.append(str(record.id))
	return ids

func _finish_army_box(end: Vector2) -> void:
	armies_box_selected.emit(armies_in_box(Rect2(_press_position, end - _press_position).abs()), _selection_additive)

func _update_box() -> void:
	overlay_layer.selection_box = Rect2(_press_position, _selection_end - _press_position).abs() if _drag_button == MOUSE_BUTTON_LEFT and _drag_distance >= 5.0 else Rect2()
	overlay_layer.queue_redraw()
