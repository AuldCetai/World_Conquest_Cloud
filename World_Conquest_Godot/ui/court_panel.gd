extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
const Art = preload("res://ui/japan_house_art.gd")
const Maritime = preload("res://ui/maritime_panel.gd")
var app: Control
var roster: Tree
var stamp := ""
var queued := false
var root_item: TreeItem
var items: Dictionary = {}
var hire_advisor: Button
var japan := false

func configure(host: Control) -> void:
	app = host
	var actions := HFlowContainer.new(); add_child(actions)
	hire_advisor = app._button(actions, "Hire advisor", func(): await app._act("advisor", {"action":"hire"}))
	japan = app.map_catalog.get("id","")=="japan_1400"
	if app.map_catalog.id in ["japan_1400","world_1400","north_america"]:
		var ports: Button = app._button(actions,"Maritime Command",_open_ports)
		ports.name = "MaritimeCommandButton"
		ports.tooltip_text = "Build harbors, hire admirals and assign coastal patrols, trade escorts or fishing duties."
	else:
		var admiral: Button = app._button(actions,"Hire admiral",func(): await app._act("hire_person",{"role":"admiral"}))
		admiral.tooltip_text = "Hire an admiral for your court. Maritime commands are available in Japan."
	var hire_general: Button=app._button(actions, "Hire general", func(): await app._act("hire_general"))
	hire_general.tooltip_text="Appoint a general from a non-ruling dynasty. Costs 10 ruler legitimacy."
	roster = Tree.new(); roster.name = "CourtRoster"; roster.custom_minimum_size = Vector2(660,310)
	roster.columns = 8; roster.column_titles_visible = true; roster.hide_root = true
	for i in 8:
		roster.set_column_title(i,["Person / role","Age","ADM","DIP","MIL","House","Death/month","Legitimacy"][i])
		roster.set_column_expand(i,i in [0,5]); roster.set_column_custom_minimum_width(i,[185,40,32,32,32,90,90,80][i])
	roster.item_activated.connect(_open_selected_family);roster.item_mouse_selected.connect(_person_context); add_child(roster)
	root_item=roster.create_item()
	app._label(self,"Double-click a person to open their dynasty. Legitimacy records their recognized standing within the household.").autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	refresh()

func _process(_delta: float) -> void:
	if not is_visible_in_tree(): return
	var next := str(app.state.get("day",0))+":"+str(app.state.get("developer",{}).get("show_person_chances",false))
	if next != stamp and not queued:
		queued=true; app._after_day(self,refresh)

func refresh() -> void:
	queued=false
	if not is_instance_valid(roster) or is_queued_for_deletion(): return
	stamp=str(app.state.get("day",0))+":"+str(app.state.get("developer",{}).get("show_person_chances",false))
	var result := Native.invoke("persons")
	var country: Dictionary = app.state.countries[app.state.player_tag]
	hire_advisor.disabled = country.get("employed_advisors", []).size() >= 3
	hire_advisor.tooltip_text = "Council is full (3/3 advisors)." if hire_advisor.disabled else "Hire and employ a new council advisor."
	for id: String in items.keys():
		if not result.get("persons",{}).has(id): items[id].free();items.erase(id)
	for id: String in result.get("persons",{}):
		var person: Dictionary=result.persons[id]
		if not items.has(id): items[id]=roster.create_item(root_item)
		var row: TreeItem=items[id]
		if japan:
			row.set_icon(0,Art.portrait(person))
			row.set_icon_max_width(0,32)
		var roles: Array=person.get("roles",[]).duplicate()
		for role: String in result.get("household",{}):
			if result.household[role]==id and not role in roles: roles.append(role)
		row.set_text(0,str(person.name)+" ("+", ".join(roles)+(", deceased" if not person.get("alive",true) else "")+")")
		row.set_text(1,str(int(person.age)))
		for i in 3: row.set_text(i+2,str(int(person.skills[["administrative","diplomatic","military"][i]])))
		row.set_text(5,str(person.get("dynasty","")))
		row.set_text(7,"%.1f%%" % person.get("legitimacy",100))
		row.set_text(6,"%.3f%%" % [100.0*float(person.monthly_death_chance)] if person.has("monthly_death_chance") else "Hidden")
		row.set_metadata(0,str(person.get("dynasty","")))
		row.set_metadata(7,id)
		var tooltip: String="Birth: %s\nLegitimacy: %.1f%%" % [person.birth_year,person.get("legitimacy",100)]
		for i in 8: row.set_tooltip_text(i,tooltip)

func _open_ports() -> void:
	var current := app.get_node_or_null("MaritimeCommand") as Window
	if current and not current.is_queued_for_deletion():
		current.grab_focus()
		return
	Maritime.new().open(app)

func _open_selected_family() -> void:
	var row:=roster.get_selected()
	if row!=null: preload("res://ui/dynasty_window.gd").open(app,str(row.get_metadata(0)))

func _person_context(position: Vector2, button: int) -> void:
	if button!=MOUSE_BUTTON_RIGHT:return
	var row:=roster.get_item_at_position(position)
	if row!=null:
		var id: String=str(row.get_metadata(7))
		app._after_day(self,func():preload("res://ui/character_card.gd").open(app,id))
