extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var rules: Dictionary
var cards: Dictionary = {}
var pages: TabContainer
var _day := -1
const JAPAN_DESCRIPTIONS := {"crown": "Ruling house and kin", "nobility": "Warrior houses", "burghers": "Townspeople and merchants", "clergy": "Temples and shrines", "commoners": "Peasant households", "clansmen": "Local warrior families"}

func configure(controller: Control) -> void:
	app = controller
	rules = Native.read_json("res://data/content/nation_systems.json")
	refresh()

func refresh() -> void:
	var selected := pages.current_tab if is_instance_valid(pages) else 0
	for child: Node in get_children():
		remove_child(child); child.queue_free()
	cards.clear()
	var primary_culture: String = str(app.state.countries.get(app.state.player_tag, {}).get("primary_culture", ""))
	var nation: Dictionary = Native.invoke("society").get("nation", {})
	custom_minimum_size = Vector2(660, 220)
	_day = int(app.state.get("day", 0))
	pages = TabContainer.new()
	pages.name = "EstatePages"
	pages.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_child(pages)
	var overview := VBoxContainer.new()
	overview.name = "Estates"
	pages.add_child(overview)
	var quests := VBoxContainer.new()
	quests.name = "Objectives"
	pages.add_child(quests)
	pages.current_tab = selected
	var diet: Button = app._button(overview, "Call Diet", _open_diet)
	diet.name = "CallDiet"
	diet.tooltip_text = "Choose one timed Estate objective. Acceptance costs 25 gold and 5 prestige, modified by inflation/corruption; once per 365 days. Success grants the requesting estate +15 loyalty and the listed rewards. Failure loses estate loyalty and ruler legitimacy. Opening or cancelling is free."
	var grid := GridContainer.new()
	grid.name = "EstateGrid"
	grid.columns = 1
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	overview.add_child(grid)
	preload("res://ui/estate_quests.gd").populate(app, quests, Native.invoke("estate_quests"), _open_diet)
	var flavor: Dictionary = Native.read_json("res://data/content/world_systems.json").get("estate_flavor", {})
	for group: String in ["estates", "foreign_estates"]:
		var names: Array = nation.get(group, {}).keys()
		names.sort()
		if "crown" in names: names.erase("crown"); names.push_front("crown")
		for name: String in names:
			var estate: Dictionary = nation[group][name]
			if not estate.get("active", true) and group == "estates": continue
			var kind := str(estate.get("type", name))
			var frame := preload("res://ui/economy_style.gd").panel("card")
			frame.custom_minimum_size.x = 640
			frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			grid.add_child(frame)
			var card := HBoxContainer.new()
			frame.add_child(card); cards[group + ":" + name] = card
			var estate_culture := primary_culture if group == "estates" else str(estate.get("culture", ""))
			var title: String = preload("res://ui/estate_names.gd").caption(estate_culture, kind, kind.capitalize())
			if group == "foreign_estates": title = estate_culture + " " + title
			var caption: Label = app._label(card, title.strip_edges())
			caption.custom_minimum_size.x = 145
			caption.size_flags_horizontal = Control.SIZE_FILL
			caption.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			caption.autowrap_mode = TextServer.AUTOWRAP_OFF
			caption.mouse_filter = Control.MOUSE_FILTER_STOP
			caption.tooltip_text = str(JAPAN_DESCRIPTIONS.get(kind, kind.capitalize())) + "\n" + str(flavor.get(kind, "A recognized estate of this nation."))
			if primary_culture != "Japanese": caption.tooltip_text = kind.capitalize() + "\n" + str(flavor.get(kind, "A recognized estate of this nation."))
			var is_crown: bool=group=="estates" and name=="crown"
			var stats := VBoxContainer.new()
			stats.name = "EstateStats"
			stats.custom_minimum_size.x = 233
			stats.add_theme_constant_override("separation", 4)
			card.add_child(stats)
			_stat(stats, "power", "%.1f%%" % estate.get("power",0), "Power: this estate's political influence.")
			var value := float(estate.get("effective_loyalty",estate.get("loyalty",50)))
			var equilibrium := float(estate.get("loyalty_equilibrium",50))
			var loyalty := _stat(stats, "loyalty", "%.1f%%" % value, "Loyalty\nEquilibrium: %.1f%%\nProjected monthly change: %+.2f percentage points.\nEach month loyalty moves 15%% of the gap toward equilibrium. Privileges, taxation and provisioning modify it." % [equilibrium,(equilibrium-value)*0.15])
			loyalty.add_theme_color_override("font_color",loyalty_color(value))
			if not is_crown:
				_stat(stats, "embellishment", "%.1f%%" % estate.get("embellishment",10), "Embellishment diverts this estate's power-weighted share of gross province income into its own wealth.")
				_stat(stats, "wealth", "%.2f" % estate.get("wealth",0), "Private wealth. Disloyal estate wealth can finance larger rebellions.")
			var slots := VBoxContainer.new()
			slots.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			card.add_child(slots)
			var privileges: Array = estate.get("privileges", [])
			var country: Dictionary=app.state.countries.get(app.state.player_tag,{})
			var limit:=maxi(0,4+int(country.get("estate_privilege_slots_bonus",0))+int(estate.get("privilege_slots_bonus",0)))
			var choose: Button=app._button(slots,"Choose privilege",func():_picker(name,kind,privileges))
			choose.name="ChoosePrivilege"
			choose.tooltip_text="%d / %d privileges. Revoke existing privileges or choose another; extra slots require modifiers." % [privileges.size(),limit]
			for index in range(privileges.size()):
				var privilege := str(privileges[index]) if index < privileges.size() else ""
				var definition: Dictionary = rules.get("estate_privileges", {}).get(kind, {}).get(privilege, {})
				var button: Button = app._button(slots, "+" if privilege.is_empty() else "", func(): _picker(name, kind, privileges))
				button.custom_minimum_size = Vector2(32, 32)
				button.icon = _icon(definition); button.expand_icon = true
				button.add_theme_constant_override("icon_max_width", 24)
				button.tooltip_text = str(definition.get("name", "Choose privilege"))
			var actions := MenuButton.new()
			var spacer := Control.new()
			spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			card.add_child(spacer)
			actions.name = "EstateInteractions"
			actions.text = "Interactions  ▾"
			actions.flat = false
			actions.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			actions.tooltip_text = "View available actions, costs and effects for " + title.strip_edges() + "."
			card.add_child(actions)
			var menu := actions.get_popup()
			var choices: Array = ["gift"] if is_crown else ["gift", "audit", "levy"]
			if group == "foreign_estates": choices.append("suspend")
			for action: String in choices:
				menu.add_item(action.capitalize())
				menu.set_item_disabled(menu.item_count - 1, not estate.get("active", true) and action != "suspend")
				menu.set_item_tooltip(menu.item_count - 1, {"gift":"25 gold: loyalty +10; non-Crown embellishment +2.", "audit":"15 gold and 3 prestige: embellishment -15, loyalty -8.", "levy":"2 prestige: take up to 50 wealth, loyalty -12.", "suspend":"Suspend the foreign estate; preserve its privileges and wealth."}[action] + " 180-day interaction cooldown (except suspension).")
			menu.index_pressed.connect(func(index: int):
				await app._act("estate_action", {"estate":group + ":" + name, "action":choices[index]})
				refresh())
	var accept: Button = app._button(overview, "Accept foreign estate", _accept_picker)
	accept.name = "AcceptForeignEstate"
	accept.tooltip_text = "Accepted or Integrated foreign cultures may form an estate. At most four foreign estates."
	accept.disabled = bool(app.state.countries.get(app.state.player_tag, {}).get("nomadic", false))

