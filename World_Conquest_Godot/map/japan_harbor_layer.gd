extends Node2D
## Retained, strictly overhead harbor plans. The offline baker reserves the
## largest sea and land footprints and supplies a road-aligned driveway.
const DATA := "res://data/scenarios/japan_1400/harbors.json"
const FEATHER := 0.065
const MODES := ["Political", "Provinces", "Ownership (polygons)", "Terrain", "Connections"]
var records: Array[Dictionary] = []
var levels := {}
var active := false
var mesh_builds := 0
var plan_builds := 0
var _mode := "Political"
var _zoom := 1.0
var _observer := ""
var _buildings := {}
var _data
var _plans := {}
var _batch: MeshInstance2D
var _vertices := PackedVector2Array()
var _uv := PackedVector2Array()
var _colors := PackedColorArray()
var _indices := PackedInt32Array()
var _frame := Transform2D.IDENTITY
var _tier := 0

func configure(data) -> void:
	_data = data
	if is_instance_valid(_batch):
		remove_child(_batch)
		_batch.queue_free()
	_batch = null
	records.clear()
	levels.clear()
	_plans.clear()
	_observer = ""
	_buildings = {}
	mesh_builds = 0
	plan_builds = 0
	if data != null and data.scenario.get("id") == "japan_1400":
		var source: Dictionary = data._read_json(DATA)
		if int(source.get("schema",0)) == 1 and source.get("map_id") == "japan_1400":
			for row: Dictionary in source.harbors:
				if data.provinces.has(row.province):
					records.append(row)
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
	var next := {}
	for row: Dictionary in records:
		var pid: String = row.province
		if int(_data.visibility.get(pid,0)) != 2:
			continue
		var level := clampi(int(buildings.get(pid,{}).get("Harbor",0)),0,10)
		if level > 0:
			next[pid] = level
	if next != levels:
		levels = next
		_rebuild()
		_update_visibility()

func set_map_mode(mode: String) -> void:
	_mode = mode
	_update_visibility()

func set_zoom(zoom: float) -> void:
	_zoom = zoom
	_update_visibility()

func _update_visibility() -> void:
	var opacity := smoothstep(2.0,6.0,_zoom)
	visible = active and not levels.is_empty() and _mode in MODES and opacity > .001
	modulate = Color(1,1,1,opacity)

func _rebuild() -> void:
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	for row: Dictionary in records:
		var pid: String = row.province
		if not levels.has(pid):
			_plans.erase(pid)
			continue
		var plan: Dictionary = _plans.get(pid,{})
		if plan.get("level") != levels[pid]:
			plan = _plan(row, levels[pid])
			_plans[pid] = plan
		# Most retained plans keep their offsets after another port changes.
		var offset: int = vertices.size() - plan.base
		if offset != 0:
			var shifted: PackedInt32Array = plan.indices
			for j in shifted.size():
				shifted[j] += offset
			plan.indices = shifted
			plan.base = vertices.size()
		indices.append_array(plan.indices)
		vertices.append_array(plan.vertices)
		uvs.append_array(plan.uv)
		colors.append_array(plan.colors)
	if not is_instance_valid(_batch):
		_batch = MeshInstance2D.new()
		_batch.name = "CoastalHarbors"
		var coverage := ShaderMaterial.new()
		coverage.shader = preload("res://map/japan_plan_coverage.gdshader")
		_batch.material = coverage
		add_child(_batch)
	if vertices.is_empty():
		_batch.mesh = null
	else:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = indices
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		_batch.mesh = mesh
	mesh_builds += 1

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
	_rect(x+.07,mid+.06,width+.14,length+.09,Color("#26363695"))
	_rect(x,mid,width+.08,length+.07,Color("#51371d"))
	_rect(x,mid,width,length,Color("#ac8050"))
	var steps := ceili(length/.17)
	for i in steps:
		var y := base + length * (i+.5) / steps
		_rect(x,y,width-.03,.81*length/steps,Color("#c79a5e") if i%3 else Color("#dcaf74"))
	for sign_x in [-1,1]:
		var edge: float = x + sign_x*width*.5
		_rect(edge,mid,.055,length,Color("#7e5736"))
		var posts := ceili(length/.68)
		for i in range(posts+1):
			var y := base + length*i/posts
			_rect(edge,y,.13,.14,Color("#503622"))
			_rect(edge-.01,y-.01,.085,.085,Color("#efd6a4") if _tier>=7 else Color("#cfa673"))

func _warehouse(x: float, y: float, w: float, h: float, red: bool) -> void:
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

func _plan(row: Dictionary, level: int) -> Dictionary:
	_vertices = PackedVector2Array()
	_uv = PackedVector2Array()
	_colors = PackedColorArray()
	_indices = PackedInt32Array()
	_tier = level
	_frame = Transform2D.IDENTITY
	var size := float(row.scale)
	var lane := .15 * minf(1.,size*1.35)
	_strip(row.connector,lane+.02,Color("#72553196"))
	_strip(row.connector,lane*.75,Color("#d0b386"))
	for span: Array in row.spans:
		_strip(span,.34,Color("#64432c"))
		_strip(span,.22,Color("#c4985f"))
	var inset := maxi(0,5-level) if not row.narrow else 0
	_strip(row.shoreline,.48*size,Color("#524936"),inset)
	_strip(row.shoreline,.35*size,Color("#b3ae94") if level>=5 else Color("#b58c58"),inset)
	_frame = Transform2D(row.angle,Vector2.ONE*size,0.,Vector2(row.point[0],row.point[1]))
	if not row.narrow:
		var w := minf(4.44,1.52+.58*level)
		_rect(0,-.42,w,.84,Color("#967044b5"))
		_rect(0,-.39,w-.12,.64,Color("#c9ae80"))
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
	if row.narrow and level>=3:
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
	plan_builds += 1
	return {"level":level, "vertices":_vertices, "uv":_uv, "colors":_colors, "indices":_indices, "base":0}
