extends "res://map/landscape_layer.gd"
## Korea uses the same wet banks, current shader and zoom transitions as Japan.
## The source has already been smoothed before bridges were surveyed. Never
## displace the surveyed channel again or a bridge could miss its crossing.
const CHANNELS := "res://data/regions/korea/rivers.json"

func configure(value: MapData) -> void:
	data = value
	active = false
	river_mesh_builds = 0
	river_count = 0
	river_points = 0
	river_triangles = 0
	for child in get_children():
		remove_child(child)
		child.queue_free()
	if data == null or not data.modules.any(func(region: Dictionary): return region.id == "korea"):
		hide()
		return
	var channels: Array = []
	for row: Dictionary in data._read_json(CHANNELS).get("rivers", []):
		var points := PackedVector2Array()
		var stations := PackedFloat32Array()
		var length := 0.
		for coordinates: Array in row.points:
			var point := Vector2(coordinates[0], coordinates[1])
			if not points.is_empty():
				var step := point.distance_to(points[-1])
				if step < .0001: continue
				length += step
			points.append(point)
			stations.append(length)
		if points.size() < 2: continue
		channels.append({"points":points, "stations":stations, "width":float(row.width),
				"start_station":-length, "taper_source":true, "taper_length":minf(8.,length*.18)})
		river_count += 1
		river_points += points.size()
	if not channels.is_empty():
		var water := ShaderMaterial.new()
		water.shader = load(RIVER_SURFACE) as Shader
		water.set_shader_parameter("estuary_fade", true)
		water.set_shader_parameter("pattern", data.load_texture("res://Assets/terrain/sea_sky_noise.png"))
		var banks := water.duplicate() as ShaderMaterial
		banks.set_shader_parameter("bank_pass", true)
		_add_river_mesh("KoreanBanks", channels, 1., .22, banks)
		_add_river_mesh("KoreanWater", channels, .92, 0., water)
		active = true
		river_mesh_builds += 1
	set_view_zoom(view_zoom)
	set_map_mode(mode)
