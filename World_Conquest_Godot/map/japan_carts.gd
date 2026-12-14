extends MultiMeshInstance2D
## Decorative local traffic, independent of trade, orders and army visibility.
## Each row stores a short path along an existing road, in world coordinates.
const ROUTES := "res://data/scenarios/japan_1400/wagon_routes.bin"
const TRAVEL := preload("res://map/japan_carts.gdshader")
const Detail := preload("res://map/japan_closeup.gd")
const NATURAL := ["Political", "Provinces", "Terrain"]

func configure(japan: bool) -> void:
	visible = false
	if not japan:
		multimesh = null
		material = null
		texture = null

func set_view(japan: bool, zoom: float, mode: String) -> void:
	var detail_zoom := Detail.visual_zoom(zoom)
	visible = japan and Detail.enabled and detail_zoom > 10.0 and mode in NATURAL
	if not visible: return
	if multimesh == null: _load_paths()
	modulate.a = smoothstep(10.,15.,detail_zoom) * .94

func _load_paths() -> void:
	var file := FileAccess.open(ROUTES, FileAccess.READ)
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
	batch.mesh = QuadMesh.new()
	batch.instance_count = rows
	batch.custom_aabb = AABB(Vector3(-2,-2,-1),Vector3(3004,2404,2))
	var origin := Transform2D.IDENTITY
	for i in rows: batch.set_instance_transform_2d(i, origin)
	texture = load("res://assets/terrain/japan_cart.svg")
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	multimesh = batch
