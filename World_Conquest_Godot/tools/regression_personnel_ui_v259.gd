extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",message)
func _initialize() -> void:
	create_timer(220).timeout.connect(func():printerr("GUI watchdog expired");quit(1))
	run.call_deferred()
func settle() -> void:
	for i in 16:await process_frame
func run() -> void:
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	var maps: Array=["japan_1400"]
	if "--regional" in OS.get_cmdline_user_args():maps=["world_1400","north_america"]
	for map: String in maps:
		var entry: Dictionary={"id":map,"map":"res://data/scenarios/"+map+"/map.json","polygons":"res://data/scenarios/"+map+"/polygons.json","ready":true}
		var raw:=Native.read_json(entry.map);var tag:="JASH";var maximum:=0;var holdings: Dictionary={}
		if map!="japan_1400":
			for province: Dictionary in raw.provinces.values():
				if province.get("habitable",false) and not province.get("water",false) and province.get("owner","Neutral")!="Neutral":holdings[province.owner]=int(holdings.get(province.owner,0))+1
			for id: String in holdings:
				if int(holdings[id])>maximum:tag=id;maximum=int(holdings[id])
		var payload: Dictionary=app.rule_data.duplicate();payload.map_json=FileAccess.get_file_as_string(entry.map);payload.country=tag;payload.seed=259
		payload.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
		var response:=Native.invoke("start",payload);check(response.get("ok",false) and int(Native.invoke("ping").get("port_revision",0))==259,"Start current native library "+map)
		if not response.get("ok",false):printerr(response);quit(1);return
		check(app._open_map(entry,response),"Open actual "+map);app._pause_clock();await settle()
		for popup: Window in app.get_viewport().get_embedded_subwindows():popup.hide()
		check(app.agent_buttons.adventurer.text.begins_with("Ninja"),"Ninja display keeps saved role key "+map)
		var home: String=app.state.countries[tag].capital;app._select_province(home);await settle()
		var page: VBoxContainer=app._province_inspector.page_body("Recruitment")
		app._province_inspector._tabs.current_tab=page.get_parent().get_index();await settle()
		var service=page.find_child("TemporaryPeasantService",true,false)
		check(Native.invoke("levy_options",{"province":home}).get("ok",false),"Authoritative service eligibility exists "+map)
		check(service!=null and service.is_visible_in_tree(),"Province recruitment contains temporary service "+map)
		if service!=null:check(service.buttons[false].disabled==not str(Native.invoke("levy_options",{"province":home}).get("levy","")).is_empty() and not service.buttons[false].tooltip_text.is_empty(),"Wartime-only levy has a clear availability tooltip "+map)
		app._open_nation_management("Country");await settle()
		var country=app._nation_panel.bodies.Country.get_child(0)
		country.current_tab=country.get_node("Laws").get_index();await settle()
		var found:=false;var pricing:=false
		for button in country.get_node("Laws").find_children("*","Button",true,false):
			if button.text.begins_with("Extensive levies"):found=true;pricing="legitimacy" in button.tooltip_text and button.icon!=null
		check(found and pricing,"Conscription choices have icon and prestige/legitimacy tooltip "+map)
		if map=="japan_1400":
			var no_values:=true
			for button in country.get_node("Laws").find_children("*","Button",true,false):no_values=no_values and not "tiers" in button.tooltip_text
			check(no_values,"Japan law tooltips omit Values")
		country.current_tab=country.get_node("Reforms").get_index();await settle()
		var tiers:=0
		for label in country.get_node("Reforms").find_children("*","Label",true,false):
			if label.text.begins_with("Reform tier"):tiers+=1
		check(tiers==5,"Five dated reform tiers appear "+map)
		app._nation_dialog.hide()
		if map=="japan_1400":
			var market:=Native.invoke("ronins");var contract: Dictionary=market.companies[0]
			var hired:=Native.invoke("hire_ronin",{"company":str(contract.id),"contract":"gold"})
			check(hired.get("ok",false),"Hire actual ronin for sidebar test")
			if hired.get("ok",false):
				app._render_state(Native.invoke("snapshot"));app._select_army(str(hired.army_id));await settle()
				var origins=app._army_inspector.find_child("RoninOrigins",true,false)
				check(origins!=null and origins.is_visible_in_tree() and origins.get_child_count()==1,"Origin flag appears on actual hired army")
				if origins!=null and origins.get_child_count()>0:check(origins.get_child(0).icon!=null,"Origin flag uses maintained flag asset")
		app._show_title();await settle()
	print("PASS %d service UI checks; %d failures" % [checks,failures]);quit(1 if failures else 0)
