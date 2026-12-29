extends Node2D
## Static regional art uses one retained, textured mesh per visible cell.
## Only the public snapshot and the surveyed village lots control what is shown.
## The shader animates wisps, wind and courtyard activity without frame callbacks.

const STYLES := ["isles","viet","cham","hills","steppe","taiga","arctic","amur","formosa"]
const MODES := ["Political","Terrain","Provinces","Ownership (polygons)"]
const BOOK := "res://map/frontier_stampbook.bin"
const WIND := preload("res://map/frontier_hamlets.gdshader")
const CELL := 164.
const KEEP := 112
const SIDE := 1024
const COMMON := 56
const SMOKE := 57
const HORSE := 60
const WALKER := 63
# Coordinates in hundredths of the clear radius. First 12 plots are homes,
# remaining 11 are fixed production or planting sites. Local +Y is the entry.
const PLOTS := [
	# Philippine waterfront, offset tiers on piles
	[-24,44, 31,51, -49,34, 54,41, -54,6, 43,8, -38,-16, 39,-19, -21,-42, 5,-49, 29,-54, -60,-31,
	 85,-13, -13,85, -20,-84, 70,-51, -51,70, -46,-64, -86,-7, 77,18, -82,27, 13,-83, 20,82],
	# Viet quadrangle with paired inner lanes
	[-42,-13, 42,-13, -42,15, 42,15, -41,-41, 41,-41, -13,-42, 13,-42, -41,43, 41,43, -15,45, 15,45,
	 -86,1, -1,-86, 86,-1, -13,85, 27,82, 77,38, -77,-38, 38,-77, -76,40, -40,-76, 76,-40],
	# Cham double court and processional axis
	[-27,44, 27,44, -52,20, 52,20, -45,-7, 45,-7, -40,-34, 40,-34, -15,-47, 15,-47, -58,49, 58,49,
	 15,85, 81,-28, -1,-86, -82,-25, 44,-74, -46,-73, -25,82, 86,6, -84,8, -65,-46, 37,70],
	# Upland terraced village, following the slope
	[-35,30, 25,43, -57,14, 49,32, -42,-13, 46,-2, -29,-39, 31,-28, -6,-53, 21,-62, -54,-41, 58,-35,
	 -18,84, 85,12, -60,62, 22,83, -35,-79, -85,-12, 52,68, -2,-86, 54,-67, -79,35, 73,-13],
	# Tent crescents and an open stock route
	[-45,-8, 40,-11, -25,-42, 17,-40, -50,24, 48,19, -31,48, 30,42, -57,-35, 57,-31, -5,-64, 56,50,
	 16,85, 43,-75, -86,2, 86,-2, -47,-72, -24,83, -64,58, 80,31, 19,-66, -68,-14, 38,69],
	# Taiga clearings, staggered family clusters
	[-31,36, 44,-7, -43,9, 45,20, -46,-20, 23,-43, -22,-42, 50,-36, -59,43, 20,50, -63,-46, 6,-65,
	 -17,84, -86,3, 86,4, 63,59, -36,-78, 42,-75, 16,84, 81,-29, -36,64, -66,18, 72,33],
	# Tundra camp, leeward annexes
	[-50,-3, 31,27, -35,25, 57,13, -17,-47, 32,-38, -47,-33, 16,52, 53,-15, -45,53, -8,-70, 8,-42,
	 63,58, -81,30, -17,84, 36,-78, 67,-53, -48,-71, -83,-23, 86,-4, 36,78, 81,30, -79,3],
	# Amur bank, two lines of timber houses
	[-35,23, -37,-18, 42,25, 40,-18, -60,16, -61,-17, 65,11, 64,-17, -12,-46, 14,-46, -20,48, 22,49,
	 58,-64, -54,-67, -63,59, 2,-86, 64,58, -16,85, 18,84, 30,-68, -26,-69, -55,-42, -86,-2],
	# Formosan ridge, branching slate and bamboo terraces
	[-48,-6, 43,-24, -21,39, 25,36, -41,-34, 46,5, -15,-46, 10,-57, -49,23, 50,32, -31,-67, 36,-52,
	 18,84, -28,81, 85,-12, -81,-28, -62,59, -85,12, 54,67, 71,-49, 83,22, -64,-57, -5,-86],
]
const SECOND_SEAT := [58,59,18,61,20,21,22,23,62]
const STILT_HOUSE := 240
const FORGE := 8
const STORES := 72
const MARKET := 136
const SCHOOL := 200
const INDUSTRY := ["Smithy","Gunsmith","Porcelain Kiln","Cannon Foundry","Mine","Glassworks","Armory"]
const BAZAAR := ["Market","Trade Center","Caravan Station","Weavery","Luxury Weavery","Jeweler"]
const SUPPLY := ["Warehouse","Lumber Camp","Granary","Barracks","Stable","Training Ground","Post Station"]
const STUDY := ["Temple School","Academy","Courthouse","Military Academy","Library","Tax Office","Printing House"]

