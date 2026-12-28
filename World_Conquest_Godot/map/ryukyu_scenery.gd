extends Node2D
var motion_enabled := true
## Static, independently culled batches for the island chain. No simulation or input.
const DETAIL = preload("res://map/japan_closeup.gd")
const FOLDER := "res://data/regions/ryukyu/"
const LEAVES = preload("res://map/ryukyu_flora.gdshader")
const SILK = preload("res://map/ryukyu_silk.gdshader")
const TURTLE = preload("res://map/ryukyu_turtle.gdshader")
const MODES := ["Political", "Provinces", "Terrain", "Ownership (polygons)"]

var _layout: Dictionary
var _extent := Rect2()
var _built := false
var _wildlife := Node2D.new()
var clearance: RefCounted

func setup(data) -> Array:
	name = "IslandLandmarks"
	add_child(_wildlife)
	hide()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for region: Dictionary in data.modules:
		if region.id == "ryukyu": _layout = region.scenery
	for key: String in _layout.get("plants",{}):
		var center: Vector2 = data.centers[key]
		_extent = Rect2(center,Vector2.ONE) if not _extent.has_area() else _extent.expand(center)
	_extent = _extent.grow(85.)
	return _layout.get("omit",[])

func set_camera(z: float, shift: Vector2, viewport: Vector2, mode: String) -> void:
	visible = DETAIL.enabled and z > 2.5 and mode in MODES and _extent.intersects(Rect2(-shift/z,viewport/z))
	if not visible: return
	if not _built:
		_build()
	modulate.a = smoothstep(2.5,5.75,z)
	_wildlife.visible = motion_enabled and z > 7.
	_wildlife.modulate.a = smoothstep(7.,13.,z)

func _texture(file: String) -> Texture2D:
	# The region travels as raw data, including on a fresh launcher install.
	var img := Image.new()
	if img.load_png_from_buffer(FileAccess.get_file_as_bytes("res://Assets/terrain/ryukyu_sources/"+file)) != OK:
		push_error("Cannot load island scenery " + file)
		return null
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

func _build() -> void:
	_built = true
	var flora := _texture("flora.png")
	var stone := _texture("gusuku.png")
	if flora == null or stone == null: return
	var leaves := ShaderMaterial.new()
	leaves.shader = LEAVES
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	var lagoon := ShaderMaterial.new()
	lagoon.shader = TURTLE
	for i in _layout.turtles.size():
		var route: Array = _layout.turtles[i]
		# Include the whole swim circuit in the engine's visibility test.
		var swimmer := MultiMesh.new()
		swimmer.transform_format = MultiMesh.TRANSFORM_2D
		swimmer.mesh = quad
		swimmer.use_custom_data = true
		swimmer.instance_count = 1
		swimmer.set_instance_transform_2d(0,Transform2D.IDENTITY)
		swimmer.set_instance_custom_data(0,Color(route[2],i,0.,0.))
		swimmer.custom_aabb = AABB(Vector3(-5,-5,-1),Vector3(10,10,2))
		var animal := MultiMeshInstance2D.new()
		animal.position = Vector2(route[0],route[1])
		animal.multimesh = swimmer
		animal.material = lagoon
		_wildlife.add_child(animal)
	for id: String in _layout.plants:
		var records: Array = _layout.plants[id]
		if records.is_empty(): continue
		var crowns := MultiMesh.new()
		crowns.transform_format = MultiMesh.TRANSFORM_2D
		crowns.mesh = quad
		crowns.use_custom_data = true
		crowns.instance_count = records.size()
		for i in records.size():
			var row: Array = records[i]
			var point := Vector2(row[0],row[1])
			var angle := float(row[3])
			crowns.set_instance_transform_2d(i, Transform2D(angle,Vector2.ONE*float(row[2]),0.,point))
			crowns.set_instance_custom_data(i,Color(float(row[4]),point.dot(Vector2(.32,.23)),angle,0.))
		if clearance!=null: clearance.bind_plants(id,crowns,records)
		var batch := MultiMeshInstance2D.new()
		batch.name = id
		batch.multimesh = crowns
		batch.texture = flora
		batch.material = leaves
		add_child(batch)
	var silk := ShaderMaterial.new()
	silk.shader = SILK
	for i in _layout.sites.size():
		var site: Dictionary = _layout.sites[i]
		var path := PackedVector2Array()
		for pair: Array in site.path:
			path.append(Vector2(pair[0],pair[1]))
		for edge in [true,false]:
			var trail := Line2D.new()
			trail.points = path
			trail.width = .24 if edge else .135
			trail.default_color = Color("514731b3") if edge else Color("ad956f")
			trail.antialiased = true
			add_child(trail)
		var hall := Sprite2D.new()
		hall.name = site.name
		hall.position = Vector2(site.point[0],site.point[1])
		hall.rotation = site.angle
		hall.texture = stone
		hall.hframes = 2
		hall.vframes = 2
		hall.frame = i
		hall.scale = Vector2.ONE * float(site["size"]) / 320.
		add_child(hall)
		# Anchor each pole to the gate. The wind has one direction across the island.
		for side in [-1,1]:
			var flag := MeshInstance2D.new()
			flag.mesh = quad
			flag.position = hall.transform * Vector2(22*side,80)
			flag.rotation = -.31
			flag.scale = Vector2.ONE * float(site["size"]) * .135
			flag.self_modulate.r = .12*(i*2+(1 if side == 1 else 0))
			flag.material = silk
			add_child(flag)
	_layout = {}

func set_motion_enabled(enabled: bool) -> void:
	motion_enabled = enabled
	if is_instance_valid(_wildlife) and not enabled: _wildlife.hide()
