extends Node2D
## Retained, strictly overhead harbor plans. The offline baker reserves the
## largest sea and land footprints and supplies a road-aligned driveway.
const DATA := "res://data/scenarios/japan_1400/harbors.json"
const FrontierQuay = preload("res://map/frontier_quays.gd")
var _regional: FrontierQuay
const FEATHER := 0.065
var records: Array[Dictionary] = []
var levels := {}
var islands := {}
var settlements := {}
var active := false
var mesh_builds := 0
var plan_builds := 0
var motion_enabled := true
var _mode := "Political"
var _zoom := 1.0
# Unbuilt ferry landings have a short public lane, never a free harbor.
var _ferry_sites := {}
var _visible_landings := {}
var _observer := ""
var _buildings := {}
var _data
var _plans := {}
# Keep drawing local. One newly built jetty used to re-upload every
# coastline, including all the waypoints and signs in distant regions.
const PAGE := 448.
var _pages := {}
var _surfaces := {}
var _coverage: ShaderMaterial
var _root: Node2D
var _life: Node2D
var _batch: MeshInstance2D
var page_builds := 0
var _fishing: MeshInstance2D
var _letters: Node2D
var _type: SystemFont
var _vertices := PackedVector2Array()
var _uv := PackedVector2Array()
var _colors := PackedColorArray()
var _indices := PackedInt32Array()
var _frame := Transform2D.IDENTITY
var _tier := 0

func configure(data) -> void:
	_data = data
	if is_instance_valid(_root):
		remove_child(_root)
		_root.queue_free()
	_root = null
	_batch = null
	_life = null
	_pages.clear()
	_surfaces.clear()
	page_builds = 0
	_fishing = null
	_letters = null
	records.clear()
	_ferry_sites.clear()
	_visible_landings.clear()
	levels.clear()
	islands.clear()
	settlements.clear()
	_plans.clear()
	_observer = ""
	_buildings = {}
	mesh_builds = 0
	plan_builds = 0
	var by_province := {}
	if data != null and data.scenario.get("id") == "japan_1400":
		var added: Dictionary = data._read_json("res://data/scenarios/japan_1400/coastal_ports.json")
		for row: Dictionary in added.get("harbors",[]):
			if data.provinces.has(row.province):by_province[row.province]=row
		var source: Dictionary = data._read_json(DATA)
		if int(source.get("schema",0)) == 1 and source.get("map_id") == "japan_1400":
			for row: Dictionary in source.harbors:
				if data.provinces.has(row.province):
					by_province[row.province] = row
		for region: Dictionary in data.modules:
			for id: String in region.get("ferry_approaches", []):
				_ferry_sites[id] = true
			for row: Dictionary in region.get("harbors", []):
				if data.provinces.has(row.province):
					by_province[row.province] = row
	# Merged districts can inherit several surveys. Match the last-record
	# selection used by regional architecture, and emit the port only once.
	records.assign(by_province.values())
	for row: Dictionary in records:
		var page := Vector2i((Vector2(row.point[0], row.point[1]) / PAGE).floor())
		if not _pages.has(page): _pages[page] = []
		_pages[page].append(row)
	active = not records.is_empty()
	_update_visibility()

func apply_snapshot(state: Dictionary, visibility_changed: bool = false) -> void:
	if not active:
		return
	var observer := str(state.get("player_tag",_observer))
	var buildings: Dictionary = state.get("settlement_buildings",{} if observer != _observer else _buildings)
	if not visibility_changed and observer == _observer and buildings == _buildings:
		return
	_observer = observer
	_buildings = buildings
	var next_landings := {}
	var next := {}
	var next_islands := {}
	var next_settlements := {}
	for row: Dictionary in records:
		var pid: String = row.province
		if int(_data.visibility.get(pid,0)) != 2:
			continue
		if _ferry_sites.has(pid): next_landings[pid] = true
		var built: Dictionary = buildings.get(pid,{})
		var level := clampi(int(built.get("Harbor",0)),0,10)
		if level > 0:
			next[pid] = level
		if int(built.get("Artificial Island",0)) > 0:
			next_islands[pid] = 1
			# This flag comes from the campaign, never from a client-side timer.
			var stage := clampi(int(built.get("Dutch Settlement",0)),0,3)
			if stage>0:
				next_settlements[pid] = stage
	if next != levels or next_islands != islands or next_settlements != settlements or next_landings != _visible_landings:
		_visible_landings = next_landings
		levels = next
		islands = next_islands
		settlements = next_settlements
		_rebuild()
	if is_instance_valid(_fishing):
		_fishing.refresh(_data,levels)
	_update_visibility()