var mesh_builds := 0
var _data
var _towns := {}
var _tiles := {}
var _frontages := {}
var _waystations := {}
var _fort_sites := {}
var _batches := {}
var _shown := {}
var _window := Rect2i()
var _margin := 12.
var _atlas: Texture2D
var _ink: ShaderMaterial
var _levels := {}
var _dev := {}
var _observer := ""
var _epoch := 0
var _zoom := 0.
var _near := false

class Brush:
	var pts := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var frame := Transform2D.IDENTITY
	var pigment := Color.WHITE

	func mark(slot: int, center: Vector2, width: float, angle: float=0., aspect: float=1., alpha: float=1., phase: int=0) -> void:
		var first := pts.size()
		var tile := slot%64
		var base := Vector2(tile%8,floorf(float(tile)*.125))
		var split := tile<16 or (tile>=48 and tile<56)
		var unit := .5 if split else 1.
		if split:
			var sector := floori(float(slot)/64.)
			base += Vector2(sector%2,floorf(float(sector)*.5))*.5
		var plan := frame * Transform2D(angle,Vector2(width,width*aspect),0.,center)
		var tint := Color(pigment,alpha)
		# The inner crop prevents a neighbouring stamp being chosen in vertex().
		for p: Vector2 in [Vector2.ZERO,Vector2.RIGHT,Vector2.DOWN,Vector2.ONE]:
			pts.append(plan*(p-Vector2(.5,.5)))
			uvs.append(Vector2(float(phase%127),0.)+(base+(p*.96875+Vector2(.015625,.015625))*unit)*.125)
			colors.append(tint)
		for k in [0,1,2,2,1,3]: indices.append(first+k)

	func finish() -> ArrayMesh:
		if indices.is_empty(): return null
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_INDEX] = indices
		var shape := ArrayMesh.new()
		shape.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		return shape

static func _xy(p: Array) -> Vector2:
	return Vector2(p[0],p[1])

func configure(data) -> void:
	name = "FrontierHamlets"
	hide()
	_data = data
	_towns = {}
	_tiles.clear()
	_frontages.clear()
	_waystations.clear()
	_fort_sites = {}
	_batches.clear()
	_shown.clear()
	_levels = {}
	_dev = {}
	_observer = ""
	_atlas = null
	_window = Rect2i()
	_margin = 12.
	_epoch = 0
	_zoom = 0.
	_near = false
	mesh_builds = 0
	queue_redraw()
	if data==null: return
	var roads := {}
	for region: Dictionary in data.modules:
		if region.get("id","") in ["frontier","southern"]:
			_towns.merge(region.get("towns",{}))
			_waystations.merge(region.get("waystations",{}))
			_fort_sites.merge(region.get("fort_sites",{}))
			roads.merge(region.get("road_paths",{}))
			for dock: Dictionary in region.get("harbors",[]):
				var pid := str(dock.province)
				if _towns.has(pid):
					var delta := _xy(dock.point)-_xy(_towns[pid].site)
					if delta.length_squared()>.01: _frontages[pid] = Vector2.DOWN.angle_to(delta)
	if _towns.is_empty(): return
	_ink = ShaderMaterial.new()
	_ink.shader = WIND
	material = _ink
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for id: String in _towns:
		var info: Dictionary = _towns[id]
		var point := _xy(info.site)
		if not _frontages.has(id) and roads.has(id):
			for path: Array in roads[id]:
				if path.size()<2: continue
				var head := _xy(path[0])
				var at_start := head.distance_squared_to(point)<.01
				if not at_start and _xy(path[-1]).distance_squared_to(point)>.01: continue
				var delta := _xy(path[1 if at_start else -2])-point
				if delta.length_squared()>.01:
					_frontages[id] = Vector2.DOWN.angle_to(delta)
					break
		var key := Vector2i((point/CELL).floor())
		if not _tiles.has(key): _tiles[key] = []
		_tiles[key].append(id)
		for stop: Array in _waystations.get(id,[]):
			_margin = maxf(_margin,point.distance_to(_xy(stop))+3.)
		for tree: Array in info.get("grove",[]):
			_margin = maxf(_margin,point.distance_to(_xy(tree))+3.)

