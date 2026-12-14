extends HBoxContainer
## Locate the fixed hillside plot, without spending gold or moving the town.
const Mines = preload("res://map/japan_mines.gd")
var _app: Control
var _capacity := Label.new()
var _show: Button
var _next: Button

func setup(app: Control) -> void:
	_app = app
	name = "MineSites"
	hide()
	add_child(_capacity)
	_capacity.add_theme_font_size_override("font_size",14)
	_capacity.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_capacity.clip_text = true
	_show = app._button(self,"Show mine",_toggle)
	_next = app._button(self,"Next mine",_cycle)
	for button in [_show,_next]:
		button.add_theme_font_size_override("font_size",13)
		button.focus_mode = Control.FOCUS_NONE
	_next.tooltip_text = "Cycle through your mine sites, starting with the largest capacity."
	visibility_changed.connect(_close_preview)

func _close_preview() -> void:
	if not is_visible_in_tree() and is_instance_valid(_app.world_map) and is_instance_valid(_app.world_map.mines):
		_app.world_map.mines.preview("")

func sync() -> void:
	visible = _app.state.get("id","")=="japan_1400" and _app._province_inspector.buildings_selected()
	if not visible: return
	var id: String = _app.selected_province
	var layer = _app.world_map.mines
	var own: bool = _app.state.territory_owner.get(id,"")==_app.state.player_tag
	var view: Dictionary = _app._province_inspector.building_preview("Mine")
	_show.disabled = not own or not layer.has_site(id) or int(view.get("max_level",0))<=0
	_show.visible = not _show.disabled
	_next.visible = not _show.disabled
	_capacity.visible = not _show.disabled
	_show.text = "Hide plan" if layer.is_previewing(id) else "Show mine"
	if _show.disabled:
		_capacity.text = "No mine site" if own else "Outside your lands"
		_show.tooltip_text = str(view.get("reason","No surveyed site here.")) if own else "Only your own mines can be developed."
		_capacity.tooltip_text = _show.tooltip_text
		return
	var good := str(view.get("secondary_deposit",view.trade_good)).capitalize()
	_capacity.text = "%s  ·  %d / %d" % [good,view.built,view.max_level]
	if view.queued>0: _capacity.text += "  +1"
	_capacity.tooltip_text = "%s · %s mine\n%d completed, %d under construction. Local limit %d." % [view.landform,good,view.built,view.queued,view.max_level]
	_show.tooltip_text = "Centre the surveyed hillside. The gold ring marks the site. Select Mine below to build."

func _visit(id: String) -> void:
	if _app.current_map_mode not in Mines.MODES: _app._choose_map_mode("Political")
	_app._show_building_site(id)
	_app.world_map.show_mine(id)
	var tab: Button = _app.find_child("BuildingFilters",true,false).get_node("economy")
	tab.button_pressed = true
	_app._filter_buildings("economy")
	_app._irrigation.sync()
	sync()

func _toggle() -> void:
	var id: String = _app.selected_province
	if _app.world_map.mines.is_previewing(id):
		_app.world_map.mines.preview("")
		sync()
	elif not _show.disabled:
		_visit(id)

func _cycle() -> void:
	var candidates: Array[String] = []
	var layer = _app.world_map.mines
	var caps: Dictionary = layer.limits
	for id: String in caps:
		if _app.state.territory_owner.get(id,"")==_app.state.player_tag and layer.has_site(id):
			candidates.append(id)
	if candidates.is_empty():
		_app._message("No mine sites in your lands. Look for an upland slope or a mineral deposit.")
		return
	candidates.sort_custom(func(a: String, b: String): return caps[a]>caps[b] if caps[a]!=caps[b] else a<b)
	_visit(candidates[(candidates.find(_app.selected_province)+1)%candidates.size()])
