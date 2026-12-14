extends RefCounted

const NATIVE_CLASS := &"WorldConquestNative"
const LIBRARY := "res://world_conquest.gdextension"

static func read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}

static func invoke(command: String, arguments: Dictionary = {}) -> Dictionary:
	var response = JSON.parse_string(invoke_raw(command, arguments))
	return response if response is Dictionary else {"ok": false, "message": "Invalid simulation JSON."}

static func invoke_raw(command: String, arguments: Dictionary = {}) -> String:
	if not ClassDB.class_exists(NATIVE_CLASS):
		GDExtensionManager.load_extension(LIBRARY)
	if not ClassDB.class_exists(NATIVE_CLASS):
		return JSON.stringify({"ok": false, "message": "The World Conquest C++ library could not be loaded."})
	var payload = arguments.duplicate()
	payload["command"] = command
	var raw = ClassDB.class_call_static(NATIVE_CLASS, &"request_json", JSON.stringify(payload))
	if not raw is String:
		return JSON.stringify({"ok": false, "message": "The simulation returned an invalid response."})
	return raw

static func rules() -> Dictionary:
	const road_file := "res://data/content/trade_road_routes.json"
	var road_routes := FileAccess.get_file_as_string(road_file) if FileAccess.file_exists(road_file) else "{}"
	return {"battle_rules_json":FileAccess.get_file_as_string("res://data/content/battle_rules.json"), "country_rules_json":FileAccess.get_file_as_string("res://data/content/country_governance.json"), "world_systems_rules_json": FileAccess.get_file_as_string("res://data/content/world_systems.json"), "economy_rules_json": FileAccess.get_file_as_string("res://data/content/trade_type_1.json"),
		"trade_roads_json": road_routes,
		"japan_irrigation": preload("res://map/japan_waterworks.gd").capacities(),
		"regional_technologies_json": FileAccess.get_file_as_string("res://data/content/regional_technologies.json"),
        "regional_coasts": read_json("res://data/content/regional_coasts.json"),
        "japan_technologies_json": FileAccess.get_file_as_string("res://data/content/japan_technologies.json"),
		"construction_rules_json": FileAccess.get_file_as_string("res://data/content/construction.json"),
		"nation_rules_json": FileAccess.get_file_as_string("res://data/content/nation_systems.json"),
		"war_rules_json": FileAccess.get_file_as_string("res://data/content/casus_belli.json"),
		"event_rules_json": FileAccess.get_file_as_string("res://data/events/events.json"),
		"goods_rules_json": FileAccess.get_file_as_string("res://data/content/trade_goods.json"),
		"content_rules_json": FileAccess.get_file_as_string("res://data/content/wc_content.json"),
		"content_rules": read_json("res://data/content/wc_content.json")}
