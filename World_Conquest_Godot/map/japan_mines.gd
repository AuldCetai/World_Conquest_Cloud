extends Node2D
## Surveyed extraction sites use the same height data as the mountain pass.
## Cache camps only when seen at close zoom. Planning never cuts down trees.
const Clearance = preload("res://map/japan_terrain_clearance.gd")
const Site = preload("res://map/japan_mine_site.gd")
const Access = preload("res://map/japan_mine_access.gd")
@onready var _roads: Node2D = $"../MineRoads"
var lanes := {}
const MODES := ["Political","Terrain","Ownership (polygons)","Provinces","Connections"]
const ORES := ["iron","copper","silver","gold","gems","salt","clay","stone"]
var _data
var _clearance: Clearance
var _observer := ""
var _levels := {}
var limits := {}
var _preview := ""
var _active := {}
var _footprints := {}
var _plans := {}
var drawings := {}
var _cliffs := {}
var _bounds := Rect2()
var _region := Rect2i()

func configure(data, clearance: Clearance) -> void:
	for node: Node in drawings.values():
		node.hide()
		node.queue_free()
	drawings.clear()
	_cliffs.clear()
	for node: Node in lanes.values():
		node.hide()
		node.queue_free()
	lanes.clear()
	_roads.visible=false
	if clearance!=null and _roads.material==null:
		var dirt := ShaderMaterial.new()
		dirt.shader=preload("res://map/japan_mine_access.gdshader")
		_roads.material=dirt
	_active.clear()
	_footprints.clear()
	_levels = {}
	limits = {}
	_observer = ""
	_preview = ""
	_data = data
	_clearance = clearance
	_plans = Clearance.mine_sites.duplicate()
	if data != null:
		for region: Dictionary in data.modules:
			_plans.merge(region.get("mines",{}))
	_region = Rect2i()
	_bounds = Rect2()
	visible = false

func has_site(id: String) -> bool:
	return _clearance != null and _plans.has(id) and limits.has(id) and _data.provinces.has(id)

func center(id: String) -> Vector2:
	var xy: Array = _plans[id].center
	return Vector2(xy[0],xy[1])

func is_previewing(id: String) -> bool:
	return id!="" and _preview==id

func preview(id: String) -> void:
	var next := id if has_site(id) and _data.owner(id)==_observer and int(_data.visibility.get(id,0))==2 else ""
	if _preview == next: return
	var old := _preview
	_preview = next
	if old!="": _update(old)
	if next!="": _update(next)

func apply_snapshot(state: Dictionary, sight_changed: bool, changes: Dictionary = {}) -> void:
	if _clearance==null: return
	var player := str(state.get("player_tag",_observer))
	var levels: Dictionary = state.get("settlement_buildings", _levels if player==_observer else {})
	var caps: Dictionary = state.get("mine_limits", limits if player==_observer else {})
	if not changes.is_empty() and not sight_changed and player==_observer:
		_levels=levels
		limits=caps
		for id: String in changes:
			if _plans.has(id) and (_active.has(id) or levels.get(id,{}).get("Mine",0)>0): _update(id)
		return
	if not sight_changed and player==_observer and levels==_levels and caps==limits: return
	_levels=levels
	limits=caps
	if player!=_observer or not has_site(_preview) or _data.owner(_preview)!=player or int(_data.visibility.get(_preview,0))!=2:
		_preview=""
	_observer=player
	for id: String in _active.keys(): _update(id)
	for id: String in levels:
		if levels[id].get("Mine",0)>0 and not _active.has(id) and _plans.has(id):
			_update(id)

func _update(id: String) -> void:
	var built := int(_levels.get(id,{}).get("Mine",0)) if int(_data.visibility.get(id,0))==2 else 0
	var planning := is_previewing(id)
	var stamp := Vector3i(built,int(limits.get(id,built)),int(planning))
	if _active.get(id)==stamp: return
	_clearance.set_stage(Clearance.MINE_KEY+id,0 if built>0 else -1)
	if built<=0 and not planning:
		_active.erase(id)
		if drawings.has(id):
			drawings[id].hide()
			drawings[id].queue_free()
			drawings.erase(id)
		if lanes.has(id):
			lanes[id].hide()
			lanes[id].queue_free()
			lanes.erase(id)
		return
	_active[id]=stamp
	if not _footprints.has(id):
		var site := Rect2(center(id),Vector2.ZERO).grow(4.)
		for xy: Array in _plans[id].get("road",[]):
			site = site.expand(Vector2(xy[0],xy[1]))
		_footprints[id]=site
	if drawings.has(id) or (visible and _bounds.intersects(_footprints[id])):
		_draw_site(id)

func _draw_site(id: String) -> void:
	if not drawings.has(id):
		var plan: Dictionary = _plans[id]
		var camp := Site.new()
		camp.cliffs = _cliffs
		camp.name="Mine_"+id
		camp.position=center(id)
		camp.rotation=float(plan.angle)
		camp.scale=Vector2.ONE*float(plan.radius)
		add_child(camp)
		drawings[id]=camp
		if plan.get("road",[]).size()>=2:
			var a := Vector2(plan.road[0][0],plan.road[0][1])
			var b := Vector2(plan.road[1][0],plan.road[1][1])
			camp.gate_direction = a.direction_to(b).rotated(-camp.rotation)
			var road := Access.new()
			road.name="Access_"+id
			road.use_parent_material=true
			road.build(plan.road)
			_roads.add_child(road)
			lanes[id]=road
	var stamp: Vector3i = _active[id]
	if lanes.has(id): lanes[id].modulate.a = .62 if stamp.x==0 else 1.
	var good := str(_data.provinces[id].get("resource",""))
	drawings[id].configure(stamp.x,stamp.y,good if good in ORES else "stone",stamp.z==1)

func set_camera(zoom: float, offset: Vector2, viewport: Vector2, mode: String) -> void:
	if _clearance==null: return
	visible = mode in MODES and zoom>3.
	_roads.visible=visible
	if not visible:
		_region=Rect2i()
		return
	modulate.a=smoothstep(3.,6.,zoom)
	_roads.modulate.a=modulate.a
	# Bucket the camera so that a one-pixel pan never scans provinces.
	var a := Vector2i((-offset/(64.*zoom)).floor())
	var b := Vector2i(((viewport-offset)/(64.*zoom)).ceil())
	var box := Rect2i(a,b-a)
	if _region==box: return
	_region=box
	_bounds=Rect2(box).grow(.1)
	_bounds.position*=64.
	_bounds.size*=64.
	for id: String in _active:
		if not drawings.has(id) and _bounds.intersects(_footprints[id]): _draw_site(id)
