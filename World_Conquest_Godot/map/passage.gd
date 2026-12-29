extends Node2D
# A few neighbouring flights share a wing mesh. No actors or simulation events.
const SKY = preload("res://map/passage.gdshader")
const Detail = preload("res://map/japan_closeup.gd")
const Blossom = preload("res://map/sakura.gd")
const Cranes = preload("res://map/japan_cranes.gd")
const LIMIT := 78
# The flocks glide across stretches of shore, not around the camera. The times
# are when the leader flies over each waypoint during an approximately 40 s loop.
const FLIGHTS := [
	[Vector2(1124,1668), -0.31, 5.3, 5.1, 8, 41.0, 3.13],
	[Vector2(1183,1645), 2.29, 4.7, 33.9, 6, 42.0, 5.81],
	[Vector2(1720,1549), 0.21, 5.6, 24.7, 9, 40.0, 2.12],
	[Vector2(900,1691), 0.26, 5.0, 4.3, 6, 37.0, 1.33],
	[Vector2(1002,1512), 2.89, 5.4, 6.0, 6, 39.0, 1.51]
]
const SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="320" viewBox="-50 -100 100 200">
<defs><g id="wing">
 <path d="M-11 0 Q-9 24 -3 39 Q-9 58 -24 81 L-21 81 L-30 93 L-23 89 L-26 94 Q-3 83 11 50 Q16 42 13 32 L6 0Z" fill="#263643" stroke="#1b3035" stroke-width="2"/>
 <path d="M-10 4 Q-8 22 -2 39 Q-6 55 -20 77 L-11 72 L-15 80 L-3 68 L-4 72 Q5 62 12 44 Q18 37 6 3Z" fill="#a5b7ba"/>
 <path d="M-7 5 L-5 15 L2 40 L-6 60 L2 55 L1 61 Q11 51 13 39 L5 3Z" fill="#e1e6dd"/>
 <path d="M-2 2 Q12 26 9 44 L4 59 Q13 48 14 38 Q12 17 6 0Z" fill="#fffbed"/>
 <path d="M-8 20 L2 44 L-1 48 L-4 32Z M-2 58 L-14 76 L-5 65Z" fill="#75888f"/>
