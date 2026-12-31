extends RefCounted

const NATIVE_CLASS := &"WorldConquestNative"
const LIBRARY := "res://world_conquest.gdextension"

static func read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}

static func invoke(command: String, arguments: Dictionary = {}) -> Dictionary:
	return _decode(invoke_raw(command, arguments))

static func _decode(raw: String) -> Dictionary:
	var response = JSON.parse_string(raw)
	return response if response is Dictionary else {"ok": false, "message": "Invalid simulation JSON."}

# Godot's frame thread alone submits and collects work. The worker gets a
# private response and a shallow snapshot of the immutable map layers.
static var _starter_catalog: Dictionary
static var _decoded: Dictionary
static var _decode_task := -1

# Keep just one previous frame until the next decode. Dropping thousands
# of replaced dictionary entries during _render_state used to stall the
# camera. Only the private holder is cleared, never a shared snapshot.
static var _retired := []

static func _decode_frame(raw: String, base: Dictionary, retired: Array) -> void:
	retired.clear()
	var result := _decode(raw)
	if result.has("map_delta") and result.get("map_base") == base.get("map_frame") and base.has_all(result.map_delta.keys()):
		prepare_patches(result, base)
	_decoded = result

static func prepare_patches(response: Dictionary, base: Dictionary) -> void:
	var bases := {}
	for key: String in response.map_delta:
		bases[key] = base[key]
		var layer: Dictionary = base[key].duplicate()
		var patch: Dictionary = response.map_delta[key]
		for id: String in patch:
			if patch[id] == null:
				layer.erase(id)
			else:
				layer[id] = patch[id]
		response[key] = layer
	response["_patch_base"] = bases

static func poll_advance(state: Dictionary) -> Dictionary:
	if _decode_task != -1:
		if not WorkerThreadPool.is_task_completed(_decode_task):
			return {"pending": true}
		return _collect_decode()
	var raw := invoke_raw("poll_advance")
	# Pending, cancelled and small replies are cheaper than scheduling a task.
	if raw.length() < 16384:
		return _decode(raw)
	var retired := _retired
	_retired = [state]
	_decode_task = WorkerThreadPool.add_task(_decode_frame.bind(raw, state.duplicate(), retired), true, "Read campaign day")
	if _decode_task == -1:
		return _decode(raw)
	return {"pending": true}

static func _collect_decode() -> Dictionary:
	WorkerThreadPool.wait_for_task_completion(_decode_task)
	_decode_task = -1
	var result := _decoded
	_decoded = {}
	return result

static func discard_decode() -> void:
	if _decode_task != -1:
		_collect_decode()
	_retired.clear()

static func invoke_raw(command: String, arguments: Dictionary = {}) -> String:
	# The native future is already consumed. Keep orders serialized until
	# the UI can publish the corresponding day and signal day_advanced.
	if _decode_task != -1 and command != "cancel_advance":
		return JSON.stringify({"ok": false, "message": "The campaign is advancing."})
	if not ClassDB.class_exists(NATIVE_CLASS):
		GDExtensionManager.load_extension(LIBRARY)
	if not ClassDB.class_exists(NATIVE_CLASS):
		return JSON.stringify({"ok": false, "message": "The World Conquest C++ library could not be loaded."})
	var payload = arguments.duplicate()
	if command == "clan_origins":
		if _starter_catalog.is_empty():_starter_catalog=read_json("res://data/content/national_ideas_experimental.json").get("starters",{})
		payload["starter_ideas"]=_starter_catalog
	payload["command"] = command
	var raw = ClassDB.class_call_static(NATIVE_CLASS, &"request_json", JSON.stringify(payload))
	if not raw is String:
		return JSON.stringify({"ok": false, "message": "The simulation returned an invalid response."})
	return raw

static func rules() -> Dictionary:
	const road_file := "res://data/content/trade_road_routes.json"
	var road_routes := FileAccess.get_file_as_string(road_file) if FileAccess.file_exists(road_file) else "{}"
	return {"army_supplies":read_json("res://data/content/army_supplies.json"),"national_ideas":read_json("res://data/content/national_ideas_experimental.json"),"battle_rules_json":FileAccess.get_file_as_string("res://data/content/battle_rules.json"), "country_rules_json":FileAccess.get_file_as_string("res://data/content/country_governance.json"), "world_systems_rules_json": FileAccess.get_file_as_string("res://data/content/world_systems.json"), "economy_rules_json": FileAccess.get_file_as_string("res://data/content/trade_type_1.json"),
		"trade_roads_json": road_routes,
		"fishery_sites": read_json("res://data/scenarios/japan_1400/fishery_sites.json").get("fishery_sites",[]),
		"coastal_ports": read_json("res://data/scenarios/japan_1400/coastal_ports.json").get("coastal_provinces",[]),
		"japan_irrigation": preload("res://map/japan_waterworks.gd").capacities(),
		"japan_technologies_json": FileAccess.get_file_as_string("res://data/content/japan_technologies.json"),
		"construction_rules_json": FileAccess.get_file_as_string("res://data/content/construction.json"),
		"nation_rules_json": FileAccess.get_file_as_string("res://data/content/nation_systems.json"),
		"war_rules_json": FileAccess.get_file_as_string("res://data/content/casus_belli.json"),
		"japan_history_json": FileAccess.get_file_as_string("res://data/events/japan_timeline.json"),
		"event_rules_json": FileAccess.get_file_as_string("res://data/events/events.json"),
		"goods_rules_json": FileAccess.get_file_as_string("res://data/content/trade_goods.json"),
		"content_rules_json": FileAccess.get_file_as_string("res://data/content/wc_content.json"),
		"content_rules": read_json("res://data/content/wc_content.json")}
