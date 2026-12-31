extends Node2D
var motion_enabled := true
## Merchant traffic under the campaign fog. All routes, courses and
## sailing times are baked offline. There is no per-frame CPU simulation.
const ART = preload("res://map/merchant_art.gd")
const DETAIL = preload("res://map/japan_closeup.gd")
const FLEET := "res://data/regions/korea/merchant_fleet.bin"
const LANES = preload("res://map/merchant_lanes.gdshader")
const SAILS = preload("res://map/merchant_fleet.gdshader")

var routes: Array = []
var seas: Array = []
var fleet: MultiMeshInstance2D
var ribbons: MeshInstance2D
var _status: Image
var _available: ImageTexture
var _last_ports: Dictionary = {}
var _last_lanes: Dictionary = {}
var _mode := ""
var _zoom := -1.
var open_routes := 0
var trading_routes := 0

func setup(data) -> void:
	name = "MerchantSeaways"
	hide()
	var chart_path := FLEET
	for pack: Dictionary in data.scenario.get("region_modules",[]):
		if pack.id == "frontier": chart_path = "res://data/regions/frontier/merchant_fleet.bin"
	var file := FileAccess.open(chart_path,FileAccess.READ)
	if not file or file.get_buffer(8).get_string_from_ascii()!="WCFLEET1":
		push_error("Missing or invalid merchant routes")
		return
	var count := file.get_32()
	if count<2 or count>100000: return
	var header: Dictionary = JSON.parse_string(file.get_buffer(count).get_string_from_utf8())
	for region: Dictionary in data.scenario.get("region_modules",[]):
		if header.regions.get(region.id)!=region.sha256: return
	var n := int(header.vertices)
	var ni := int(header.indices)
	var width := int(header.columns)
	var height: int = header.routes.size()*2
	var bytes := (8*n+ni+width*height*4)*4
	if n<=0 or ni<=0 or width<2 or height==0 or height>510 or header.seas.size()>4096 or bytes!=file.get_length()-file.get_position():
		push_error("Truncated shipping chart")
		return
	var raw := file.get_buffer(bytes)
	var hash_ctx := HashingContext.new()
	hash_ctx.start(HashingContext.HASH_SHA256)
	hash_ctx.update(raw)
	if hash_ctx.finish().hex_encode()!=header.sha256:
		push_error("Corrupt merchant tracks")
		return
	routes = header.routes
	seas = header.seas
	var status_width:=maxi(256,int(header.get("sea_divisor",255))+1)
	_status = Image.create(status_width,2,false,Image.FORMAT_R8)
	_status.fill(Color.BLACK)
	_available = ImageTexture.create_from_image(_status)
	var surface := ArrayMesh.new()
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	var xy := raw.slice(0,n*8).to_float32_array()
	var st := raw.slice(n*8,n*16).to_float32_array()
	var cl := raw.slice(n*16,n*32).to_float32_array()
	var vertices := PackedVector2Array()
	var texcoords := PackedVector2Array()
	var colors := PackedColorArray()
	vertices.resize(n)
	texcoords.resize(n)
	colors.resize(n)
	for i in n:
		vertices[i] = Vector2(xy[i*2],xy[i*2+1])
		texcoords[i] = Vector2(st[i*2],st[i*2+1])
		colors[i] = Color(cl[i*4],cl[i*4+1],cl[i*4+2],1.)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = texcoords
	arrays[Mesh.ARRAY_COLOR] = colors
	var start := n*32+ni*4
	arrays[Mesh.ARRAY_INDEX] = raw.slice(n*32,start).to_int32_array()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	ribbons = MeshInstance2D.new()
	ribbons.name = "Fairways"
	ribbons.mesh = surface
	var water := ShaderMaterial.new()
	water.shader = LANES
	water.set_shader_parameter("sea_divisor",float(header.get("sea_divisor",255)))
	water.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
	water.set_shader_parameter("available",_available)
	ribbons.material = water
	add_child(ribbons)
	var chart := Image.create_from_data(width,height,false,Image.FORMAT_RGBAF,raw.slice(start))
	var paint := ShaderMaterial.new()
	paint.shader = SAILS
	paint.set_shader_parameter("pattern",preload("res://Assets/terrain/sea_sky_noise.png"))
	paint.set_shader_parameter("tracks",ImageTexture.create_from_image(chart))
	paint.set_shader_parameter("available",_available)
	fleet = MultiMeshInstance2D.new()
	fleet.name = "MerchantShips"
	fleet.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	fleet.texture = ART.texture()
	fleet.material = paint
	fleet.multimesh = _convoys(surface.get_aabb().grow(25.))
	add_child(fleet)

