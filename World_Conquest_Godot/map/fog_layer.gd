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
var _rim: ArrayMesh
var _rim_visibility := PackedByteArray()
var border_index: Node2D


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
	material = null
	_rim = null
	_rim_visibility.clear()
	if data.scenario.get("ocean_expansion_version",0)==1:
		var veil := ShaderMaterial.new()
		veil.shader = preload("res://map/survey_fog.gdshader")
		veil.set_shader_parameter("clouds",preload("res://Assets/terrain/sea_sky_noise.png"))
		material = veil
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
		# Use the same sea veil on both sides of the old chart boundary.
		# Unknown land stays fully opaque.
		if japan:
			if state == 0 and data.scenario.has("ocean_expansion_version") and data.is_water(id):
				# Keep the animated sea visible. A dark veil reveals no shipping,
				# actors, names or unexplored land. Only the background shows.
				color = Color("#0e293c68")
			elif data.is_water(id) and (state == 1 or data.provinces[id].get("continent") == "Ocean"):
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
		if material != null and border_index != null:
			_build_fringe()
			if _rim != null: draw_mesh(_rim, null)

# Reach a short distance into already seen terrain. The opaque original
# polygon stays intact. Only rebuild when the set of unknown lands changes.
func _build_fringe() -> void:
	var rows: PackedFloat32Array = data.border_rows
	if rows.is_empty() or border_index.province_edge_indices.is_empty(): return
	var hidden := PackedByteArray()
	hidden.resize(data.province_ids.size())
	var count := 0
	for i in hidden.size():
		var id: String = data.province_ids[i]
		if int(data.visibility.get(id,2)) == 0 and not data.is_water(id):
			hidden[i]=1
			count+=1
	if _rim_visibility == hidden: return
	_rim_visibility = hidden
	_rim = null
	if count==0: return
	var vertices := PackedVector2Array()
	var uv := PackedVector2Array()
	var colors := PackedColorArray()
	# Visit only the smaller side of the frontier using the existing edge table.
	var side := 1 if count*2 < hidden.size() else 0
	for i in hidden.size():
		if hidden[i]!=side: continue
		var id: String = data.province_ids[i]
		if data.is_water(id):continue
		for base in border_index.province_edge_indices.get(id,[]):
			var other:=int(rows[base+4])
			if other==i:other=int(rows[base+5])
			if other<0 or hidden[other]==side or data.is_water(data.province_ids[other]): continue
			var a := Vector2(rows[base],rows[base+1])
			var b := Vector2(rows[base+2],rows[base+3])
			var h := a.distance_to(b)*.5
			if h < .0005:continue
			var dir := (b-a).normalized()
			var mid := (a+b)*.5
			for corner in [Vector2(-1,-1),Vector2(-1,1),Vector2(1,-1),Vector2(1,-1),Vector2(-1,1),Vector2(1,1)]:
				var local: Vector2 = corner * Vector2(h+15.,15.)
				vertices.append(mid+dir*local.x+dir.orthogonal()*local.y)
				uv.append(local)
				colors.append(Color(0.,roundf(h)/255.,0.,1.))
	if vertices.is_empty(): return
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vertices
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_COLOR] = colors
	_rim = ArrayMesh.new()
	_rim.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arr,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
