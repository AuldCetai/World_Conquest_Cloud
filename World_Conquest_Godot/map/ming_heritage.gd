extends Node2D
## Static ramparts and precincts. A moving child is the only layer updated
## between camera changes. All locations are read from the campaign survey.
const DIR := "res://data/regions/ming/"
const STRIDE := 128.
const MERLON_STEP := .72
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
var wall_ratings := {}
var _wall_phase := 0
var _early_posts := {}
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
		# Split once at district boundaries. A garrison can only light or
		# patrol its own section of the surveyed path.
		span.sections = []
		span.strip = strip
		var distances:=PackedFloat32Array([0.])
		var rect := Rect2(strip[0],Vector2.ZERO)
		var pid := ""
		var start := 0
		for j in range(1,strip.size()):
			rect = rect.expand(strip[j])
			distances.append(distances[-1]+strip[j-1].distance_to(strip[j]))
			var district: String = data.pick(strip[j-1].lerp(strip[j],.5),false)
			if district!=pid:
				if j-1>start: span.sections.append(_section(strip.slice(start,j),pid,start))
				pid=district
				start=j-1
		span.distances=distances
		span.sections.append(_section(strip.slice(start),pid,start))
		span.frame = rect.grow(8.)
		for tower: Dictionary in span.towers:
			if not _early_posts.has(tower.pid) or int(tower.kind)>int(_early_posts[tower.pid].kind):
				_early_posts[tower.pid]=tower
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

func _section(line: PackedVector2Array, pid: String, first: int) -> Dictionary:
	var arc:=PackedFloat32Array([0.])
	for i in range(1,line.size()):arc.append(arc[-1]+line[i-1].distance_to(line[i]))
	return {"line":line,"arc":arc,"pid":pid,"first":first}

func apply_state(state: Dictionary) -> void:
	var changed:=false
	if state.has("date"):
		var year:=int(state.date.get("year",1400))
		var phase:=int(year>=1436)+int(year>=1465)+int(year>=1522)+int(year>=1567)
		changed=engineering.update_year(year) or phase!=_wall_phase
		_wall_phase=phase
	if state.has("ming_wall_ratings") and wall_ratings!=state.ming_wall_ratings:
		wall_ratings=state.ming_wall_ratings.duplicate()
		changed=true
	if changed:
		queue_redraw()
		_live.queue_redraw()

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
	# Yang, Zhang & Li (2024). The opening line is a chain of isolated
	# beacons and pass compounds. Only the northeast gains early curtains.
	var extended:bool=_wall_phase>=2 or (_wall_phase==1 and span.name=="Liaoxi Watch")
	var earth:=bool(span.earth) or _wall_phase<3 or (_wall_phase==3 and int(span.grade)<3)
	if extended:
		# Width follows the surveyed fabric and era. Military gate bonuses
		# must not widen one district and expose a joint at its border.
		var grade:=mini(int(span.grade),maxi(1,_wall_phase-1))
		var first:=-1
		for section: Dictionary in span.sections:
			if int(wall_ratings.get(section.pid,0))>0:
				if first<0:first=int(section.first)
				if _lod>=2 and section.arc[-1]>4.:_patrols.append(section)
			elif first>=0:
				_curtain(span,first,section.first,grade,earth)
				first=-1
		if first>=0:_curtain(span,first,span.strip.size()-1,grade,earth)
	for tower: Dictionary in span.towers:
		if not wall_ratings.has(tower.pid):continue
		if not extended and _early_posts[tower.pid]!=tower:continue
		var at:=Vector2(tower.at[0],tower.at[1])
		if not _frame.has_point(at):continue
		var kind:=int(tower.kind)
		if not extended and kind==2:
			_pass_works(at,float(tower.angle))
		_sprite(at,tower.angle,[1.78,2.38,3.55][kind],(33 if earth else 30)+kind)
		_towers.append(tower)

func _pass_works(at: Vector2, angle: float) -> void:
	# Short rammed-earth wings leave the road under the gate unobstructed.
	draw_set_transform(at,angle)
	for side in [-1,1]:
		var wing:=PackedVector2Array([Vector2(side*1.1,0),Vector2(side*4.2,0),Vector2(side*5.8,-.72)])
		draw_polyline(wing,Color("#423428a8"),1.55,true)
		draw_polyline(wing,Color("#8b663c"),1.2,true)
		draw_polyline(wing,Color("#e0bd79"),.68,true)
		if _lod>=2:
			for j in 6:
				var post:=Vector2(side*(2.15+.37*j),-.31)
				draw_line(post,post+Vector2(0,-.34),Color("#563c27"),.16)
	draw_set_transform(Vector2.ZERO)

func _curtain(span: Dictionary, first: int, last: int, grade: int, earth: bool) -> void:
	# A stroke ends at a surveyed break or an inactive section. Keep its
	# joins, paving and shadows continuous over friendly district borders.
	var line: PackedVector2Array = span.strip
	if first!=0 or last!=line.size()-1:line=line.slice(first,last+1)
	var radius := .29+.11*float(grade)
	var base := Color("#6a5139") if earth else Color("#4b4842")
	var walk := Color("#c59b63") if earth else Color("#b7aa8a")
	draw_set_transform(Vector2(.28,.49))
	draw_polyline(line,Color("#2a211e45"),radius*3.4,true)
	draw_polyline(line,Color("#2a211ea9"),radius*2.35,true)
	draw_set_transform(Vector2.ZERO)
	draw_polyline(line,base,radius*2.48,true)
	draw_polyline(line,walk.lightened(.18),radius*1.94,true)
	if _lod>=1:
		draw_polyline(line,base,radius*1.22,true)
		draw_polyline(line,walk.darkened(.13),radius*.94,true)
	if _lod<2 or _wall_phase<3:return
	# Start each visible edge at the next multiple of a fixed distance
	# along the original survey. Culling and fog never move the pattern.
	var arc: PackedFloat32Array = span.distances
	for j in range(first+1,last+1):
		var a: Vector2 = span.strip[j-1]
		if not _frame.has_point(a):continue
		var b: Vector2 = span.strip[j]
		var step := a.direction_to(b)
		var n := step.orthogonal()*radius*.87
		for tooth in range(ceili(arc[j-1]/MERLON_STEP),ceili(arc[j]/MERLON_STEP)):
			var c := a+step*(tooth*MERLON_STEP-arc[j-1])
			draw_line(c+n-step*.14,c+n+step*.14,walk.lightened(.35),.20)
			draw_line(c-n-step*.14,c-n+step*.14,walk.darkened(.20),.20)
			if _lod>=3: draw_line(c-n*.56,c+n*.56,Color("#694e3559"),.04)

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
		if not wall_ratings.has(pid) or int(_data.visibility.get(pid,0))!=2:continue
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