func set_map_mode(mode: String) -> void:
	_mode = mode
	_update_visibility()

func set_zoom(zoom: float) -> void:
	_zoom = zoom
	_update_visibility()

func _update_visibility() -> void:
	var opacity := smoothstep(2.0,6.0,_zoom)
	visible = active and (not levels.is_empty() or not islands.is_empty() or not _visible_landings.is_empty()) and opacity > .001
	modulate = Color(1,1,1,opacity)
	if is_instance_valid(_fishing): _fishing.set_zoom(_zoom)
	if is_instance_valid(_life): _life.set_view(_zoom, _mode, motion_enabled)

func _create_root() -> void:
	_root = Node2D.new()
	_root.name = "CoastalHarbors"
	add_child(_root)
	_coverage = ShaderMaterial.new()
	_coverage.shader = preload("res://map/japan_plan_coverage.gdshader")
	_letters = Node2D.new()
	_letters.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_letters.draw.connect(_draw_signs)
	_root.add_child(_letters)
	_fishing = preload("res://map/japan_fishing.gd").new()
	_fishing.motion_enabled = motion_enabled
	_root.add_child(_fishing)
	_life = preload("res://map/quay_life.gd").new()
	_root.add_child(_life)

func _rebuild() -> void:
	if not is_instance_valid(_root): _create_root()
	for page: Vector2i in _pages:
		var dirty := false
		for row: Dictionary in _pages[page]:
			var pid: String = row.province
			var level := int(levels.get(pid,0))
			var island := islands.has(pid)
			var stage := int(settlements.get(pid,0))
			if level == 0 and not island and not _visible_landings.has(pid):
				if _plans.erase(pid): dirty = true
				continue
			var plan: Dictionary = _plans.get(pid,{})
			if plan.get("level") != level or plan.get("island") != island or plan.get("stage") != stage:
				_plans[pid] = _plan(row,level,island,stage)
				dirty = true
		if dirty: _upload_page(page)
	_batch = _surfaces.values()[0] if not _surfaces.is_empty() else null
	_letters.queue_redraw()
	mesh_builds += 1

func _upload_page(page: Vector2i) -> void:
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var active_docks: Array[Dictionary] = []
	for row: Dictionary in _pages[page]:
		var plan: Dictionary = _plans.get(row.province,{})
		if plan.is_empty(): continue
		# The artificial island occupies the same footprint and has no long pier.
		if not plan.island and plan.level > 0: active_docks.append(row)
		var offset: int = vertices.size() - plan.base
		if offset != 0:
			var shifted: PackedInt32Array = plan.indices
			for j in shifted.size(): shifted[j] += offset
			plan.indices = shifted
			plan.base = vertices.size()
		indices.append_array(plan.indices)
		vertices.append_array(plan.vertices)
		uvs.append_array(plan.uv)
		colors.append_array(plan.colors)
	var batch: MeshInstance2D = _surfaces.get(page)
	if vertices.is_empty():
		if batch != null:
			_surfaces.erase(page)
			_root.remove_child(batch)
			batch.queue_free()
	else:
		if batch == null:
			batch = MeshInstance2D.new()
			batch.material = _coverage
			_surfaces[page] = batch
			_root.add_child(batch)
			_root.move_child(batch, 0)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = indices
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		batch.mesh = mesh
	_life.refresh_page(page, active_docks, levels)
	page_builds += 1

# Small convex pieces use one fan. Colors are baked into the retained mesh.
func _face(points: PackedVector2Array, tint: Color, mask := PackedVector2Array()) -> void:
	var base := _vertices.size()
	_vertices.append_array(_frame * points)
	# Leave shared roof facets opaque. Feathering an internal seam
	# would show the surface below it.
	if mask.is_empty(): mask.resize(points.size())
	_uv.append_array(mask)
	for i in points.size():
		_colors.append(tint)
		if i >= 2:
			_indices.append(base)
			_indices.append(base+i-1)
			_indices.append(base+i)

