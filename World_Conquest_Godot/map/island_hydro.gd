extends Node2D
## Inland water on scenic islands. The lake/river bank, channel and deep
## lake polygons share the same projection as the terrain and tree masks.
const PATH := "res://data/regions/bluewater/island_hydro.bin"
const MapData = preload("res://map/map_data.gd")
const WATER = preload("res://map/island_hydro.gdshader")
const BATCH_RANGE := 720.0
const BATCH_LIMIT := 4096 * 3
const BATCH_STRIDE := 32 * 3
var _last_zoom := -1.0

func configure(data) -> void:
	name = "IslandWaters"
	if int(data.scenario.get("ocean_expansion_version",0)) != 1: return
	var file := FileAccess.open(PATH,FileAccess.READ)
	if file == null or file.get_length() < 88 or file.get_length() > 8*1024*1024: return
	if file.get_buffer(4).get_string_from_ascii() != "HYD1": return
	var counts := [file.get_32(),file.get_32(),file.get_32()]
	var reserved := file.get_32()
	var packed := file.get_32()
	var expected := 0
	for count: int in counts:
		if count < 3 or count > 1000000 or count%3 != 0: return
		expected += count*8
	if 88+packed+reserved != file.get_length(): return
	file.seek(88) # land hashes are checked during the offline regression
	var raw := file.get_buffer(packed).decompress(expected,FileAccess.COMPRESSION_DEFLATE)
	if raw.size() != expected: return
	var start := 0
	for layer in counts.size():
		var count: int = counts[layer]
		var vertices := MapData.vector_pairs(raw, start, count)
		if vertices.size() != count: return
		start += 8*count
		var ink := ShaderMaterial.new()
		ink.shader = WATER
		ink.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
		ink.set_shader_parameter("layer",layer)
		# Coastlines thousands of units apart should not share one canvas
		# bounding box. Keep the order and vertices of each source triangle.
		var group := Node2D.new()
		add_child(group)
		if layer == 1: _join_mouths(group, ink, vertices)
		var first := 0
		# Sample a block at a time, refining only at a change of region.
		for begin in range(0, count, BATCH_STRIDE):
			var i := mini(begin + BATCH_STRIDE, count) - 3
			if i - first < BATCH_LIMIT and vertices[first].distance_squared_to(vertices[i]) < BATCH_RANGE*BATCH_RANGE:
				continue
			var cut := maxi(first + 3, begin)
			while cut < i and cut - first < BATCH_LIMIT and vertices[first].distance_squared_to(vertices[cut]) < BATCH_RANGE*BATCH_RANGE:
				cut += 3
			_add_piece(group, ink, vertices.slice(first, cut))
			first = cut
		_add_piece(group, ink, vertices.slice(first))
	update_camera(Rect2(),1.)

func _add_piece(group: Node2D, ink: ShaderMaterial, points: PackedVector2Array) -> void:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	var surface := ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var piece := MeshInstance2D.new()
	piece.mesh = surface
	piece.material = ink
	group.add_child(piece)

# Rounded island silhouettes offset a few mouths by less than one map
# unit. Join these banks visually without expanding the navigation mask.
func _join_mouths(group: Node2D, ink: ShaderMaterial, channel: PackedVector2Array) -> void:
	for outline: PackedVector2Array in [
		# Andaman passages, west and east, then the southern cut.
		PackedVector2Array([
			Vector2(-6021.183,4992.168), Vector2(-6020.478,4992.279), Vector2(-6019.869,4992.804),
			Vector2(-6019.77,4992.914), Vector2(-6020.23,4992.58), Vector2(-6020.86,4992.29)
		]),
		PackedVector2Array([
			Vector2(-6003.228,4992.495), Vector2(-6003.498,4991.856), Vector2(-6003.393,4991.79),
			Vector2(-6003.684,4991.337), Vector2(-6003.01,4991.64), Vector2(-6003.23,4992.19),
			Vector2(-6003.17,4992.52)
		]),
		PackedVector2Array([
			Vector2(-6023.73,5027.622), Vector2(-6023.661,5027.331), Vector2(-6024.018,5026.962),
			Vector2(-6023.55,5026.842), Vector2(-6023.424,5026.302), Vector2(-6023.20,5026.55),
			Vector2(-6022.53,5026.75), Vector2(-6022.79,5026.88), Vector2(-6023.01,5027.69)
		]),
		# Northeast Sumatra and the narrow throat of Lake Taupo.
		PackedVector2Array([
			Vector2(-4827.714,6378.162), Vector2(-4827.48,6377.92), Vector2(-4827.24,6377.56),
			Vector2(-4826.54,6378.05), Vector2(-4826.10,6378.06), Vector2(-4826.43,6378.43),
			Vector2(-4826.679,6378.834), Vector2(-4826.886,6378.336), Vector2(-4827.318,6378.417),
			Vector2(-4827.384,6377.997)
		]),
		PackedVector2Array([
			Vector2(8015.175,12594.825), Vector2(8015.874,12595.542), Vector2(8015.544,12595.386),
			Vector2(8015.175,12595.308), Vector2(8014.806,12595.401), Vector2(8014.958,12595.099)
		])
	]:
		# Each patch starts on a known channel point. Skip it on a new
		# chart if the corresponding mouth has moved.
		if not channel.has(outline[0]): continue
		# Triangulate in a local frame to preserve sub-unit areas at large
		# map coordinates, but submit the original world-space positions.
		var local := PackedVector2Array()
		for p in outline:
			local.append(p - outline[0])
		var points := PackedVector2Array()
		for i in Geometry2D.triangulate_polygon(local):
			points.append(outline[i])
		if not points.is_empty(): _add_piece(group, ink, points)

func update_camera(_visible: Rect2, zoom: float) -> void:
	if _last_zoom == zoom: return
	_last_zoom = zoom
	visible = zoom > .28
	if visible: modulate.a = smoothstep(.28,1.3,zoom)
