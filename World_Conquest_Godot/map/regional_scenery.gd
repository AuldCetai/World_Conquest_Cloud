extends Node2D
## World/North America adapter. Offline geometry and retained batches only.
## Nature remains underneath real fog; live towns/works require current sight.
const MODES := ["Political", "Provinces", "Terrain", "Connections"]
const Detail = preload("res://map/japan_closeup.gd")
var active := false
var mesh_builds := 0
var object_uploads := 0
var show_locations := true
var _data
var _source := {}
var _mode := "Political"
var _zoom := 1.0
var _static: Node2D
var _settlements: MeshInstance2D
var _towns := {}
var _ledger := {}
var _snapshot := []
var _fishing: MeshInstance2D
var _points := PackedVector2Array()
var _colors := PackedColorArray()
var _indices := PackedInt32Array()

func configure(data, ambient: Dictionary = {}) -> void:
	_data = data
	active = false
	mesh_builds = 0
	object_uploads = 0
	_snapshot = []
	_ledger = {}
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	if data == null or data.scenario.get("id","") not in ["world_1400","north_america"]: return
	if not data.regional_scenery_compatible: return
	var path := "res://data/scenarios/%s/scenery/objects.json" % data.scenario.id
	if not FileAccess.file_exists(path): return
	_source = data._read_json(path)
	if int(_source.get("schema",0)) != 1 or _source.get("map_id") != data.scenario.id: return
	_fishing = preload("res://map/japan_fishing.gd").new()
	_fishing.use_default_sites = false
	_fishing.spots = ambient.get("fishing",{})
	add_child(_fishing)
	_static = Node2D.new()
	_static.name = "DryFarmlandRoadsAndRelief"
	add_child(_static)
	_settlements = MeshInstance2D.new()
	_settlements.name = "VisibleSettlementsAndHarbors"
	add_child(_settlements)
	_towns = _source.get("towns",{})
	_build_nature()
	active = true
	set_camera(1.0,Vector2.ZERO,Vector2.ZERO,_mode)

func _clear() -> void:
	_points.clear(); _colors.clear(); _indices.clear()

func _face(points: PackedVector2Array, tint: Color) -> void:
	var triangles := Geometry2D.triangulate_polygon(points)
	if triangles.is_empty(): return
	var start := _points.size()
	_points.append_array(points)
	for point in points: _colors.append(tint)
	for index in triangles: _indices.append(start+index)

func _quad(center: Vector2, width: float, height: float, tint: Color, angle := 0.0) -> void:
	var transform := Transform2D(angle,center)
	_face(PackedVector2Array([transform*Vector2(-width,-height),transform*Vector2(width,-height),
		transform*Vector2(width,height),transform*Vector2(-width,height)]),tint)

func _line(a: Vector2, b: Vector2, width: float, tint: Color) -> void:
	var side := a.direction_to(b).orthogonal()*width
	_face(PackedVector2Array([a-side,b-side,b+side,a+side]),tint)

func _publish(target: MeshInstance2D) -> void:
	if _points.is_empty():
		target.mesh = null
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _points
	arrays[Mesh.ARRAY_COLOR] = _colors
	arrays[Mesh.ARRAY_INDEX] = _indices
	var batch := ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	target.mesh = batch
	mesh_builds += 1

func _xy(values: Array) -> Vector2:
	return Vector2(float(values[0]),float(values[1]))

func _build_nature() -> void:
	_clear()
	# Lake triangles are independently clipped/triangulated offline, including holes.
	var lake: Array = _source.get("lakes",[])
	for i in range(0,lake.size(),3):
		_face(PackedVector2Array([_xy(lake[i]),_xy(lake[i+1]),_xy(lake[i+2])]),Color("#407888"))
	var lakes := MeshInstance2D.new()
	lakes.name = "MeasuredLakes"
	add_child(lakes)
	_publish(lakes)
	_clear()
	for field: Dictionary in _source.get("fields",[]):
		var points := PackedVector2Array()
		for xy: Array in field.points: points.append(_xy(xy))
		var tint := Color(field.color)
		tint.a = .68
		_face(points,tint)
		# Tiny furrows follow the parcel's own axis; no rice steps or waterworks.
		if points.size() >= 4:
			for fraction: float in [.25,.5,.75]:
				_line(points[0].lerp(points[3],fraction),points[1].lerp(points[2],fraction),.018,Color("#706d3d80"))
	for road: Dictionary in _source.get("roads",[]):
		var points: Array = road.points
		for i in range(1,points.size()): _line(_xy(points[i-1]),_xy(points[i]),.045,Color("#c2af8970"))
	# Mountain relief comes from the georeferenced ground, not generic peak icons.
	var object_mesh := MeshInstance2D.new()
	_static.add_child(object_mesh)
	_publish(object_mesh)

func apply_snapshot(state: Dictionary, sight := false) -> void:
	if not active: return
	var development: Dictionary = state.get("settlement_development",{})
	var buildings: Dictionary = state.get("settlement_buildings",{})
	var current := [state.get("player_tag",""),development,buildings]
	if not sight and current == _snapshot: return
	_snapshot = current.duplicate(true)
	_clear()
	for pid: String in _towns:
		# No live development, buildings or owner-dependent scenery in fog/TI.
		if int(_data.visibility.get(pid,0)) != 2 or _data.owner(pid) == "Neutral": continue
		var row: Dictionary = _towns[pid]
		var stage := clampi(int(development.get(pid,0))/3,0,3)
		var count := 3+stage*3
		var p := _xy(row.point)
		var r := float(row.radius)*.65
		var frame := Transform2D(float(row.angle),p)
		for i in count:
			var angle := float(i)*2.399963
			var distance := r*sqrt(float(i+1)/float(count+1))*.72
			var q := frame*(Vector2.from_angle(angle)*distance)
			var roof := Color(row.roof)
			_quad(q+Vector2(.035,.045),r*.13,r*.085,Color("#332d2470"),float(row.angle))
			_quad(q,r*.13,r*.085,roof,float(row.angle))
			_quad(q+Vector2(0,-r*.025),r*.13,r*.025,roof.lightened(.18),float(row.angle))
	for row: Dictionary in _source.get("harbors",[]):
		var pid: String = row.province
		if int(_data.visibility.get(pid,0)) != 2: continue
		if int(buildings.get(pid,{}).get("Harbor",0)) > 0:
			_quad(_xy(row.point),.5,.12,Color("#b99966"))
	_publish(_settlements)
	object_uploads += 1
	var harbors := {}
	for pid: String in _fishing.spots:
		if int(_data.visibility.get(pid,0)) == 2:
			harbors[pid] = int(buildings.get(pid,{}).get("Harbor",0))
	_fishing.refresh(_data,harbors)

func set_camera(value: float, _offset: Vector2, _size: Vector2, mode: String) -> void:
	_zoom = value
	_mode = mode
	visible = active
	if not active: return
	_static.visible = Detail.enabled and _zoom >= 5.5 and mode in MODES
	_settlements.visible = _zoom >= 4.0 and show_locations
	_fishing.set_zoom(_zoom)
	_fishing.visible = _fishing.visible and show_locations

func get_debug_stats() -> Dictionary:
	return {"active":active,"mesh_builds":mesh_builds,"object_uploads":object_uploads,
		"towns":_towns.size(),"farmlands":_source.get("fields",[]).size(),
		"roads":_source.get("roads",[]).size(),"no_daily_geometry":true}