func _rect(x: float, y: float, w: float, h: float, tint: Color) -> void:
	var pad := FEATHER / _frame.x.length()
	var half := Vector2(w,h)*.5
	var span := half + Vector2.ONE*pad
	var mask := span / half
	var center := Vector2(x,y)
	var flip := Vector2(1,-1)
	_face(PackedVector2Array([center-span,center+span*flip,center+span,center-span*flip]),tint,
		PackedVector2Array([-mask,mask*flip,mask,-mask*flip]))

func _strip(path: Array, width: float, tint: Color, inset := 0) -> void:
	var last := path.size()-1-inset
	var half_width := width*.5 + FEATHER
	var side_uv := Vector2(half_width*2.0/width,0)
	var mask := PackedVector2Array([-side_uv,side_uv,side_uv,-side_uv])
	var a := Vector2.ZERO
	var b := Vector2.ZERO
	for i in range(inset,last+1):
		var p := Vector2(path[i][0],path[i][1])
		var prev := Vector2(path[maxi(i-1,0)][0],path[maxi(i-1,0)][1])
		var next := Vector2(path[mini(i+1,path.size()-1)][0],path[mini(i+1,path.size()-1)][1])
		var side := prev.direction_to(next).orthogonal() * half_width
		if i > inset:
			_face(PackedVector2Array([a,b,p+side,p-side]),tint,mask)
		a = p-side
		b = p+side

func _pier(x: float, base: float, tip: float, width: float) -> void:
	var length := tip-base
	var mid := (base+tip)*.5
	var timber := _regional.wood if _regional else Color("#c79a5e")
	var plank := timber.lightened(.20) if _regional else Color("#dcaf74")
	_rect(x+.07,mid+.06,width+.14,length+.09,Color("#26363695"))
	_rect(x,mid,width+.08,length+.07,Color("#51371d"))
	_rect(x,mid,width,length,timber.darkened(.24) if _regional else Color("#ac8050"))
	var steps := ceili(length/.17)
	for i in steps:
		var y := base + length * (i+.5) / steps
		_rect(x,y,width-.03,.81*length/steps,timber if i%3 else plank)
	for sign_x in [-1,1]:
		var edge: float = x + sign_x*width*.5
		_rect(edge,mid,.055,length,Color("#7e5736"))
		var posts := ceili(length/.68)
		for i in range(posts+1):
			var y := base + length*i/posts
			_rect(edge,y,.13,.14,Color("#503622"))
			_rect(edge-.01,y-.01,.085,.085,Color("#efd6a4") if _tier>=7 else Color("#cfa673"))

func _warehouse(x: float, y: float, w: float, h: float, red: bool) -> void:
	if _regional:
		_regional.store(self,Vector2(x,y),Vector2(w,h),red)
		return
	# Hip roofs with long ridge tiles, eaves and raised end caps, seen vertically.
	_rect(x+.09,y+.09,w+.12,h+.12,Color("#38241787"))
	_rect(x,y,w+.05,h+.05,Color("#382d27"))
	_rect(x,y,w,h,Color("#cba46a"))
	var tile := Color("#a34e32") if red else Color("#52616a")
	var a := Vector2(x-w*.48,y-h*.46)
	var b := Vector2(x+w*.48,y-h*.46)
	var c := Vector2(x+w*.48,y+h*.46)
	var d := Vector2(x-w*.48,y+h*.46)
	var left := Vector2(x-w*.29,y)
	var right := Vector2(x+w*.29,y)
	_face(PackedVector2Array([a,b,right,left]),tile.lightened(.23))
	_face(PackedVector2Array([left,right,c,d]),tile.darkened(.24))
	_face(PackedVector2Array([a,left,d]),tile)
	_face(PackedVector2Array([b,c,right]),tile.darkened(.1))
	_rect(x,y,w*.73,.095,Color("#24282a"))
	_rect(x,y-.03,w*.73,.05,Color("#b4b2a1"))
	for s in [-1,1]:
		_rect(x+s*w*.34,y,.105,.15,Color("#e4bf70") if _tier>=9 else Color("#383b3b"))

