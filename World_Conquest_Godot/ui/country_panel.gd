extends TabContainer
const Native = preload("res://ui/native_campaign.gd")
const Card = preload("res://ui/character_card.gd")
const Art = preload("res://ui/japan_house_art.gd")
const Skills := {"administrative":"Administration", "diplomatic":"Diplomacy", "military":"Military"}
var app: Control
var household_labels: Dictionary = {}
var household_rows := {}
var japanese_art := false
var household_stamp := ""
var household_pending := false

func _page(tabs: TabContainer, title: String) -> VBoxContainer:
	var page := VBoxContainer.new()
	page.name = title
	tabs.add_child(page)
	return page

func _caption(parent: Control, text: String, pixels: int, color: Color) -> Label:
	var label: Label = app._label(parent, text)
	label.add_theme_font_size_override("font_size",pixels)
	label.add_theme_color_override("font_color",color)
	return label

func _make_role(parent: Control, role: String) -> void:
	var frame := PanelContainer.new()
	parent.add_child(frame)
	var box := StyleBoxFlat.new()
	box.bg_color = Color("#203236") if role == "ruler" else Color("#19282e")
	box.border_color = Color("#bd995a") if role == "ruler" else Color("#6a614b")
	box.set_border_width_all(1)
	box.set_content_margin_all(10)
	box.content_margin_right = 16
	box.set_corner_radius_all(3)
	frame.add_theme_stylebox_override("panel",box)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation",16)
	frame.add_child(row)
	var portrait := TextureRect.new()
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	portrait.custom_minimum_size = Vector2(84,94)
	portrait.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(portrait)
	var identity := VBoxContainer.new()
	identity.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	identity.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	identity.add_theme_constant_override("separation",3)
	row.add_child(identity)
	_caption(identity,role.capitalize(),16,Color("#efc983"))
	var label := _caption(identity,"",18,Color("#fcf1d7"))
	label.custom_minimum_size.x = 200
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	household_labels[role] = label
	var stats := HBoxContainer.new()
	stats.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	stats.add_theme_constant_override("separation",10)
	row.add_child(stats)
	var values := {}
	for stat: String in Skills:
		stats.add_child(VSeparator.new())
		var column := VBoxContainer.new()
		column.custom_minimum_size.x = 92
		stats.add_child(column)
		_caption(column,Skills[stat],14,Color("#d9ceaf")).horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var value := _caption(column,"",25,Color("#f5d490"))
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		values[stat] = value
	var details: Button = app._button(row,"Details",func():
		Card.open(app,str(label.get_meta("character_id",""))))
	details.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	for item: Control in [label,portrait]:
		item.gui_input.connect(func(event: InputEvent):
			if details.visible and event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
				item.accept_event()
				details.pressed.emit())
	household_rows[role] = {"portrait":portrait,"stats":stats,"values":values,"details":details}

