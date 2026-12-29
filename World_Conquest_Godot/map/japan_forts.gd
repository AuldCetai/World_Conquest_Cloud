extends MeshInstance2D
## One fixed pad per Japanese land province. Only public, completed buildings
## are rendered. Decoration follows the town's development, never combat stats.
const Clearance = preload("res://map/japan_terrain_clearance.gd")
const Art = preload("res://map/japan_fort_art.gd")
const Hamlets = preload("res://map/frontier_hamlets.gd")
const FORT_ATLAS := "res://map/frontier_fort_art.bin"
const FORT_SIZE := 160
var _frontier: MeshInstance2D
var _frontier_sites := {}
var _frontier_towns := {}
@onready var lanes: MeshInstance2D = $"../FortLanes"
var _clearance: Clearance
var _data
var _levels := {}
var _observer := ""
var _show := true
var _zoom := 1.
var _dirty := false
var completed := {}
var compact_towns := {}
var mesh_builds := 0

func configure(data, clearance: Clearance) -> void:
	_clearance = clearance
	_data = data
	_frontier_sites = {}
	_frontier_towns = {}
	if _frontier!=null:
		_frontier.mesh = null
		_frontier.texture = null
	for region: Dictionary in data.modules:
		if region.id in ["ming","frontier","southern"]:
			Clearance.fort_sites.merge(region.get("fort_sites",{}),true)
		if region.id in ["frontier","southern"]:
			_frontier_towns.merge(region.get("towns",{}))
			_frontier_sites.merge(region.get("fort_sites",{}))
	_levels = {}
	_observer = ""
	completed = {}
	compact_towns = {}
	mesh_builds = 0
	_dirty = false
	visible = false
	lanes.visible = false
	lanes.mesh = null
	mesh = null
	texture = null
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

func has_site(id: String) -> bool:
	if _clearance==null or not _data.provinces.has(id): return false
	# FrontierHamlets provides the small inner stockade when the current
	# survey has no exterior pad. Never reuse a stale pad from a prior map.
	if _frontier_towns.has(id): return _frontier_sites.has(id)
	return Clearance.fort_sites.has(id)

func center(id: String) -> Vector2:
	var xy: Array = Clearance.fort_sites[id].point
	return Vector2(xy[0],xy[1])

func apply_snapshot(state: Dictionary, development: Dictionary, changes: Dictionary = {}) -> void:
	if _clearance == null: return
	var player := str(state.get("player_tag",_observer))
	_levels = state.get("settlement_buildings",_levels if player==_observer else {})
	_observer = player
	var next := {} if changes.is_empty() else completed.duplicate()
	for id: String in _levels if changes.is_empty() else changes:
		next.erase(id)
		if int(_levels.get(id,{}).get("Fort",0))<1: continue
		if int(_data.visibility.get(id,0))!=2 or not has_site(id): continue
		var value := int(development.get(id,0))
		next[id] = int(value>=3)+int(value>=6)+int(value>=10)
	if next == completed: return
	var compact := {}
	for id: String in completed:
		if not next.has(id): _clearance.set_stage(Clearance.FORT_KEY+id,-1)
	for id: String in next:
		if not completed.has(id): _clearance.set_stage(Clearance.FORT_KEY+id,0)
		if Clearance.fort_sites[id].get("town",false): compact[id] = true
	compact_towns = compact
	completed = next
	_dirty = true
	if completed.is_empty():
		if _frontier!=null: _frontier.mesh = null
		mesh = null
		lanes.mesh = null
	set_view(_zoom,_show)

func set_view(zoom: float, show_locations: bool) -> void:
	_zoom = zoom
	_show = show_locations
	visible = _show and zoom>2.5 and not completed.is_empty()
	lanes.visible = visible
	if not visible: return
	modulate.a = smoothstep(2.5,5.75,zoom)
	lanes.modulate = modulate
	if _dirty: _rebuild()