func _accept_picker() -> void:
	var result := Native.invoke("society")
	var nation: Dictionary = result.get("nation", {})
	var body: VBoxContainer = app._dialog("Accept foreign estate")
	var count := 0
	for culture: String in nation.get("cultures", {}):
		if not str(nation.get("culture_acceptance", {}).get(culture, "Neutral")) in ["Accepted", "Integrated"]: continue
		for kind: String in ["nobility", "burghers", "clergy", "commoners"]:
			var key := culture + " " + kind.capitalize()
			if nation.get("foreign_estates", {}).has(key): continue
			count += 1
			var button: Button = app._button(body, key, func():
				await app._act("foreign_estate", {"culture":culture, "kind":kind})
				body.get_meta("dialog").queue_free(); refresh())
			button.disabled = nation.get("foreign_estates", {}).size() >= 4
			button.tooltip_text = "Create or restore this estate, retaining saved privileges. Four foreign estate slots in total."
	if count == 0: app._label(body, "Raise a foreign culture to Accepted or Integrated first.")
	app.PopupLayout.show_body(body)

func _stat(row: Container, kind: String, value: String, description: String) -> Label:
	var cell := HBoxContainer.new()
	cell.name = kind.capitalize()
	cell.add_theme_constant_override("separation", 6)
	cell.mouse_filter = Control.MOUSE_FILTER_STOP
	cell.tooltip_text = description
	row.add_child(cell)
	var emblem := TextureRect.new()
	emblem.texture = app._texture("res://Assets/ui/estate_stats/"+kind+".png")
	emblem.custom_minimum_size = Vector2(24,24)
	emblem.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	emblem.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	emblem.mouse_filter = Control.MOUSE_FILTER_PASS
	cell.add_child(emblem)
	var caption: Label = app._label(cell, kind.capitalize())
	caption.add_theme_font_size_override("font_size", 15)
	caption.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caption.custom_minimum_size.x = 114
	caption.autowrap_mode = TextServer.AUTOWRAP_OFF
	var label: Label = app._label(cell, value)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	label.autowrap_mode = TextServer.AUTOWRAP_OFF
	label.name = kind.capitalize()+"Value"
	label.add_theme_font_size_override("font_size",16)
	label.mouse_filter = Control.MOUSE_FILTER_PASS
	return label