func _hull(shape: PackedVector2Array, color: Color) -> void:
	# An interior fan lets a single interpolant measure distance to each
	# hull facet, including the tapered bow, without another draw call.
	var points := PackedVector2Array([Vector2.ZERO])
	var mask := PackedVector2Array([Vector2.ZERO])
	for i in range(-1,shape.size()):
		points.append(shape[i]*1.35)
		mask.append(Vector2(1.35,0))
	_face(points,color,mask)

func _ship(x: float, y: float, size: float, angle: float, sail: bool) -> void:
	var saved := _frame
	_frame = saved * Transform2D(angle,Vector2.ONE*size,0.,Vector2(x,y))
	if _regional:
		_regional.boat(self,sail)
		_frame = saved
		return
	var hull := PackedVector2Array([Vector2(-.18,-.78),Vector2(.18,-.78),Vector2(.27,-.32),
		Vector2(.27,.29),Vector2(.16,.59),Vector2(0,.84),Vector2(-.16,.59),Vector2(-.27,.29),Vector2(-.27,-.32)])
	_hull(Transform2D(0.,Vector2(1.21,1.08),0.,Vector2(.055,.04))*hull,Color("#164245bf"))
	_hull(hull,Color("#502f1c"))
	_hull(Transform2D(0.,Vector2(.74,.87),0.,Vector2.ZERO)*hull,Color("#c1884a"))
	_rect(0,-.45,.32,.27,Color("#60381f"))
	for row in 4:
		_rect(0,-.21+.18*row,.37,.075,Color("#e5bf7c"))
	if sail:
		_rect(0,-.08,.055,1.36,Color("#6b432a"))
		_rect(.025,.01,.77,.42,Color("#805632"))
		_rect(0,-.03,.73,.38,Color("#fff0cb"))
		_rect(0,.09,.69,.07,Color("#d2b988"))
		_rect(0,-.08,.13,.13,Color("#a13924"))
	_frame = saved

func _plan(row: Dictionary, level: int, island: bool = false, stage: int = 0) -> Dictionary:
	_vertices = PackedVector2Array()
	_uv = PackedVector2Array()
	_colors = PackedColorArray()
	_indices = PackedInt32Array()
	_tier = level
	_frame = Transform2D.IDENTITY
	# Only new regional quays opt in. Authored trading islands keep their own art.
	if level > 0 and not island and _data != null:
		var district: Dictionary = _data.provinces.get(row.province,{})
		if district.get("region_pack","") in ["frontier","southern"]:
			_regional = FrontierQuay.new(district)
	var board := Transform2D.IDENTITY
	_shore(row,level,island)
	if island:
		board = _trading_island(row.narrow,stage)
	elif level>0:
		_docks(level,row.narrow)
	_regional = null
	plan_builds += 1
	return {"level":level, "island":island, "stage":stage, "board":board,
		"vertices":_vertices, "uv":_uv, "colors":_colors, "indices":_indices, "base":0}

