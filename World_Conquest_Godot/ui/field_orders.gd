extends RefCounted
## Presentation of the existing native army snapshot. Orders retain the
## selected army ID even if the player clicks another stack on the map.
const S = preload("res://ui/economy_style.gd")
const Controls = preload("res://ui/imperial_controls.gd")
const Inspector = preload("res://ui/army_inspector.gd")
const Roster = preload("res://ui/japan_unit_roster.gd")
const Native = preload("res://ui/native_campaign.gd")
const FORMATIONS := {
	"line": "An even front across the battlefield.",
	"column": "A narrow formation with several ranks.",
	"wedge": "Concentrate the front rank at the point of attack.",
	"skirmish": "Spread the front ranks for ranged fighting."
}

static func _painting(app: Control) -> Texture2D:
	var tag: String = app.state.player_tag
	var country: Dictionary = app.state.countries[tag]
	var capital: String = country.get("capital","")
	var region: String = app.world_map.data.provinces.get(capital,{}).get("region","")
	var year := int(app.state.date.year)
	var path := Inspector.art_path(year, region)
	if not path.is_empty(): return app._texture(path)
	var culture: String = country.get("primary_culture",app.map_catalog.countries.get(tag,{}).get("primary_culture",""))
	return preload("res://ui/army_art.gd").painting(year,region,culture)

static func _header(app: Control, body: Container, title: String, subtitle: String) -> void:
	var panel := S.panel("header")
	body.add_child(panel)
	var row := HBoxContainer.new()
	panel.add_child(row)
	var art := _painting(app)
	if art != null:
		var photo := TextureRect.new()
		photo.texture = art
		photo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		photo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		photo.custom_minimum_size = Vector2(158,72)
		photo.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_child(photo)
	var text := VBoxContainer.new()
	text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	text.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	text.add_theme_constant_override("separation",4)
	row.add_child(text)
	for line in [S.label(title,22,S.GOLD,true),S.label(subtitle,16)]:
		line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text.add_child(line)

static func _action_icon(button: Button, key: String) -> void:
	button.icon = load("res://Assets/ui/army_actions/"+key+".png")
	button.expand_icon = true
	button.add_theme_constant_override("icon_max_width",24)
	button.custom_minimum_size.y = 36

static func _composition(army: Dictionary, military: Dictionary) -> String:
	var counts: Dictionary = army.get("composition",{})
	var lines := PackedStringArray()
	for unit: String in counts:
		var count := int(counts[unit])
		if count > 0: lines.append("%d × %s" % [count,Roster.display_name(military,unit)])
	return "    ·    ".join(lines) if not lines.is_empty() else "No active regiments"

static func overview(app: Control, body: VBoxContainer) -> void:
	var data: Dictionary = app.state.military
	var nation: Dictionary = app.state.countries[app.state.player_tag]
	_header(app,body,"%d / %d soldiers" % [data.get("men",0),data.get("army_capacity",0)],
		"Army tradition  %.1f     ·     Base upkeep  %.2f gold per month" % [nation.get("tradition",0),nation.get("monthly_army_upkeep",0)])
	var hire: Button = app._button(body,"Generals",app._open_generals)
	_action_icon(hire,"general")
	var leaders := {}
	var total := 0
	for army: Dictionary in app.state.get("armies",[]):
		if army.owner != app.state.player_tag: continue
		total += 1
		var commander := "No general"
		var key := str(army.get("general_id",""))
		if not key.is_empty():
			if leaders.is_empty():
				for p: Dictionary in Native.invoke("persons").get("persons",{}).values():
					if p.has("leader_id"): leaders[str(p.leader_id)]=str(p.name)
			commander = leaders.get(key,"Assigned general")
		var card := S.panel("alternate" if total%2 else "section")
		body.add_child(card)
		var box := VBoxContainer.new()
		box.add_theme_constant_override("separation",6)
		card.add_child(box)
		var info := HBoxContainer.new()
		box.add_child(info)
		info.add_child(S.icon("army",25))
		var name_label := S.label(str(army.get("name",army.id)),19,S.GOLD,true)
		name_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		info.add_child(name_label)
		info.add_child(S.label("%d men" % army.get("men",0),18,S.INK,true))
		var pv: Dictionary = app.world_map.data.provinces.get(army.get("province",""),{})
		var summary := S.label("    ·    ".join([str(pv.get("name","Unknown")),str(army.get("status","")).capitalize(),str(army.get("formation","line")).capitalize(),commander]),16)
		summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		box.add_child(summary)
		var units := S.label(_composition(army,data),16,Color("#d0d5c4"))
		units.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		box.add_child(units)
		var inspect: Button = app._button(box,"Inspect " + str(army.get("name",army.id)),_inspect.bind(app,str(army.id)))
		inspect.tooltip_text = "Select this army and centre the map on its location."
		_action_icon(inspect,"units")
	if total == 0: body.add_child(S.label("No armies in the field. Recruit troops in an owned province.",16))

