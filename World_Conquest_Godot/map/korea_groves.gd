extends Node2D
## Standalone near-view batches. Only open the Korean index on a scenario
## containing the peninsula. The atlas and stands stream on first approach.
const DETAIL = preload("res://map/japan_closeup.gd")
const FOLIAGE = preload("res://map/korea_groves_wind.gdshader")
const FILE := "res://data/regions/korea/groves.bin"
const MODES := ["Political","Terrain","Provinces","Ownership (polygons)"]
const STRIDE := 12 * 4

var _source: FileAccess
var _cell := 128
var _atlas_start := 0
var _atlas_size := 0
var _tiles := {}
var _view := Rect2i()
var _art: Texture2D
var _leaves: ShaderMaterial
var _quad: QuadMesh

func setup(data) -> void:
	name = "KoreanGroves"
	hide()
	for child in get_children():
		remove_child(child)
		child.queue_free()
	_source = null
	_art = null
	_tiles.clear()
	_view = Rect2i()
	if data == null: return
	for region: Dictionary in data.modules:
		if region.id!="korea": continue
		var file := FileAccess.open(FILE,FileAccess.READ)
		if not file or file.get_buffer(4).get_string_from_ascii()!="KRG1":
			push_error("Missing or incomplete Korean grove index")
			return
		_cell = file.get_32()
		var count := file.get_32()
		_atlas_size = file.get_32()
		_atlas_start = 16+count*16
		var offset := _atlas_start+_atlas_size
		if _cell<1 or offset>file.get_length() or _atlas_size<8: return
		var table := file.get_buffer(count*16).to_int32_array()
		for i in range(0,table.size(),4):
			var row := Vector2i(table[i+2],table[i+3])
			if row.x!=offset or row.y<=0: return
			_tiles[Vector2i(table[i],table[i+1])] = row
			offset += row.y*STRIDE
		if offset!=file.get_length():
			push_error("Incomplete Korean grove payload")
			return
		_source = file
		texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		_leaves = ShaderMaterial.new()
		_leaves.shader = FOLIAGE
		_quad = QuadMesh.new()
		_quad.size = Vector2.ONE
		break

func set_camera(z: float, shift: Vector2, viewport: Vector2, mode: String) -> void:
	visible = _source!=null and DETAIL.enabled and z>3.1 and mode in MODES
	if not visible: return
	modulate.a = smoothstep(3.1,6.1,z)
	if _tiles.is_empty(): return
	var bounds := Rect2(-shift/z,viewport/z).grow(2.)
	var low := Vector2i((bounds.position/_cell).floor())
	var high := Vector2i((bounds.end/_cell).ceil())
	var area := Rect2i(low,high-low)
	if area==_view: return
	_view = area
	for y in range(low.y,high.y):
		for x in range(low.x,high.x):
			var key := Vector2i(x,y)
			if not _tiles.has(key): continue
			_batch(_tiles[key])
			_tiles.erase(key)

func _batch(row: Vector2i) -> void:
	if _art==null:
		_source.seek(_atlas_start)
		var w := _source.get_32()
		var h := _source.get_32()
		var image := Image.create_from_data(w,h,true,Image.FORMAT_RGBA8,_source.get_buffer(_atlas_size-8))
		_art = ImageTexture.create_from_image(image)
	_source.seek(row.x)
	var crowns := MultiMesh.new()
	crowns.transform_format = MultiMesh.TRANSFORM_2D
	crowns.use_custom_data = true
	crowns.mesh = _quad
	crowns.instance_count = row.y
	crowns.buffer = _source.get_buffer(row.y*STRIDE).to_float32_array()
	var batch := MultiMeshInstance2D.new()
	batch.multimesh = crowns
	batch.material = _leaves
	batch.texture = _art
	add_child(batch)
