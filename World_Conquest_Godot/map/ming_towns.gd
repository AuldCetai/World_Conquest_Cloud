extends Node2D
## The roads and surveyed towns share one index. Each visible cell contributes
## a single road mesh and a small stack of atlas quads, no per-building nodes.
const REGION := "res://data/regions/ming/"
const MODES := ["Political","Terrain","Provinces","Ownership (polygons)"]
const RECORD_SIZE := 24
const Roads = preload("res://map/ming_road_interaction.gd")
var _roads := Roads.new()
var _trails := preload("res://map/ming_paths.gd").new()
var _lanes := {}
var _near := false

var _source: FileAccess
var _tiles := {}
var _shown := {}
var _window := Rect2i()
var _cell := 0
var _margin := 0
var _atlas: Texture2D
var _side := 0
var _cols := 0
var mesh_builds := 0
var _epoch := -1

func configure(data) -> void:
	_roads = Roads.new()
	_roads.data = data
	_epoch = -1
	name = "MingTowns"
	hide()
	_tiles.clear()
	_lanes.clear()
	_near = false
	_shown.clear()
	_source = null
	_atlas = null
	_window = Rect2i()
	mesh_builds = 0
	queue_redraw()
	if data == null or not data.modules.any(func(region: Dictionary): return region.id == "ming"):
		return
	var f := FileAccess.open(REGION+"roads.bin",FileAccess.READ)
	if not f or f.get_buffer(8).get_string_from_ascii()!="MINGR001":
		push_error("Missing or invalid Ming town survey")
		return
	_cell = f.get_32()
	_margin = f.get_32()
	var count := f.get_32()
	var offset := 20 + count*RECORD_SIZE
	if _cell<1 or offset>f.get_length():
		push_error("Invalid Ming road index")
		return
	var rows := f.get_buffer(count*RECORD_SIZE).to_int32_array()
	for i in range(0,rows.size(),6):
		var key := Vector2i(rows[i],rows[i+1])
		_tiles[key] = [offset,rows[i+2],rows[i+3],rows[i+4],rows[i+5]]
		offset += rows[i+5]
	if offset!=f.get_length():
		push_error("Incomplete Ming town survey")
		_tiles.clear()
		return
	_source = f
	_trails.configure()
	var ink := ShaderMaterial.new()
	ink.shader = preload("res://map/ming_towns.gdshader")
	ink.set_shader_parameter("flecks",load("res://Assets/terrain/sea_sky_noise.png"))
	material = ink
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func set_camera(zoom: float, shift: Vector2, viewport_size: Vector2, mode: String) -> void:
	if _source==null: return
	if zoom<=1.3 or mode not in MODES:
		hide()
		return
	modulate.a = smoothstep(1.3,3.8,zoom)
	var view := Rect2(-shift/zoom,viewport_size/zoom).grow(_margin)
	var lo := Vector2i((view.position/_cell).floor())
	var last := Vector2i((view.end/_cell).ceil())
	var area := Rect2i(lo,last-lo)
	var nearby := zoom>(4.25 if _near else 5.0)
	if area==_window and _near==nearby:
		visible = not _shown.is_empty()
		return
	_window = area
	_near = nearby
	var next := {}
	var next_lanes := {}
	for y in range(lo.y,last.y):
		for x in range(lo.x,last.x):
			var key := Vector2i(x,y)
			if nearby:
				next_lanes[key] = _lanes[key] if _lanes.has(key) else _trails.read_cell(key)
			if not _tiles.has(key): continue
			if _shown.has(key):
				next[key] = _shown[key]
			else:
				var batch := _read_cell(_tiles[key], _missing(key))
				if not batch.is_empty(): next[key] = batch
	_shown = next
	_lanes = next_lanes
	if not next.is_empty() and _atlas==null: _read_atlas()
	visible = not next.is_empty()
	queue_redraw()

func _read_atlas() -> void:
	var book := FileAccess.open(REGION+"towns.bin",FileAccess.READ)
	if book==null or book.get_length()<8:
		push_error("Missing Ming town art")
		return
	_cols = book.get_32()
	_side = book.get_32()
	var n := _cols*_side
	var image := Image.create_from_data(n,n,true,Image.FORMAT_RGBA8,book.get_buffer(book.get_length()-8))
	_atlas = ImageTexture.create_from_image(image)