func _convoys(bounds: AABB) -> MultiMesh:
	var sailings := PackedColorArray()
	for i in routes.size():
		var route: Dictionary = routes[i]
		var count := maxi(1,roundi(route.length/200.))
		for direction in 2:
			var row := i*2+direction
			var stagger := fposmod((row+1)*.618034,.82)+.09
			for boat in count:
				var pos := (boat+stagger+.08*sin(boat*5.+row))/count
				var kind := int(route.style)
				# Visiting hulls share the same lanes on inter-regional legs.
				if route.id=="hakata" and direction==1: kind = 0
				if route.id=="kume" and direction==1: kind = 2
				# Reserve alternating berths for laden carriers on longer runs.
				# The shader admits them only while merchants use this pair.
				if boat % 2 == 1 and not str(route.get("pair","")).is_empty(): kind += 4
				sailings.append(Color(row,pos,kind,route.laps[direction]))
	var ships := MultiMesh.new()
	ships.transform_format = MultiMesh.TRANSFORM_2D
	ships.use_custom_data = true
	ships.mesh = _rig()
	ships.instance_count = sailings.size()
	ships.custom_aabb = bounds
	for i in sailings.size():
		ships.set_instance_transform_2d(i,Transform2D.IDENTITY)
		ships.set_instance_custom_data(i,sailings[i])
	return ships

func _rig() -> ArrayMesh:
	# Sails and hull sample tightly cropped rectangles from the atlas.
	# The wake follows the last bend. The final six strips carry a silk streamer.
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var triangles := PackedInt32Array()
	for part in 9:
		var steps := 8 if part==0 else (6 if part==8 else 1)
		var cut := .0 if part==0 or part==8 else (.065 if part==1 else .32)
		var first := v.size()
		for j in steps+1:
			var y := lerpf(cut,1.-cut,float(j)/steps)
			for k in 2:
				var x := lerpf(.205,.795,k) if part==1 else float(k)
				v.append(Vector3(x-.5,y-.5,0))
				uv.append(Vector2(x,y+part*2.))
			if j==0: continue
			var a := first+2*(j-1)
			triangles.append_array(PackedInt32Array([a,a+1,a+2,a+1,a+3,a+2]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = v
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_INDEX] = triangles
	var result := ArrayMesh.new()
	result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	return result

func refresh(data, levels: Dictionary, sight: bool) -> void:
	if not _available: return
	var lanes: Dictionary = data.historic_lanes if "historic_lanes" in data else {}
	if not sight and levels==_last_ports and lanes==_last_lanes: return
	_last_lanes = lanes.duplicate()
	_last_ports = levels.duplicate()
	var all_seen := true
	for i in range(1,seas.size()):
		var seen := int(data.visibility.get(seas[i],0))==2
		_status.set_pixel(i,0,Color.WHITE if seen else Color.BLACK)
		all_seen = all_seen and seen
	# Open ocean outside the surveyed sea cells requires a revealed chart.
	_status.set_pixel(0,0,Color.WHITE if all_seen else Color.BLACK)
	open_routes = 0
	trading_routes = 0
	for i in routes.size():
		var connected := true
		for endpoint: String in [routes[i]["from"],routes[i].to]:
			if endpoint in ["west","china"]: continue
			if not levels.has(endpoint): connected = false
		# Coastal traffic within one market keeps sailing between visible
		# ports. Inter-market services also need an open native link.
		var pair := str(routes[i].get("pair",""))
		var state := 1 if pair.is_empty() else int(lanes.get(pair,0))
		var a := str(routes[i]["from"])
		var b := str(routes[i].to)
		if not connected or lanes.has("!" + (a+"|"+b if a<b else b+"|"+a)): state = 0
		_status.set_pixel(i,1,Color(1.0 if state >= 2 else (0.625 if state == 1 else 0.0),0,0))
		if state > 0: open_routes += 1
		if state >= 2: trading_routes += 1
	_available.update(_status)
	visible = open_routes>0

func set_view(zoom: float, mode: String) -> void:
	if not fleet: return
	var chart := mode in ["Markets","Trade goods"]
	if _mode!=mode or _zoom!=zoom:
		ribbons.material.set_shader_parameter("chart",1. if chart else 0.)
		for layer in [ribbons,fleet]: layer.material.set_shader_parameter("view_zoom",zoom)
		_mode = mode
		_zoom = zoom
	fleet.visible = DETAIL.enabled and motion_enabled
	ribbons.visible = DETAIL.enabled or chart

func set_preview_clock(seconds: float) -> void:
	for layer in [ribbons,fleet]: layer.material.set_shader_parameter("clock_override",seconds)

func set_motion_enabled(enabled: bool) -> void:
	if motion_enabled == enabled: return
	motion_enabled = enabled
	if fleet != null: fleet.visible = DETAIL.enabled and enabled
	if ribbons != null: ribbons.material.set_shader_parameter("motion_enabled", enabled)
