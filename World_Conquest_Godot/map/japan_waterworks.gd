extends Node2D
## A single surveyed plan provides game capacity, preview and completed artwork.
## Geometry is immutable. Only actually built or selected sites own draw commands.
const PATH := "res://data/scenarios/japan_1400/irrigation.json"
const Site = preload("res://map/japan_dam_site.gd")
const Clearance = preload("res://map/japan_terrain_clearance.gd")
var clearance: Clearance
const MODES := ["Political","Terrain","Ownership (polygons)","Provinces","Connections"]
static var _plans: Dictionary
static var _limits: Dictionary
static var _loaded := false

static func capacities() -> Dictionary:
	if _loaded: return _limits
	_loaded = true
	if not FileAccess.file_exists(PATH):
		push_error("Missing irrigation plans for Japan.")
		return _limits
	var catalog: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	if int(catalog.get("version",0))!=1:
		push_error("Incompatible irrigation plans for Japan.")
		return _limits
	const KOREA := "res://data/regions/korea/irrigation.json"
	if FileAccess.file_exists(KOREA):
		var regional: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(KOREA))
		catalog.sites.merge(regional.sites)
	for key: String in catalog.sites:
		var plan: Dictionary = catalog.sites[key]
		var count := int(plan.get("capacity",0))
		if count < 1 or count > 64 or count!=plan.fields.size() or plan.dam.size()!=2 or plan.pool.size()<3:
			push_error("Invalid irrigation plan at "+key)
			continue
		_plans[key]=plan
		_limits[key]=count
	return _limits

var _data
var _japan := false
var _zoom := 1.0
var _mode := "Political"
var _built: Dictionary = {}
var _observer := ""
var _preview := ""
var drawings := {}
var _surface: ShaderMaterial

func configure(data) -> void:
	_data = data
	_japan = data != null and data.scenario.get("id","")=="japan_1400"
	_built = {}
	_observer = ""
	_preview = ""
	for node: Node in drawings.values(): node.queue_free()
	drawings.clear()
	clearance = Clearance.new() if _japan else null
	visible = false
	if _japan:
		capacities()
		if _surface == null:
			_surface = ShaderMaterial.new()
			_surface.shader = preload("res://map/japan_waterworks.gdshader")

func has_site(id: String) -> bool:
	return _japan and _plans.has(id) and _data.provinces.has(id)

func site_bounds(id: String) -> Rect2:
	# The paddies can now extend far along a single bank. Frame the current
	# block plus the proposed next lot when the player opens Show site.
	var plan: Dictionary = _plans[id]
	var count := mini(plan.fields.size(),1 + int(_built.get(id,{}).get("Irrigated Rice",0)))
	var bounds := Rect2(Vector2(plan.dam[0][0],plan.dam[0][1]),Vector2.ZERO)
	var paths := [plan.dam,plan.pool]
	for i in count:
		paths.append(plan.fields[i].plot)
	for path: Array in paths:
		for xy: Array in path:
			bounds = bounds.expand(Vector2(xy[0],xy[1]))
	return bounds.grow(1.25)

func is_previewing(id: String) -> bool:
	return not id.is_empty() and id == _preview

func preview(id: String) -> void:
	if not _japan or _preview == id: return
	var old := _preview
	_preview = id if has_site(id) else ""
	if old != "": _sync(old)
	if _preview != "": _sync(_preview)
	_visibility()

func apply_snapshot(state: Dictionary, sight_changed := false, changes: Dictionary = {}) -> void:
	if not _japan: return
	var player := str(state.get("player_tag",_observer))
	var levels: Dictionary = state.get("settlement_buildings",_built if _observer==player else {})
	if not changes.is_empty() and not sight_changed and player==_observer:
		_built = levels
		for id: String in changes:
			if has_site(id) and (drawings.has(id) or levels.get(id,{}).get("River Dam",0)>0): _sync(id)
		_visibility()
		return
	if not sight_changed and player==_observer and levels==_built: return
	if player != _observer: _preview = ""
	_observer = player
	_built = levels
	for id: String in drawings.keys():
		_sync(id)
	for id: String in levels:
		if levels[id].get("River Dam",0)>0 and not drawings.has(id) and has_site(id):
			_sync(id)
	_visibility()

func _sync(id: String) -> void:
	var seen := int(_data.visibility.get(id,0))==2
	var built: Dictionary = _built.get(id,{})
	var dam := int(built.get("River Dam",0))>0
	var previewing: bool = id==_preview and _data.owner(id)==_observer
	var rice := clampi(int(built.get("Irrigated Rice",0)),0,int(_limits[id]))
	clearance.set_stage(id,rice if seen and dam else -1)
	if not seen or not (dam or previewing):
		if drawings.has(id):
			drawings[id].hide()
			drawings[id].queue_free()
			drawings.erase(id)
		return
	if not drawings.has(id):
		var patch := Site.new()
		patch.name = "Waterworks_"+id
		patch.material = _surface
		add_child(patch)
		drawings[id]=patch
	drawings[id].update_plan(_plans[id],dam,rice,previewing)

func set_zoom(zoom: float) -> void:
	_zoom=zoom
	_visibility()

func set_map_mode(mode: String) -> void:
	_mode=mode
	_visibility()

func _visibility() -> void:
	visible = _japan and not drawings.is_empty() and _zoom>2.5
	if visible: modulate.a = smoothstep(2.5,5.75,_zoom)
