extends Node2D
## Static ramparts and precincts. A moving child is the only layer updated
## between camera changes. All locations are read from the campaign survey.
const DIR := "res://data/regions/ming/"
const STRIDE := 128.
var _data
var _tiles := {}
var _areas: Array = []
var _frame := Rect2()
var _lod := -1
var _sprites: Texture2D
var _live := Node2D.new()
var _nearby: Array = []
var _towers: Array = []
var _patrols: Array = []
var _phase := 0.
var _timer := 0.
var _forts := {}
var gates: Dictionary = {}
var monuments: Dictionary = {}
var engineering := preload("res://map/ming_imperial_works.gd").new()

func configure(data) -> void:
	_data = data
	engineering.configure(data)
	name = "MingHeritage"
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_live.name = "BeaconsAndPatrols"
	add_child(_live)
	_live.draw.connect(_moving)
	set_process(false)
	var frontier: Dictionary = data._read_json(DIR+"frontier.json")
	gates = frontier.gates
	for span: Dictionary in frontier.walls:
		var strip := PackedVector2Array()
		for q: Array in span.path: strip.append(Vector2(q[0],q[1]))
		span.line = strip
		var rect := Rect2(strip[0],Vector2.ZERO)
		var arc := PackedFloat32Array([0.])
		for j in range(1,strip.size()):
			rect = rect.expand(strip[j])
			arc.append(arc[-1]+strip[j].distance_to(strip[j-1]))
		span.arc = arc
		span.frame = rect.grow(6.)
		_areas.append(span)
	var approaches := {}
	for region: Dictionary in data.modules:
		if region.id == "ming":
			approaches = region.get("precinct_approaches", {})
			break
	for s: Dictionary in data._read_json(DIR+"precincts.json").sites:
		if approaches.has(s.province):
			s = s.duplicate()
			s.road = approaches[s.province]
		var p := Vector2(s.at[0],s.at[1])
		var key := Vector2i((p/STRIDE).floor())
		if not _tiles.has(key): _tiles[key]=[]
		s.center = p
		_tiles[key].append(s)
		if int(s.slot)>=16: monuments[s.title]=s

func apply_state(state: Dictionary) -> void:
	if state.has("date") and engineering.update_year(int(state.date.get("year",1400))):
		queue_redraw()
		_live.queue_redraw()
	if not state.has("settlement_buildings"): return
	_forts = state.settlement_buildings

func set_camera(zoom: float, shift: Vector2, viewport_size: Vector2, mode: String) -> void:
	var visible_rect := Rect2(-shift/zoom,viewport_size/zoom)
	if zoom<.42 or visible_rect.position.x > -500. or mode not in ["Political","Terrain","Ownership (polygons)","Provinces"]:
		hide()
		set_process(false)
		return
	show()
	if _sprites == null:
		var img := Image.create_from_data(1536,1536,true,Image.FORMAT_RGBA8,FileAccess.get_file_as_bytes(DIR+"precincts.bin"))
		_sprites = ImageTexture.create_from_image(img)
	var lod := int(zoom>=1.6)+int(zoom>=3.3)+int(zoom>=6.8)
	modulate.a = smoothstep(.42,.88,zoom)
	_live.visible = zoom>3.2
	_live.modulate.a = smoothstep(3.2,6.,zoom)
	_sync_process()
	if _frame.encloses(visible_rect) and _lod==lod: return
	_lod = lod
	_frame = visible_rect.grow(24.)
	queue_redraw()
	_live.queue_redraw()

func _process(delta: float) -> void:
	_phase += delta
	_timer += delta
	if _timer < .042: return
	_timer = 0.
	_live.queue_redraw()

func _sprite(p: Vector2, angle: float, radius: float, slot: int) -> void:
	var uv := Vector2(slot%6,floorf(slot/6.))*256.
	draw_set_transform(p,angle)
	var rect := Rect2(-Vector2.ONE*radius,Vector2.ONE*radius*2.)
	draw_texture_rect_region(_sprites,Rect2(rect.position+Vector2(.08,.14)*radius,rect.size),Rect2(uv,Vector2(256,256)),Color(.11,.085,.065,.37))
	draw_texture_rect_region(_sprites,rect,Rect2(uv,Vector2(256,256)))
	draw_set_transform(Vector2.ZERO)

func _draw() -> void:
	_towers.clear()
	_nearby.clear()
	_patrols.clear()
	if _sprites==null: return
	if _lod>=1:
		var lo := Vector2i((_frame.position/STRIDE).floor())
		var hi := Vector2i((_frame.end/STRIDE).floor())
		for x in range(lo.x,hi.x+1):
			for y in range(lo.y,hi.y+1):
				for s: Dictionary in _tiles.get(Vector2i(x,y),[]):
					if not _frame.has_point(s.center): continue
					var p: Vector2 = s.center
					var slot := int(s.slot)
					var road := Vector2(s.road[0],s.road[1])
					draw_line(p,road,Color("#8f7143bd"),.37)
					draw_line(p,road,Color("#dbc08cde"),.23)
					_sprite(p,s.angle,s.radius,slot)
					if _lod>=2 and (slot>=16 or slot in [2,3,5,11,14]): _nearby.append(s)
	for span: Dictionary in _areas:
		if not _frame.intersects(span.frame): continue
		_rampart(span)
	engineering.draw_sites(self,_frame,_lod)
	_sync_process()

func _sync_process() -> void:
	set_process(visible and _live.visible and (not _towers.is_empty() or not _nearby.is_empty() or not _patrols.is_empty() or not engineering.local_sites.is_empty()))

