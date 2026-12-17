extends MultiMeshInstance2D
## Decorative local traffic, independent of trade, orders and army visibility.
## Each row stores a short path along an existing road, in world coordinates.
const ROUTES := "res://data/scenarios/japan_1400/wagon_routes.bin"
const TRAVEL := preload("res://map/japan_carts.gdshader")
const Detail := preload("res://map/japan_closeup.gd")
var _data
var _routes_path := ""
var _extent := Vector2.ZERO
var _route_provinces: Array = []
var loads := 0

func configure(data, ambient: Dictionary = {}) -> void:
	_data = data
	_extent = data.map_size
	_routes_path = ROUTES if data.scenario.get("id","") == "japan_1400" else str(ambient.get("cart_routes",""))
	_route_provinces = ambient.get("cart_provinces",[])
	loads = 0
	visible = false
	multimesh = null
	material = null
	texture = null

func set_view(enabled: bool, zoom: float, _mode: String) -> void:
	var detail_zoom := Detail.visual_zoom(zoom)
	visible = enabled and Detail.enabled and detail_zoom > 10.0 and not _routes_path.is_empty()
	if not visible: return
	if multimesh == null: _load_paths()
	visible = multimesh != null
	modulate.a = smoothstep(10.,15.,detail_zoom) * .94

func refresh_sight() -> void:
	if multimesh == null: return
	for i in multimesh.instance_count:
		var shown := true
		if i < _route_provinces.size():
			for pid: String in _route_provinces[i]:
				shown = shown and int(_data.visibility.get(pid,0)) == 2
		multimesh.set_instance_custom_data(i,Color(1.,1.,1.,1. if shown else 0.))

func _load_paths() -> void:
	var file := FileAccess.open(_routes_path, FileAccess.READ)
	if file == null: return
	var columns := file.get_32()
	var rows := file.get_32()
	if columns != 96 or rows < 1 or rows > 4096 or file.get_length() != 8 + rows*columns*8: return
	var bytes := file.get_buffer(file.get_length()-8)
	var routes := Image.create_from_data(columns, rows, false, Image.FORMAT_RGF, bytes)
	var surface := ShaderMaterial.new()
	surface.shader = TRAVEL
	surface.set_shader_parameter("waypoints", ImageTexture.create_from_image(routes))
	material = surface
	# Keep the entire batch in one draw. Bounds include all points travelled.
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.use_custom_data = true
	batch.mesh = QuadMesh.new()
	batch.instance_count = rows
	batch.custom_aabb = AABB(Vector3(-2,-2,-1),Vector3(_extent.x+4.,_extent.y+4.,2))
	var origin := Transform2D.IDENTITY
	for i in rows: batch.set_instance_transform_2d(i, origin)
	texture = load("res://assets/terrain/japan_cart.svg")
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	multimesh = batch
	loads += 1
	refresh_sight()
