extends Node2D
## Static near-view relief below the political borders, water and buildings.
## Texture blocks are already in GPU format. Read only the visible grid.
const Closeup = preload("res://map/japan_closeup.gd")
const PATH := "res://data/scenarios/japan_1400/mountains.bin"
const UNITS := 16
const WIDTH := 400
const RECT := Rect2(8,8,384,384)
const MIP_BYTES := 213728 # DXT5 for 400 x 400 down to 1 x 1.
# The first two DXT5 levels have aligned dimensions (one byte per texel).
# All three tiers use the original mip tails, including their guard bands.
const TIER_WIDTH := [400, 200, 100]
const TIER_OFFSET := [0, 160000, 200000]
const TIER_REGION := [RECT, Rect2(4,4,192,192), Rect2(2,2,96,96)]
const KEEP := 96
var _tier := -1
var _japan := false
var _opened := false
var _file: FileAccess
var _index := {}
var _textures := {}
var _region := Rect2i()
var _visible_tiles: Array[Vector2i] = []
var _pending: Array[Vector2i] = []

func configure(data) -> void:
	_japan = data != null and data.scenario.get("id","") == "japan_1400"
	visible = false
	set_process(false)
	_file = null
	_opened = false
	_index.clear()
	_clear_tiles()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func _clear_tiles() -> void:
	_tier = -1
	_region = Rect2i()
	_textures.clear()
	_visible_tiles.clear()
	_pending.clear()
	queue_redraw()

func _open_index() -> void:
	_opened = true
	var file := FileAccess.open(PATH,FileAccess.READ)
	if file == null or file.get_buffer(4).get_string_from_ascii() != "JPM1": return
	var count := file.get_32()
	var end := file.get_length() - count * 8
	if count < 1 or count > 30000 or end < 8: return
	file.seek(end)
	var table := file.get_buffer(count * 8)
	var pos := 8
	var index := {}
	for i in range(0,table.size(),8):
		var tile := Vector2i(table.decode_u16(i),table.decode_u16(i+2))
		var length := table.decode_u32(i+4)
		if length < 1 or length > MIP_BYTES+1024 or pos+length > end or index.has(tile): return
		index[tile] = Vector2i(pos,length)
		pos += length
	if pos != end: return
	_file = file
	_index = index

func _read_tile(tile: Vector2i) -> Texture2D:
	var record: Vector2i = _index[tile]
	_file.seek(record.x)
	var bytes := _file.get_buffer(record.y).decompress(MIP_BYTES, FileAccess.COMPRESSION_ZSTD)
	if bytes.size() != MIP_BYTES: return null
	var width: int = TIER_WIDTH[_tier]
	if _tier > 0: bytes = bytes.slice(TIER_OFFSET[_tier])
	var art := Image.create_from_data(width, width, true, Image.FORMAT_DXT5, bytes)
	return ImageTexture.create_from_image(art)

func _tier_for(zoom: float) -> int:
	# Physical pixels per map unit are 24, 12 and 6. Switch up before
	# magnification and allow a little hysteresis on a reverse wheel turn.
	if zoom < 4.65 or (_tier == 2 and zoom < 5.4): return 2
	if zoom < 9.3 or (_tier > 0 and zoom < 10.8): return 1
	return 0

func set_camera(zoom: float, offset: Vector2, viewport: Vector2, mode: String) -> void:
	var detail_zoom := Closeup.visual_zoom(zoom)
	visible = _japan and Closeup.enabled and mode in ["Political","Terrain","Provinces"] and detail_zoom > 5.
	if not visible:
		set_process(false)
		# Keep warm tiles across zoom and map-mode changes, but release GPU
		# storage when the player explicitly switches close-up detail off.
		if not Closeup.enabled and _region != Rect2i():
			_clear_tiles()
		return
	modulate.a = smoothstep(5.,12.,detail_zoom)
	if not _opened: _open_index()
	if _file == null: return
	var a := Vector2i((-offset/(zoom*UNITS)).floor())
	var b := Vector2i(((viewport-offset)/(zoom*UNITS)).ceil())
	var box := Rect2i(a,b-a)
	var tier := _tier_for(zoom)
	if box == _region and tier == _tier:
		set_process(not _pending.is_empty())
		return
	_tier = tier
	_region = box
	_pending.clear()
	_visible_tiles.clear()
	for y in range(a.y,b.y):
		for x in range(a.x,b.x):
			var tile := Vector2i(x,y)
			if not _index.has(tile): continue
			_visible_tiles.append(tile)
			if not _textures.has(tile):
				_pending.append(tile)
				continue
			# Touch visible entries so the oldest off-screen ones expire first.
			var tex: Texture2D = _textures[tile]
			_textures.erase(tile)
			_textures[tile] = tex
			# Keep the old image on screen while a sharper one streams in.
			# A wider view can reuse any finer cached tile without new I/O.
			if tex.get_width() < TIER_WIDTH[_tier]: _pending.append(tile)
	# A large camera jump streams the centre first. A stationary map has no tick.
	if _pending.size() > 12:
		var middle := box.get_center()
		_pending.sort_custom(func(x: Vector2i,y: Vector2i): return x.distance_squared_to(middle) > y.distance_squared_to(middle))
	_upload()

func _process(_delta: float) -> void:
	_upload()

func _upload() -> void:
	for i in mini(_pending.size(),12):
		var tile: Vector2i = _pending.pop_back()
		var tex := _read_tile(tile)
		if tex != null: _textures[tile] = tex
	if _textures.size() > maxi(KEEP,_visible_tiles.size()):
		var keys := _textures.keys()
		for i in keys.size()-maxi(KEEP,_visible_tiles.size()): _textures.erase(keys[i])
	set_process(not _pending.is_empty())
	queue_redraw()

func _draw() -> void:
	for tile in _visible_tiles:
		var tex: Texture2D = _textures.get(tile)
		if tex != null:
			var source: Rect2 = TIER_REGION[TIER_WIDTH.find(tex.get_width())]
			draw_texture_rect_region(tex, Rect2(Vector2(tile*UNITS),Vector2.ONE*UNITS),source,Color.WHITE,false,false)