func _read_atlas() -> void:
	var source := FileAccess.open(BOOK,FileAccess.READ)
	if not source or source.get_length()!=5592404:
		push_error("Missing or damaged frontier atlas. Rebuild with map/frontier_stampbook.gd")
		return
	var book := Image.create_from_data(SIDE,SIDE,true,Image.FORMAT_RGBA8,source.get_buffer(source.get_length()))
	_atlas = ImageTexture.create_from_image(book)

func apply_snapshot(state: Dictionary, development: Dictionary, patch: Dictionary={}) -> void:
	if _tiles.is_empty(): return
	var owner := str(state.get("player_tag",_observer))
	var partial := _epoch>0 and _observer==owner and not patch.is_empty()
	_levels = state.get("settlement_buildings",_levels if owner==_observer else {})
	_dev = development
	_observer = owner
	# Only cached cells become stale. Off-screen changes are reconciled on
	# entry, so neither the timer nor a sight change scans every province.
	var redraw := false
	if partial:
		var changed := {}
		for id: String in patch:
			if not _towns.has(id): continue
			var key := Vector2i((_xy(_towns[id].site)/CELL).floor())
			if changed.has(key): continue
			changed[key] = true
			if _batches.has(key): _batches[key].epoch = -1
			if _shown.has(key) and _sync(key): redraw = true
	else:
		_epoch += 1
		for key: Vector2i in _shown:
			if _sync(key): redraw = true
	if redraw: queue_redraw()

func set_camera(zoom: float, offset: Vector2, viewport: Vector2, mode: String) -> void:
	if _tiles.is_empty(): return
	if zoom<=1.3 or mode not in MODES:
		hide()
		_window = Rect2i()
		_shown.clear()
		return
	if zoom!=_zoom:
		modulate.a = smoothstep(1.3,3.8,zoom)
		_ink.set_shader_parameter("life",smoothstep(6.5,13.,zoom))
		_zoom = zoom
	var area := Rect2(-offset/zoom,viewport/zoom).grow(_margin)
	var lo := Vector2i((area.position/CELL).floor())
	var hi := Vector2i((area.end/CELL).floor())
	var window := Rect2i(lo,hi-lo+Vector2i.ONE)
	var near := zoom>(3.1 if _near else 3.6)
	if window==_window and near==_near: return
	_near = near
	_window = window
	_shown.clear()
	for y in range(lo.y,hi.y+1):
		for x in range(lo.x,hi.x+1):
			var key := Vector2i(x,y)
			if not _tiles.has(key): continue
			_shown[key] = true
			_sync(key)
			# Touch this batch so revisiting a coastline does not rebuild it.
			var batch: Dictionary = _batches[key]
			_batches.erase(key)
			_batches[key] = batch
	if _batches.size()>KEEP:
		for key: Vector2i in _batches.keys():
			if _batches.size()<=KEEP: break
			if not _shown.has(key): _batches.erase(key)
	visible = not _shown.is_empty()
	if visible and _atlas==null: _read_atlas()
	queue_redraw()

func _sync(key: Vector2i) -> bool:
	var batch: Dictionary = _batches.get(key,{})
	if batch.is_empty():
		batch = {"epoch":-1,"revision":{},"meshes":{}}
		_batches[key] = batch
	if int(batch.epoch)!=_epoch:
		var next := {}
		for id: String in _tiles[key]:
			if int(_data.visibility.get(id,0))!=2: continue
			var tag := str(_data.provinces.get(id,{}).get("owner","Neutral"))
			if tag in ["","Neutral"]:
				next[id] = [-1,0,{}]
				continue
			var v := int(_dev.get(id,0))
			var tier := int(v>=3)+int(v>=6)+int(v>=10)
			var built: Dictionary = _levels.get(id,{})
			# Public ledgers are immutable, compare by value to avoid unrelated
			# district edits causing camera stutters.
			next[id] = [tier,0 if _fort_sites.has(id) else int(built.get("Fort",0)),built]
		batch.epoch = _epoch
		if batch.revision!=next:
			batch.revision = next
			batch.meshes.clear()
	if batch.meshes.has(_near): return false
	var brush := Brush.new()
	for id: String in batch.revision:
		_paint(brush,_towns[id],batch.revision[id],id)
	batch.meshes[_near] = brush.finish()
	if not brush.pts.is_empty(): mesh_builds += 1
	return true

