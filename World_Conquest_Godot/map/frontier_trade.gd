extends Node2D
## Markets-only map key. Gold marks connections available in the regional
## trade ledger. The two directions are symbolic, independent of cargo volume.
const CHART := "res://data/regions/frontier/overland.bin"
const INK := """
shader_type canvas_item;
render_mode unshaded;
uniform float view_zoom = 1.;
uniform bool motion_enabled = true;
varying float close_view;
varying float across;

void vertex() {
	close_view = smoothstep(.20, 2.4, view_zoom);
	float radius = mix(5., 8., close_view);
	vec2 miter = (COLOR.rg - .5) * 4.;
	VERTEX += miter * UV.y * (radius / view_zoom - .20);
	across = UV.y * radius;
}

// Arrowhead, then two small pack marks. Arc length follows the road bends,
// so the train never takes a shortcut between province centres.
float caravan(float along, float side) {
	float p = mod(along - 21600.*(TIME/3600.) + 52., 144.) - 52.;
	float point = max(abs(p + .88*side) - 1.15, side - 4.1);
	float pack = min(length(vec2(p+9., side)) - 1.64, length(vec2(p+15.,side)) - 1.15);
	return min(point,pack);
}

void fragment() {
	float z = mix(.70,1.10,close_view);
	float edge = abs(across);
	float side = edge / z;
	float along = UV.x * view_zoom / z;
	float outgoing = caravan(along, side);
	float returning = caravan(-along+72., side);
	float d = min(outgoing, returning);
	float train = motion_enabled ? smoothstep(.16,.60,view_zoom) : 0.;
	float trim = 1. - smoothstep(.75, 2.15, side);
	float line = 1. - smoothstep(.1, 1.19, side);
	float rim = (1. - smoothstep(.3,1.62,d)) * train;
	float mark = (1. - smoothstep(-.40,.63,d)) * train;
	vec3 shadow = vec3(.22,.125,.065);
	vec3 gilding = vec3(1.,.79,.325);
	vec3 light = outgoing < returning ? vec3(1.,.94,.72) : vec3(1.,.73,.26);
	vec3 colour = mix(mix(shadow,gilding,line),shadow,rim);
	float opacity = max(trim * mix(.67,.82,close_view),rim*.96);
	COLOR = vec4(mix(colour,light,mark),opacity * smoothstep(.08,.30,view_zoom));
}
"""

var motion_enabled := true
var _fingerprint := ""
var _data
var _file: FileAccess
var _cells := {}
var _meshes := {}
var _shown: Array[ArrayMesh] = []
var _span := 0
var _pad := 0
var _window := Rect2i()
var _ink: ShaderMaterial
var _zoom := -1.


func configure(data) -> void:
	_data = data
	name = "FrontierTrade"
	hide()
	_fingerprint = ""
	_file = null
	_cells.clear()
	_meshes.clear()
	_shown.clear()
	_span = 0
	_window = Rect2i()
	_zoom = -1.
	if data == null: return
	for region: Dictionary in data.scenario.get("region_modules", []):
		if region.id == "frontier": _fingerprint = region.sha256


func _open_chart() -> void:
	# Never open the chart or compile its shader on other map modes.
	var source := FileAccess.open(CHART, FileAccess.READ)
	if not source or source.get_buffer(8).get_string_from_ascii() != "WCLAND01":
		push_error("Missing overland market chart. Run tools/frontier_land_trade.py.")
		return
	var step := source.get_32()
	var count := source.get_32()
	var pad := source.get_32()
	var pos := 52 + 20*count
	if step < 1 or count < 1 or pos > source.get_length() or source.get_buffer(32).hex_encode() != _fingerprint:
		push_error("Stale overland market chart. Run tools/frontier_land_trade.py.")
		return
	var index := source.get_buffer(20*count).to_int32_array()
	for i in range(0,index.size(),5):
		var key := Vector2i(index[i],index[i+1])
		_cells[key] = Vector4i(pos,index[i+2],index[i+3],index[i+4])
		pos += index[i+4]
	if pos != source.get_length():
		_cells.clear()
		push_error("Truncated overland market chart.")
		return
	_file = source
	_span = step
	_pad = pad
	var shader := Shader.new()
	shader.code = INK
	_ink = ShaderMaterial.new()
	_ink.shader = shader
	_ink.set_shader_parameter("motion_enabled",motion_enabled)
	material = _ink


func _include(key: Vector2i) -> void:
	if not _cells.has(key): return
	if not _meshes.has(key):
		var info: Vector4i = _cells[key]
		var n := info.y
		var size := 32*n + 4*info.z
		if n < 4 or info.z < 6 or size > 4194304: return
		_file.seek(info.x)
		var raw := _file.get_buffer(info.w).decompress(size,FileAccess.COMPRESSION_DEFLATE)
		if raw.size() != size:
			push_error("Truncated market corridor at " + str(key))
			return
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = raw.slice(0,n*8).to_vector2_array()
		arrays[Mesh.ARRAY_TEX_UV] = raw.slice(n*8,n*16).to_vector2_array()
		arrays[Mesh.ARRAY_COLOR] = raw.slice(n*16,n*32).to_color_array()
		var faces := raw.slice(n*32).to_int32_array()
		var bands: Array = _data.road_chart.markets["%d,%d"%[key.x,key.y]]
		var kept := PackedInt32Array()
		for i in bands.size():
			var leg: Array = bands[i]
			if not _data.road_settled(leg[1]) or not _data.road_settled(leg[2]): continue
			var end := int(bands[i+1][0]) if i+1 < bands.size() else faces.size()
			kept.append_array(faces.slice(int(leg[0]),end))
		if kept.is_empty():
			_meshes[key] = null
			return
		arrays[Mesh.ARRAY_INDEX] = kept
		var surface := ArrayMesh.new()
		surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		_meshes[key] = surface
	if _meshes[key] != null: _shown.append(_meshes[key])


func refresh_settlements() -> void:
	if _file == null: return
	_meshes.clear()
	_shown.clear()
	for key: Vector2i in _cells:
		if _window.has_point(key): _include(key)
	visible = not _shown.is_empty()
	queue_redraw()


func set_camera(zoom: float,offset: Vector2,viewport: Vector2,mode: String) -> void:
	if mode != "Markets" or zoom <= .08:
		_window = Rect2i()
		if visible: hide()
		return
	if _file == null:
		if _fingerprint.is_empty(): return
		_open_chart()
		if _file == null:
			_fingerprint = ""
			return
	if _zoom != zoom:
		_ink.set_shader_parameter("view_zoom",zoom)
		_zoom = zoom
	# One retained draw list per visible tile window, no per-frame callbacks.
	# The entire chart fits in under a megabyte of uncompressed mesh data.
	var view := Rect2(-offset/zoom,viewport/zoom).grow(_pad+16./zoom)
	var low := Vector2i((view.position/_span).floor())
	var high := Vector2i((view.end/_span).floor())
	var window := Rect2i(low, high-low+Vector2i.ONE)
	if window != _window:
		_window = window
		_shown.clear()
		if window.get_area() > _cells.size():
			for key: Vector2i in _cells:
				if window.has_point(key): _include(key)
		else:
			for y in range(low.y,high.y+1):
				for x in range(low.x,high.x+1): _include(Vector2i(x,y))
		queue_redraw()
	visible = not _shown.is_empty()


func _draw() -> void:
	for surface: ArrayMesh in _shown:
		draw_mesh(surface,null)

func set_motion_enabled(enabled: bool) -> void:
	motion_enabled = enabled
	if _ink != null: _ink.set_shader_parameter("motion_enabled", enabled)
