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
var _cyclone: Sprite2D
var _storm: Dictionary = {}

var _view_style := -1
var updates := 0

# Only the presentation texture is staged. Keep the last complete texture on
# screen while the next weather field is being built over several frames.
const STATIONS_PER_FRAME := 768
const PIXELS_PER_FRAME := 4096
# Each station contributes to at most four pixels. Keep their static
# footprints in a compact list. Most of the chart is empty sea or margin.
var _sample_pixels := PackedInt32Array()
var _station_slots := PackedInt32Array()
var _influence := PackedFloat32Array()
var _weights := PackedVector3Array()
var _pixels := PackedByteArray()
var _station_index := 0
var _pixel_index := 0
var _codes := ""
var _season_month := 1

func _sync_storm() -> void:
	if not enabled or _storm.is_empty() or DisplayServer.get_name()=="headless":
		if _cyclone != null: _cyclone.hide()
		return
	if _cyclone == null:
		_cyclone=Sprite2D.new()
		_cyclone.name="Typhoon"
		_cyclone.texture=preload("res://Assets/terrain/sea_sky_noise.png")
		var vortex:=ShaderMaterial.new()
		vortex.shader=preload("res://map/frontier_cyclone.gdshader")
		vortex.set_shader_parameter("clouds",_lighting())
		vortex.set_shader_parameter("noise_map",preload("res://Assets/terrain/sea_sky_noise.png"))
		_cyclone.material=vortex
		add_child(_cyclone)
	_cyclone.position=Vector2(_storm.x,_storm.y)
	_cyclone.scale=Vector2.ONE*float(_storm.radius)*3.0/_cyclone.texture.get_size()
	_cyclone.material.set_shader_parameter("wind",.45+.55*float(_storm.strength))
	_cyclone.material.set_shader_parameter("fade",_strength*(1.-.7*smoothstep(1.7,8.,_zoom)))
	_cyclone.show()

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
	_view_style = -1
	_stations.clear()
	_sample_pixels.clear()
	_station_slots.clear()
	_influence.clear()
	_weights.clear()
	_area = Rect2()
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
	_front.set_shader_parameter("noise_map",preload("res://Assets/terrain/sea_sky_noise.png"))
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
	_sync_storm()
	if visible and _latest == null: _refresh_climate()
	_sync_processing()

func _notification(what: int) -> void:
	if what == NOTIFICATION_VISIBILITY_CHANGED: _sync_processing()

func _sync_processing() -> void:
	set_process(enabled and is_visible_in_tree() and DisplayServer.get_name()!="headless")

func set_view(zoom: float, shift: Vector2, dimensions: Vector2, mode: String) -> void:
	var z := maxf(.001,zoom)
	var view := Rect2(-shift/z,dimensions/z).intersection(_sky)
	# The shader uses world coordinates. Retain the same quad until the
	# camera leaves its padded coverage. Weather and time remain live.
	if view.has_area() and not _area.encloses(view):
		_area = view.grow(256. / z).intersection(_sky)
		queue_redraw()
	var natural := mode in ["Political","Terrain","Provinces","Ownership (polygons)"]
	var style := int(natural) + 2*int(Detail.enabled)
	if _zoom == z and _view_style == style: return
	_zoom = z
	_view_style = style
	var fade := smoothstep(13.5,24.,_zoom)
	_strength = lerpf(1.,.165,fade) * (1. if natural else .32)
	if not Detail.enabled: _strength *= .62
	_sync_storm()
	_front.set_shader_parameter("strength",_strength)
	_front.set_shader_parameter("zoom",_zoom)
	_front.set_shader_parameter("economy_mode",not Detail.enabled)

func apply_snapshot(state: Dictionary) -> void:
	if state.has("cyclone") or not _storm.is_empty():
		_storm=state.get("cyclone",{})
		_sync_storm()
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

func _prepare_sampling() -> void:
	# Slot 0 absorbs clipped samples and is never published. Keeping four
	# slots per station avoids branches in the monthly accumulation loop.
	var slots := PackedInt32Array()
	slots.resize(_grid.x * _grid.y)
	_sample_pixels = PackedInt32Array([0])
	_station_slots.resize(4 * _stations.size())
	_influence.resize(_station_slots.size())
	for i in _stations.size():
		var pt := _stations[i]
		var cell := Vector2i(pt.floor())
		for dy in 2:
			for dx in 2:
				var at := cell + Vector2i(dx,dy)
				if at.x < 0 or at.y < 0 or at.x >= _grid.x or at.y >= _grid.y: continue
				var weight := (1.-absf(pt.x-at.x)) * (1.-absf(pt.y-at.y))
				if weight == 0.: continue
				var pixel := at.y * _grid.x + at.x
				if slots[pixel] == 0:
					slots[pixel] = _sample_pixels.size()
					_sample_pixels.append(3 * pixel)
				var j := i * 4 + dy * 2 + dx
				_station_slots[j] = slots[pixel]
				_influence[j] = weight

func _refresh_climate(sliced := false) -> void:
	# Restart if visibility or the month changed mid-build. In particular,
	# never publish observations collected before a fog-of-war change.
	if not sliced or _weights.is_empty() or _codes != _pending or _season_month != _month:
		_codes = _pending
		_season_month = _month
		if _sample_pixels.is_empty() and _codes.length() == _stations.size(): _prepare_sampling()
		_weights = PackedVector3Array()
		_weights.resize(_sample_pixels.size())
		_pixels = PackedByteArray()
		_pixels.resize(_grid.x * _grid.y * 3)
		_station_index = 0
		_pixel_index = 1
	if _codes.length() == _stations.size() and _station_index < _stations.size():
		var until := mini(_stations.size(), _station_index + STATIONS_PER_FRAME) if sliced else _stations.size()
		for i in range(_station_index, until):
			var code := _codes.unicode_at(i)-48
			if code<0 or code>=CONDITIONS.size(): continue
			var climate: Vector2 = CONDITIONS[code]
			var v := Vector3(climate.x,climate.y,1.)
			var j := 4 * i
			_weights[_station_slots[j]] += v * _influence[j]
			_weights[_station_slots[j+1]] += v * _influence[j+1]
			_weights[_station_slots[j+2]] += v * _influence[j+2]
			_weights[_station_slots[j+3]] += v * _influence[j+3]
		_station_index = until
		if _station_index < _stations.size(): return
	var limit := mini(_weights.size(), _pixel_index + PIXELS_PER_FRAME) if sliced else _weights.size()
	for i in range(_pixel_index, limit):
		var w := _weights[i]
		if w.z==0.: continue
		var amount := minf(1.,w.z*2.0)
		var offset := _sample_pixels[i]
		_pixels[offset] = roundi(255.*amount*w.x/w.z)
		_pixels[offset+1] = roundi(255.*amount*w.y/w.z)
		_pixels[offset+2] = roundi(255.*amount)
	_pixel_index = limit
	if _pixel_index < _weights.size(): return
	var tex := ImageTexture.create_from_image(Image.create_from_data(_grid.x,_grid.y,false,Image.FORMAT_RGB8,_pixels))
	_weights = PackedVector3Array()
	_pixels = PackedByteArray()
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
		_refresh_climate(is_processing() and _latest != null and _stations.size() > STATIONS_PER_FRAME)
	set_time(elapsed+step)

func set_time(seconds: float) -> void:
	elapsed = seconds
	_front.set_shader_parameter("time_s",elapsed)

func _draw() -> void:
	if _area.has_area(): draw_rect(_area,Color.WHITE)
