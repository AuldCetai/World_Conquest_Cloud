extends RefCounted
## Read once per campaign load. Custom/edited maps never reuse stale placements.
static func load_for(data) -> Dictionary:
	var mid := str(data.scenario.get("id", ""))
	if mid not in ["world_1400", "north_america"]: return {}
	# The regional loader verifies the actual maintained map/polygon paths
	# and packed-geometry hash. A custom polygon file must never borrow FX.
	if data.get("regional_scenery_compatible") != true: return {}
	var folder := "res://data/scenarios/" + mid + "/"
	var path := folder + "scenery/ambient.json"
	if not FileAccess.file_exists(path): return {}
	var chart: Dictionary = data._read_json(path)
	if chart.get("schema") != 1 or chart.get("map_id") != mid: return {}
	var extent: Array = chart.get("world_size",[])
	if extent.size() != 2 or Vector2(float(extent[0]),float(extent[1])) != data.map_size: return {}
	# Compare the live dictionary as well as file hashes, so editor/custom loads
	# cannot borrow placements merely by retaining a maintained campaign ID.
	if data.scenario != data._read_json(folder + "map.json"): return {}
	for name: String in chart.get("source_sha256",{}):
		if FileAccess.get_sha256(folder+name) != chart.source_sha256[name]: return {}
	for key: String in ["coverage", "cart_routes"]:
		if FileAccess.get_sha256(str(chart.get(key,""))) != chart.get(key+"_sha256",""): return {}
	return chart