# Module quays have a permanent .295-wide public road with .06 shoulders.
# Fit roofs to its actual approach inside the dry yard surveyed by port_bounds.
# This runs once when a retained plan changes, never during pan or zoom.
func _quay_stores(row: Dictionary, level: int, island: bool) -> Array[Rect2]:
	var stores: Array[Rect2] = []
	if level < 2 or row.narrow: return stores
	var size := float(row.scale)
	var origin := Vector2(row.point[0], row.point[1])
	var pad := FEATHER / size
	var clearance := .23 / size # .2075 plus space for joins on the curved strip
	var back := -1.58
	var front := -.74 if island else -.45 # clear the trading island guardhouse
	var left := -.36 - pad
	var right := .43 + pad
	var town := Vector2.ZERO
	var a := Vector2.ZERO
	for i in row.connector.size():
		var xy: Array = row.connector[i]
		var b := (Vector2(xy[0], xy[1]) - origin).rotated(-float(row.angle)) / size
		if i == 0:
			town = b
		elif maxf(a.y, b.y) >= back-clearance and minf(a.y, b.y) <= front+clearance:
			# Clip oblique segments before projecting their occupied horizontal
			# interval. The rest of a long approach lies well outside this yard.
			var x0 := a.x
			var x1 := b.x
			if absf(b.y-a.y) > .00001:
				x0 = lerpf(a.x,b.x,clampf((back-clearance-a.y)/(b.y-a.y),0.,1.))
				x1 = lerpf(a.x,b.x,clampf((front+clearance-a.y)/(b.y-a.y),0.,1.))
			left = minf(left,minf(x0,x1)-clearance)
			right = maxf(right,maxf(x0,x1)+clearance)
		a = b
	# Keep the town end of very short island approaches free of new roofs.
	var core := minf(2.5/size,.60*town.length())
	var dy := absf(town.y-clampf(town.y,back,front))
	if dy < core:
		var dx := sqrt(core*core-dy*dy)
		left = minf(left,town.x-dx)
		right = maxf(right,town.x+dx)
	# _warehouse extends .025 past the top/left and its shadow .15 past
	# the bottom/right. Both have a fixed world-space antialias margin.
	var trim := .175 + 2.*pad
	var minimum := trim + .39
	var bays := [Vector2(-2.28,left),Vector2(right,2.28)]
	if 2.28-right > 2.28+left: bays.reverse()
	var second: Vector2 = bays[1]
	var split := level >= 7 or (level >= 4 and second.y-second.x < minimum)
	for i in 2:
		var bay: Vector2 = bays[i]
		var available := bay.y-bay.x
		if available < minimum or (i == 1 and level < 4): continue
		var count := 2 if i == 0 and split and available >= 2.*minimum+.015 else 1
		var step := available/count
		var w := minf(1.48,step-trim-(.015 if count == 2 else 0.))
		var h := minf(front-back-trim,.36+w*.42)
		for slot in count:
			var center := Vector2(bay.x+(slot+.5)*step,(front+back)*.5)-Vector2.ONE*.0625
			var extent := Vector2(w,h)
			stores.append(Rect2(center-extent*.5,extent))
	return stores

func _shore(row: Dictionary, level: int, island: bool = false) -> void:
	var size := float(row.scale)
	var lane := .15 * minf(1.,size*1.35)
	if not row.get("public_road",false):
		_strip(row.connector,lane+.02,Color("#72553196"))
		_strip(row.connector,lane*.75,Color("#d0b386"))
	for span: Array in row.spans:
		_strip(span,.34,Color("#64432c"))
		_strip(span,.22,Color("#c4985f"))
	if level == 0 and not island:
		# Extend only the last half-unit to the landing, without warehouses or a pier.
		_strip([row.connector[-1], row.point], lane*.75, Color("#d0b386"))
		return
	var inset := maxi(0,5-level) if not row.narrow else 0
	_strip(row.shoreline,.48*size,Color("#524936"),inset)
	_strip(row.shoreline,.35*size,Color("#b3ae94") if level>=5 else Color("#b58c58"),inset)
	_frame = Transform2D(row.angle,Vector2.ONE*size,0.,Vector2(row.point[0],row.point[1]))
	if not row.narrow:
		var w := minf(4.44,1.52+.58*level)
		_rect(0,-.42,w,.84,Color("#967044b5"))
		_rect(0,-.39,w-.12,.64,Color("#c9ae80"))
		if _regional or row.get("public_road",false):
			# Use the surveyed approach even for private landing lanes.
			var stores := _quay_stores(row,maxi(level,2),island)
			for i in stores.size():
				var rect := stores[i]
				var center := rect.get_center()
				var footprint := rect.size * (.78 if _regional and level == 1 else 1.)
				_warehouse(center.x,center.y,footprint.x,footprint.y,i==2 or (i==1 and level>=8))
		else:
			if level >= 2:
				_warehouse(-1.22,-.83,1.36,.79,false)
			if level >= 4:
				_warehouse(1.30,-.91,1.58,.95,level>=8)
			if level >= 7:
				_warehouse(-.06,-1.23,.71,.60,true)
		for i in mini(6,level):
			var x := -.52-.26*(i%3)
			var y := -.32+.21*floorf(i/3.)
			_rect(x,y,.23,.21,Color("#754321"))
			_rect(x-.012,y-.012,.16,.15,Color("#dfad67"))

