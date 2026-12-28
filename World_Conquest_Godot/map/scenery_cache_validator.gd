extends RefCounted
## Authored scenery dependency checks. One instance per load: no daily/frame work,
## no timestamp-only cache and no writes to authored or private campaign data.
const MANIFEST := "res://data/regions/scenery_cache_manifest.json"
const PROVINCE_FIELDS := ["terrain", "vegetation", "x", "y", "water", "impassable", "region_pack",
	"sea_id", "market", "neighbors", "travel_neighbors", "ferry_neighbors", "ming_biome", "frontier_biome"]
const TOP_FIELDS := ["region_modules", "world_rect", "regional_trade_roads",
	"render_edges", "geometry_binary", "borders_binary", "authoritative_region_borders"]
const GROUPS := ["regional_scenery", "overland_markets", "merchant_shipping", "japan_roads", "japan_harbors"]
# These four v289 Git blobs end in LF, while the original builder used CRLF.
# Keep in sync with tools/scenery_cache_manifest.py. No body or binary conversion.
const TERMINAL_EOL_FILES := [
	"res://data/scenarios/japan_1400/polygons_current.json",
	"res://data/scenarios/japan_1400/map.json",
	"res://data/scenarios/japan_1400/harbors.json",
	"res://data/regions/ryukyu/scenery.json",
]
var prepared_source: Dictionary = {} # Optional already-parsed authored catalogue, consumed once.
var source_document: Dictionary = {}
var hashes := {}
var _alternate_hashes := {}
var manifest: Dictionary = {}
var checked_files := 0
var check_us := 0

static func applies(document: Dictionary) -> bool:
	return document.get("id", "") == "japan_1400" and int(document.get("province_setup_revision", 0)) >= 273

func file_hash(path: String) -> String:
	if not hashes.has(path):
		hashes[path] = FileAccess.get_sha256(path) if FileAccess.file_exists(path) else ""
		checked_files += 1
	return str(hashes[path])

func matches_hash(path: String, expected: String) -> bool:
	var raw := file_hash(path)
	if raw.is_empty(): return false
	if raw == expected: return true
	if path not in TERMINAL_EOL_FILES: return false
	if not _alternate_hashes.has(path):
		var bytes := FileAccess.get_file_as_bytes(path)
		if bytes.size() < 2 or bytes[-1] != 10: return false
		var body_size := bytes.size() - (2 if bytes[-2] == 13 else 1)
		if body_size < 1 or bytes[body_size - 1] in [10, 13]: return false
		if bytes[-2] == 13:
			bytes.remove_at(bytes.size() - 2)
		else:
			bytes.insert(bytes.size() - 1, 13)
		var ctx := HashingContext.new()
		if ctx.start(HashingContext.HASH_SHA256) != OK or ctx.update(bytes) != OK: return false
		_alternate_hashes[path] = ctx.finish().hex_encode()
	return _alternate_hashes[path] == expected

static func safe_path(path: String) -> bool:
	return path.begins_with("res://data/") and not path.contains("..") and not path.contains("\\")

func validate_files(manifest_path: String = MANIFEST) -> Array[String]:
	var began := Time.get_ticks_usec()
	var issues: Array[String] = []
	hashes.clear()
	_alternate_hashes.clear()
	checked_files = 0
	manifest = {}
	source_document = prepared_source.duplicate()
	prepared_source = {}
	if FileAccess.file_exists(manifest_path):
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
		if parsed is Dictionary: manifest = parsed
	if manifest.get("schema", 0) != 1 or manifest.get("map_id", "") != "japan_1400":
		issues.append("Missing or unsupported scenery cache manifest. Restore data/regions/scenery_cache_manifest.json with its matching assets.")
		return issues
	var source := authored_document()
	var required_geometry: Array[String] = []
	for pack: Dictionary in source.get("region_modules", []):
		required_geometry.append(str(pack.get("geometry", "")).trim_prefix("res://"))
	required_geometry.sort()
	var groups: Dictionary = manifest.get("groups", {})
	for name: String in GROUPS:
		var group: Dictionary = groups.get(name, {})
		if group.is_empty():
			issues.append("Missing scenery dependency group: " + name)
			continue
		var changed: Array[String] = []
		if name in ["regional_scenery", "overland_markets", "merchant_shipping"]:
			var recorded_geometry: Array[String] = []
			for path: String in group.get("inputs", {}):
				if path.begins_with("data/regions/") and path.ends_with("/geometry.json"): recorded_geometry.append(path)
			recorded_geometry.sort()
			if recorded_geometry != required_geometry: changed.append("regional dependency coverage changed")

		for role: String in ["inputs", "outputs"]:
			var paths: Dictionary = group.get(role, {})
			if paths.is_empty(): changed.append("missing " + role + " list")
			for relative: String in paths:
				var path := "res://" + relative
				if not safe_path(path) or str(paths[relative]).length() != 64:
					changed.append("invalid dependency: " + relative)
				elif not matches_hash(path, str(paths[relative])):
					changed.append(role + " changed or missing: " + relative)
		if not changed.is_empty():
			issues.append("Stale scenery [" + name + "]: " + "; ".join(changed) + "\n" + str(group.get("repair", "Run the matching scenery builder.")))
	check_us = Time.get_ticks_usec() - began
	return issues

func authored_document() -> Dictionary:
	if not source_document.is_empty(): return source_document
	var path := str(manifest.get("authored_map", ""))
	if not safe_path(path) or not FileAccess.file_exists(path): return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	source_document = parsed if parsed is Dictionary else {}
	return source_document

static func province_changed(current: Dictionary, authored: Dictionary) -> bool:
	for field: String in PROVINCE_FIELDS:
		if current.get(field) != authored.get(field): return true
	return false

static func configuration_issues(document: Dictionary, authored: Dictionary) -> Array[String]:
	var issues: Array[String] = []
	if not applies(document): return issues
	if authored.is_empty():
		issues.append("The authored scenery source is unavailable.")
		return issues
	for field: String in TOP_FIELDS:
		if document.get(field) != authored.get(field):
			issues.append("Scenery source changed: " + field)
	var centers_before := {}
	var centers_after := {}
	for pair: Array in [[authored, centers_before], [document, centers_after]]:
		for id: String in pair[0].get("market_centres", {}):
			var province: String = str(pair[0].market_centres[id].get("province", ""))
			if not province.is_empty(): pair[1][id] = province
	if centers_before != centers_after: issues.append("Scenery source changed: market centres")
	var before: Dictionary = authored.get("provinces", {})
	var after: Dictionary = document.get("provinces", {})
	if before.size() != after.size(): issues.append("Scenery province membership changed.")
	var count := 0
	var examples: Array[String] = []
	for id: String in after:
		if not before.has(id) or province_changed(after[id], before.get(id, {})):
			count += 1
			if examples.size() < 5: examples.append(id)
	if count > 0:
		issues.append("Scenery-affecting province edits: %d (%s). Rebuild private scenery offline before playing; source assets remain protected." % [count, ", ".join(examples)])
	return issues
