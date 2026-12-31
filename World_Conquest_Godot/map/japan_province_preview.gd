extends PanelContainer
## Only reads the player's map snapshot. No province queries or simulation
## calls while panning. A single delayed hit test distinguishes roads and units.
const MapData := preload("res://map/map_data.gd")
const CREAM := Color("#fff0cf")
const GOLD := Color("#f4cd82")
const MIST := Color("#cae0e5")
var _delay := Timer.new()
var _title: Label
var _clan: Label
var _detail: Label
var _works: Label
var _training: Label
var _construction: Label
var _hint: Label
var _flag: TextureRect
var _point := Vector2.ZERO
var _id := ""
var _road := ""

func _ready() -> void:
	name = "ProvincePreview"
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	mouse_behavior_recursive = Control.MOUSE_BEHAVIOR_DISABLED
	hide()
	var plate := StyleBoxFlat.new()
	plate.bg_color = Color("#0c1c25fa")
	plate.border_color = Color("#bb914e")
	plate.set_border_width_all(1)
	plate.set_corner_radius_all(5)
	plate.set_content_margin_all(10)
	plate.shadow_size = 5
	plate.shadow_color = Color("#03091288")
	plate.shadow_offset = Vector2(1,2)
	add_theme_stylebox_override("panel", plate)
	var box := VBoxContainer.new()
	add_child(box)
	var header := HBoxContainer.new()
	header.add_theme_constant_override("separation",9)
	box.add_child(header)
	_flag = TextureRect.new()
	_flag.custom_minimum_size = Vector2(32,22)
	_flag.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_flag.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	header.add_child(_flag)
	_title = _row(header, 19, CREAM)
	_clan = _row(box, 16, GOLD)
	_detail = _row(box, 15, MIST)
	_works = _row(box, 15, GOLD)
	_works.hide()
	_training = _row(box, 15, CREAM)
	_training.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_training.hide()
	_construction = _row(box, 15, GOLD)
	_construction.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_construction.hide()
	_hint = _row(box, 14, Color("#aad8d0"))
	_delay.one_shot = true
	_delay.wait_time = .34
	_delay.timeout.connect(_show_if_over_map)
	add_child(_delay)

func _row(parent: Control, pixels: int, ink: Color) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size",pixels)
	label.add_theme_color_override("font_color",ink)
	parent.add_child(label)
	return label

func cancel() -> void:
	_delay.stop()
	_id = ""
	_road = ""
	hide()

func track(id: String, point: Vector2) -> void:
	if _id == id and point.distance_squared_to(_point) < 16.0:
		return
	cancel()
	if id.is_empty() or get_parent().data.is_water(id):
		return
	_id = id
	_point = point
	_delay.start()

func _show_if_over_map() -> void:
	var map = get_parent()
	if not map.is_visible_in_tree() or not map.get_window().has_focus() or get_viewport().gui_get_hovered_control() != map:
		cancel()
		return
	show_at(_id,_point)

func show_at(id: String, point: Vector2) -> void:
	var map = get_parent()
	_delay.stop()
	if id.is_empty() or map.data.is_water(id) or map._drag_button != 0 or map.hover_target(point) != id:
		cancel()
		return
	if not map.overlay_layer.pick_army(point).is_empty() or not map.overlay_layer.pick_battle(point).is_empty():
		cancel()
		return
	_id = id
	_point = point
	_road = map.road_layer.road_at(map.screen_to_world(point), 5.0 / map.zoom)
	refresh()

func _clan_name(data: MapData, tag: String) -> String:
	var info: Dictionary = data.countries.get(tag, {})
	return str(info.get("short_name",info.get("name",tag)))