func _docks(level: int, narrow: bool) -> void:
	var reach := 1.76+level*.24
	if level >= 3:
		_rect(-.87,.67,2.1,.46,Color("#654627"))
		_rect(-.87,.67,2.1,.32,Color("#cf9e60"))
		_pier(-1.76,.49,1.45+.19*level,.34)
	if level >= 5:
		_rect(.92,.67,2.15,.46,Color("#654627"))
		_rect(.92,.67,2.15,.32,Color("#cf9e60"))
		_pier(1.82,.49,1.18+.23*level,.39)
	_pier(0,-.66,reach,.34+.024*level)
	if narrow and level>=3:
		_warehouse(-.97,.65,1.23,.66,false)
		if level>=6:
			_warehouse(1.12,.65,1.30,.66,true)
	_ship(.65,1.58+.07*level,.71+.05*level,-.056,level>=5)
	if level>=3:
		_ship(-1.15,1.89+.03*level,.85,.094,false)
	if level>=5:
		_ship(-2.45,1.62,1.12,-.14,true)
	if level>=6:
		_ship(2.48,1.55+.10*level,1.10,.06,level>=8)
	if level>=7:
		_ship(-.64,reach-.29,.86,-.05,true)
	if level>=8:
		_warehouse(1.81,1.01,.71,.65,true)
	if level>=9:
		_ship(1.25,3.98,.83,1.51,false)
	if level>=10:
		_warehouse(0,reach-.17,.78,.62,true)

# The two projects share a single surveyed basin. Keep the harbor warehouses
# landward and put the bridge watch on the road, clear of the island.
func _guardhouse(narrow: bool) -> void:
	var saved := _frame
	var gate := narrow or _tier>=4
	var anchor := Vector2(0 if gate else .58,-.29)
	_frame = saved * Transform2D(0.,Vector2.ONE*(.60 if narrow else 1.),0.,anchor)
	_rect(0,.15,.77,.50,Color("#4f2e21"))
	_rect(0,.24,.68,.21,Color("#baa373"))
	_rect(0,.26,.26,.19,Color("#433126"))
	for x in [-.27,.27]:
		_rect(x,.30,.10,.17,Color("#87291d"))
		_rect(x,.31,.06,.10,Color("#ffb352"))
	_warehouse(0,0,.81,.52,false)
	_rect(0,.01,.95,.10,Color("#172937"))
	_rect(0,-.02,.92,.05,Color("#b9c9c4"))
	for x in [-.44,.44]:
		_rect(x,-.018,.09,.13,Color("#e4b760"))
	_frame = saved

func _fan(angle: float, radius: float) -> Vector2:
	return Vector2(sin(angle)*lerpf(radius,5.52,.32),cos(angle)*radius-.97)

func _trading_island(narrow: bool, stage: int) -> Transform2D:
	var outer := []
	var inner := []
	for i in 25:
		var a := lerpf(-.58,.58,i/24.)
		outer.append(_fan(a,5.52+.019*sin(i*1.63)))
		inner.append(_fan(a,2.44+.021*cos(i*1.32)))
		if i>0:
			_face(PackedVector2Array([inner[i-1],outer[i-1],outer[i],inner[i]]),Color("#e2c482"))
	inner.reverse()
	var perimeter: Array = [inner[-1]] + outer + inner + [outer[0],outer[1]]
	_strip(perimeter,.51,Color("#1c474777"),1)
	_strip(perimeter,.35,Color("#766754"),1)
	_strip(perimeter,.26,Color("#bf9860"),1)
	_strip(perimeter,.13,Color("#f5dca0"),1)
	for i in 23:
		var a := (i-11)*.047
		var p := _fan(a,4.90+.18*cos(i*2.15))
		_rect(p.x,p.y,.13+.06*sin(i),.07,Color("#cba366"))
		if i%4==0 or i%5==1:
			var r := _fan(a,5.52)
			_rect(r.x,r.y,.26,.23,Color("#625949"))
			_rect(r.x-.015,r.y-.055,.19,.12,Color("#b2a58a"))
	_pier(0,-.66,1.71,.32)
	_guardhouse(narrow)
	if stage>0:
		_dutch_town(stage)
		return Transform2D.IDENTITY
	# Face the player even on the opposite coast. Keep the two lines in
	# one cached CanvasItem for all visible sites, without per-frame layout.
	var saved := _frame
	# Keep the approach clear even when the coast runs north to south.
	var size := saved.x.length()
	var depth := saved.y.normalized().abs().dot(Vector2(1.99,.95))
	var fit := minf(1.,(1.72-FEATHER/size)/depth)
	_frame = Transform2D(0.,Vector2.ONE*size*fit,0.,saved*Vector2(0,2.77))
	for x in [-1.23,1.23]:
		_rect(x+.08,.99,.32,.54,Color("#694b317f"))
		_rect(x,.94,.24,.63,Color("#482f1d"))
		_rect(x-.03,.94,.12,.58,Color("#af7141"))
	_rect(.07,.08,3.83,1.72,Color("#2a211aae"))
	_rect(0,0,3.82,1.72,Color("#422917"))
	_rect(0,0,3.69,1.60,Color("#d69a55"))
	_rect(0,0,3.55,1.48,Color("#192b35"))
	_rect(0,.35,3.54,.70,Color("#11222b"))
	for side in [-1,1]:
		_rect(side*1.49,.31,.30,.065,Color("#e7a452"))
		for y in [-.63,.63]:
			_rect(side*1.66,y,.073,.073,Color("#fcd284"))
	var board := _frame
	_frame = saved
	return board