func _process(_delta: float) -> void:
	# Preserve estate controls and tab geometry across daily updates.
	if is_visible_in_tree() and not app.get("_advancing") and _day != int(app.state.get("day", 0)):
		_day = int(app.state.get("day", 0))
		var quests: VBoxContainer = pages.get_child(1)
		for child: Node in quests.get_children(): quests.remove_child(child); child.queue_free()
		preload("res://ui/estate_quests.gd").populate(app, quests, Native.invoke("estate_quests"), _open_diet)
		var country: Dictionary = app.state.countries.get(app.state.player_tag, {})
		for key: String in cards:
			var estate: Dictionary = country.get(key.get_slice(":", 0), {}).get(key.get_slice(":", 1), {})
			for stat: String in ["power", "loyalty", "embellishment", "wealth"]:
				var label: Label = cards[key].find_child(stat.capitalize() + "Value", true, false)
				if label == null: continue
				var value := float(estate.get("effective_loyalty", estate.get("loyalty", 50))) if stat == "loyalty" else float(estate.get(stat, 0))
				label.text = "%.2f" % value if stat == "wealth" else "%.1f%%" % value
				if stat == "loyalty":
					label.add_theme_color_override("font_color", loyalty_color(value))
					var equilibrium := float(estate.get("loyalty_equilibrium", 50))
					label.get_parent().tooltip_text = "Loyalty\nEquilibrium: %.1f%%\nProjected monthly change: %+.2f percentage points.\nMonthly recovery is 15%% of the gap toward equilibrium." % [equilibrium, (equilibrium - value) * 0.15]

func _open_diet() -> void:
	app._after_day(self, func(): preload("res://ui/estate_quests.gd").open_diet(app, refresh))


func _icon(definition: Dictionary) -> Texture2D:
	var path := str(definition.get("icon_asset", ""))
	return app._texture("res://" + path) if not path.is_empty() else null

func _picker(estate: String, kind: String, selected: Array) -> void:
	var title: String = preload("res://ui/estate_names.gd").caption(str(app.state.countries.get(app.state.player_tag, {}).get("primary_culture", "")), kind, kind.capitalize()) if estate == kind else estate.capitalize()
	var body: VBoxContainer = app._dialog("Privileges - " + title)
	var catalog: Dictionary = rules.get("estate_privileges", {}).get(kind, {})
	if catalog.is_empty(): app._label(body, "No privileges are authored for this estate yet.")
	for key: String in catalog:
		var definition: Dictionary = catalog[key]
		var button: Button = app._button(body, ("Revoke " if key in selected else "Grant ") + str(definition.get("name", key)), func():
			await app._act("privilege", {"estate": estate, "privilege": key})
			body.get_meta("dialog").queue_free()
			refresh())
		var country: Dictionary=app.state.countries.get(app.state.player_tag,{})
		var estates: Dictionary=country.get("estates",{}) if country.get("estates",{}).has(estate) else country.get("foreign_estates",{})
		var limit:=maxi(0,4+int(country.get("estate_privilege_slots_bonus",0))+int(estates.get(estate,{}).get("privilege_slots_bonus",0)))
		button.disabled=not key in selected and selected.size()>=limit
		button.tooltip_text="Privilege limit reached (%d). Revoke one first." % limit if button.disabled else str(definition.get("description",""))
		button.icon = _icon(definition)
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width", 30)
		app._label(body, "Loyalty %+.1f · Power %+.1f\n%s" % [definition.get("loyalty", 0), definition.get("power", 0), definition.get("effects", definition.get("description", ""))])
	app.PopupLayout.show_body(body)


static func loyalty_color(value: float) -> Color:
	return Color("#e77561") if value<33 else Color("#b4df70") if value>66 else preload("res://ui/economy_style.gd").INK
