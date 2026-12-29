extends RefCounted
## Geometry only. Neither travel times nor the simulation graph use this layer.
## Rebuild after road or ferry changes with tools/prepare_ming_road_alignment.py.
const FILE := "res://data/regions/ming/road_alignment.bin"

static func _open() -> FileAccess:
	var file := FileAccess.open(FILE, FileAccess.READ)
	if not file or file.get_buffer(4).get_string_from_ascii() != "MRA1":
		push_warning("Missing Ming road alignment. Keeping the original survey.")
		return null
	return file

static func align_access(region: Dictionary) -> void:
	var file := _open()
	if not file: return
	var size := file.get_32()
	if size > 65536 or size > file.get_length() - file.get_position(): return
	var sites: Variant = JSON.parse_string(file.get_buffer(size).get_string_from_utf8())
	if not sites is Dictionary or sites.get("route_count", -1) != region.march_routes.size(): return
	for harbor: Dictionary in region.get("harbors", []):
		if sites.ports.has(harbor.province):
			harbor.connector = sites.ports[harbor.province]
	for id: String in sites.forts:
		if region.fort_sites.has(id):
			region.fort_sites[id].path = sites.forts[id]
	region.precinct_approaches = sites.precincts

static func align_marches(region: Dictionary, paths: Dictionary) -> void:
	if not region.has("precinct_approaches"): return
	var file := _open()
	if not file: return
	var size := file.get_32()
	file.seek(8 + size)
	var count := file.get_32()
	if count > region.march_routes.size(): return
	for i in count:
		var key := file.get_pascal_string()
		var points := file.get_32()
		if points < 2 or points > 4096 or file.get_position() + 8 * points > file.get_length():
			push_warning("Truncated Ming road alignment. Keeping remaining survey routes.")
			return
		var line := file.get_buffer(8 * points).to_vector2_array()
		if not paths.has(key) or not region.march_routes.has(key): continue
		var original: PackedVector2Array = paths[key]
		if original.size() < 2 or original[0].distance_to(line[0]) > .001 or original[-1].distance_to(line[-1]) > .001:
			continue
		paths[key] = line