# Dutch merchant houses are narrow and deep with stepped parapets facing
# the canal. Tile, shaded slope, coping and chimney all read from above.
func _gable(at: Vector2, angle: float, w: float, h: float, tile: Color) -> void:
	var saved := _frame
	_frame = saved * Transform2D(angle,at)
	_rect(.055,.058,w+.11,h+.09,Color("#412b2388"))
	_rect(0,0,w+.06,h+.06,Color("#4f2b20"))
	_rect(0,0,w,h,tile.darkened(.29))
	_rect(0,-h*.23,w,h*.48,tile.lightened(.14))
	_rect(0,0,w,.054,Color("#722c1a"))
	_rect(0,-.021,w,.033,Color("#ffb565"))
	for x in [-w*.49,w*.49]:
		_rect(x,0,.052,h+.025,Color("#f8dfac"))
		_rect(x,0,.095,h*.48,Color("#eed29c"))
		_rect(x,0,.133,h*.20,Color("#fff0cd"))
	_rect(w*.24,h*.23,.11,.105,Color("#5e301f"))
	_rect(w*.24-.01,h*.23-.015,.075,.07,Color("#e2ae74"))
	_frame = saved

func _dutch_town(stage: int) -> void:
	var saved := _frame
	# A narrow canal opens to the sea between stone quays. Leave the mouth
	# clear of houses, with a timber crossing between the two lanes.
	_rect(0,3.32,1.30,2.13,Color("#b09a78"))
	_rect(0,3.48,.93,2.34,Color("#554639"))
	_rect(0,3.52,.72,2.31,Color("#215564"))
	_rect(0,3.60,.59,2.12,Color("#357785"))
	for i in 6:
		_rect(.10*sin(i*2.35),2.56+i*.36,.19,.04,Color("#8ac3ba"))
	for s in [-1,1]:
		_rect(.43*s,3.46,.096,2.17,Color("#eee0b9"))
		_rect(.53*s,3.39,.082,2.06,Color("#806243"))
		if stage>=2:
			_rect(1.47*s,3.04,.18,2.02,Color("#f1d59d"))
		for i in 5:
			_rect(.405*s,2.63+i*.43,.115,.10,Color("#66402b"))
	_frame = saved * Transform2D(-PI*.5,Vector2(0,3.17))
	_pier(0,-.58,.58,.21)
	_frame = saved
	if stage>=2:
		_ship(0,4.0,.48,.015,false)

	# Trading houses line the inner quay. The outer blocks turn towards
	# the two landing stages rather than running past the fan-shaped wall.
	var red := Color("#bc4c2b")
	var brick := Color("#a83d25")
	var orange := Color("#db7031")
	var slate := Color("#52656e")
	_gable(Vector2(-1.37,1.81),.24,.85,.53,orange)
	_gable(Vector2(1.42,1.78),-.24,.79,.51,red)
	_gable(Vector2(-1.02,2.53),0,.73,.38,red)
	_gable(Vector2(-1.05,2.99),0,.80,.36,orange)
	_gable(Vector2(1.0,3.04),0,.68,.44,brick)
	# Investment fills vacant plots without displacing existing houses.
	if stage>=2:
		_gable(Vector2(-.76,1.98),.10,.42,.49,slate)
		_gable(Vector2(-1.02,3.48),0,.71,.44,brick)
		_gable(Vector2(1.03,2.54),0,.77,.39,orange)
		_gable(Vector2(1.06,3.51),0,.80,.34,slate)
		_gable(Vector2(-1.94,2.75),.18,.66,.47,brick)
		_gable(Vector2(2.07,3.31),-.29,.89,.49,orange)
	if stage>=3:
		_gable(Vector2(.78,1.98),-.10,.40,.46,orange)
		_gable(Vector2(-1.07,4.01),.11,.78,.39,orange)
		_gable(Vector2(1.01,3.98),-.10,.71,.41,red)
		_gable(Vector2(-2.10,3.35),.28,.97,.48,red)
		_gable(Vector2(-1.91,3.83),.31,.72,.33,slate)
		_gable(Vector2(1.91,2.76),-.21,.60,.44,red)
		_gable(Vector2(1.96,3.86),-.32,.86,.37,brick)

	# Two jetties in the protected water by the shoulders of the island.
	# The broad west berth hosts the merchant vessel with two square sails.
	for s in [-1,1]:
		if s==1 and stage<2:
			continue
		_frame = saved * Transform2D(-s*PI*.5,Vector2(1.72*s,1.15))
		_pier(0,-.08,.96,.20)
		_frame = saved
		for i in stage:
			var p := Vector2(s*(1.71+.20*i),2.22-.055*i)
			_rect(p.x,p.y,.19,.20,Color("#764125"))
			_rect(p.x-.02,p.y-.014,.132,.134,Color("#e1a358"))
	if stage>=3:
		_ship(2.62,1.90,.72,-.41,true)
	_ship(-2.63,1.91,.85,.41,false)
	_frame = saved * Transform2D(.41,Vector2(-2.63,1.91))
	_rect(0,0,.045,1.46,Color("#6a401f"))
	for i in 2:
		var y := -.25+.48*i
		var beam := .70-i*.23
		_rect(0,y+.045,beam+.06,.36,Color("#704728"))
		_rect(0,y,beam,.32,Color("#ffedc5"))
		_rect(0,y+.12,beam-.035,.067,Color("#dca465"))
		_rect(0,y,.10,.10,Color("#87341f"))
	# Keep the ensign upright, independent of the shoreline direction.
	_frame = Transform2D(0.,Vector2.ONE*saved.x.length(),0.,saved*Vector2(0,2.02))
	_rect(-.555,.08,.105,1.08,Color("#52331f"))
	_rect(-.573,.08,.043,1.08,Color("#e3be80"))
	_rect(.023,.02,1.22,.81,Color("#32291f"))
	_rect(.023,.02,1.125,.72,Color("#fff7e2"))
	_rect(.023,-.22,1.125,.24,Color("#bd3027"))
	_rect(.023,.26,1.125,.24,Color("#234985"))
	_frame = saved

