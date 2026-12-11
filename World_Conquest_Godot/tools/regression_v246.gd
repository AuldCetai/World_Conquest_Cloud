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
	root.get_texture().get_image().save_png("res://reports/v246_"+("world_" if "--world" in OS.get_cmdline_user_args() else "japan_")+name+".png")
func verify() -> void:
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(Native.invoke("ping").port_revision==246,"v246 DLL loaded")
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
	var white := true
	for label: Node in tooltip.find_children("", "Label", true, false): white = white and label.get_theme_color("font_color") == Color.WHITE and label.modulate == Color.WHITE
	check(white, "all custom tooltip Labels explicitly white")
	check(preload("res://ui/campaign_style.gd").parchment_theme().get_color("font_color","TooltipLabel") == Color.WHITE,"parchment tooltip text remains white")
	check(app._classic_theme().get_color("font_color","TooltipLabel") == Color.WHITE,"classic tooltip text remains white")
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
	for i in 4:
		if app.state.get("events",[]).is_empty(): break
		app._event_answer(0); await settle()
	var inspector=app._province_inspector
	for group: Control in [inspector._cultures,inspector._religions,inspector._social]: check(group.get_parent() is PanelContainer,"Society information has separate border")
	check(app.corruption_label.text.begins_with("Corruption"),"Corruption infobar exists")
	check(app.speed.get_global_rect().end.x <= root.size.x,"new infobar fits viewport")
	check(inspector._fields.authority.text.ends_with("%"),"province Authority value displayed")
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
	app._nation_panel.show_section("Estates");await settle()
	var estate_view: Control=app._nation_panel.bodies.Estates.get_child(0)
	var equilibrium:=false
	for label: Node in estate_view.find_children("","Label",true,false): equilibrium=equilibrium or label.text.contains(" -> ")
	check(equilibrium,"Estate cards separate current loyalty from equilibrium")
	await capture("estates")
	app._nation_dialog.queue_free();await settle()
	var payload: Dictionary=Native.rules()
	payload.map_json=FileAccess.get_file_as_string("res://data/scenarios/"+scenario_id+"/map.json")
	payload.save_json=FileAccess.get_file_as_string("res://reports/v246_"+("world_battle_fixture.wcport" if scenario_id=="world_1400" else "battle_fixture.wcport"))
	var response:=Native.invoke("load",payload)
	check(response.get("ok",false),"battle fixture loads through native API")
	if not response.get("ok",false):printerr(response);quit(1);return
	app._render_state(response);app.world_map.focus_province(cap,4);await settle()
	var overlay=app.world_map.overlay_layer
	check(not overlay.battle_hit_boxes.is_empty(),"visible battle has flag marker hit box")
	check(overlay.pick_battle(overlay.battle_hit_boxes[0].rect.get_center())==cap,"battle marker resolves province")
	await capture("battle_marker")
	var map: Control=app.world_map
	var point: Vector2=map.world_to_screen(map.data.centers[cap])
	var before: Vector2=map.offset
	var press:=InputEventMouseButton.new();press.button_index=MOUSE_BUTTON_LEFT;press.pressed=true;press.position=point-Vector2(70,50);map._gui_input(press)
	var motion:=InputEventMouseMotion.new();motion.position=point+Vector2(70,70);motion.relative=Vector2(140,120);map._gui_input(motion);await settle()
	check(map.overlay_layer.selection_box.has_area(),"left drag draws overlay selection marquee")
	await capture("army_box")
	press.pressed=false;press.position=motion.position;map._gui_input(press);await settle()
	print("Box own selection: ",app.selected_armies," offset stable: ",map.offset==before)
	check(app.selected_armies.size()>=2 and map.offset==before,"box selects multiple own armies without panning")
	var own_only:=true
	for id: String in app.selected_armies: own_only=own_only and not app._player_army(id).is_empty()
	check(own_only and not map.overlay_layer.selection_box.has_area(),"box excludes enemies and clears after release")
	var pan:=InputEventMouseButton.new();pan.button_index=MOUSE_BUTTON_RIGHT;pan.pressed=true;pan.position=point;map._gui_input(pan)
	motion.position=point+Vector2(20,15);motion.relative=Vector2(20,15);map._gui_input(motion);pan.pressed=false;pan.position=motion.position;map._gui_input(pan)
	check(map.offset!=before,"right drag retains map panning")
	app._open_nation_management("Finance");await settle()
	var debt: Control=app.find_child("DebtPanel",true,false)
	check(debt!=null and not buttons(debt,"Take loan").is_empty(),"Finance exposes loan/debt controls")
	var count: int=app.state.countries[tag].get("loans",{}).size()
	buttons(debt,"Take loan")[0].pressed.emit();await settle()
	check(app.state.countries[tag].loans.size()==count+1,"Take loan commits native ledger")
	buttons(debt,"Repay")[0].pressed.emit();await settle()
	check(app.state.countries[tag].loans.size()==count,"Repay commits native ledger")
	(app._nation_panel.bodies.Finance.get_parent() as ScrollContainer).ensure_control_visible(debt)
	await settle();await capture("finance")
	app._nation_dialog.queue_free();await settle()
	var start:=Time.get_ticks_usec();app._open_battle(cap);await settle()
	var panel: Control=app.find_child("BattlePanel",true,false)
	check(panel!=null and not panel.board.hit_boxes.is_empty(),"dedicated battle window draws unit slots and tooltips")
	check(panel.board.report.battle.sides.size()==2,"both sides drawn")
	check(panel.time_icons.size()==3 and panel.caption.text.contains("One daily resolution"),"battle presents times of day instead of three phases")
	var art:=true
	for icon: Control in panel.time_icons.values(): art=art and icon.texture!=null and icon.tooltip_text.contains("Attack modifiers") and icon.get_theme_color("font_color","TooltipLabel") == Color.WHITE
	check(art,"all three time icons have assets and modifier tooltips")
	await capture("battle")
	print("Battle window open/frame settle ms: ",(Time.get_ticks_usec()-start)/1000.)
	print("PASS " if failures.is_empty() else "FAIL ",checks," focused v246 UI checks; ",failures)
	quit(0 if failures.is_empty() else 1)
