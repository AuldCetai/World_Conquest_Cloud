extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
var app: Control
var output:="C:/Riski/v260_ui"
func _initialize() -> void:
	create_timer(240).timeout.connect(func():printerr("FAIL UI timeout");quit(1))
	run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok: failures+=1;printerr("FAIL ",message)
func settle() -> void:
	for i in 12:await process_frame
func snap(name: String) -> void:
	await settle()
	if DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output.path_join(name+".png"))
func run() -> void:
	DirAccess.make_dir_recursive_absolute(output)
	root.gui_embed_subwindows=true;root.size=Vector2i(1280,800)
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	app._show_setup(entry.map);await settle()
	var flag: Button=app.recommended_flags.get_node_or_null("Recommended_JASH")
	check(flag!=null,"Recommended flag exists")
	if flag!=null:
		var tooltip: Control=flag._make_custom_tooltip("");app.add_child(tooltip);await settle()
		check(tooltip.size.y>0 and tooltip.size.y<root.size.y*.7,"Recommended tooltip dynamically fits below viewport height")
		check(not str(tooltip.get_child(0).get_child(1).get("text")).contains("Territorial setup is approximate"),"Approximation disclaimer removed")
		await snap("menu_tooltip");tooltip.queue_free()
	check(app.start_campaign(entry,"JASH"),"Start expanded East Asia with real UI")
	app._pause_clock();await settle()
	for window: Window in app.get_viewport().get_embedded_subwindows():window.hide()
	var map=app.world_map
	check(map.data.province_ids.size()==8067,"All province IDs retained")
	# Probe charted water through the actual camera API, with visibility explicitly
	# granted in this disposable fixture. Land still has overlap priority.
	var hit:=""
	for id: String in map.data.province_ids:
		if not map.data.is_water(id):continue
		map.data.visibility[id]=2
		var p: Dictionary=map.data.provinces[id]
		var point:=Vector2(p.x,p.y)
		if map.data.pick(point)==id:
			hit=map.get_province_at_screen(map.world_to_screen(point));break
	check(not hit.is_empty() and map.data.is_water(hit),"Sea zone selectable through world-map picking")
	app._open_nation_management("Country");await settle()
	var country=app._nation_panel.bodies.Country.get_child(0)
	var values=country.get_node_or_null("Values")
	check(values!=null and not country.is_tab_hidden(values.get_index()),"Values subtab restored")
	app._nation_panel.show_section("Society");await settle()
	check(app._nation_panel.bodies.Society.get_child(0).get_node_or_null("Cultures")!=null,"Cultures subtab restored")
	app._nation_dialog.hide()
	app._open_imperial_court();await settle()
	check(app._imperial_dialog.visible and app._imperial_dialog.size.x<root.size.x and app._imperial_dialog.size.y<root.size.y,"Imperial court is a bounded window")
	var court=app._imperial_dialog.get_node("ImperialCourt")
	check(court.depose!=null and court.claimant_label.text.contains("claimant"),"Deposition action and claimant shown")
	await snap("imperial_court");app._imperial_dialog.hide()
	var army:=""
	for a: Dictionary in app.state.armies:
		if a.owner==app.state.player_tag:army=str(a.id);break
	app._select_army(army,false);await settle()
	var inspector=app._army_inspector
	check(inspector.get_node_or_null("TemporaryPeasantService")!=null,"Peasant service belongs to army sidebar")
	check(app._province_inspector.find_child("TemporaryPeasantService",true,false)==null,"Peasant buttons removed from province recruitment")
	check(inspector._view_button.icon!=null and inspector._view_button.tooltip_text=="Current units","Current units button has icon asset")
	inspector._view_button.pressed.emit();await settle()
	check(inspector.show_units and inspector._view_button.tooltip_text=="Army details","Army units view has return action")
	check(inspector.missing_image.visible and inspector.missing_image.text.contains("early_"),"Missing army texture names expected asset")
	await snap("army_units")
	app._open_generals();await settle()
	var before=app.get_node("GeneralPicker")
	var hire: Button=null
	for b in before.find_children("*","Button",true,false):
		if b.text.begins_with("Hire General"):hire=b;break
	if hire!=null:
		hire.pressed.emit();await settle()
		check(app.get_node("GeneralPicker")!=before,"Hiring refreshes general picker immediately")
	else:check(false,"General hiring action exists")
	print("PASS " if failures==0 else "FAIL ",checks," v260 UI checks; ",failures," failures")
	quit(0 if failures==0 else 1)
