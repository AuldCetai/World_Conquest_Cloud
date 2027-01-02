extends VBoxContainer
const Art=preload("res://ui/economy_style.gd")
var app: Control
var _stamp: Array=[]
static func title(app: Control, row: Dictionary) -> String:
	var type:=str(row.get("type",""))
	if type=="nationalist":return "Restore "+str(app.state.countries.get(str(row.get("beneficiary","")),{}).get("name",row.get("beneficiary","")))
	if type=="estate":
		var culture:=str(app.state.countries.get(str(app.state.player_tag),{}).get("primary_culture",""))
		return preload("res://ui/estate_names.gd").caption(culture,str(row.get("estate_kind","")),str(row.get("estate","Estate")).capitalize())+" revolt"
	return "Peasant revolt" if type=="peasant" else "Unrest risk"
func configure(host: Control) -> void:
	app=host;name="Revolts";theme=Art.make_theme();size_flags_vertical=SIZE_EXPAND_FILL
func _process(_delta: float) -> void:
	if not is_visible_in_tree() or app._advancing:return
	var stamp: Array=[app._campaign_generation,app.state.get("day",0),app.state.get("rebellion_watch",[])]
	if stamp==_stamp:return
	_stamp=stamp.duplicate(true);_render()
func _render() -> void:
	for child in get_children():remove_child(child);child.queue_free()
	add_child(Art.label("Revolts and unrest",23,Art.GOLD,true))
	var scroll:=ScrollContainer.new();scroll.custom_minimum_size.y=180;scroll.size_flags_vertical=SIZE_EXPAND_FILL;scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED;add_child(scroll)
	var list:=VBoxContainer.new();list.size_flags_horizontal=SIZE_EXPAND_FILL;scroll.add_child(list)
	var rows: Array=app.state.get("rebellion_watch",[])
	if rows.is_empty():list.add_child(Art.label("No active revolts or provinces with high unrest.",17))
	for row: Dictionary in rows:
		var card:=Art.panel("field");card.name=str(row.province);list.add_child(card)
		var column:=VBoxContainer.new();card.add_child(column)
		var heading:=HBoxContainer.new();column.add_child(heading)
		var place: Button=app._button(heading,str(row.name),func():app._select_province(str(row.province));app.world_map.focus_province(str(row.province)))
		place.size_flags_horizontal=SIZE_EXPAND_FILL
		column.add_child(Art.label(title(app,row),18,Art.GOLD,true))
		column.add_child(Art.label("Unrest %.2f | Rebels active"%float(row.unrest) if row.active else "Unrest %.2f | Rebellion progress %.2f%%"%[float(row.unrest),float(row.progress)],16))
		var bar:=ProgressBar.new();bar.max_value=100;bar.value=clampf(100.0*(1.0-float(row.enforce_days)/360.0),0,100) if row.active and int(row.get("enforce_days",-1))>=0 else (0.0 if row.active else float(row.progress));bar.custom_minimum_size.y=16;bar.tooltip_text="Progress toward enforcing demands after 360 days of continued occupation." if row.active else "Progress toward an uprising at 100%.";column.add_child(bar)
		if row.active:
			var demands:=Art.label(str(row.get("demand","")),16);demands.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;column.add_child(demands)
			column.add_child(Art.label("Enforcement in %d days of continued occupation"%int(row.enforce_days) if int(row.get("enforce_days",-1))>=0 else "Occupation timer has not started",15))
			if str(row.get("type",""))!="nationalist":
				var accept: Button=app._button(column,"Grant demands",func():app._act("revolt_concede",{"province":str(row.province)}))
				accept.tooltip_text="Fulfil the stated demand and end this faction's revolt. Stability -25; ruler legitimacy -10. Leading estate gains +20 power for ten years. Peasant settlements also cap taxation at 50% for ten years."
