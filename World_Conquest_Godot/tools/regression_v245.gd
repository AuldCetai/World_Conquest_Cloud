extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures: Array = []
var app: Control
func _initialize() -> void: call_deferred("verify")
func check(value: bool, message: String) -> void:
	checks+=1
	if not value: failures.append(message);printerr("FAIL ",message)
func settle() -> void:
	for i in 6: await process_frame
func buttons(node: Node, title: String) -> Array:
	var found: Array=[]
	if node is Button and node.text==title: found.append(node)
	for child: Node in node.get_children(): found.append_array(buttons(child,title))
	return found
func capture(name: String) -> void:
	if "--capture" not in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v245_"+("world_" if "--world" in OS.get_cmdline_user_args() else "japan_")+name+".png")
func verify() -> void:
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(Native.invoke("ping").port_revision==245,"v245 DLL loaded")
	app._show_setup();await settle()
	var scenario_id := "world_1400" if "--world" in OS.get_cmdline_user_args() else "japan_1400"
	var tag := "SWED" if scenario_id=="world_1400" else "JASH"
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id==scenario_id:app.scenario_menu.select(i);app._setup_map_selected(i)
	check(not app.country_menu.visible,"recommended dropdown hidden")
	check(app.recommended_flags.get_child_count()==app.country_menu.item_count,"recommendations rendered as flags")
	var button: Button=app.recommended_flags.get_child(0)
	check(button.icon!=null or not button.text.is_empty(),"flag has image or explicit tag fallback")
	var tooltip: Control=button._make_custom_tooltip("")
	check(tooltip.get_child(1).text.contains("Scenario:") and tooltip.get_child(2).custom_minimum_size.y>=70,"situation tooltip and unique content space")
	tooltip.free();button.pressed.emit();await settle()
	check(app.country_menu.get_item_metadata(app.country_menu.selected).tag==button.nation.tag,"flag selects actual nation")
	app._choose_setup_tag(tag);await capture("recommendations")
	buttons(app.setup_window,"Other nations")[0].pressed.emit();await settle()
	var picker: Control=app.find_child("NationSelectionMap",true,false).get_parent()
	check(picker.zoom==2.0 and picker.map.clip_contents,"nation picker starts zoomed and clipped")
	var cap: String=app._setup_catalog.countries[tag].capital
	var province: Dictionary=app._setup_catalog.provinces[cap]
	var uv:=Vector2(float(province.x)/app._setup_catalog.width,float(province.y)/app._setup_catalog.height)
	check(picker.choose_at(picker.map_rect().position+uv*picker.map_rect().size)==tag,"zoomed picking resolves owning tag")
	var wheel:=InputEventMouseButton.new();wheel.button_index=MOUSE_BUTTON_WHEEL_UP;wheel.pressed=true;wheel.position=picker.map_rect().position+uv*picker.map_rect().size
	picker._pick(wheel);await settle()
	check(picker.zoom>2.0 and picker.choose_at(picker.map_rect().position+uv*picker.map_rect().size)==tag,"wheel zoom preserves accurate province picking")
	await capture("picker_zoom")
	picker.nation_chosen.emit(tag);await settle()
	var inspector=app._province_inspector
	for group: Control in [inspector._cultures,inspector._religions,inspector._social]: check(group.get_parent() is PanelContainer,"Society information has separate border")
	check(inspector._charts.size()==3,"all three Society groups retain own chart")
	inspector._tabs.current_tab=2;await settle();await capture("society")
	app._open_nation_management("Society");await settle()
	var society: Control=app._nation_panel.bodies.Society.get_child(0)
	var icons: Array=society.find_children("","TextureRect",true,false)
	check(not icons.is_empty(),"culture acceptance status icons exist beside status text")
	await capture("cultures")
	app._nation_panel.show_section("Country");await settle()
	var country: TabContainer=app._nation_panel.bodies.Country.get_child(0)
	check(country.get_child_count()==3,"Country contains Household/Values/Laws")
	check(Native.invoke("country").country.household.has_all(["ruler","heir","consort"]),"current household fields exposed")
	country.current_tab=1;await settle();await capture("values")
	country.current_tab=2;await settle();await capture("laws")
	buttons(country,"Open markets")[0].pressed.emit();await settle()
	check(Native.invoke("country").country.enacted_laws.get("commerce")=="open_markets","law button commits native effect")
	app._nation_dialog.queue_free();await settle()
	var payload: Dictionary=Native.rules()
	payload.map_json=FileAccess.get_file_as_string("res://data/scenarios/"+scenario_id+"/map.json")
	payload.save_json=FileAccess.get_file_as_string("res://reports/v245_"+("world_battle_fixture.wcport" if scenario_id=="world_1400" else "battle_fixture.wcport"))
	var response:=Native.invoke("load",payload)
	check(response.get("ok",false),"battle fixture loads through native API")
	if not response.get("ok",false):printerr(response);quit(1);return
	app._render_state(response);app.world_map.focus_province(cap,4);await settle()
	var overlay=app.world_map.overlay_layer
	check(not overlay.battle_hit_boxes.is_empty(),"visible battle has flag marker hit box")
	check(overlay.pick_battle(overlay.battle_hit_boxes[0].rect.get_center())==cap,"battle marker resolves province")
	await capture("battle_marker")
	var start:=Time.get_ticks_usec();app._open_battle(cap);await settle()
	var panel: Control=app.find_child("BattlePanel",true,false)
	check(panel!=null and not panel.board.hit_boxes.is_empty(),"dedicated battle window draws unit slots and tooltips")
	check(panel.board.report.battle.sides.size()==2,"both sides drawn")
	await capture("battle")
	print("Battle window open/frame settle ms: ",(Time.get_ticks_usec()-start)/1000.)
	print("PASS " if failures.is_empty() else "FAIL ",checks," focused v245 UI checks; ",failures)
	quit(0 if failures.is_empty() else 1)
