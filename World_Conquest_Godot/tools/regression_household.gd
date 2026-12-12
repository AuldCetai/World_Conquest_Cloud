extends SceneTree

const Native = preload("res://ui/native_campaign.gd")
var app: Control
var failures := PackedStringArray()

func _initialize() -> void:
	verify.call_deferred()

func check(condition: bool, message: String) -> void:
	if not condition:
		failures.append(message)
		printerr("FAIL ", message)

func settle() -> void:
	for frame in 6:
		await process_frame

func button(page: Control, title: String) -> Button:
	for control: Node in page.find_children("*", "Button", true, false):
		if control.text == title:
			return control
	return null

func country() -> TabContainer:
	return app._nation_panel.bodies.Country.get_child(0)

func verify() -> void:
	app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup()
	for index in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(index).id == "japan_1400":
			app.scenario_menu.select(index)
			app._setup_map_selected(index)
			break
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	for event in 5:
		if app.state.events.is_empty():
			break
		app._event_answer(0)
		await settle()
	app._open_nation_management("Country")
	await settle()
	var tabs := country()
	var names := PackedStringArray()
	for index in tabs.get_tab_count():
		names.append(tabs.get_tab_title(index))
	check(names == PackedStringArray(["Household", "Values", "Laws", "Reforms", "Decisions"]), "Country navigation")
	var house := tabs.get_node("Household") as TabContainer
	check(house.get_tab_count() == 3 and house.get_current_tab_control().name == "Overview", "Household opens its overview")
	var data := Native.invoke("persons")
	check(tabs.household_labels.ruler.text.contains(data.persons[data.household.ruler].name), "Current ruler on overview")
	var fire := button(house.get_node("Overview"), "Fire")
	check(fire != null, "Council on overview")
	if fire:
		fire.pressed.emit()
		await settle()
	app._nation_panel.show_section("Finance")
	await settle()
	check(app._nation_panel.built.has("Finance"), "Finance panel is populated before hiring")
	app._nation_panel.show_section("Country")
	await settle()
	house = country().get_node("Household")
	house.current_tab = house.get_node("Court").get_index()
	await settle()
	var before: Array = Native.invoke("actors").employed
	var hire := button(house.get_current_tab_control(), "Hire advisor")
	check(hire != null and not hire.disabled, "Vacant council seat is available in Court")
	if hire and not hire.disabled:
		hire.pressed.emit()
		await settle()
	var after := Native.invoke("actors")
	check(after.employed.size() == before.size() + 1, "Court hire fills a seat")
	check(not app._nation_panel.built.has("Finance"), "Finance refreshes its cached data after Court hires an advisor")
	for id: String in after.employed:
		if not id in before:
			check(not str(after.persons[id].get("advisor_trait", "")).is_empty(), "Court hire applies council office immediately")
	house = country().get_node("Household")
	check(house.get_current_tab_control().name == "Court", "Court stays selected after hiring")
	hire = button(house.get_current_tab_control(), "Hire advisor")
	check(hire.disabled == (after.employed.size() >= 3), "Court hire respects council capacity")
	house.current_tab = house.get_node("Dynasties").get_index()
	await settle()
	button(house.get_current_tab_control(), "Open dynasty").pressed.emit()
	await settle()
	var graph := app.find_child("FamilyGraph", true, false)
	check(graph != null and not graph.boxes.is_empty(), "Dynasties opens a populated family tree")
	app._nation_panel.show_section("Military")
	await settle()
	await app._act("developer_option", {"option":"show_person_chances", "enabled":true})
	app._nation_panel.show_section("Country")
	await settle()
	house = country().get_node("Household")
	check(house.get_current_tab_control().name == "Dynasties", "Nested selection survives a refresh on another page")
	print("Household checks ", "PASS" if failures.is_empty() else "FAIL")
	app.free()
	quit(0 if failures.is_empty() else 1)
