extends Node2D
const MapData = preload("res://map/map_data.gd")
## Source renderer's unexplored/explored colours. Visibility is explicitly
## supplied by simulation; this layer never calculates or reveals information.
var data: MapData
var _batch: ArrayMesh
var _colors: Image
var _palette: ImageTexture
var _width := 1
# Only polygons without an authored triangle list need individual meshes.
var _separate := {}

# Read Japan's existing triangles once before Political releases the CPU copy.
# One texel per province preserves visibility changes without rebuilding the
# mesh or submitting hundreds of individual meshes on every camera frame.
func configure(value: MapData) -> void:
	data = value
	queue_redraw()
	_batch = null
	_colors = null
	_palette = null
	_separate.clear()
	var count := value.province_ids.size()
	if value.scenario.get("id","") != "japan_1400" or count == 0: return
	# A square lookup keeps the texture small on integrated GPUs and the UVs
	# at texel centres, even with more than 4096 provinces on the chart.
	_width = 1
	while _width * _width < count:
		_width *= 2
	var vertices := PackedVector2Array()
	var coords := PackedVector2Array()
	var block := PackedVector2Array()
	for i in count:
		var id := value.province_ids[i]
		if not value.packed_triangles.has(id):
			# The original islands use JSON, while the added regions are binary.
			# Convert these once and let Political reuse the very same vertices.
			var source: Array = value.render_triangles.get(id, [])
			if source.is_empty() or source.size() % 3 != 0:
				_separate[id] = true
				continue
			var packed := PackedVector2Array()
			packed.resize(source.size())
			for j in source.size():
				var point: Array = source[j]
				packed[j] = Vector2(point[0], point[1])
			value.packed_triangles[id] = packed
		var points: PackedVector2Array = value.packed_triangles[id]
		vertices.append_array(points)
		block.resize(points.size())
		block.fill(Vector2((i % _width) + 0.5, (i / _width) + 0.5) / _width)
		coords.append_array(block)
	if vertices.is_empty(): return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = coords
	_batch = ArrayMesh.new()
	_batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	_colors = Image.create_empty(_width,_width,false,Image.FORMAT_RGBA8)
	_palette = ImageTexture.create_from_image(_colors)
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST

func _draw() -> void:
	if data == null or data.visibility.is_empty():
		return
	var japan: bool = data.scenario.get("id","") == "japan_1400"
	var batched := _batch != null
	var fogged := false
	if batched: _colors.fill(Color.TRANSPARENT)
	for i in data.province_ids.size():
		var id := data.province_ids[i]
		var state := int(data.visibility.get(id, 2))
		if state >= 2:
			continue
		var color := Color(0.0314, 0.0588, 0.0941, 1.0) if state == 0 else Color(0.2235, 0.2627, 0.2902, 0.5)
		# Japan's outer ocean is unplayable. Tint only the static seascape,
		# matching the coastal sea zones. Unknown land stays fully opaque.
		if japan:
			if data.is_water(id) and (state == 1 or data.provinces[id].get("continent") == "Ocean"):
				color = Color("#183b5059")
			elif state == 1:
				color = Color("#23324868")
			elif state == 0:
				# Use exact 8-bit components so Image.set_pixel and canvas
				# modulation agree even on the darkest unexplored land.
				color = Color("#080f18")
		if batched and not _separate.has(id):
			_colors.set_pixel(i % _width, i / _width, color)
			fogged = true
		elif data.meshes.has(id):
			draw_mesh(data.meshes[id], null, Transform2D.IDENTITY, color)
	if batched and fogged:
		_palette.update(_colors)
		draw_mesh(_batch, _palette)
