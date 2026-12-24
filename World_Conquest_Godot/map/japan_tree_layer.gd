extends Node2D
## Offline tree instances, retained by spatial chunk. Parent World supplies
## transforms. Camera changes only cull chunks and change the LOD opacity.
const CONFIG := "res://data/scenarios/japan_1400/trees.json"
const PROFILE := "res://Assets/terrain/japan_canopy_profile.png"
const ORIGINAL := "res://Assets/terrain/japan_tree_crowns.png"
const SHADER = preload("res://map/japan_canopy.gdshader")
const CLASSIC = preload("res://map/tree_crown.gdshader")
var new_canopy := true
const NATURAL_MODES := ["Political", "Provinces", "Terrain", "Ownership (polygons)"]
var active := false
var view_zoom := 1.0
var mode := "Political"
var instance_count := 0
var mesh_builds := 0
var visible_instances := 0
var visible_chunks := 0
var tree_alpha := 0.0
var _chunks: Array[Dictionary] = []
var _candidates: Array[Dictionary] = []
var _region := Rect2i()
var _cell := 64.0
const RECORD_BYTES := 8 * 4
var _source: FileAccess
var _texture: Texture2D
var _shader: ShaderMaterial
var _quad: QuadMesh
var _offset := Vector2.ZERO
var _viewport := Vector2.ZERO
var _grid := Vector2i(4,4)
var _crown_scale := .85

const Clearance = preload("res://map/japan_terrain_clearance.gd")
var _clearance: Clearance

func set_canopy(enabled: bool) -> void:
	if new_canopy == enabled: return
	new_canopy = enabled
	if not active: return
	_texture = load(PROFILE if enabled else ORIGINAL)
	_shader.shader = SHADER if enabled else CLASSIC
	if enabled: preload("res://map/sakura.gd").bind_groves(_shader)
	_set_breeze()
	for chunk: Dictionary in _chunks:
		if chunk.node!=null: chunk.node.texture = _texture

func configure(data, clearance: Clearance = null, clearings: Dictionary = {}) -> void:
	_clearance = clearance
	active = false
	instance_count = 0
	mesh_builds = 0
	_chunks.clear()
	_candidates.clear()
	_region = Rect2i()
	_source = null
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	_texture = null
	if data == null or str(data.scenario.get("id", "")) != "japan_1400":
		_update_visibility()
		return
	if not FileAccess.file_exists(CONFIG): return
	var config: Variant = JSON.parse_string(FileAccess.get_file_as_string(CONFIG))
	if not config is Dictionary or int(config.get("schema",0)) != 1: return
	var file := FileAccess.open(str(config.get("instances","")),FileAccess.READ)
	if file == null: return
	instance_count = int(config.get("count",0))
	_crown_scale = clampf(float(config.get("crown_scale",1.)),.25,1.)
	if file.get_length() != instance_count * RECORD_BYTES:
		instance_count = 0
		return
	_source = file
	var path := PROFILE if new_canopy else str(config.get("atlas",ORIGINAL))
	_texture = load(path) as Texture2D if ResourceLoader.exists(path) else null
	if _texture == null:
		var image := Image.load_from_file(ProjectSettings.globalize_path(path))
		if image == null or image.is_empty(): return
		image.generate_mipmaps()
		_texture = ImageTexture.create_from_image(image)
	_shader = ShaderMaterial.new()
	_shader.shader = SHADER if new_canopy else CLASSIC
	if new_canopy: preload("res://map/sakura.gd").bind_groves(_shader)
	_quad = QuadMesh.new()
	_quad.size = Vector2(2,2)
	_cell = maxf(1.0, float(config.get("chunk_size",64)))
	for entry: Dictionary in config.get("chunks",[]):
		var rect: Array = entry.get("rect",[])
		if rect.size() != 4: continue
		var start := int(entry.offset)
		var count := int(entry.count)
		if start < 0 or count <= 0 or start > instance_count - count: continue
		_chunks.append({"rect":Rect2(rect[0],rect[1],rect[2],rect[3]).grow(.6),
			"offset":start,"count":count,"node":null})
	for region: Dictionary in data.modules:
		var canopy: Dictionary = region.get("canopy",{})
		if canopy.is_empty(): continue
		var source := FileAccess.open(str(canopy.path),FileAccess.READ)
		var total := int(canopy.count)
		var permanent: Array = region.get("scenery",{}).get("town_clearings",[])
		if source == null or source.get_length() != total * RECORD_BYTES:
			push_error("Missing or incomplete region canopy in " + str(region.id))
			continue
		for entry: Dictionary in canopy.chunks:
			var b: Array = entry.rect
			var count := int(entry.count)
			var start := int(entry.offset)
			if b.size()!=4 or count<=0 or start<0 or start>total-count: continue
			var chunk := {"rect":Rect2(b[0],b[1],b[2],b[3]).grow(.6),
				"offset":start,"count":count,"node":null,"stream":source,"group":str(region.id)+":trees"}
			for key in ["town_gaps","gaps"]:
				var skip: Array = permanent if key == "town_gaps" else clearings.get(region.id,[])
				for tree in skip:
					var local := int(tree) - start
					if local >= 0 and local < count:
						if not chunk.has(key): chunk[key] = []
						chunk[key].append(local)
			_chunks.append(chunk)
			instance_count += count
	active = instance_count > 0
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_update_visibility()