func configure(host: Control) -> void:
	app = host
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_font_size_override("font_size",14);get_tab_bar().add_theme_font_size_override("font_size",14)
	var response := Native.invoke("country")
	var country: Dictionary = response.get("country", {})
	var rules: Dictionary = response.get("rules", {})
	var overview := _page(self, "Household")
	var court_page := _page(self, "Court")
	var dynasties := _page(self, "Dynasties")
	var council_page := _page(self, "Council")
	var values := _page(self, "Values")
	var page := _page(self, "Laws")
	var reforms := _page(self, "Reforms")
	var decisions_page := _page(self, "Decisions")
	var ideas:=preload("res://ui/national_ideas_panel.gd").new();add_child(ideas);ideas.configure(app)
	var persons: Dictionary = Native.invoke("persons")
	var nation: Dictionary = app.map_catalog.get("countries",{}).get(str(app.state.player_tag),{})
	japanese_art = app.map_catalog.get("id","") == "japan_1400" and nation.get("primary_culture","") == "Japanese"
	overview.add_theme_constant_override("separation",8)
	for role: String in ["ruler", "heir", "consort"]:
		_make_role(overview,role)
	var modifiers := preload("res://ui/modifier_strip.gd").new();overview.add_child(modifiers);modifiers.configure(app,"country",str(app.state.player_tag))
	_show_household(persons)
	var council := preload("res://ui/council_panel.gd").new()
	council_page.add_child(council)
	council.configure(app)
	var board := preload("res://ui/values_board.gd").new()
	values.add_child(board); board.configure(country.get("values",{}),rules.get("axes",[]))
	for category: String in rules.get("categories",{}):
		var definition: Dictionary = rules.categories[category]
		app._label(page,str(definition.name))
		var choices := HFlowContainer.new(); page.add_child(choices)
		for law: String in definition.laws:
			var entry: Dictionary = definition.laws[law]
			var active := str(country.get("enacted_laws",{}).get(category,"")) == law
			var button: Button = app._button(choices,str(entry.name) + (" (enacted)" if active else ""),func():
				await app._act("enact_law",{"category":category,"law":law}))
			button.icon = app._texture("res://Assets/ui/laws/"+category+".png"); button.expand_icon = true
			button.add_theme_constant_override("icon_max_width",24)
			button.disabled = active or not preload("res://ui/value_requirements.gd").allowed(country,entry)
			var text := "%.2f prestige, %.1f ruler legitimacy. One change per category every %d days." % [float(entry.prestige)*(1.0+float(country.get("corruption",0))/100.0+(0.25 if int(country.get("bankrupt_until",-1))>int(app.state.day) else 0.0)),float(entry.get("legitimacy",5)),int(rules.get("law_cooldown_days",365))]
			button.tooltip_text = text+"\nRaising mobilization costs %d stability; new reserves arrive over 180 days. Lowering the law does not return men to population." % int(entry.get("stability",0))+preload("res://ui/value_requirements.gd").effects(entry,rules.axes)+preload("res://ui/value_requirements.gd").describe(entry,rules.axes)
		page.add_child(HSeparator.new())

	var court := preload("res://ui/court_panel.gd").new()
	court_page.add_child(court)
	court.configure(app)
	if app.map_catalog.get("id","")=="japan_1400":
		var effects_page := council_page
		var effects:=preload("res://ui/japan_council_effects.gd").new()
		effects.name="CouncilEffects"
		effects_page.add_child(effects)
		effects_page.move_child(effects,0)
		effects.configure(host)
		var ledger:=preload("res://ui/japan_clan.gd").new()
		dynasties.add_child(ledger)
		ledger.configure(app)
	else:
		_legacy_tree(dynasties, persons, country)
	var government:=preload("res://ui/government_panel.gd").new();government.name="GovernmentReforms";reforms.add_child(government);government.configure(app)
	var decisions:=preload("res://ui/decisions_panel.gd").new();decisions_page.add_child(decisions);decisions.configure(app)

func _legacy_tree(dynasties: VBoxContainer, persons: Dictionary, country: Dictionary) -> void:
	app._label(dynasties,"Dynasties and family connections")
	var picker:=OptionButton.new();picker.name="DynastyPicker";dynasties.add_child(picker)
	var houses: Array=[]
	for person: Dictionary in persons.get("persons",{}).values():
		var house: String=person.get("dynasty","")
		if not house.is_empty() and not house in houses: houses.append(house)
	houses.sort()
	for house: String in houses:
		picker.add_item(house)
		picker.set_item_metadata(picker.item_count-1,house)
	var own: int=houses.find(str(country.get("dynasty","")))
	if own>=0: picker.select(own)
	app._button(dynasties,"Open dynasty",func():
		if picker.selected>=0: preload("res://ui/dynasty_window.gd").open(app,str(picker.get_item_metadata(picker.selected))))
	app._label(dynasties,"Includes parents, children and cross-household spouses. Imported scenario rulers and generated families are marked.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART

func _process(_delta: float) -> void:
	if not is_visible_in_tree() or current_tab!=0 or household_pending: return
	var stamp:=str(app.state.get("day",0))
	if stamp==household_stamp: return
	household_pending=true;app._after_day(self,_refresh_household)

func _refresh_household() -> void:
	household_pending=false
	if is_queued_for_deletion():return
	_show_household(Native.invoke("persons"))

func _show_household(data: Dictionary) -> void:
	household_stamp = str(app.state.get("day", 0))
	for role: String in household_labels:
		var person: Dictionary = data.get("persons", {}).get(data.get("household", {}).get(role, ""), {})
		var row: Dictionary = household_rows[role]
		var label: Label = household_labels[role]
		var portrait: TextureRect = row.portrait
		row.stats.visible = not person.is_empty()
		row.details.visible = not person.is_empty()
		if person.is_empty():
			for item: Control in [label,portrait]:
				item.set_meta("character_id","")
				item.mouse_default_cursor_shape = Control.CURSOR_ARROW
				item.tooltip_text = ""
			portrait.hide()
			label.text = "None recorded"
			continue
		portrait.texture = Art.portrait(person) if japanese_art else null
		portrait.visible = portrait.texture != null
		for item: Control in [label,portrait]:
			Card.bind_person(item,app,str(person.id))
			item.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
			item.tooltip_text = "Click to inspect %s." % person.name
		row.details.tooltip_text = "View %s’s character, traits and family." % person.name
		var skills: Dictionary = person.get("skills", {})
		label.text = "%s\nAge %d    ·    Legitimacy %.1f%%" % [person.name,person.age,person.get("legitimacy",100)]
		for stat: String in Skills:
			row.values[stat].text = str(int(skills.get(stat,0)))