func _draw_signs() -> void:
	if islands.size() == settlements.size():
		return
	if _type == null:
		_type = SystemFont.new()
		_type.font_names = PackedStringArray(["Georgia","Cambria","Times New Roman"])
		_type.font_weight = 700
		_type.generate_mipmaps = true
	for pid: String in islands:
		if settlements.has(pid):
			continue
		var board: Transform2D = _plans[pid].board
		_letter(board,"VERY TRADE",3.18,-.13,Color("#fff6dd"))
		_letter(board,"ISLAND",2.50,.54,Color("#ffcc69"))
	_letters.draw_set_transform_matrix(Transform2D.IDENTITY)

func _letter(board: Transform2D, line: String, width: float, y: float, ink: Color) -> void:
	line=preload("res://ui/localization.gd").text(line)
	var extent := _type.get_string_size(line,HORIZONTAL_ALIGNMENT_LEFT,-1,32).x
	var scale_xy := Vector2(width/extent,.019 if y<0 else .022)
	_letters.draw_set_transform_matrix(board * Transform2D(0.,scale_xy,0.,Vector2(-width*.5,y)))
	_letters.draw_string(_type,Vector2.ZERO,line,HORIZONTAL_ALIGNMENT_LEFT,-1,32,ink)

func set_motion_enabled(enabled: bool) -> void:
	motion_enabled = enabled
	if is_instance_valid(_life): _life.set_view(_zoom, _mode, enabled)
	if is_instance_valid(_fishing):
		_fishing.motion_enabled = enabled
		_fishing.set_zoom(_zoom)