func set_camera(zoom_value: float, camera_offset: Vector2, viewport_size: Vector2 = Vector2.ZERO) -> void:
	view_zoom = maxf(.001,zoom_value)
	_offset = camera_offset
	_viewport = viewport_size if viewport_size != Vector2.ZERO else get_viewport_rect().size
	_update_visibility()

func set_view_zoom(value: float) -> void:
	view_zoom = maxf(.001,value)
	_update_visibility()

func set_map_mode(value: String) -> void:
	mode = value
	_update_visibility()

func _set_breeze() -> void:
	if not new_canopy or _shader == null: return
	const Detail = preload("res://map/japan_closeup.gd")
	var animate := Detail.enabled and mode in ["Political","Terrain","Provinces"]
	var detail_zoom := Detail.visual_zoom(view_zoom) if animate else 0.
	_shader.set_shader_parameter("camera_view",Vector4(_offset.x,_offset.y,view_zoom,detail_zoom))

func _update_visibility() -> void:
	tree_alpha = smoothstep(5.5,8.,preload("res://map/japan_closeup.gd").visual_zoom(view_zoom))
	visible = active and mode in NATURAL_MODES and tree_alpha > .001
	visible_chunks = 0
	visible_instances = 0
	if not visible: return
	_set_breeze()
	modulate = Color(1,1,1,tree_alpha * (.90 if mode == "Terrain" else .78))
	var viewport_size := _viewport if _viewport != Vector2.ZERO else get_viewport_rect().size
	var bounds := Rect2(-_offset/view_zoom,viewport_size/view_zoom).grow(1.)
	# Keep exact viewport culling, but only reconsider distant forests when
	# a camera edge crosses a tile, not for each pixel of a WASD pan.
	var first := Vector2i((bounds.position / _cell).floor())
	var last := Vector2i((bounds.end / _cell).ceil())
	var region := Rect2i(first,last-first)
	if region != _region or not region.has_area():
		_region = region
		_candidates.clear()
		var broad := Rect2(Vector2(first)*_cell,Vector2(region.size)*_cell).grow(.01)
		for chunk: Dictionary in _chunks:
			if broad.intersects(chunk.rect):
				_candidates.append(chunk)
			elif chunk.node != null and chunk.node.visible:
				chunk.node.hide()
	for chunk: Dictionary in _candidates:
		var showing: bool = bounds.intersects(chunk.rect)
		var node: MultiMeshInstance2D = chunk.node
		if showing and node != null and chunk.has("gaps") and chunk.detailed != preload("res://map/japan_closeup.gd").enabled:
			# Restore the original crowns when the player switches to classic terrain.
			node.queue_free()
			node = null
		if showing and node == null:
			node = _build_chunk(chunk)
			chunk.node = node
		if node != null and node.visible != showing: node.visible = showing
		if showing and node != null:
			visible_chunks += 1
			visible_instances += int(chunk.count)

