extends RefCounted
const Native = preload("res://ui/native_campaign.gd")
static var catalog := {}
static func caption(culture: String, kind: String, fallback: String) -> String:
	if catalog.is_empty(): catalog = Native.read_json("res://data/content/estate_names.json")
	var names: Dictionary = catalog.get("cultures", {}).get(culture, {})
	if names.has(kind): return str(names[kind])
	for family: Dictionary in catalog.get("families", {}).values():
		if culture in family.get("cultures", []): return str(family.get("names", {}).get(kind, fallback))
	return fallback
