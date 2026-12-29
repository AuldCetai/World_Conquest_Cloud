extends Node2D
## A low-pass survey for the whole realm, streamed detail for just the camera.
## Place after Background and before PoliticalFills, in original world units.
const Detail = preload("res://map/japan_closeup.gd")
const REGION := "res://data/regions/ming/"
const ATLAS := 512
const CELL := 128
const ATLAS_PAD := 8
const DETAIL_PAD := 4
const MAX_DETAIL_TEXELS := 7 * 1024 * 1024
const BUDGET_US := 1550
const LAND_MODES := ["Political", "Provinces", "Terrain", "Ownership (polygons)"]

var _ink: ShaderMaterial
var _wave_motion := true
var _files := {}
var _clearances: FileAccess
var _offsets := {}
var _sheets := {}
var _tiles := {}
var _atlas := {}
var _fine := {}
var _requested := {}
var _waiting: Array[Vector2i] = []
var _window := Rect2i()
var _view_style := Vector3.ZERO
var _near := false
var _extent := Rect2()
var resident_texels := 0
var uploads := 0

func configure(data) -> void:
	name = "MingRelief"
	set_process(false)
	hide()
	_files.clear()
	_offsets.clear()
	_clearances = null
	_sheets.clear()
	_tiles.clear()
	_atlas.clear()
	_fine.clear()
	_requested.clear()
	_waiting.clear()
	resident_texels = 0
	uploads = 0
	_near = false
	_window = Rect2i()
	_view_style = Vector3.ZERO
	_extent = Rect2()
	_ink = null
	material = null
	queue_redraw()
	if data == null or not data.modules.any(func(region: Dictionary): return region.id == "ming"):
		return
	var index = JSON.parse_string(FileAccess.get_file_as_string(REGION + "terrain_index.json"))
	if not index is Dictionary or index.get("schema") != 1 or index.get("cell") != CELL or index.get("sheet") != ATLAS:
		push_error("Missing or invalid Ming relief index")
		return
	for rate: int in [0,2,4]:
		var path: String = REGION + {0:"overview.bin", 2:"terrain.bin", 4:"littoral.bin"}[rate]
		var file := FileAccess.open(path, FileAccess.READ)
		if file == null:
			push_error("Missing Ming relief survey " + path)
			return
		_files[rate] = file
	for row: Array in index.overview:
		_sheets[Vector2i(row[0], row[1])] = row
	_clearances = FileAccess.open(REGION+"clearings.bin",FileAccess.READ)
	if _clearances==null or _clearances.get_buffer(8).get_string_from_ascii()!="MINGC001" or _clearances.get_32()!=index.detail.size():
		push_error("Missing or invalid Ming clearance survey")
		return
	var cursor := 12+4*int(index.detail.size())
	for row: Array in index.detail:
		var origin := Vector2i(row[0], row[1])
		_tiles[origin] = row
		var length := _clearances.get_32()
		_offsets[origin] = Vector2i(cursor,length)
		cursor += length
		var cell := Rect2(Vector2(origin), Vector2.ONE * CELL)
		_extent = cell if not _extent.has_area() else _extent.merge(cell)
	if cursor!=_clearances.get_length():
		push_error("Incomplete Ming clearance survey")
		return
	_ink = ShaderMaterial.new()
	_ink.shader = preload("res://map/ming_relief.gdshader")
	_ink.set_shader_parameter("pattern", load("res://Assets/terrain/sea_sky_noise.png"))
	_ink.set_shader_parameter("groves", load("res://Assets/terrain/forest_topdown_tile.png"))
	_ink.set_shader_parameter("cropland", load("res://Assets/terrain/fields_topdown_tile.png"))
	_ink.set_shader_parameter("crowns", load("res://Assets/terrain/japan_tree_crowns.png"))
	_ink.set_shader_parameter("boughs", _brush("canopy.bin"))
	_ink.set_shader_parameter("erosion", _brush("erosion.bin"))
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	material = _ink

func _brush(file: String) -> Texture2D:
	var raw := FileAccess.get_file_as_bytes(REGION+file)
	if raw.size()!=1398100:
		push_error("Missing or incomplete Ming brush " + file)
		return null
	return ImageTexture.create_from_image(Image.create_from_data(512,512,true,Image.FORMAT_RGBA8,raw))