func _build_chunk(chunk: Dictionary) -> MultiMeshInstance2D:
	# Consume just this chunk. The MultiMesh and sparse clearance bindings
	# retain everything needed after upload, including its original offsets.
	var count := int(chunk.count)
	var stream: FileAccess = chunk.get("stream",_source)
	stream.seek(int(chunk.offset) * RECORD_BYTES)
	var records := stream.get_buffer(count * RECORD_BYTES).to_float32_array()
	if records.size() != count * 8: return null
	var buffer := PackedFloat32Array()
	buffer.resize(count*16)
	# Only the original woodland survey has a spare margin around the crown.
	# The detailed shader may use it, but never expand past the reserved disk.
	# A negative margin selects the original island style. Zero is reserved for
	# the mainland riverside copses, which use the new light at their true size.
	var margin := -1. if chunk.has("stream") else minf(.17,1./_crown_scale-1.)
	for i in count:
		var source := i*8
		var target := i*16
		var radius := records[source+2]*_crown_scale
		var angle := records[source+3]
		var axis := Vector2.from_angle(angle)
		var ca := axis.x * radius
		var sa := axis.y * radius
		# MultiMesh 2D transform is two padded vec4 rows, then color/custom.
		buffer[target]=ca; buffer[target+1]=-sa; buffer[target+2]=0.; buffer[target+3]=records[source]
		buffer[target+4]=sa; buffer[target+5]=ca; buffer[target+6]=0.; buffer[target+7]=records[source+1]
		buffer[target+8]=records[source+5]; buffer[target+9]=records[source+6]; buffer[target+10]=records[source+7]; buffer[target+11]=1.
		buffer[target+12] = records[source+4]
		buffer[target+13] = axis.x
		buffer[target+14] = axis.y
		buffer[target+15] = margin
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.use_colors = true
	batch.use_custom_data = true
	batch.mesh = _quad
	batch.instance_count = count
	if chunk.has("town_gaps"):
		for local: int in chunk.town_gaps: buffer[local*16+11] = 0.
	if chunk.has("gaps"):
		chunk.detailed = preload("res://map/japan_closeup.gd").enabled
		if chunk.detailed:
			for local: int in chunk.gaps: buffer[local*16+11] = 0.
	if not chunk.has("stream"): Clearance.fit_shore("trees",int(chunk.offset),buffer)
	batch.buffer = buffer
	if _clearance!=null: _clearance.bind_batch(chunk.get("group","trees"),int(chunk.offset),batch,buffer)
	var node := MultiMeshInstance2D.new()
	node.texture = _texture
	node.material = _shader
	node.multimesh = batch
	add_child(node)
	mesh_builds += 1
	return node

func get_debug_stats() -> Dictionary:
	var uploaded_instances := 0
	for chunk: Dictionary in _chunks:
		if chunk.node != null: uploaded_instances += int(chunk.count)
	return {"active":active,"total_instances":instance_count,"chunks":_chunks.size(),
		"visible_chunks":visible_chunks,"visible_instances":visible_instances,
		"mesh_builds":mesh_builds,"tree_alpha":tree_alpha,"record_bytes":0,"source_bytes":instance_count*RECORD_BYTES,
		"uploaded_instance_bytes":uploaded_instances*64,"atlas_rgba_mip_bytes":1398100 if _texture != null else 0,
		"per_tree_nodes":0,"view_zoom":view_zoom,"crown_scale":_crown_scale}