# The dry roads are streamed with their planks, piers and deck. Cull
# complete face intervals so the picker sees the exact same network.
func _missing(key: Vector2i) -> PackedInt32Array:
	var skipped := PackedInt32Array()
	var bands: Array = _roads.data.road_chart.ming.get("%d,%d"%[key.x,key.y],[])
	for i in bands.size():
		var strip: Array = bands[i]
		if _roads.data.road_settled(strip[1]) and _roads.data.road_settled(strip[2]): continue
		skipped.append(int(strip[0]))
		skipped.append(int(bands[i+1][0]) if i+1 < bands.size() else int(_tiles[key][2]))
	return skipped

func _read_cell(row: Array, skipped: PackedInt32Array) -> Array:
	var v := int(row[1])
	var k := int(row[2])
	var n := int(row[3])
	var size := v*24 + k*4 + n*20
	if v<0 or k<0 or n<0 or size<1 or size>4194304: return []
	_source.seek(int(row[0]))
	var raw := _source.get_buffer(int(row[4])).decompress(size,FileAccess.COMPRESSION_DEFLATE)
	if raw.size()!=size:
		push_error("Incomplete Ming town batch")
		return []
	var mesh: ArrayMesh
	var lines := Roads.Lines.new()
	if v>0:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = raw.slice(0,v*8).to_vector2_array()
		arrays[Mesh.ARRAY_COLOR] = raw.slice(v*8,v*24).to_color_array()
		arrays[Mesh.ARRAY_INDEX] = raw.slice(v*24,v*24+k*4).to_int32_array()
		if not skipped.is_empty():
			var faces: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var kept := PackedInt32Array()
			var end := 0
			for i in range(0,skipped.size(),2):
				kept.append_array(faces.slice(end,skipped[i]))
				end = skipped[i+1]
			kept.append_array(faces.slice(end))
			if kept.is_empty(): return [null,raw.slice(v*24+k*4).to_float32_array(),lines,skipped]
			arrays[Mesh.ARRAY_INDEX] = kept
		lines.vertices = arrays[Mesh.ARRAY_VERTEX]
		lines.indices = arrays[Mesh.ARRAY_INDEX]
		mesh = ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		mesh_builds+=1
	return [mesh,raw.slice(v*24+k*4).to_float32_array(),lines,skipped]

func apply_road_snapshot(state: Dictionary, sight: bool) -> void:
	if _roads.apply_snapshot(state,sight): queue_redraw()
	if _epoch == _roads.data.road_epoch: return
	_epoch = _roads.data.road_epoch
	for key: Vector2i in _shown:
		var skipped := _missing(key)
		if _shown[key][3] != skipped:
			_shown[key] = _read_cell(_tiles[key],skipped)
			queue_redraw()

func paved(id: String) -> bool:
	return _roads.paved(id)

func upgrade_level(id: String) -> int:
	return _roads.upgrade_level(id)

func road_at(point: Vector2,tolerance: float) -> String:
	if not is_visible_in_tree() or tolerance<0.: return ""
	return _roads.pick(point,tolerance,_shown,_cell,_margin)

func _draw() -> void:
	for lane in _lanes.values():
		if lane!=null: draw_mesh(lane,null)
	for batch: Array in _shown.values():
		if batch[0]!=null: draw_mesh(batch[0],null)
	_roads.draw(self,_shown,_cell,_margin)
	if _atlas==null: return
	for batch: Array in _shown.values():
		var sites: PackedFloat32Array = batch[1]
		for i in range(0,sites.size(),5):
			var r := Vector2.ONE*sites[i+2]
			var slot := int(sites[i+4])
			var origin := Vector2(slot%_cols,floorf(float(slot)/_cols))*_side
			draw_set_transform(Vector2(sites[i],sites[i+1]),sites[i+3])
			draw_texture_rect_region(_atlas,Rect2(-r,2.*r),Rect2(origin,Vector2.ONE*_side))
	draw_set_transform(Vector2.ZERO)
