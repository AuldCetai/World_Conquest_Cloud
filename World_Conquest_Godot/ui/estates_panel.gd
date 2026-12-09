extends TabContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var rules: Dictionary

func configure(controller: Control) -> void:
	app = controller
	rules = Native.read_json("res://data/content/nation_systems.json")
	refresh()

func refresh() -> void:
	var selected := current_tab
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	var nation: Dictionary = Native.invoke("society").get("nation", {})
	custom_minimum_size = Vector2(560, 220)
	for group: String in ["estates", "foreign_estates"]:
		var page := VBoxContainer.new()
		page.name = "Basic Estates" if group == "estates" else "Foreign Estates"
		add_child(page)
		var names: Array = nation.get(group, {}).keys()
		names.sort()
		if "crown" in names:
			names.erase("crown")
			names.push_front("crown")
		for name: String in names:
			var estate: Dictionary = nation[group][name]
			if not estate.get("active", true): continue
			var kind := str(estate.get("type", name))
			var caption: Label = app._label(page, "%s — power %.1f · loyalty %.1f" % [name.capitalize(), estate.get("power", 0), estate.get("effective_loyalty", estate.get("loyalty", 0))])
			caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			var slots := HBoxContainer.new()
			page.add_child(slots)
			var privileges: Array = estate.get("privileges", [])
			for index in range(maxi(4, privileges.size())):
				var privilege := str(privileges[index]) if index < privileges.size() else ""
				var definition: Dictionary = rules.get("estate_privileges", {}).get(kind, {}).get(privilege, {})
				var button: Button = app._button(slots, "+" if privilege.is_empty() else "", func(): _picker(name, kind, privileges))
				button.custom_minimum_size = Vector2(44, 38)
				button.icon = _icon(definition)
				button.expand_icon = true
				button.add_theme_constant_override("icon_max_width", 28)
				button.tooltip_text = str(definition.get("name", "Choose privilege"))
			if kind == "crown": app._label(page, rules.get("crown_loyalty_note", "")).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		if group == "foreign_estates":
			var cultures := OptionButton.new()
			page.add_child(cultures)
			for culture: String in nation.get("culture_acceptance", {}):
				if nation.culture_acceptance[culture] in ["Accepted", "Integrated"]: cultures.add_item(culture)
			for kind: String in ["nobility", "burghers", "clergy", "commoners"]:
				var accept: Button = app._button(page, "Accept " + kind.capitalize(), func():
					if cultures.selected >= 0:
						await app._act("foreign_estate", {"culture": cultures.get_item_text(cultures.selected), "kind": kind})
						refresh())
				accept.disabled = cultures.item_count == 0 or bool(app.state.countries[app.state.player_tag].get("nomadic", false))
	current_tab = clampi(selected, 0, get_tab_count() - 1)

func _icon(definition: Dictionary) -> Texture2D:
	var path := str(definition.get("icon_asset", ""))
	return app._texture("res://" + path) if not path.is_empty() else null

func _picker(estate: String, kind: String, selected: Array) -> void:
	var body: VBoxContainer = app._dialog("Privileges — " + estate)
	var catalog: Dictionary = rules.get("estate_privileges", {}).get(kind, {})
	if catalog.is_empty(): app._label(body, "No privileges are authored for this estate yet.")
	for key: String in catalog:
		var definition: Dictionary = catalog[key]
		var button: Button = app._button(body, ("Revoke " if key in selected else "Grant ") + str(definition.get("name", key)), func():
			await app._act("privilege", {"estate": estate, "privilege": key})
			body.get_meta("dialog").queue_free()
			refresh())
		button.icon = _icon(definition)
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width", 30)
		app._label(body, "Loyalty %+.1f · Power %+.1f\n%s" % [definition.get("loyalty", 0), definition.get("power", 0), definition.get("effects", definition.get("description", ""))])
	app.PopupLayout.show_body(body)