func refresh() -> void:
	var map = get_parent()
	var data: MapData = map.data
	var sight := int(data.visibility.get(_id,0))
	if sight <= 0 or not data.provinces.has(_id):
		cancel()
		return
	var p: Dictionary = data.provinces[_id]
	var tag := data.owner(_id)
	var controller := data.controller(_id)
	_title.text = str(p.get("name",_id))
	_flag.texture = data.flag(tag) if tag != "Neutral" and data.countries.has(tag) else null
	_flag.visible = _flag.texture != null
	_clan.text = _clan_name(data,tag)
	if controller != tag:
		_clan.text += "  ·  Held by " + _clan_name(data,controller)
	_clan.add_theme_color_override("font_color",GOLD if controller == tag else Color("#ffb593"))
	var facts := PackedStringArray()
	for key in ["terrain","vegetation"]:
		var value := str(p.get(key,""))
		if key == "vegetation" and p.has("ming_biome"): value = p.ming_biome
		if value not in ["","None","null"]: facts.append(value)
	if sight < 2:
		facts.append("Last known")
	elif map.overlay_layer.settlement_development.has(_id):
		facts.append("Dev " + str(int(map.overlay_layer.settlement_development[_id])))
	_detail.text = "   ·   ".join(facts)
	var sites := PackedStringArray()
	if p.has("ming_landmark"): sites.append(p.ming_landmark)
	if map._ming_heritage != null:
		var survey = map._ming_heritage.engineering
		for work: Dictionary in survey.districts.get(_id,[]):
			var title: String = work.title
			if work.kind=="grain":
				title += "   ·   Qingjiangpu locks" if survey.locks_open else "   ·   Grain transfer"
			sites.append(title)
	if p.has("ming_wall"):
		var wall: Dictionary = p.ming_wall
		var rank:=int(map._ming_heritage.wall_ratings.get(_id,-1)) if map._ming_heritage!=null else -1
		sites.append("Northern frontier   ·   "+str(wall.name)+("   ·   Gate" if wall.gate else ""))
		if sight==2:
			if rank<0:
				sites.append("Inactive post   ·   Requires an intact, guarded Fort under local control")
			elif rank==0:
				sites.append("Beacon post   ·   No extended wall defenses")
			else:
				sites.append("Frontier defense   −%d%% losses   ·   −%d%% siege speed" % [rank*3,rank*10])
				sites.append("Siege defense halved without supply")
				sites.append("Sabotage disables the wall bonus")
		for marker: Dictionary in map.overlay_layer.tactical_records:
			if marker.get("province") == _id and marker.get("kind") == "siege":
				sites.append("Current siege penalty   −%.0f%%" % (100.*float(marker.get("ming_wall_reduction",0.))))
	if p.has("ming_crossings"):
		var ferries := PackedStringArray()
		var bridges := PackedStringArray()
		for key: String in p.ming_crossings:
			if int(data.visibility.get(key,0))<1: continue
			var dest := str(data.provinces.get(key,{}).get("name",key))
			if p.ming_crossings[key]=="bridge": bridges.append(dest)
			else: ferries.append(dest)
		if not bridges.is_empty(): sites.append("Bridge   +1 day   ·   "+", ".join(bridges))
		if not ferries.is_empty(): sites.append("Ferry   +3 days   ·   "+", ".join(ferries))
	_works.visible = not sites.is_empty()
	if _works.visible: _works.text = "\n".join(sites)
	_hint.text = "Shift + right-click   Diplomacy" if tag != "Neutral" else "Click   Inspect"
	if not _road.is_empty() and sight == 2 and int(data.visibility.get(_road,0)) == 2:
		_hint.text = "Right-click   Roads in " + str(data.provinces[_road].get("name",_road))
	for army: Dictionary in map.overlay_layer.armies:
		if army.get("selected",false) and army.get("owner","") == map.player_tag:
			_hint.text = "Right-click   Army orders"
			break
	var area: Rect2 = map.visible_map_rect().grow(-8)
	var training = map.overlay_layer.recruitment
	var avoid := Rect2(_point, Vector2.ZERO)
	var construction = map.overlay_layer.construction
	var build_hit: bool = construction.pick(map.overlay_layer, _point) == _id
	var train_hit: bool = training.pick(map.overlay_layer, _point) == _id
	_construction.visible = not train_hit and construction.visible_at(map.overlay_layer, _id)
	if _construction.visible:
		_construction.custom_minimum_size.x = minf(345,area.size.x-26)
		_construction.size.x = _construction.custom_minimum_size.x
		_construction.text = construction.summary(_id)
		if build_hit:
			for card: Dictionary in construction.records:
				if card.province == _id:
					avoid = card.rect
					_hint.text = "Click   Open buildings"
					break
	_training.visible = not build_hit and training.visible_at(map.overlay_layer, _id)
	if _training.visible:
		_training.custom_minimum_size.x = minf(345, area.size.x - 26)
		# Hidden containers do not lay out until shown. Give the wrapping
		# label its actual width before asking for the popup's minimum size.
		_training.size.x = _training.custom_minimum_size.x
		_training.text = training.summary(_id)
		for card: Dictionary in training.records:
			if card.province == _id and card.rect.has_point(_point):
				avoid = card.rect
				_hint.text = "Click   Open recruitment"
				break
	reset_size()
	if size.x > area.size.x or size.y > area.size.y or not area.has_point(_point):
		cancel()
		return
	# Prefer a free quadrant. In a crowded battle use the least overlap.
	var best := INF
	var markers: Array = map.overlay_layer.army_hit_boxes + map.overlay_layer.battle_hit_boxes
	markers.append_array(training.records)
	markers.append_array(construction.records)
	if map.has_meta("minimap"):
		var mini := map.get_meta("minimap") as Control
		if is_instance_valid(mini) and mini.is_visible_in_tree():
			var local: Transform2D = map.get_global_transform().affine_inverse() * mini.get_global_transform()
			markers.append({"rect": local * Rect2(Vector2.ZERO,mini.size)})
	for x in [avoid.end.x+21, avoid.position.x-size.x-19]:
		for y in [avoid.end.y+22, avoid.position.y-size.y-16]:
			var pos := Vector2(x,y).clamp(area.position,area.end-size).round()
			var candidate := Rect2(pos,size).grow(6)
			if candidate.has_point(_point): continue
			var overlap := 0.0
			for item: Dictionary in markers:
				overlap += candidate.intersection(item.rect).get_area()
			if overlap < best:
				best = overlap
				position = pos
	if best == INF:
		cancel()
		return
	show()
