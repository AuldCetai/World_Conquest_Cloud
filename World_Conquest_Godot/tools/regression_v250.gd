extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Army=preload("res://ui/army_inspector.gd")
const Estate=preload("res://ui/estates_panel.gd")
var app: Control
var checks:=0
var failures: Array=[]
func _initialize() -> void:call_deferred("verify")
func check(value: bool,message: String) -> void:
	checks+=1
	if not value:failures.append(message);printerr("FAIL ",message)
func settle() -> void:
	for frame in 10:await process_frame
func buttons(node: Node,title: String) -> Array:
	var result: Array=[]
	if node is BaseButton and node.get("text")==title:result.append(node)
	for child: Node in node.get_children():result.append_array(buttons(child,title))
	return result
func texts(node: Node) -> String:
	var result: String=str(node.text)+"\n" if node is Label else ""
	for child: Node in node.get_children():result+=texts(child)
	return result
func load_fixture(path: String) -> void:
	var args:=Native.rules();args.save_json=FileAccess.get_file_as_string(path);args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/map.json")
	var response:=Native.invoke("load",args);check(response.get("ok",false),"native fixture loaded: "+path)
	app._render_state(response);await settle()
func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v250_"+name+".png")
func verify() -> void:
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(Native.invoke("ping").port_revision==250,"v250 native DLL")
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 5:
		if app.state.events.is_empty():break
		app._event_answer(0);await settle()
	check(Army.expected_art(1479,"East Asia")=="early_east_asia_army.png" and Army.expected_art(1480,"East Asia")=="middle_east_asia_army.png","early/middle artwork boundary")
	check(Army.expected_art(1560,"East Asia")=="middle_east_asia_army.png" and Army.expected_art(1561,"East Asia")=="late_east_asia_army.png","middle/late artwork boundary")
	var own: Dictionary={}
	for army: Dictionary in app.state.armies:
		if army.owner=="JASH":own=army;break
	app._select_army(str(own.id));await settle()
	check(not app._army_inspector.missing_image.visible and app._army_inspector.image.texture != null,"Japanese armies have an era image or a military woodcut fallback")
	Army.art_catalog={Army.expected_art(1400,"East Asia"):"res://Assets/ui/location_icons/terrain.png"}
	check(Army.art_path(1400,"East Asia")=="res://Assets/ui/location_icons/terrain.png","new army convention selects existing art")
	Army.art_catalog.clear()
	var cap: String=app.state.countries.JASH.capital;app._select_province(cap);await settle()
	var inspector: Control=app._province_inspector
	var view: Dictionary=Native.invoke("inspect",{"province":cap});view.province.terrain="Test terrain";view.province.vegetation="Test vegetation";view.province.unrest=-2
	inspector.show_province(view);await settle()
	check(inspector._missing_image.visible and inspector._missing_image.text.contains("test-terrain-test-vegetation.png"),"missing province image displays exact filename")
	check(not inspector._fields.unrest.text.contains("-"),"displayed unrest cannot be negative")
	view.province.impassable=true;inspector.show_province(view);await settle()
	var only_details: bool=inspector._tabs.current_tab==0
	for index in range(1,inspector._tabs.get_tab_count()):only_details=only_details and inspector._tabs.is_tab_hidden(index)
	check(only_details,"impassable province exposes Details only")
	var interactable:=false
	for button: BaseButton in inspector.find_children("*","BaseButton",true,false):
		if button.is_visible_in_tree() and inspector._pages.Details.is_ancestor_of(button):interactable=true
	check(not interactable,"impassable Details has no visible interaction buttons")
	await capture("impassable_missing_art")
	view.province.impassable=false;inspector.show_province(view);await settle();check(not inspector._tabs.is_tab_hidden(1) and buttons(inspector,"Fabricate Claim")[0].visible,"normal selection restores tabs/actions")
	app._open_nation_management("Estates");await settle()
	var panel: Control=app._nation_panel.bodies.Estates.get_child(0)
	var crown: Control=panel.cards["estates:crown"]
	check(not texts(crown).contains("Embellishment") and not texts(crown).contains("Wealth"),"Crown private accounts removed from card")
	check(buttons(crown,"Audit").is_empty() and buttons(crown,"Levy").is_empty(),"Crown accounting actions absent")
	var loyalty: Label=crown.find_child("Loyalty",true,false)
	check(not loyalty.text.contains("->") and loyalty.tooltip_text.contains("Equilibrium:") and loyalty.tooltip_text.contains("monthly change:"),"equilibrium and monthly change moved to tooltip")
	check(Estate.loyalty_color(32)==Color("#b91c1c") and Estate.loyalty_color(33)==Color("#292316") and Estate.loyalty_color(66)==Color("#292316") and Estate.loyalty_color(67)==Color("#15803d"),"loyalty colour thresholds")
	await capture("estates")
	app._nation_dialog.queue_free();await settle()
	await load_fixture("res://reports/v250_active_fixture.wcport")
	check(app._at_war_with("JHOS") and not app._at_war_with("JASH"), "diplomacy distinguishes the enemy from the player's own country")
	cap=app.state.countries.JASH.capital;app._open_battle(cap);await settle()
	var first: AcceptDialog=app._battle_dialog
	check(is_instance_valid(first) and first.visible,"active battle opens window")
	app._open_battle(cap);await settle();check(app._battle_dialog==first,"repeated battle selection reuses singleton")
	await load_fixture("res://reports/v250_resolved_fixture.wcport")
	check(not is_instance_valid(app._battle_dialog),"battle window closes upon native resolution")
	app._open_battle(cap);await settle();check(not is_instance_valid(app._battle_dialog),"resolved battle cannot reopen live window")
	await load_fixture("res://reports/v250_active_fixture.wcport")
	app._open_battle(cap);await settle();app._open_nation_management("Diplomacy","JHOS");await settle()
	check(not is_instance_valid(app._battle_dialog) and is_instance_valid(app._nation_dialog),"diplomacy replaces battle context")
	var result:=Native.invoke("white_peace",{"country":"JHOS"});check(result.get("ok",false),"native peace accepted")
	app._render_state(Native.invoke("snapshot"));await settle();check(not is_instance_valid(app._nation_dialog),"settled peace closes matching diplomacy window")
	await load_fixture("res://reports/v250_active_fixture.wcport")
	app._open_peace("JHOS");await settle();var peace: AcceptDialog=app._peace_dialog
	app._open_peace("JHOS");await settle();check(app._peace_dialog==peace,"repeated peace selection reuses singleton")
	check(app.timer.is_stopped(),"peace builder pauses clock")
	var send: Array=buttons(peace,"Send Terms");check(send.size()==1,"single peace send action")
	if not send.is_empty():send[0].pressed.emit();await settle()
	check(not app._at_war_with("JHOS") and not is_instance_valid(app._peace_dialog),"Send Terms commits peace and closes builder")
	await load_fixture("res://reports/v250_active_fixture.wcport")
	app._run_clock();app._open_peace("JHOS");await settle();app._open_battle(cap);await settle()
	check(not is_instance_valid(app._peace_dialog) and is_instance_valid(app._battle_dialog),"battle replaces peace context")
	check(not app.timer.is_stopped(),"closing peace context restores prior running clock");app._pause_clock()
	print("PASS " if failures.is_empty() else "FAIL ",checks," focused v250 native UI checks; ",failures)
	quit(0 if failures.is_empty() else 1)