</g></defs>
<use href="#wing"/><use href="#wing" transform="scale(1 -1)"/>
<path d="M-11 0 L-40 -13 L-43 -4 L-37 -1 L-43 5 L-40 12Z" fill="#f3efdc" stroke="#41535c" stroke-width="2"/>
<path d="M-34 -4 L-20 1 L-36 6Z" fill="#94a7ab"/>
<path d="M-31 0 Q-13 -7 -1 -7 L21 -4 L21 6 Q-9 11 -31 0" fill="#536975"/>
<path d="M-24 -2 Q0 -11 17 -6 Q31 -8 34 -2 Q34 6 20 5 Q-4 10 -24 -2" fill="#fff9e6"/>
<path d="M-21 -1 Q-8 -7 11 0 L-3 4Z" fill="#ccd6d2"/>
<path d="M32 -3L47 0L32 2Z" fill="#edac53" stroke="#93522a" stroke-width="1"/>
<circle cx="27" cy="-4" r="1.7" fill="#252329"/>
</svg>"""
# The distant flocks and harbor gulls share a single mipmapped painting.
static var _gull: ImageTexture

static func gull_art() -> ImageTexture:
	if _gull == null:
		var im := Image.new()
		if im.load_svg_from_string(SVG) != OK: push_error("Could not draw gull plumage")
		im.fix_alpha_edges()
		im.generate_mipmaps()
		_gull = ImageTexture.create_from_image(im)
	return _gull

var _seabirds: MultiMeshInstance2D
var _shadows: MultiMeshInstance2D
var _mist: Polygon2D
var _blossom: Blossom
var _birds: MultiMesh
var _flights: Array = []
var _routes: Array = []
var _regional := false
var _mainland := Rect2()
var _region := Rect2i()
var _view := Rect2()
var _opacity := 0.0
var _used := 0
var _seconds := 0.0

static func in_range(scale_factor: float, _mode: String) -> bool:
	return Detail.enabled and Detail.visual_zoom(scale_factor) > 5.5

func _notification(what: int) -> void:
	if what == NOTIFICATION_VISIBILITY_CHANGED:
		set_process(is_visible_in_tree())

func _process(delta: float) -> void:
	_seconds += minf(.1,delta)
	var fog := smoothstep(.18,.95,cos((_seconds-15.)*TAU/43.))
	show_time(_seconds,fog)

func setup(extent: Vector2, ambient: Dictionary = {}) -> void:
	# World and North America replace the Japanese chart. Island modules extend it.
	_regional = not ambient.is_empty() and not ambient.has("region_ids")
	var bounds := Rect2(Vector2.ZERO,extent)
	_routes = FLIGHTS.duplicate(true)
	if _regional:
		_routes.clear()
	else:
		_routes.append_array(Cranes.FLIGHTS)
		if ambient.has("region_ids"):
			_mainland = bounds
			bounds = ambient.get("world_rect", bounds)
	for row: Array in ambient.get("bird_flights",[]):
		var route := row.duplicate()
		route[0] = Vector2(row[0][0],row[0][1])
		_routes.append(route)
	name = "SeaPassage"
	var art := gull_art()
	_birds = MultiMesh.new()
	_birds.transform_format = MultiMesh.TRANSFORM_2D
	_birds.use_custom_data = true
	_birds.instance_count = LIMIT
	_birds.visible_instance_count = 0
	_birds.custom_aabb = AABB(Vector3(bounds.position.x-20.,bounds.position.y-20.,-1.), Vector3(bounds.size.x+40.,bounds.size.y+40.,2.))
	_birds.mesh = _wing_mesh()
	_shadows = _batch(art,true)
	if not _regional:
		_blossom = Blossom.new()
		add_child(_blossom)
		_blossom.setup(extent)
	_mist = Polygon2D.new()
	_mist.name = "ValleyMist"
	# Japan's new weather pass owns both the haze and the cloud shadows.
	_mist.visible = _regional
	_mist.polygon = PackedVector2Array([bounds.position,Vector2(bounds.end.x,bounds.position.y),bounds.end,Vector2(bounds.position.x,bounds.end.y)])
	var sky := ShaderMaterial.new()
	sky.shader = preload("res://map/tidal_mist.gdshader")
	sky.set_shader_parameter("drift",load("res://Assets/terrain/sea_sky_noise.png"))
	_mist.material = sky
	add_child(_mist)
	_seabirds = _batch(art,false)

func _wing_mesh() -> ArrayMesh:
	# Bending strips keep a rigid head and body, with independently flexing wing tips.
	var v := PackedVector2Array()
	var u := PackedVector2Array()
	var idx := PackedInt32Array()
	for i in 25:
		var y := float(i-12)/12.
		for x in [-.5,.5]:
			v.append(Vector2(x,y))
			u.append(Vector2(x+.5,y*.5+.5))
		if i<24:
			var q := i*2
			idx.append_array(PackedInt32Array([q,q+1,q+3,q,q+3,q+2]))
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = v
	parts[Mesh.ARRAY_TEX_UV] = u
	parts[Mesh.ARRAY_INDEX] = idx
	var base := ArrayMesh.new()
	base.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,parts,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	return base

func _batch(art: Texture2D, shadow: bool) -> MultiMeshInstance2D:
	var b := MultiMeshInstance2D.new()
	b.name = "FlightShadows" if shadow else "BlackTailedGulls"
	b.texture = art
	b.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	b.multimesh = _birds
	if shadow: b.position = Vector2(.80,1.34)
	var plume := ShaderMaterial.new()
	plume.shader = SKY
	plume.set_shader_parameter("shadow_pass",shadow)
	if not _regional: plume.set_shader_parameter("crane_wings",Cranes.plumage())
	b.material = plume
	add_child(b)
	return b

func set_camera(scale_factor: float, shift: Vector2, dimensions: Vector2, mode: String) -> void:
	_opacity = smoothstep(5.5,10.5,Detail.visual_zoom(scale_factor))
	visible = in_range(scale_factor,mode) and _opacity>0.001
	if not visible: return
	if _blossom != null: _blossom.set_camera(scale_factor,shift,dimensions)
	_view = Rect2(-shift / scale_factor,dimensions / scale_factor).grow(4.)
	_seabirds.modulate.a = _opacity
	_shadows.modulate.a = _opacity
	var first := Vector2i((_view.position/Vector2(155,99)).floor())
	var last := Vector2i((_view.end/Vector2(155,99)).floor())
	var chunk := Rect2i(first,last-first+Vector2i.ONE)
	if chunk == _region: return
	_region = chunk
	_flights.clear()
	for f in _routes:
		if _view.grow(310).has_point(f[0]): _flights.append(f)
	if _regional: return # Baked coastal routes only, never transplant Japan groves.
	for y in range(first.y-1,last.y+2):
		for x in range(first.x-1,last.x+2):
			var mark := Vector2((x+.5)*155.,(y+.5)*99.)
			# No extra procedural flocks over the open sea between island groups.
			if _mainland.has_area() and not _mainland.has_point(mark): continue
			var seed_num := absi(hash(Vector2i(x,y))%10007)
			var used := false
			for r in _routes:
				if mark.distance_to(r[0])<92.: used=true
			if used: continue
			var phi := seed_num*.00852
			_flights.append([mark,.56*sin(phi)+PI*float(seed_num%2),4.6+.7*cos(phi),float(seed_num%38),4+seed_num%5,42.+4.*sin(4.*phi),phi])

func _flock(f: Array,t: float) -> void:
	var crane: bool = f.size()>7 and f[7]=="crane"
	var age: float = wrapf(t-f[3],-f[5]*.5,f[5]*.5)
	var velocity: float = f[2]
	var distance := age*velocity
	var phase: float = f[6]
	var front := Vector2.from_angle(f[1])
	var perp := front.orthogonal()
	var center: Vector2 = f[0]+front*distance
	if not _view.grow(26.).has_point(center): return
	# Cycle ends are outside the route. Fade a distant group across the seam.
	var weight := smoothstep(.0,3.,float(f[5])*.5-absf(age))
	if weight < .02: return
	for i in int(f[4]):
		if _used>=LIMIT: return
		var seed_value: float = i*13.987+phase*7.61
		var rank := float((int(i)+1)>>1)
		var wing := 1. if i%2==0 else -1.
		var lag := rank*(2.18+.45*sin(seed_value)) + .66*cos(t*.85+seed_value)
		var side := rank*wing*(1.97+.39*cos(seed_value)) + .8*sin(seed_value+t*.54)
		var along := distance-lag
		var wave := along*.073+phase
		var curl := 2.9*sin(wave)+1.2*sin(wave*1.85+1.2)
		var slope := .212*cos(wave)+.162*cos(wave*1.85+1.2)
		var tangent := front + perp*slope
		var pos: Vector2 = f[0]+front*along+perp*curl + tangent.orthogonal()*side
		if not _view.has_point(pos): continue
		var heading := tangent.angle()+.085*cos(seed_value+t*.54)
		var size := (.79+.105*sin(seed_value*5.2))*weight
		if crane: size *= 1.36
		var pose := Transform2D(heading,Vector2.ONE*size,0.,pos)
		_birds.set_instance_transform_2d(_used,pose)
		_birds.set_instance_custom_data(_used,Color(fposmod(seed_value*.34,1.),.5+.45*cos(seed_value),.5+.5*sin(wave),0. if crane else 1.))
		_used+=1

func show_time(t: float, fog: float) -> void:
	if not visible: return
	if _blossom != null and _blossom.visible: _blossom.show_time(t)
	if _mist.visible:
		_mist.material.set_shader_parameter("density",fog*_opacity)
		_mist.material.set_shader_parameter("light_strength",_opacity)
		_mist.material.set_shader_parameter("local_time",t)
	_seabirds.material.set_shader_parameter("local_time",t)
	_shadows.material.set_shader_parameter("local_time",t)
	_used=0
	for flight: Array in _flights: _flock(flight,t)
	_birds.visible_instance_count=_used