func _access_paths() -> void:
	# All approach strips sit below the main roads, avoiding bright seams
	# where the paths meet the pavement. Feather within the surveyed width.
	var points := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var tints := [Color("#48382100"),Color("#674831"),Color("#c79d61"),
		Color("#e3be80"),Color("#805d3c"),Color("#48382100")]
	var widths := [-.11,-.086,-.063,.055,.084,.11]
	for id: String in completed:
		var path: Array = Clearance.fort_sites[id].get("path",[])
		if path.size()<2: continue
		var line := PackedVector2Array()
		for p: Array in path: line.append(Vector2(p[0],p[1]))
		for i in line.size():
			var normal := line[maxi(0,i-1)].direction_to(line[mini(i+1,line.size()-1)]).orthogonal()
			for j in widths.size():
				var k := points.size()
				points.append(line[i]+normal*float(widths[j]))
				colors.append(tints[j])
				if not i or not j: continue
				var prev := k-widths.size()
				indices.append_array(PackedInt32Array([prev-1,prev,k-1,k-1,prev,k]))
	if indices.is_empty():
		lanes.mesh = null
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var shape := ArrayMesh.new()
	shape.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	lanes.mesh = shape

class Batch:
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()

	func add(frame: Transform2D,radius: float,cell: Vector2,layout: Vector2) -> void:
		var first := vertices.size()
		for uv: Vector2 in [Vector2.ZERO,Vector2.RIGHT,Vector2.DOWN,Vector2.ONE]:
			vertices.append(frame*((uv*2.-Vector2.ONE)*radius))
			uvs.append((cell+uv)/layout)
		for i: int in [0,1,2,2,1,3]: indices.append(first+i)

	func finish() -> ArrayMesh:
		if indices.is_empty(): return null
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_INDEX] = indices
		var shape := ArrayMesh.new()
		shape.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		return shape

static func _frontier_texture() -> Texture2D:
	var file := FileAccess.open(FORT_ATLAS,FileAccess.READ)
	var width := 4*FORT_SIZE
	var height := Hamlets.STYLES.size()*FORT_SIZE
	var w := width
	var h := height
	var expected := 0
	while true:
		expected += 4*w*h
		if w==1 and h==1: break
		w = maxi(1,w>>1)
		h = maxi(1,h>>1)
	if not file or file.get_32()!=expected:
		push_error("Missing or damaged regional fort atlas")
		return null
	var bytes := file.get_buffer(file.get_length()-4).decompress(expected,FileAccess.COMPRESSION_ZSTD)
	if bytes.size()!=expected:
		push_error("Incomplete regional fort atlas")
		return null
	return ImageTexture.create_from_image(Image.create_from_data(width,height,true,Image.FORMAT_RGBA8,bytes))

func _rebuild() -> void:
	# Two retained batches at most, with the same access lane mesh, local +Y
	# entrance and survey radius. No fort nodes and no per-frame rebuilding.
	var classic := Batch.new()
	var frontier := Batch.new()
	for id: String in completed:
		if _data.provinces[id].get("region_pack","")=="korea": continue
		var site: Dictionary = Clearance.fort_sites[id]
		var frame := Transform2D(float(site.angle),center(id))
		if _frontier_sites.has(id):
			var town: Dictionary = _frontier_towns.get(id,{})
			var row := Hamlets.STYLES.find(town.get("style",_data.provinces[id].get("local_style","hills")))
			frontier.add(frame,float(site.radius),Vector2(completed[id],maxi(row,0)),Vector2(4,Hamlets.STYLES.size()))
		else:
			var cell := Vector2(completed[id],1. if site.get("island",false) else 0.)
			classic.add(frame,float(site.radius),cell,Vector2(4,2))
	mesh = classic.finish()
	if mesh!=null: texture = Art.texture()
	if not frontier.indices.is_empty():
		if _frontier==null:
			_frontier = MeshInstance2D.new()
			_frontier.name = "FrontierForts"
			_frontier.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			add_child(_frontier)
		if _frontier.texture==null: _frontier.texture = _frontier_texture()
		_frontier.mesh = frontier.finish() if _frontier.texture!=null else null
	elif _frontier!=null: _frontier.mesh = null
	_access_paths()
	_dirty = false
	if mesh!=null or not frontier.indices.is_empty(): mesh_builds += 1
