extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var rules: Dictionary
var cards: Dictionary = {}

func configure(controller: Control) -> void:
	app = controller
	rules = Native.read_json("res://data/content/nation_systems.json")
	refresh()

func refresh() -> void:
	for child: Node in get_children():
		remove_child(child); child.queue_free()
	cards.clear()
	var nation: Dictionary = Native.invoke("society").get("nation", {})
	custom_minimum_size = Vector2(660, 220)
	var diet: Button = app._button(self, "Call diet", func():
		await app._act("estate_action", {"action": "diet"})
		refresh())
	diet.tooltip_text = "25 gold, 5 prestige. Active estates: loyalty +10, power +3, non-Crown embellishment +3. Once per 365 days."
	var grid := GridContainer.new()
	grid.name = "EstateGrid"
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	add_child(grid)
	var flavor: Dictionary = Native.read_json("res://data/content/world_systems.json").get("estate_flavor", {})
	for group: String in ["estates", "foreign_estates"]:
		var names: Array = nation.get(group, {}).keys()
		names.sort()
		if "crown" in names: names.erase("crown"); names.push_front("crown")
		for name: String in names:
			var estate: Dictionary = nation[group][name]
			if not estate.get("active", true) and group == "estates": continue
			var kind := str(estate.get("type", name))
			var frame := PanelContainer.new()
			frame.custom_minimum_size.x = 320
			frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			var style := StyleBoxFlat.new()
			style.bg_color = Color("#d8cdb5")
			style.border_color = Color("#78634c")
			style.set_border_width_all(1)
			style.set_content_margin_all(9)
			frame.add_theme_stylebox_override("panel", style)
			grid.add_child(frame)
			var card := VBoxContainer.new()
			frame.add_child(card); cards[group + ":" + name] = card
			var caption: Label = app._label(card, name.capitalize() + (" (Foreign)" if group == "foreign_estates" else ""))
			caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			caption.mouse_filter = Control.MOUSE_FILTER_STOP
			caption.tooltip_text = str(flavor.get(kind, "A recognized estate of this nation."))
			var is_crown: bool=group=="estates" and name=="crown"
			app._label(card,"Power %.1f%%" % estate.get("power",0))
			var value:=float(estate.get("effective_loyalty",estate.get("loyalty",50)))
			var equilibrium:=float(estate.get("loyalty_equilibrium",50))
			var loyalty: Label=app._label(card,"Loyalty %.1f%%" % value);loyalty.name="Loyalty"
			loyalty.add_theme_color_override("font_color",loyalty_color(value))
			loyalty.mouse_filter=Control.MOUSE_FILTER_STOP
			loyalty.tooltip_text="Equilibrium: %.1f%%\nProjected monthly change: %+.2f percentage points.\nEach month loyalty moves15%% of the gap toward equilibrium. Base50%%; privileges, taxation, cultural spending and provisioning modify it. Diets/interactions temporarily change current loyalty." % [equilibrium,(equilibrium-value)*0.15]
			if not is_crown:
				var wealth: Label=app._label(card,"Embellishment %.1f%% | Wealth %.2f" % [estate.get("embellishment",10),estate.get("wealth",0)])
				wealth.tooltip_text="Embellishment diverts this estate's power-weighted share of gross province income into its own wealth. Disloyal estate wealth can finance larger rebellions.";wealth.mouse_filter=Control.MOUSE_FILTER_STOP
			var slots := HFlowContainer.new()
			card.add_child(slots)
			var privileges: Array = estate.get("privileges", [])
			for index in range(maxi(4, privileges.size())):
				var privilege := str(privileges[index]) if index < privileges.size() else ""
				var definition: Dictionary = rules.get("estate_privileges", {}).get(kind, {}).get(privilege, {})
				var button: Button = app._button(slots, "+" if privilege.is_empty() else "", func(): _picker(name, kind, privileges))
				button.custom_minimum_size = Vector2(44, 38)
				button.icon = _icon(definition); button.expand_icon = true
				button.add_theme_constant_override("icon_max_width", 28)
				button.tooltip_text = str(definition.get("name", "Choose privilege"))
			var actions := HBoxContainer.new()
			card.add_child(actions)
			for action: String in (["gift"] if is_crown else ["gift", "audit", "levy"]):
				var button: Button = app._button(actions, action.capitalize(), func():
					await app._act("estate_action", {"estate": group + ":" + name, "action": action})
					refresh())
				button.tooltip_text = ("25 gold: loyalty +10. 180-day interaction cooldown." if is_crown else {"gift": "25 gold: loyalty +10, embellishment +2.", "audit": "15 gold, 3 prestige: embellishment -15, loyalty -8.", "levy": "2 prestige: take up to 50 saved wealth, loyalty -12."}[action] + " 180-day interaction cooldown.")
				button.disabled = not estate.get("active",true)
			if group == "foreign_estates":
				var suspend: Button = app._button(card,"Suspend estate",func():
					await app._act("estate_action",{"estate":group+":"+name,"action":"suspend"});refresh())
				suspend.tooltip_text = "Free an accepted-estate slot; retain all privileges and wealth in the dormant record."
	app._label(self,"Accepted foreign estates: %d / 4" % nation.get("foreign_estates",{}).size())
	var accept_row := HFlowContainer.new()
	add_child(accept_row)
	var cultures := OptionButton.new()
	accept_row.add_child(cultures)
	for culture: String in nation.get("culture_acceptance", {}):
		if nation.culture_acceptance[culture] in ["Accepted", "Integrated"]: cultures.add_item(culture)
	for kind: String in ["nobility", "burghers", "clergy", "commoners"]:
		var accept: Button = app._button(accept_row, "Accept " + kind.capitalize(), func():
			if cultures.selected >= 0:
				await app._act("foreign_estate", {"culture": cultures.get_item_text(cultures.selected), "kind": kind})
				refresh())
		accept.disabled = nation.get("foreign_estates",{}).size() >= 4 or cultures.item_count == 0 or bool(app.state.countries[app.state.player_tag].get("nomadic", false))

	if not nation.get("dormant_foreign_estates",{}).is_empty():
		app._label(self,"Dormant foreign estates (preserved; restore via acceptance when space is available):")
		for name: String in nation.dormant_foreign_estates: app._label(self,name)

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


static func loyalty_color(value: float) -> Color:
	return Color("#b91c1c") if value<33 else Color("#15803d") if value>66 else Color("#292316")