func _draw() -> void:
	if _atlas==null: return
	for key: Vector2i in _shown:
		var mesh: ArrayMesh = _batches[key].meshes.get(_near)
		if mesh!=null: draw_mesh(mesh,_atlas)

static func _built(levels: Dictionary, kinds: Array) -> bool:
	for kind: String in kinds:
		if int(levels.get(kind,0))>0: return true
	return false

static func _lot(plan: Array,index: int) -> Vector2:
	return Vector2(plan[index*2],plan[index*2+1])*.01

static func _housing(col: int, variant: int) -> int:
	if col==8: return STILT_HOUSE + variant
	return col+variant*64

static func _heading(col: int, at: Vector2) -> float:
	match col:
		0: return .24*at.x-.08
		1: return PI*.5 if absf(at.x)>absf(at.y) else 0.
		2: return PI*.5 if absf(at.y)<.34 else 0.
		3: return -.34+at.y*.18
		7: return PI*.5 if absf(at.y)<.34 else .05
		8: return -.2+at.x*.33
		_: return at.angle()+PI*.5

static func _lane(b: Brush, a: Vector2, dest: Vector2, width: float, opacity: float) -> void:
	var span := dest-a
	var length := span.length()
	if length<.05: return
	b.mark(COMMON,a+span*.5,length*1.41,span.angle(),width/length,opacity)

