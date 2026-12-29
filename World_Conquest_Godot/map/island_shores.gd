extends Node2D
## Static world-space stands and strips. Keep only a small window of decoded
## MultiMeshes. In particular, traversing the entire Pacific cannot retain all
## shore buffers. Never scan vegetation or rebuild instances on a normal pan.
const Detail = preload("res://map/japan_closeup.gd")
const PACK := "res://data/regions/bluewater/island_shores.bin"
const NATURAL := ["Political","Terrain","Provinces","Ownership (polygons)"]
const CAPS := [64,128]
var _source: FileAccess
var _tiles := [{},{}]
var _resident := [{},{}]
var _windows := [Rect2i(),Rect2i()]
var _materials: Array[ShaderMaterial] = []
var _layers: Array[Node2D] = []
var _quad := QuadMesh.new()
var _scale := -1.0
var _moving := true
var _cell := 128
var decoded_pages := 0

func configure(veil: Node2D) -> void:
	name = "IslandStands"
	var file := FileAccess.open(PACK,FileAccess.READ)
	if file == null or file.get_buffer(4).get_string_from_ascii() != "PAL1": return
	_cell = file.get_32()
	var count := file.get_32()
	if _cell != 128 or count < 1 or count > 90000 or 44+count*24>file.get_length(): return
	file.seek(44)
	var items := file.get_buffer(24*count).to_int32_array()
	for i in range(0,items.size(),6):
		var pos := Vector2i(items[i],items[i+1])
		var layer := items[i+2]
		var item := Vector3i(44+24*count+items[i+3],items[i+4],items[i+5])
		if layer < 0 or layer > 1 or item.x < 44 or item.y < 1 or item.z <= 0 or item.z > 4194304: return
		if item.x+item.y>file.get_length() or item.z % (48 if layer == 0 else 96) != 0: return
		_tiles[layer][pos] = item
	_source = file
	_quad.size = Vector2(2,2)
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for i in 2:
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://map/island_crown.gdshader") if i == 0 else preload("res://map/island_surf.gdshader")
		if i == 1: mat.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
		_materials.append(mat)
		var layer := Node2D.new()
		layer.name = "Crowns" if i==0 else "Surf"
		if i == 0:
			add_child(layer)
		else:
			# Breakers lie below the exact land silhouette on both shores.
			veil.get_parent().add_child(layer)
			veil.get_parent().move_child(layer,veil.get_index())
		_layers.append(layer)

func _exit_tree() -> void:
	if _layers.size()>1 and is_instance_valid(_layers[1]): _layers[1].queue_free()

func set_camera(view: Rect2, zoom: float, mode: String, moving: bool) -> void:
	if _source == null: return
	if _scale != zoom or moving != _moving:
		for mat in _materials:
			mat.set_shader_parameter("motion",moving)
			mat.set_shader_parameter("zoom",zoom)
		_scale = zoom
		_moving = moving
	var detailed := Detail.enabled and mode in NATURAL
	for i in 2:
		var layer := _layers[i]
		var strength := smoothstep(3.1,6.35,zoom) if i == 0 else smoothstep(1.25,4.2,zoom)
		layer.visible = detailed and strength>0.001
		if not layer.visible: continue
		layer.modulate.a = strength
		var bounds := view.grow(3. if i == 0 else 48.)
		var low := Vector2i((bounds.position/_cell).floor())
		var high := Vector2i((bounds.end/_cell).ceil())
		var window := Rect2i(low,high-low)
		if _windows[i] == window: continue
		_windows[i] = window
		var nodes: Dictionary = _resident[i]
		for y in range(low.y,high.y):
			for x in range(low.x,high.x):
				var tile := Vector2i(x,y)
				if nodes.has(tile) or not _tiles[i].has(tile): continue
				var node := _open(i,_tiles[i][tile])
				if node == null: continue
				nodes[tile] = node
				_insert_tile(layer,node,tile)
		if nodes.size() > CAPS[i]:
			for tile: Vector2i in nodes.keys():
				if window.has_point(tile): continue
				nodes[tile].queue_free()
				nodes.erase(tile)
				if nodes.size() <= CAPS[i]: break

# A canopy or breaker may extend into the next tile. Always composite
# from north to south, including after eviction or a reverse approach.
func _insert_tile(layer: Node2D, node: Node2D, tile: Vector2i) -> void:
	var order := tile.y * 1024 + tile.x
	node.set_meta(&"tile_order",order)
	var lo := 0
	var hi := layer.get_child_count()
	while lo < hi:
		var mid := (lo+hi)>>1
		if int(layer.get_child(mid).get_meta(&"tile_order")) < order:
			lo = mid+1
		else:
			hi = mid
	layer.add_child(node)
	if lo != node.get_index(): layer.move_child(node,lo)

func _open(index: int, item: Vector3i) -> Node2D:
	_source.seek(item.x)
	var raw := _source.get_buffer(item.y).decompress(item.z,FileAccess.COMPRESSION_DEFLATE)
	if raw.size() != item.z: return null
	decoded_pages += 1
	if index == 0:
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_2D
		batch.use_custom_data = true
		batch.mesh = _quad
		batch.instance_count = item.z / 48
		batch.buffer = raw.to_float32_array()
		var crowns := MultiMeshInstance2D.new()
		crowns.multimesh = batch
		crowns.texture = preload("res://Assets/terrain/japan_canopy_profile.png")
		crowns.material = _materials[index]
		return crowns
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	const MapData := preload("res://map/map_data.gd")
	arrays[Mesh.ARRAY_VERTEX] = MapData.vector_pairs(raw,0,item.z/16)
	arrays[Mesh.ARRAY_TEX_UV] = MapData.vector_pairs(raw,item.z/2,item.z/16)
	var strip := ArrayMesh.new()
	strip.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	var node := MeshInstance2D.new()
	node.mesh = strip
	node.material = _materials[index]
	return node
