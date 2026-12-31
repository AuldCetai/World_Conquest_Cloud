extends MultiMeshInstance2D
## Decorative local traffic, independent of trade, orders and army visibility.
## Each row stores a short path along an existing road, in world coordinates.
const ROUTES := "res://data/scenarios/japan_1400/wagon_routes.bin"
const TRAVEL := preload("res://map/japan_carts.gdshader")
const Detail := preload("res://map/japan_closeup.gd")
const Caravans := preload("res://map/korea_caravan_art.gd")
var _data
var _routes_path := ""
var _bounds := Rect2()
var _route_provinces: Array = []
var _members := PackedColorArray()
var loads := 0

func configure(data, ambient: Dictionary = {}) -> void:
	_data = data
	_bounds = Rect2(Vector2.ZERO,data.map_size)
	_routes_path = ROUTES if data.scenario.get("id","") == "japan_1400" else str(ambient.get("cart_routes",""))
	_route_provinces = ambient.get("cart_provinces",[]).duplicate()
	if data.scenario.get("id","") == "japan_1400":
		_route_provinces = data.road_chart.carts.duplicate()
	_members.clear()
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
				if int(_data.visibility.get(pid,0)) != 2 or (_routes_path == ROUTES and not _data.road_settled(pid)):
					shown = false
					break
		var member := _members[i]
		member.a = 1. if shown else 0.
		_members[i] = member
		multimesh.set_instance_custom_data(i,member)

# Only called at first close zoom. An instance references a waypoint row, a
# sprite and its distance behind the lead traveller. Sharing path samples also
# lets the train bend round corners without stretching a single long sprite.
func _caravan(row: int, local: int, bytes: PackedByteArray) -> void:
	var offset := row * 96 * 8
	var first := Vector2(bytes.decode_float(offset), bytes.decode_float(offset+4))
	var second := Vector2(bytes.decode_float(offset+8), bytes.decode_float(offset+12))
	# All 96 stations in a row are sampled at a constant arc length.
	var length := maxf(first.distance_to(second)*95., .1)
	var ticket := (local*73 + 19) % 97
	var pair: Array = _route_provinces[row]
	if pair.is_empty(): return
	var source := str(pair[mini(1,pair.size()-1)] if fposmod(float(row)*.3127,1.) < .5 else pair[0])
	var good := str(_data.provinces.get(source,{}).get("resource",""))
	var cargo := ticket % 4
	match good:
		"food", "salt": cargo = 0
		"clay", "fruit": cargo = 1
		"wood", "livestock": cargo = 2
		"silk": cargo = 3
	var group: Array
	match ticket % 5:
		0, 1: group = [8, cargo] # drover and loaded ox cart
		2: group = [8, 4+cargo, 4+(cargo+1)%4] # pack train
		3: group = [6, 8+((ticket+1)%4), 8+cargo] # laden ox and handlers
		_: group = [8+cargo, 8+(cargo+2)%4, 8+(cargo+1)%4] # jige porters
	var previous := 0.
	var gap := 0.
	for j in group.size():
		var tile: int = group[j]
		var half := .89 if tile < 4 else (.62 if tile < 8 else .42)
		if j > 0: gap += previous + half + .12
		if gap > length * .1: break
		var member := Color(float(row), float(tile), gap / length, 1.)
		if j == 0:
			_members[row] = member
		else:
			_members.append(member)
			_route_provinces.append(pair)
		previous = half

func _load_paths() -> void:
	var file := FileAccess.open(_routes_path, FileAccess.READ)
	if file == null: return
	var columns := file.get_32()
	var rows := file.get_32()
	if columns != 96 or rows < 1 or rows > 4096 or file.get_length() != 8 + rows*columns*8: return
	var bytes := file.get_buffer(file.get_length()-8)
	var caravan_ranges: Array = []
	for region: Dictionary in _data.modules:
		if not region.has("land_traffic"): continue
		var traffic: Dictionary = region.land_traffic
		if traffic.has("roads_sha256") and FileAccess.get_sha256("res://data/regions/ming/roads.bin") != traffic.roads_sha256:
			push_error("Stale Ming road traffic. Run tools/rebuild_visual_scenery.py.")
			continue
		var extra: int = traffic.provinces.size()
		if rows + extra > 4096 or not traffic.path.begins_with("res://data/regions/") or traffic.path.contains(".."): continue
		if FileAccess.get_sha256(traffic.path) != traffic.sha256:
			push_error("Corrupt cart routes for " + str(region.id))
			continue
		var samples := FileAccess.get_file_as_bytes(traffic.path)
		if samples.size() != extra*columns*8: continue
		if region.get("id","") in ["korea", "ming"]:
			caravan_ranges.append([rows, extra])
		while _route_provinces.size() < rows: _route_provinces.append([])
		_route_provinces.append_array(traffic.provinces)
		bytes.append_array(samples)
		rows += extra
		_bounds = _data.world_rect
	var routes := Image.create_from_data(columns, rows, false, Image.FORMAT_RGF, bytes)
	var surface := ShaderMaterial.new()
	surface.shader = TRAVEL
	surface.set_shader_parameter("waypoints", ImageTexture.create_from_image(routes))
	_members.resize(rows)
	_members.fill(Color(0.,0.,0.,1.))
	if not caravan_ranges.is_empty():
		var atlas := Caravans.texture()
		if atlas != null:
			surface.set_shader_parameter("caravan",atlas)
			for span: Array in caravan_ranges:
				for j in int(span[1]): _caravan(int(span[0])+j, j, bytes)
	material = surface
	# Keep the entire batch in one draw. Bounds include all points travelled.
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_2D
	batch.use_custom_data = true
	batch.mesh = QuadMesh.new()
	batch.instance_count = _members.size()
	batch.custom_aabb = AABB(Vector3(_bounds.position.x-2,_bounds.position.y-2,-1),Vector3(_bounds.size.x+4.,_bounds.size.y+4.,2))
	var origin := Transform2D.IDENTITY
	for i in batch.instance_count: batch.set_instance_transform_2d(i, origin)
	texture = load("res://Assets/terrain/japan_cart.png")
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	multimesh = batch
	loads += 1
	refresh_sight()
