extends HBoxContainer
## Route the player to a surveyed reach without revealing enemy construction.
const Waterworks = preload("res://map/japan_waterworks.gd")
var _app: Control
var _capacity := Label.new()
var _show: Button
var _next: Button
var _complete := false

func setup(app: Control) -> void:
	_app = app
	name = "RiverSites"
	hide()
	add_child(_capacity)
	_capacity.add_theme_font_size_override("font_size",14)
	_capacity.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_capacity.clip_text = true
	_show = app._button(self,"Show site",_toggle)
	_next = app._button(self,"Next site",_cycle)
	for button in [_show,_next]:
		button.add_theme_font_size_override("font_size",13)
		button.focus_mode = Control.FOCUS_NONE
	_next.tooltip_text = "Find the next suitable river in your lands."
	visibility_changed.connect(_close_preview)

func _close_preview() -> void:
	if not is_visible_in_tree() and is_instance_valid(_app.world_map) and is_instance_valid(_app.world_map.waterworks):
		_app.world_map.waterworks.preview("")

func sync() -> void:
	visible = _app.state.get("id","") == "japan_1400" and _app._province_inspector.buildings_selected()
	if not visible: return
	var id: String = _app.selected_province
	var own: bool = _app.state.territory_owner.get(id,"")==_app.state.player_tag
	var view: Dictionary = _app._province_inspector.building_preview("River Dam")
	var limit := int(view.get("irrigation_limit",0))
	_show.disabled = not own or limit <= 0
	_show.visible = not _show.disabled
	_next.visible = not _show.disabled
	_capacity.visible = not _show.disabled
	_complete = limit > 0 and view.get("rice_levels",0) == limit
	_show.text = "Hide plan" if _app.world_map.waterworks.is_previewing(id) and not _complete else "Show site"
	_show.tooltip_text = "Centre the completed river works." if _complete else "Gold outlines mark proposed works. The blue pool is upstream of the dam."
	if not own:
		_capacity.text = "Outside your lands"
		_show.tooltip_text = "Only your own river sites can be developed."
	elif limit <= 0:
		_capacity.text = "No suitable river"
		_show.tooltip_text = "A dam needs a clear reach, room for a reservoir and adjoining farmland."
	elif view.get("dam_built",false):
		_capacity.text = "Irrigated rice  %d / %d" % [view.rice_levels,limit]
	else:
		_capacity.text = "River site  ·  %d paddies" % limit

func _visit(id: String) -> void:
	if _app.current_map_mode not in Waterworks.MODES: _app._choose_map_mode("Political")
	_app._show_building_site(id)
	_app.world_map.show_waterworks(id)
	var tab: Button = _app.find_child("BuildingFilters",true,false).get_node("economy")
	tab.button_pressed = true
	_app._filter_buildings("economy")
	_app._mine_sites.sync()
	sync()

func _toggle() -> void:
	var id: String = _app.selected_province
	if _app.world_map.waterworks.is_previewing(id) and not _complete:
		_app.world_map.waterworks.preview("")
		sync()
	elif not _show.disabled:
		_visit(id)

func _cycle() -> void:
	var candidates: Array[String] = []
	for id: String in Waterworks.capacities():
		if _app.state.territory_owner.get(id,"")==_app.state.player_tag:
			candidates.append(id)
	if candidates.is_empty():
		_app._message("You own no suitable river sites. Look for an open reach with room for a reservoir and canals.")
		return
	candidates.sort()
	_visit(candidates[(candidates.find(_app.selected_province)+1)%candidates.size()])

func order_rice() -> void:
	var id: String = _app.selected_province
	var generation: int = _app._campaign_generation
	while _app._advancing and not _app._quitting: await _app.day_advanced
	if _app._quitting or generation!=_app._campaign_generation or _app.state.is_empty() or id!=_app.selected_province: return
	if _app.has_node("ConvertFarm") or not _app.state.events.is_empty(): return
	var view: Dictionary = _app._province_inspector.building_preview("Irrigated Rice")
	var order := {"province":id,"building":"Irrigated Rice"}
	if not view.get("can_build",false) or not view.get("converts_farm",false):
		_app._act("build",order)
		return
	var running: bool = _app._clock_running()
	_app._pause_clock()
	var prompt := ConfirmationDialog.new()
	prompt.name = "ConvertFarm"
	prompt.title = "Irrigated Rice  ·  " + str(_app._province_inspector._last_view.province.get("name",id))
	prompt.dialog_text = ("There are fewer than %d free rural workers.\nConvert one Farm into an irrigated paddy on completion?\n\n%.2f gold   ·   %d days   ·   +%d food   ·   +%d food capacity\nThe Farm keeps producing until the paddy opens." % [view.workers,view.cost,view.days,view.food,view.food_capacity])
	prompt.ok_button_text = "Convert Farm"
	_app._theme_dialog(prompt)
	_app.add_child(prompt)
	prompt.canceled.connect(prompt.queue_free)
	prompt.confirmed.connect(func():
		if prompt.is_queued_for_deletion(): return
		prompt.queue_free()
		if generation == _app._campaign_generation and id==_app.selected_province:
			order.convert_farm = true
			_app._act("build",order))
	prompt.tree_exited.connect(func():
		if running and generation == _app._campaign_generation and _app.is_inside_tree() and not _app.state.is_empty() and _app.state.events.is_empty() and not _app.state.get("game_over",false):
			_app._run_clock.call_deferred(),CONNECT_ONE_SHOT)
	prompt.popup_centered()
	prompt.get_cancel_button().grab_focus()