func _rampart(span: Dictionary) -> void:
	var line: PackedVector2Array = span.line
	var radius := .39+.078*float(span.grade)
	var base := Color("#6a5139") if span.earth else Color("#4b4842")
	var walk := Color("#c59b63") if span.earth else Color("#b7aa8a")
	draw_set_transform(Vector2(.28,.49))
	draw_polyline(line,Color("#2a211e45"),radius*3.4,true)
	draw_polyline(line,Color("#2a211ea9"),radius*2.35,true)
	draw_set_transform(Vector2.ZERO)
	draw_polyline(line,base,radius*2.48,true)
	draw_polyline(line,walk.lightened(.18),radius*1.94,true)
	if _lod>=1:
		draw_polyline(line,base,radius*1.22,true)
		draw_polyline(line,walk.darkened(.13),radius*.94,true)
	var arc: PackedFloat32Array = span.arc
	if _lod>=2:
		_patrols.append(span)
		var along := 0.
		for j in range(1,line.size()):
			var a := line[j-1]
			var b := line[j]
			var step := a.direction_to(b)
			var n := step.orthogonal()*radius*.87
			if not _frame.has_point(a): along = arc[j]; continue
			while along<arc[j]:
				var c := a+step*(along-arc[j-1])
				draw_line(c+n-step*.14,c+n+step*.14,walk.lightened(.35),.20)
				draw_line(c-n-step*.14,c-n+step*.14,walk.darkened(.20),.20)
				if _lod>=3: draw_line(c-n*.56,c+n*.56,Color("#694e3559"),.04)
				along+=.72
	for tower: Dictionary in span.towers:
		var at := Vector2(tower.at[0],tower.at[1])
		if not _frame.has_point(at):continue
		var slot := 33 if span.earth else 30
		var kind := int(tower.kind)
		_sprite(at,tower.angle,[1.78,2.38,3.55][kind],slot+kind)
		_towers.append(tower)

func _plume(p: Vector2, age: float, scale: float, ink: Color) -> void:
	for j in 8:
		var f := fposmod(age*.19+j*.125,1.)
		var offset := Vector2(f*(3.75+.68*sin(age*.85+3.*f)),-f*(2.5+.52*sin(f*6.+age*.42)))
		_live.draw_circle(p+scale*offset,scale*(.18+.86*f),Color(ink,ink.a*(1.-f)),true,-1.,true)

func _moving() -> void:
	engineering.moving(_live,_phase,_data)
	for s: Dictionary in _nearby:
		var p: Vector2 = s.center
		var r := float(s.radius)
		var t := _phase+p.y
		var slot := int(s.slot)
		if slot in [14,28,2,5,11,16,25,26]:
			_plume(p+Vector2(-.21,-.23).rotated(s.angle)*r,t,.72 if slot in [14,28] else .40,Color("#d6ccc185"))
		if slot>=16:
			# Lanterns glow on either side of the main entrance.
			for side in [-1,1]:
				var door := p+Vector2(side*.24,.65).rotated(s.angle)*r
				var flicker := .87+.13*sin(t*3.+side)
				_live.draw_circle(door,r*.083*flicker,Color("#ee76244b"))
				_live.draw_circle(door,.086*flicker,Color("#ffb53b"))
	for tower: Dictionary in _towers:
		var p := Vector2(tower.at[0],tower.at[1])
		var pid: String = tower.pid
		if int(_forts.get(pid,{}).get("Fort",0))<1 or _data.controller(pid)!=_data.owner(pid) or int(_data.visibility.get(pid,0))!=2:continue
		var t := _phase+p.x*.18
		if int(tower.kind)==0:
			var pulse := .15+.045*sin(t*7.)+.026*cos(t*13.)
			_live.draw_circle(p,.46,Color("#ea833748"))
			_live.draw_circle(p,pulse,Color("#ed6028"))
			_live.draw_circle(p+Vector2(.03,-.04),pulse*.6,Color("#ffdf71"))
			if fposmod(t,21.)<14.: _plume(p,t,.74,Color("#d7cdb391"))
		else:
			var post := p+Vector2(-1.,-.91).rotated(tower.angle)
			# Keep sub-unit triangles local. Area tests far west of the origin
			# lose precision with absolute coordinates on the small pennants.
			_live.draw_set_transform(post)
			var mid := Vector2(.55,.12*sin(3.*t))
			var end := Vector2(1.09,.19*sin(3.*t-1.6))
			var hem := Vector2(0,.54)
			_live.draw_colored_polygon(PackedVector2Array([Vector2.ZERO,mid,mid+hem,hem]),Color("#91301a"))
			_live.draw_colored_polygon(PackedVector2Array([mid,end,end+hem,mid+hem]),Color("#b63d21"))
			_live.draw_line(Vector2.ZERO,mid,Color("#efc469"),.08)
			_live.draw_circle(Vector2.ZERO,.10,Color("#f3cc75"))
			_live.draw_set_transform(Vector2.ZERO)
	for span: Dictionary in _patrols:
		var arc: PackedFloat32Array = span.arc
		var line: PackedVector2Array = span.line
		for k in ceili(arc[-1]/30.):
			var d := fposmod(1.16*_phase+(k+.5)*30.,arc[-1])
			var j := clampi(arc.bsearch(d),1,arc.size()-1)
			var step := line[j-1].direction_to(line[j])
			var p := line[j-1]+step*(d-arc[j-1])
			if not _frame.has_point(p):continue
			for i in 3:
				var pos := p-step*i*.42
				_live.draw_circle(pos+Vector2(.065,.11),.154,Color("#302821ad"))
				_live.draw_circle(pos,.124,Color("#902f1a") if i==0 else Color("#453f3a"))
				_live.draw_circle(pos-Vector2(.015,.05),.074,Color("#cfb575"))
