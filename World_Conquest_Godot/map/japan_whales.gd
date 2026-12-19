extends Node2D
## Only the visible pods advance a transform. The same tide clock drives all
## the routes, so returning to a bay never snaps a whale back to its start.
const Detail = preload("res://map/japan_closeup.gd")
const SURFACE := preload("res://map/japan_whales.gdshader")
# Surveyed against the Japan coverage mask and the z8 elevation grid.
# Centre, route bearing, along- and across-route radii, phase, scale, calf.
const PODS := [
	[Vector2(1315,1778),-.58,11.5,6.25,0.,1.,true], # Kumano
	[Vector2(980,1870),.34,12.,7.,6.5,.93,false],
	[Vector2(1710,1630),1.25,10.,5.8,11.,.94,false],
	[Vector2(1960,1640),-.54,18.,10.,21.,.99,false],
	[Vector2(2280,530),.25,19.,10.,9.,.95,true],
	[Vector2(500,2160),1.1,13.,7.,15.,.98,false],
	[Vector2(1240,1480),-.32,12.,6.8,3.,.87,false],
	[Vector2(250,2120),.8,15.,9.,12.,1.,false],
	[Vector2(2290,1110),1.46,21.,12.,5.,.97,true]
]
# Original dorsal illustration in a 10 x 7 canvas. The long paired pectorals,
# scalloped flukes, tubercles and light undersides distinguish the humpback.
const FIN := """<path d="M66 -32C54 -64 8 -95 -38 -121Q-67 -136 -97 -124Q-84 -111 -69 -109L-57 -98L-38 -93Q-18 -89 2 -63L26 -34Z" fill="#204557" stroke="#092835" stroke-width="3"/>
<path d="M42 -49Q-13 -104 -85 -123Q-66 -131 -30 -114Q24 -86 55 -55Z" fill="#aec9c3"/>
<path d="M31 -62Q-23 -106 -63 -111L-49 -101L-19 -91L15 -61Z" fill="#5c8693"/>
<path d="M-154 -7Q-161 -27 -183 -53Q-201 -81 -241 -83L-227 -66L-224 -55L-218 -50L-217 -40L-212 -34L-214 -24L-209 -20L-210 -12L-204 -5L-194 0L-162 3Z" fill="#173745" stroke="#0c2532" stroke-width="3"/>
<path d="M-164 -12Q-198 -77 -234 -78Q-212 -51 -205 -14L-194 -2Z" fill="#446474"/>
<path d="M-201 -22L-194 -5L-207 -10L-214 -37L-221 -60L-211 -53Z" fill="#9db3b5"/>"""
const BACK := """<defs>
<linearGradient id="spine" x1="0%" y1="0%" x2="0%" y2="100%"><stop offset="0" stop-color="#132f40"/><stop offset=".22" stop-color="#42657a"/><stop offset=".41" stop-color="#6b8491"/><stop offset=".61" stop-color="#2b485b"/><stop offset="1" stop-color="#0b2333"/></linearGradient>
</defs>
<path d="M-194 0Q-181 -8 -158 -11C-72 -15 5 -67 120 -54Q216 -43 235 -15Q245 0 235 15Q216 43 120 54C5 67 -72 15 -158 11Q-181 8 -194 0Z" fill="url(#spine)" stroke="#0b2739" stroke-width="3.6"/>
<path d="M-164 -3Q-103 -16 -54 -19Q-20 -26 38 -27Q-22 -19 -45 -13Z" fill="#8faaa9"/>
<path d="M-160 3Q-83 13 -59 12L4 10Q-38 17 -71 15Z" fill="#1e3c4c"/>
<path d="M125 -51Q223 -35 235 -9Q194 -36 171 -32L144 -45Z" fill="#aec9ca"/>
<path d="M-79 -5L-94 -24Q-71 -26 -54 -10L-38 -6L-53 4L-82 7Z" fill="#122f40"/>
<path d="M-94 -24L-63 -15L-50 -7L-74 -13Z" fill="#74959f"/>
<path d="M128 42Q209 30 233 16L212 32Q158 52 128 50Z" fill="#587c8a"/>
<path d="M206 3Q192 -4 139 0L150 -6Q193 -7 206 3Z" fill="#284254"/>
<path d="M104 -13Q116 -3 133 -12Q121 0 105 -5M104 13Q116 3 133 12Q121 0 105 5" fill="#0d2b37"/>
<path d="M62 -23L84 -26L93 -22L71 -19ZM-41 -11L24 -11L-8 -8Z" fill="#8aa7b0"/>
<g fill="#102532"><circle cx="124" cy="-47" r="5"/><circle cx="124" cy="47" r="5"/></g>
<g fill="#b9c9cc"><circle cx="170" cy="-15" r="3"/><circle cx="189" cy="-10" r="3"/><circle cx="208" cy="-7" r="3"/><circle cx="185" cy="-24" r="3"/><circle cx="149" cy="-32" r="4"/><circle cx="164" cy="28" r="3"/><circle cx="185" cy="19" r="3"/><circle cx="102" cy="-34" r="3"/><circle cx="112" cy="-30" r="2"/></g>"""
var _whales: Array[Sprite2D] = []
var _routes: Array = []
var _live := PackedInt32Array()
var _art: Texture2D
var _seconds := 0.
var _fade := 0.

