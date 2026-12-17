extends Node2D
## Presentation only. The simulation owns the monthly weather and all gameplay
## modifiers. Interpolate nearby observations instead of drawing province edges.
const Front = preload("res://map/weather.gdshader")
const Detail = preload("res://map/japan_closeup.gd")
const LIGHT := "res://map/weather_clouds.bin"
const STEP := 32.
const MORPH := 3.2
# Wetness and frozen share, in world_systems.json weather_index order.
const CONDITIONS := [Vector2(.94,1.),Vector2(.80,.93),Vector2(.31,.24),Vector2(.87,0.),
	Vector2(.42,.0),Vector2(.96,.0),Vector2(.23,.0),Vector2(.10,.0)]
const SEASON := [.33,.36,.46,.49,.59,.79,.69,.52,.67,.53,.42,.35]
static var _light: ImageTexture
var enabled := true
var elapsed := 0.
var _seed := -1
var _chart := Rect2()
var _sky := Rect2()
var _grid := Vector2i()
var _stations := PackedVector2Array()
var _pending := ""
var _current := ""
var _month := 1
var _shown_month := -1
var _front: ShaderMaterial
var _latest: ImageTexture
var _blend := 1.
var _strength := 1.
var _zoom := 1.
var _area := Rect2()
var updates := 0

static func _lighting() -> ImageTexture:
	if _light != null: return _light
	var file := FileAccess.open(LIGHT,FileAccess.READ)
	if file == null: return null
	var size := file.get_32()
	var length := file.get_32()
	if size != 1536 or length < 1 or length > 10000000: return null
	var pixels := file.get_buffer(file.get_length()-8).decompress(length,FileAccess.COMPRESSION_DEFLATE)
	if pixels.size() != length: return null
	var image := Image.create_from_data(size,size,true,Image.FORMAT_RGB8,pixels)
	if image == null or image.is_empty(): return null
	_light = ImageTexture.create_from_image(image)
	return _light

func setup(data, active: bool) -> void:
	name = "WeatherFronts"
	_chart = data.world_rect
	_sky = _chart
	# Let offshore clouds cross the western margin, but never expand
	# the simulation grid or invent weather stations outside the map.
	if data.modules.any(func(pack: Dictionary): return pack.id=="korea"):
		_sky = _chart.grow(8192.)
	_grid = Vector2i((_chart.size/STEP).ceil()) + Vector2i(1,1)
	var ids: Array = data.province_ids.duplicate()
	ids.sort()
	for id in ids:
		_stations.append((data.centers[id]-_chart.position)/STEP)
	_front = ShaderMaterial.new()
	_front.shader = Front
	_front.set_shader_parameter("noise_map",preload("res://assets/terrain/sea_sky_noise.png"))
	_front.set_shader_parameter("grid_origin",_chart.position)
	_front.set_shader_parameter("grid_extent",Vector2(_grid)*STEP)
	material = _front
	set_enabled(active)

func set_enabled(value: bool) -> void:
	enabled = value
	if DisplayServer.get_name()=="headless":
		hide()
		return
	if enabled and _light == null and _lighting() == null:
		push_error("Missing weather lighting atlas. Run tools/bake_weather_clouds.gd.")
		enabled = false
	if enabled: _front.set_shader_parameter("billows",_light)
	visible = enabled
	if visible and _latest == null: _refresh_climate()
	_sync_processing()

func _notification(what: int) -> void:
	if what == NOTIFICATION_VISIBILITY_CHANGED: _sync_processing()

func _sync_processing() -> void:
	set_process(enabled and is_visible_in_tree() and DisplayServer.get_name()!="headless")

func set_view(zoom: float, shift: Vector2, dimensions: Vector2, mode: String) -> void:
	_zoom = maxf(.001,zoom)
	_area = Rect2(-shift/_zoom,dimensions/_zoom).intersection(_sky)
	var natural := mode in ["Political","Terrain","Provinces","Ownership (polygons)"]
	var fade := smoothstep(13.5,24.,_zoom)
	_strength = lerpf(1.,.165,fade) * (1. if natural else .32)
	if not Detail.enabled: _strength *= .62
	_front.set_shader_parameter("strength",_strength)
	_front.set_shader_parameter("zoom",_zoom)
	_front.set_shader_parameter("economy_mode",not Detail.enabled)
	queue_redraw()

func apply_snapshot(state: Dictionary) -> void:
	if state.has("weather_codes"): _pending = state.weather_codes
	if state.has("date"): _month = clampi(int(state.date.get("month",_month)),1,12)
	if not state.has("settlement_layout_seed"): return
	var key := int(state.settlement_layout_seed)
	if key == _seed: return
	_seed = key
	var rng := RandomNumberGenerator.new()
	rng.seed = key ^ 0x7592a3
	_front.set_shader_parameter("system_offset",Vector2(rng.randf(),rng.randf()))
	_shown_month = -1
	_latest = null
	_blend = 1.
	if visible: _refresh_climate()

func _refresh_climate() -> void:
	# Splat observations onto a small lattice once, never per camera movement.
	# Each pixel stores weighted precipitation, snow and observation weight.
	var weights := PackedVector3Array()
	weights.resize(_grid.x*_grid.y)
	if _pending.length() == _stations.size():
		for i in _stations.size():
			var code := _pending.unicode_at(i)-48
			if code<0 or code>=CONDITIONS.size(): continue
			var climate: Vector2 = CONDITIONS[code]
			var v := Vector3(climate.x,climate.y,1.)
			var pt := _stations[i]
			var cell := Vector2i(pt.floor())
			for dy in 2:
				for dx in 2:
					var at := cell+Vector2i(dx,dy)
					if at.x<0 or at.y<0 or at.x>=_grid.x or at.y>=_grid.y: continue
					var weight := (1.-absf(pt.x-at.x))*(1.-absf(pt.y-at.y))
					weights[at.y*_grid.x+at.x] += v*weight
	var pixels := PackedByteArray()
	pixels.resize(weights.size()*3)
	for i in weights.size():
		var w := weights[i]
		if w.z==0.: continue
		var amount := minf(1.,w.z*2.0)
		pixels[i*3] = roundi(255.*amount*w.x/w.z)
		pixels[i*3+1] = roundi(255.*amount*w.y/w.z)
		pixels[i*3+2] = roundi(255.*amount)
	var tex := ImageTexture.create_from_image(Image.create_from_data(_grid.x,_grid.y,false,Image.FORMAT_RGB8,pixels))
	var fresh := _latest == null
	_front.set_shader_parameter("older",tex if fresh else _latest)
	_front.set_shader_parameter("newer",tex)
	var previous_month := _month if fresh else _shown_month
	_front.set_shader_parameter("seasons",Vector2(SEASON[previous_month-1],SEASON[_month-1]))
	_latest = tex
	_current = _pending
	_shown_month = _month
	_blend = 1. if fresh else 0.
	_front.set_shader_parameter("transition",_blend)
	updates += 1

func _process(delta: float) -> void:
	var step := minf(delta,.10)
	if _blend < 1.:
		_blend = minf(1.,_blend+step/MORPH)
		_front.set_shader_parameter("transition",smoothstep(0.,1.,_blend))
	elif _pending != _current or _shown_month != _month:
		_refresh_climate()
	set_time(elapsed+step)

func set_time(seconds: float) -> void:
	elapsed = seconds
	_front.set_shader_parameter("time_s",elapsed)

func _draw() -> void:
	if _area.has_area(): draw_rect(_area,Color.WHITE)
