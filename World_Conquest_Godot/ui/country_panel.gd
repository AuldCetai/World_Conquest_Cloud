extends TabContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var household_labels: Dictionary = {}
var household_stamp := ""
var household_pending := false
var household_tabs := TabContainer.new()

func _page(tabs: TabContainer, title: String) -> VBoxContainer:
	var page := VBoxContainer.new()
	page.name = title
	tabs.add_child(page)
	return page

func configure(host: Control) -> void:
	app = host
	add_theme_font_size_override("font_size",14);get_tab_bar().add_theme_font_size_override("font_size",14)
	var response := Native.invoke("country")
	var country: Dictionary = response.get("country", {})
	var rules: Dictionary = response.get("rules", {})
	var overview := _page(self, "Household")
	household_tabs.name = "HouseholdActions"
	overview.add_child(household_tabs)
	household_tabs.get_tab_bar().add_theme_font_size_override("font_size", 14)
	var shortcuts := _page(household_tabs, "Household actions")
	var court_page := _page(self, "Court")
	var dynasties := _page(self, "Dynasties")
	var council_page := _page(self, "Council")
	var values := _page(self, "Values")
	set_tab_hidden(values.get_index(), true) # Japan branch does not expose Values.
	var page := _page(self, "Laws")
	var reforms := _page(self, "Reforms")
	var decisions_page := _page(self, "Decisions")
	var persons: Dictionary = Native.invoke("persons")
	for role: String in ["ruler", "heir", "consort"]:
		app._label(overview, role.capitalize())
		household_labels[role] = app._label(overview)
		household_labels[role].autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_show_household(persons)
	overview.move_child(household_tabs, overview.get_child_count()-1)
	overview.add_child(HSeparator.new())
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
			button.icon = app._texture("res://assets/ui/laws/"+category+".svg"); button.expand_icon = true
			button.add_theme_constant_override("icon_max_width",24)
			button.disabled = active or not preload("res://ui/value_requirements.gd").allowed(country,entry)
			var text := "%s gold, %s prestige. One change per category every %d days." % [snappedf(float(entry.gold) * (1.0 + float(country.get("inflation", 0)) / 100.0), 0.01), snappedf(float(entry.prestige) * (1.0 + float(country.get("corruption", 0)) / 100.0 + (0.25 if int(country.get("bankrupt_until", -1)) > int(app.state.day) else 0.0)), 0.01), int(rules.get("law_cooldown_days", 365))]
			button.tooltip_text = text+preload("res://ui/value_requirements.gd").effects(entry,rules.axes)+preload("res://ui/value_requirements.gd").describe(entry,rules.axes)
		page.add_child(HSeparator.new())

	var court := preload("res://ui/court_panel.gd").new()
	court_page.add_child(court)
	court.configure(app)
	if app.map_catalog.get("id","")=="japan_1400":
		var effects_page := council_page
		var effects:=preload("res://ui/japan_council_effects.gd").new()
		effects.name="CouncilEffects"
		effects_page.add_child(effects)
		effects.configure(host)
		var ledger:=preload("res://ui/japan_clan.gd").new()
		dynasties.add_child(ledger)
		ledger.configure(app)
		var bar:=HBoxContainer.new()
		shortcuts.add_child(bar)
		app._button(bar,"Manage dynasty",func(): current_tab=dynasties.get_index())
		app._button(bar,"Court and ports",func(): current_tab=court_page.get_index())
		app._button(bar,"National modifiers",func(): current_tab=council_page.get_index())
		app._label(bar, "House of "+str(persons.get("dynasty","")))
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
	if not is_visible_in_tree() or current_tab!=0 or household_tabs.current_tab!=0 or household_pending: return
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
		if person.is_empty():
			household_labels[role].text = "None recorded"
			continue
		var skills: Dictionary = person.get("skills", {})
		household_labels[role].text = "%s | age %d | ADM %d / DIP %d / MIL %d | Legitimacy %.1f%%" % [
			person.name, person.age, skills.get("administrative", 0), skills.get("diplomatic", 0), skills.get("military", 0),person.get("legitimacy",100)]
