extends TabContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var household_labels: Dictionary = {}
var household_stamp := ""
var household_pending := false

func configure(host: Control) -> void:
	app = host
	add_theme_font_size_override("font_size",14);get_tab_bar().add_theme_font_size_override("font_size",14)
	for child: Node in get_children(): remove_child(child); child.queue_free()
	var response := Native.invoke("country")
	var country: Dictionary = response.get("country", {})
	var rules: Dictionary = response.get("rules", {})
	for name: String in ["Household","Values","Laws","Court","Dynasties","Reforms","Decisions","Council"]:
		var page := VBoxContainer.new(); page.name = name; add_child(page)
	var persons: Dictionary = Native.invoke("persons")
	var household: Control = get_child(0)
	for role: String in ["ruler","heir","consort"]:
		app._label(household,role.capitalize())
		var id: String=persons.get("household",{}).get(role,"")
		var person: Dictionary=persons.get("persons",{}).get(id,{})
		household_labels[role] = app._label(household,str(person.get("name","None recorded"))+(" | age %s%d | ADM %d / DIP %d / MIL %d" % ["",int(person.get("age",0)),person.get("skills",{}).get("administrative",0),person.get("skills",{}).get("diplomatic",0),person.get("skills",{}).get("military",0)] if not person.is_empty() else ""))
	var board := preload("res://ui/values_board.gd").new()
	get_child(1).add_child(board); board.configure(country.get("values",{}),rules.get("axes",[]))
	var page: Control = get_child(2)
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
			var text := "%s gold, %s prestige. One change per category per365 days." % [snappedf(float(entry.gold) * (1.0 + float(country.get("inflation", 0)) / 100.0), 0.01), snappedf(float(entry.prestige) * (1.0 + float(country.get("corruption", 0)) / 100.0 + (0.25 if int(country.get("bankrupt_until", -1)) > int(app.state.day) else 0.0)), 0.01)]
			button.tooltip_text = text+preload("res://ui/value_requirements.gd").effects(entry,rules.axes)+preload("res://ui/value_requirements.gd").describe(entry,rules.axes)
		page.add_child(HSeparator.new())

	var court := preload("res://ui/court_panel.gd").new(); get_child(3).add_child(court);court.configure(app)
	var dynasties: Control=get_child(4)
	app._label(dynasties,"Dynasties and family connections")
	var picker:=OptionButton.new();dynasties.add_child(picker)
	var houses: Array=[]
	for person: Dictionary in persons.get("persons",{}).values():
		var house: String=person.get("dynasty","")
		if not house.is_empty() and not house in houses: houses.append(house)
	houses.sort()
	for house: String in houses: picker.add_item(house)
	var own: int=houses.find(str(country.get("dynasty","")))
	if own>=0: picker.select(own)
	app._button(dynasties,"Open dynasty",func():
		if picker.selected>=0: preload("res://ui/dynasty_window.gd").open(app,picker.get_item_text(picker.selected)))
	app._label(dynasties,"Includes parents, children and cross-household spouses. Imported scenario rulers and generated families are marked.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART

	var government:=preload("res://ui/government_panel.gd").new();government.name="GovernmentReforms";get_child(5).add_child(government);government.configure(app)

	var decisions:=preload("res://ui/decisions_panel.gd").new();get_child(6).add_child(decisions);decisions.configure(app)
	var council:=preload("res://ui/council_panel.gd").new();get_child(7).add_child(council);council.configure(app)

func _process(_delta: float) -> void:
	if not is_visible_in_tree() or current_tab!=0 or household_pending: return
	var stamp:=str(app.state.get("day",0))
	if stamp==household_stamp: return
	household_stamp=stamp;household_pending=true;app._after_day(self,_refresh_household)

func _refresh_household() -> void:
	household_pending=false
	if is_queued_for_deletion():return
	var data:=Native.invoke("persons")
	for role: String in household_labels:
		var p: Dictionary=data.get("persons",{}).get(data.get("household",{}).get(role,""),{})
		household_labels[role].text=str(p.get("name","None recorded"))+(" | age %s%d | ADM %d / DIP %d / MIL %d" % ["",int(p.get("age",0)),p.get("skills",{}).get("administrative",0),p.get("skills",{}).get("diplomatic",0),p.get("skills",{}).get("military",0)] if not p.is_empty() else "")