func set_camera(zoom: float, offset: Vector2, viewport_size: Vector2, mode: String) -> void:
	if _ink == null or zoom <= 0.0: return
	var view := Rect2(-offset / zoom, viewport_size / zoom)
	var active := view.intersects(_extent)
	if not active:
		if visible:
			hide()
			set_process(false)
			_window = Rect2i()
			_waiting.clear()
			_requested.clear()
			_fine.clear()
			resident_texels = 0
			queue_redraw()
		return
	var detailed := Detail.enabled and mode in LAND_MODES
	var style := Vector3(zoom, Detail.visual_zoom(zoom), float(detailed))
	if style != _view_style:
		_view_style = style
		_ink.set_shader_parameter("view_zoom", style.y)
		_ink.set_shader_parameter("camera_zoom", zoom)
		_ink.set_shader_parameter("detailed", detailed)
	var close := Detail.enabled and zoom >= (1.42 if _near else 1.65)
	var area := view.grow(2.0).intersection(_extent)
	var stride := CELL if close else ATLAS
	var start := Vector2i((area.position / stride).floor())
	var end := Vector2i((area.end / stride).ceil())
	var next := Rect2i(start, end - start)
	if visible and _window == next and close == _near: return
	show()
	_near = close
	_window = next
	_requested.clear()
	_waiting.clear()
	for y in range(start.y, end.y):
		for x in range(start.x, end.x):
			var key := Vector2i(x, y) * stride
			if _near and not _tiles.has(key): continue
			var sheet := Vector2i((Vector2(key) / ATLAS).floor()) * ATLAS
			if not _sheets.has(sheet): continue
			if not _atlas.has(sheet): _read_sheet(sheet)
			_requested[key] = sheet
			if not _near: continue
			if _fine.has(key):
				# Refresh insertion order so eviction prefers the oldest camera cells.
				var tex: Texture2D = _fine[key]
				_fine.erase(key)
				_fine[key] = tex
			else:
				_waiting.append(key)
	if _waiting.size() > 1:
		var focus := area.get_center() - Vector2.ONE * (CELL / 2.0)
		_waiting.sort_custom(func(a: Vector2i,b: Vector2i):
			return Vector2(a).distance_squared_to(focus) > Vector2(b).distance_squared_to(focus))
	set_process(not _waiting.is_empty())
	queue_redraw()

func _read_sheet(key: Vector2i) -> void:
	var row: Array = _sheets[key]
	var source: FileAccess = _files[0]
	source.seek(int(row[2]))
	const SIDE := ATLAS / 2 + ATLAS_PAD * 2
	var raw := source.get_buffer(int(row[3]))
	if raw.size() != int(row[3]) or raw.size() < SIDE * SIDE * 4:
		push_error("Incomplete Ming atlas sheet")
		return
	var image := Image.create_from_data(SIDE, SIDE, true, Image.FORMAT_RGBA8, raw)
	_atlas[key] = ImageTexture.create_from_image(image)

func _process(_delta: float) -> void:
	var until := Time.get_ticks_usec() + BUDGET_US
	while not _waiting.is_empty():
		var key: Vector2i = _waiting.pop_back()
		_load_detail(key)
		if Time.get_ticks_usec() >= until: break
	if _waiting.is_empty(): set_process(false)
	queue_redraw()

func _load_detail(key: Vector2i) -> void:
	var row: Array = _tiles[key]
	var rate := int(row[4])
	var side := CELL * rate + DETAIL_PAD * 2
	var mask_side := 2*CELL + (4 if rate==4 else 8)
	# Count the two-channel distance texture against the same total byte budget.
	var needed := side * side + mask_side*mask_side/2
	if resident_texels + needed > MAX_DETAIL_TEXELS:
		for old: Vector2i in _fine.keys():
			if _requested.has(old): continue
			var tex: CanvasTexture = _fine[old]
			var mask := tex.specular_texture
			resident_texels -= tex.get_width() * tex.get_height()+mask.get_width()*mask.get_height()/2
			_fine.erase(old)
			if resident_texels + needed <= MAX_DETAIL_TEXELS: break
		# Very large displays can fall back to the exact same low-pass chart.
		if resident_texels + needed > MAX_DETAIL_TEXELS: return
	var source: FileAccess = _files[rate]
	source.seek(int(row[2]))
	var image := Image.new()
	if image.load_webp_from_buffer(source.get_buffer(int(row[3]))) != OK or image.get_size() != Vector2i(side, side):
		push_error("Incomplete Ming relief tile " + str(key))
		return
	if rate == 4: image.generate_mipmaps()
	var range_bytes: Vector2i = _offsets[key]
	_clearances.seek(range_bytes.x)
	var bytes := _clearances.get_buffer(range_bytes.y).decompress(mask_side*mask_side*2,FileAccess.COMPRESSION_DEFLATE)
	if bytes.size()!=mask_side*mask_side*2:
		push_error("Incomplete Ming land use tile "+str(key))
		return
	# The unshaded material uses the spare canvas texture slot to keep
	# vegetation and terrain on the same lattice without extra draw calls.
	var tile := CanvasTexture.new()
	tile.diffuse_texture = ImageTexture.create_from_image(image)
	tile.specular_texture = ImageTexture.create_from_image(Image.create_from_data(mask_side,mask_side,false,Image.FORMAT_RG8,bytes))
	_fine[key] = tile
	resident_texels += needed
	uploads += 1

func _draw() -> void:
	var stride := CELL if _near else ATLAS
	for key: Vector2i in _requested:
		var sheet: Vector2i = _requested[key]
		var target := Rect2(Vector2(key), Vector2.ONE * stride)
		if _near and _fine.has(key):
			var tex: Texture2D = _fine[key]
			var source := Rect2(Vector2.ONE * DETAIL_PAD, tex.get_size() - Vector2.ONE * (2 * DETAIL_PAD))
			draw_texture_rect_region(tex, target, source, Color.WHITE, false, false)
		elif _atlas.has(sheet):
			var origin := Vector2.ONE * ATLAS_PAD + Vector2(key - sheet) * 0.5
			draw_texture_rect_region(_atlas[sheet], target, Rect2(origin, Vector2.ONE * stride * 0.5), Color.WHITE, false, false)

func set_motion_enabled(enabled: bool) -> void:
	if _wave_motion == enabled or _ink == null: return
	_wave_motion = enabled
	_ink.set_shader_parameter("wave_motion", enabled)
