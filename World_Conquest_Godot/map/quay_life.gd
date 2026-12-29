extends Node2D
## Close-up life at surveyed, occupied jetties. No timers or per-frame CPU
## processing. One shared mesh per visible page, updated with its port plans.
const Passage = preload("res://map/passage.gd")
const Detail = preload("res://map/japan_closeup.gd")
var pages := {}
var _art: ShaderMaterial
var _model: ArrayMesh

func _init() -> void:
	name = "WorkingQuays"
	hide()
	_art = ShaderMaterial.new()
	_art.shader = preload("res://map/quay_life.gdshader")
	_model = _rig()

func set_view(zoom: float, mode: String, motion: bool) -> void:
	var amount := smoothstep(7.,15.,zoom) if Detail.enabled and motion else 0.
	if mode not in ["Political","Terrain","Ownership (polygons)","Provinces","Markets","Trade goods"]:
		amount *= .42
	visible = amount > .002
	if visible: modulate.a = amount

func refresh_page(key: Vector2i, docks: Array[Dictionary], levels: Dictionary) -> void:
	var layer: MultiMeshInstance2D = pages.get(key)
	if docks.is_empty():
		if layer != null:
			pages.erase(key)
			remove_child(layer)
			layer.queue_free()
		return
	if layer == null:
		layer = MultiMeshInstance2D.new()
		layer.texture = Passage.gull_art()
		layer.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		layer.material = _art
		pages[key] = layer
		add_child(layer)
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.use_custom_data = true
	batch.mesh = _model
	batch.instance_count = docks.size()
	var bounds := AABB()
	for i in docks.size():
		var row := docks[i]
		var point := Vector2(row.point[0], row.point[1])
		var anchor := Vector3(point.x,point.y,0.)
		bounds = AABB(anchor,Vector3.ZERO) if i == 0 else bounds.expand(anchor)
		var seed_id := absi(hash(Vector2i(roundi(point.x*100.),roundi(point.y*100.))))
		var tier := int(levels[row.province])
		var pose := Transform2D(row.angle,Vector2.ONE*float(row.scale),0.,point)
		batch.set_instance_transform_2d(i,pose)
		batch.set_instance_custom_data(i,Color(float(seed_id%977)/977., tier, float(seed_id%19), row.scale))
	batch.custom_aabb = bounds.grow(15.)
	layer.multimesh = batch

func _rig() -> ArrayMesh:
	# Bows, stevedores, then a low banking gull and its moving shadow.
	var v := PackedVector2Array()
	var uv := PackedVector2Array()
	var triangles := PackedInt32Array()
	for part in 4:
		var rows := 4 if part >= 2 else 1
		for j in rows+1:
			var first := v.size()
			for i in 2:
				var p := Vector2(i,float(j)/rows)
				v.append(p-.5*Vector2.ONE)
				uv.append(p+Vector2(0,2*part))
			if j > 0:
				triangles.append_array(PackedInt32Array([first-2,first-1,first,first-1,first+1,first]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = v
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = triangles
	var result := ArrayMesh.new()
	result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	return result
