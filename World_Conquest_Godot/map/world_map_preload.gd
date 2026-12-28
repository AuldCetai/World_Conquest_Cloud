extends Node

signal finished

const MapData = preload("res://map/map_data.gd")
const MapScene = preload("res://map/WorldMap.tscn")
const LoadBudget = preload("res://map/map_load_budget.gd")

var running := false
var ready_map: WCWorldMap
var _map_path := ""
var _polygon_path := ""
var _modified_at := 0
var _scenery_manifest_sha := ""
var _catalog: Dictionary = {}
var _reader: Thread
var _budget := LoadBudget.new()

func start(map_path: String, polygon_path: String, catalog: Dictionary = {}) -> void:
	_map_path = map_path
	_polygon_path = polygon_path
	_modified_at = FileAccess.get_modified_time(map_path)
	_catalog = catalog
	_scenery_manifest_sha = FileAccess.get_sha256(preload("res://map/scenery_cache_validator.gd").MANIFEST)
	running = true
	_prepare.call_deferred()

func matches(entry: Dictionary) -> bool:
	if entry.map != _map_path or entry.polygons != _polygon_path or FileAccess.get_modified_time(_map_path) != _modified_at:
		return false
	if str(entry.get("id", "")) == "japan_1400":
		var check = preload("res://map/scenery_cache_validator.gd").new()
		if FileAccess.get_sha256(check.MANIFEST) != _scenery_manifest_sha: return false
		if not _catalog.has("configuration"): check.prepared_source = _catalog
		if not check.validate_files().is_empty(): return false
	return true

func prioritize() -> void:
	_budget.paced = false

func discard() -> void:
	_budget.cancelled = true
	if not running:
		queue_free()

func _exit_tree() -> void:
	if _reader != null and _reader.is_started():
		_reader.wait_to_finish()

static func _read_map(map_path: String, polygon_path: String, catalog: Dictionary) -> MapData:
	var candidate := MapData.new()
	if not candidate.load_files(map_path, polygon_path, false, catalog):
		return null
	return candidate

func _prepare() -> void:
	# Let the setup window paint before starting CPU and disk work.
	await get_tree().process_frame
	if _budget.cancelled:
		_complete()
		return
	_reader = Thread.new()
	if _reader.start(_read_map.bind(_map_path, _polygon_path, _catalog), Thread.PRIORITY_LOW) != OK:
		_reader = null
		_complete()
		return
	while _reader.is_alive():
		await get_tree().process_frame
	var candidate := _reader.wait_to_finish() as MapData
	_reader = null
	# The menu warms the standard binary World map. Other formats use the
	# regular loader, including the editor's saved map configurations.
	if _budget.cancelled or candidate == null or candidate.border_rows.is_empty():
		_complete()
		return
	await _load_background(candidate)
	if _budget.cancelled:
		_complete()
		return

	var viewport := SubViewport.new()
	viewport.size = Vector2i(320, 240)
	viewport.gui_disable_input = true
	viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(viewport)
	var view := MapScene.instantiate() as WCWorldMap
	viewport.add_child(view)
	view.set_process(false)
	await view.prepare_scenario(candidate, _budget)
	if not _budget.cancelled and DisplayServer.get_name() != "headless":
		viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
		await RenderingServer.frame_post_draw
	if not _budget.cancelled:
		ready_map = view
	_complete()

func _load_background(candidate: MapData) -> void:
	var path := str(candidate.scenario.get("background_texture", ""))
	if not path.is_empty() and ResourceLoader.exists(path):
		if ResourceLoader.load_threaded_request(path, "Texture2D") == OK:
			while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				await get_tree().process_frame
			candidate.background = ResourceLoader.load_threaded_get(path) as Texture2D
	if not _budget.cancelled and candidate.background == null:
		candidate.load_background()

func _complete() -> void:
	running = false
	finished.emit()
	if _budget.cancelled:
		queue_free()