func setup(extent: Vector2, ambient: Dictionary = {}) -> void:
	name = "WhalePassage"
	hide()
	set_process(false)
	var home := ambient.is_empty() or ambient.has("region_ids")
	var pods: Array = PODS.duplicate() if home and extent == Vector2(3000,2400) else []
	for row: Array in ambient.get("whale_pods",[]):
		var pod := row.duplicate()
		pod[0] = Vector2(row[0][0],row[0][1])
		pods.append(pod)
	for pod in pods:
		_routes.append([pod,false])
		if pod[6]: _routes.append([pod,true])
	_whales.resize(_routes.size())

func _new_whale() -> Sprite2D:
	if _art == null:
		var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="448" viewBox="-500 -350 1000 700">'+FIN+'<g transform="scale(1 -1)">'+FIN+'</g>'+BACK+'</svg>'
		var raster := Image.new()
		if raster.load_svg_from_string(svg) != OK: push_error("Could not draw the humpback")
		raster.fix_alpha_edges()
		raster.generate_mipmaps()
		_art = ImageTexture.create_from_image(raster)
	var sprite := Sprite2D.new()
	sprite.texture = _art
	sprite.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	sprite.material = ShaderMaterial.new()
	sprite.material.shader = SURFACE
	sprite.material.set_shader_parameter("pattern",load("res://assets/terrain/sea_sky_noise.png"))
	add_child(sprite)
	return sprite

func set_camera(zoom: float, shift: Vector2, dimensions: Vector2, _mode: String) -> void:
	var old_fade := _fade
	_fade = smoothstep(2.,5.,zoom) if Detail.enabled else 0.
	var next := PackedInt32Array()
	if _fade > 0.:
		var view := Rect2(-shift / zoom, dimensions / zoom)
		for i in _routes.size():
			var pod: Array = _routes[i][0]
			if not view.grow(pod[2]+9.).has_point(pod[0]): continue
			if _whales[i] == null: _whales[i] = _new_whale()
			next.append(i)
	# The world transform handles panning. Only refresh poses here when
	# membership or opacity changes, otherwise _process does it once.
	var changed := next != _live
	if changed:
		for i in _live:
			if i not in next: _whales[i].hide()
		for i in next: _whales[i].show()
		_live = next
	visible = not _live.is_empty()
	if visible and (changed or old_fade != _fade): show_time(_seconds)

func _notification(what: int) -> void:
	if what == NOTIFICATION_VISIBILITY_CHANGED:
		set_process(is_visible_in_tree() and not _live.is_empty())

func _process(delta: float) -> void:
	show_time(_seconds + minf(.12,delta))

func show_time(t: float) -> void:
	_seconds = t
	for i in _live:
		var pod: Array = _routes[i][0]
		var calf: bool = _routes[i][1]
		var clock: float = t+pod[4]
		var a: float = pod[2]
		var b: float = pod[3]
		var q := (clock-6.)*1.04/a
		var forward := Vector2(a*cos(q),b*sin(q)).normalized()
		var p := Vector2(a*sin(q),-b*cos(q))
		if calf: p += forward.orthogonal()*(2.85+.22*sin(t*.58))-forward*(2.38+.34*cos(t*.72))
		var whale := _whales[i]
		whale.position = pod[0]+p.rotated(pod[1])
		whale.rotation = pod[1]+forward.angle()
		whale.scale = Vector2.ONE*(10./640.)*pod[5]*(.60 if calf else 1.)
		whale.material.set_shader_parameter("motion",Vector3(clock,1. if calf else 0.,_fade))