func _paint(b: Brush, site: Dictionary, status: Array, id: String="") -> void:
	var tier: int = status[0]
	var fort: int = status[1]
	var built: Dictionary = status[2]
	var col := maxi(0,STYLES.find(site.style))
	var local := 3 if col==8 else col
	var point := _xy(site.site)
	var key := absi(int(site.seed))
	var capital := bool(site.get("capital",false)) and tier>=0
	var camp := tier<0
	var scale_factor := clampf(float(site.get("scale",1.)),.35,1.5)
	var district: Dictionary = _data.provinces.get(id,{})
	# A small council grows into the normal settlement art with development.
	if tier >= 0 and tier < 2 and district.has("community_home") and district.community_home == district.get("owner",""):
		scale_factor *= .57 if tier == 0 else .78
	var radius := minf(float(site.site[4])*.72,minf(9.,(8.8 if capital else 5.4+float(key%22)*.1)*scale_factor))
	b.pigment = Color.WHITE
	b.frame = Transform2D.IDENTITY
	if _near:
		# Rural waystations share the village's visibility and tile cache.
		for stop: Array in _waystations.get(id,[]):
			var post := _xy(stop)
			var facing := float(stop[2])+PI*.5
			b.mark(COMMON,post,3.8,facing,.81,.61)
			b.mark(_housing(col,key%4),post,2.14,facing,.91)
			b.mark(HORSE,post+Vector2.from_angle(facing)*1.12,.86,facing,1.,1.,key)
		var i := 1
		for tree: Array in site.get("grove",[]):
			var phase := (key+i*23)%127
			var size := (.9+float(phase%16)*.082)*(.68 if col in [4,6] else 1.)
			b.mark((40 if phase%5==1 else 32)+local,_xy(tree),size,float(phase)*.22,1.,.96,phase)
			i += 1
	if radius<.18 or (camp and not site.get("camp",false) and not district.get("local_camp",false)): return
	if camp: radius *= .69
	var angle := (float(key%97)-48.)*.012
	if _frontages.has(id): angle = float(_frontages[id])
	elif col not in [1,2]: angle += float(int(key/97.)%8)*PI*.25
	var hand := 1. if key%2==0 else -1.
	b.frame = Transform2D(angle,Vector2(hand*radius,radius),0.,point)
	var center := Vector2(0.,-.035)
	var seat := capital or tier>=2 or (tier>=0 and key%4==0)
	var seat_slot := _housing(col,int(key/7.)%4)
	if seat:
		seat_slot = int(SECOND_SEAT[col]) if col==8 or key%3==0 else 16+col
	var seat_size := (.673 if seat else .53) if fort<=0 else .60
	if not _near:
		b.mark(seat_slot,center,seat_size*1.15)
		if fort>0: b.mark(24+local,center,.95)
		return
	b.mark(COMMON,center,2.,angle*.44,.96,.53 if camp else .78)
	var plan: Array = PLOTS[col]
	var thin := col in [5,6]
	var lots := 2 if camp else (3 if thin else 5)+2*tier+int(capital)
	var rng := RandomNumberGenerator.new()
	rng.seed = key
	var lanes := col not in [4,5,6]
	var port := int(built.get("Harbor",0))>0
	# Keep the approach clear. Lanes run through each plan's common ground.
	_lane(b,Vector2.ZERO,Vector2(0.,.86),.066,.80)
	match col:
		0:
			_lane(b,Vector2(-.66,.19),Vector2(.0,.27),.066,.68)
			_lane(b,Vector2(.0,.27),Vector2(.67,.19),.066,.7)
			_lane(b,Vector2(-.53,-.29),Vector2(.57,-.39),.045,.58)
		1,2:
			for side in [-.31,.31]:
				_lane(b,Vector2(side,-.62),Vector2(side,.61),.043,.76)
				_lane(b,Vector2(-.57,side),Vector2(.57,side),.034,.62)
		3,8:
			for y in [-.29,.33]:
				_lane(b,Vector2(-.65,y+.11),Vector2(.61,y-.1),.065,.66)
		7:
			_lane(b,Vector2(-.81,.01),Vector2(.81,.02),.085,.76)
			_lane(b,Vector2(-.55,-.33),Vector2(.53,-.31),.057,.54)
	for j in lots:
		var index := (j*5+int(key/11.))%12
		var loc := _lot(plan,index)
		if fort>0:
			# Unsurveyed outposts have an inner defence instead. Reserve its
			# corner towers and leave an open gate on the local approach.
			var arc := TAU*(float(index)+.5)/12.
			var span := .646 if lanes and index%3==1 else .528
			loc = center+Vector2.from_angle(arc)*span
		var rot := _heading(col,loc)+rng.randf_range(-.117,.117)
		var width := rng.randf_range(.233,.286) if fort<=0 else rng.randf_range(.20,.24)
		var variant := rng.randi_range(0,3)
		if col==8:
			# Raised woven walls near the water, slate in the upland interior.
			if j%3!=2: variant = (1+variant%2) if site.get("port",false) else (variant%2)*3
		var slot := _housing(col,variant)
		b.mark(COMMON,loc,.416,rot,.88,.36)
		if not lanes and not camp: _lane(b,loc*.43,loc,.08,.51)
		b.pigment = Color(1.,.98,.96).darkened(rng.randf_range(.0,.13))
		b.mark(slot,loc,width,rot,rng.randf_range(.85,1.03))
		b.pigment = Color.WHITE
	b.mark(seat_slot,center,seat_size)
	if fort>0: b.mark(24+local,center,.931)
	if camp: return
	var trade := _built(built,BAZAAR)
	var workshop := _built(built,INDUSTRY)
	var fields := int(built.get("Farm",0))+int(built.get("Irrigated Rice",0))
	var works := [FORGE+col,STORES+col,MARKET+col,SCHOOL+col]
	if col==8: works = [244,245,246,247]
	var plots := [48+local if fields>0 or col==4 else -1,works[2] if trade else -1,
		works[0] if workshop else -1,works[1] if _built(built,SUPPLY) else -1,
		176+local if port or int(built.get("Fishery",0))>0 else -1,works[3] if _built(built,STUDY) else -1,
		112+local if fields>=4 else -1,_housing(col,2) if tier>=2 else -1,_housing(col,3) if tier>=3 else -1]
	for j in 11:
		var index := 12+(j+key%11)%11
		var at := _lot(plan,index)
		var stamp: int = int(plots[j]) if j<plots.size() else -1
		var direction := _heading(col,at)
		if stamp>=0:
			b.mark(COMMON,at*.94,.445,direction,.84,.42)
			b.mark(stamp,at,.29,direction,.81)
			if j==2: b.mark(SMOKE,at,.189,-angle,1.,.53,key)
		elif index%4!=3:
			b.mark(32+local,at,.24,direction,1.,.93,index*8+key)
	if radius<1.8: return
	if not (seat and col in [1,2]):
		b.mark(SMOKE,center+Vector2(.013,-.03),.184,-angle,1.,.38,key+37)
	if col==4 and not capital and tier<2:
		b.mark(HORSE,Vector2(-.025,.69),.169,-angle,1.,1.,key)
	elif trade or capital or col==4:
		b.mark(WALKER,Vector2(.0,.43),.10,-angle,1.,1.,key)

func set_motion_enabled(enabled: bool) -> void:
	if _ink != null: _ink.set_shader_parameter("motion_enabled", enabled)