static func _inspect(app: Control, id: String) -> void:
	var army: Dictionary = app._player_army(id)
	if army.is_empty():
		app._message("This army is no longer available.")
		return
	if is_instance_valid(app._nation_dialog):
		app._nation_dialog.hide()
		app._nation_dialog.canceled.emit()
	app._select_army(id,false)
	app.world_map.focus_province(str(army.province),app.world_map.zoom)

static func orders(app: Control, body: VBoxContainer, army: Dictionary) -> void:
	var id := str(army.id)
	_header(app,body,str(army.get("name",id)),"%d men   ·   %s" % [army.get("men",0),_composition(army,app.state.military)])
	var choices := VBoxContainer.new()
	choices.name = "Formations"
	body.add_child(choices)
	for key: String in FORMATIONS:
		var btn: Button = app._button(choices,key.capitalize(),_set_order.bind(app,choices,id,key))
		btn.name = key
		btn.icon = Controls.formation_icon(key)
		btn.tooltip_text = FORMATIONS[key]
		btn.custom_minimum_size.y = 41
		btn.toggle_mode = true
		btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
		btn.add_theme_constant_override("h_separation",15)
	_mark_current(choices,army)
	var split := VBoxContainer.new()
	split.name = "Detachments"
	body.add_child(split)
	_splits(app,split,army)

static func _mark_current(box: VBoxContainer, army: Dictionary) -> void:
	for button: Button in box.get_children():
		var active: bool = button.name == str(army.get("formation","line"))
		button.set_pressed_no_signal(active)
		button.text = str(button.name).capitalize() + ("     ·     Current formation" if active else "")
		button.disabled = army.is_empty()

static func _set_order(app: Control, box: VBoxContainer, id: String, key: String) -> void:
	await app._act("formation",{"army":id,"formation":key})
	if is_instance_valid(box): _mark_current(box,app._player_army(id))

static func _splits(app: Control, box: VBoxContainer, army: Dictionary) -> void:
	for child in box.get_children():
		box.remove_child(child)
		child.queue_free()
	var living := 0
	var counts := {}
	for regiment: Dictionary in army.get("regiments",[]):
		if int(regiment.get("men",0)) <= 0: continue
		living += 1
		counts[regiment.unit] = counts.get(regiment.unit,0) + 1
	box.add_child(HSeparator.new())
	if living < 2:
		app._label(box,"At least two living regiments are needed to split an army.")
		return
	for unit: String in counts:
		var name := Roster.display_name(app.state.military,unit)
		var btn: Button = app._button(box,"Split off one " + name,_split.bind(app,box,str(army.id),unit))
		btn.tooltip_text = "%d regiments of this type. Detach one into a new army." % counts[unit]
		_action_icon(btn,"commands")

static func _split(app: Control, box: VBoxContainer, id: String, unit: String) -> void:
	await app._act("split_army",{"army":id,"composition":{unit:1}})
	if not is_instance_valid(box): return
	var army: Dictionary = app._player_army(id)
	_splits(app,box,army)
	var page := box.get_parent()
	if not army.is_empty():
		var header := page.get_child(0)
		page.remove_child(header)
		header.queue_free()
		_header(app,page,str(army.get("name",id)),"%d men   ·   %s" % [army.get("men",0),_composition(army,app.state.military)])
		page.move_child(page.get_child(-1),0)

