extends "res://tools/regression_frontier.gd"
const Tile=preload("res://ui/building_button.gd")
var app:Control
func snap(file:String) -> void:
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func run() -> void:
	root.set_disable_input(true);root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup(app.scenarios[0].map);await settle();app._choose_setup_tag("JMNG");app.setup_window.hide()
	check(app.start_campaign(app.scenarios[0],"JMNG"),"Ming starts using shared building rules")
	app._pause_clock();app._resume_after_event=false;await settle()
	var cap:=str(app.state.countries.JMNG.capital);app._select_province(cap);await settle()
	var inspector=app._province_inspector
	inspector._tabs.current_tab=1;app._render_inspection(cap);await settle()
	var view:Dictionary=inspector._last_view
	check(view.building_previews.Smithy.visible,"Ming can see basic workshops without an invented research gate")
	check(not view.building_previews.Gunsmith.visible,"Unresearched advanced workshop hidden")
	check(not app._building_grid.get_node("Build_Fishery").visible,"Inland capital has no Fishery")
	check(not app._building_grid.get_node("Build_River_Dam").visible and not app._building_grid.get_node("Build_Irrigated_Rice").visible,"No waterworks without a surveyed reach")
	var rect:Rect2=app.sidebar.get_global_rect();var portrait:Rect2=inspector._preview.get_global_rect()
	var stable:=true;var bounded:=true
	for category:String in ["all","economy","trade","military","research","admin","all"]:
		app.find_child("BuildingFilters",true,false).get_node(category).set_pressed_no_signal(true)
		app._filter_buildings(category);await settle()
		stable=stable and app.sidebar.get_global_rect().is_equal_approx(rect) and inspector._preview.get_global_rect().is_equal_approx(portrait)
		for tile:Control in app._building_grid.get_children():
			if tile.is_visible_in_tree():bounded=bounded and tile.get_global_rect().end.x<=rect.end.x
	check(stable,"Every building category keeps the same sidebar and portrait size")
	check(bounded,"All visible building tiles stay inside the sidebar")
	await snap("v300_ming_buildings")
	var target:=str(app.state.countries.JM03.capital);app._select_province(target);await settle();app._render_inspection(target);await settle()
	view=inspector._last_view
	check(view.province.owner!="JMNG","Known foreign territory selected")
	var existing_only:=true;var readonly:=true
	for tile:Node in app._building_grid.get_children():
		if tile is Tile and tile.visible:
			existing_only=existing_only and int(view.province.get("buildings",{}).get(tile.building,0))>0
			readonly=readonly and tile.disabled and view.building_previews[tile.building].read_only
	check(existing_only and readonly,"Foreign building tiles show completed structures only, with no actions")
	check(not app._road_builder.visible and not app._irrigation.visible and not app._mine_sites.visible,"Foreign construction helpers hidden")
	var children_before:=app.get_child_count()
	app._building_action("Farm",true);await settle()
	check(app.get_child_count()==children_before,"Foreign right-click cannot dispatch a building action or open an error dialog")
	await snap("v300_foreign_buildings")
	var fixture=preload("res://ui/building_button.gd").new();root.add_child(fixture)
	fixture.building="Gunsmith";fixture.get_preview=func(_name:String):return {"visible":true,"built":2,"level":3,"read_only":true,"can_build":false}
	fixture.update_availability(fixture.get_preview.call("Gunsmith"),true)
	var tip:VBoxContainer=fixture._make_custom_tooltip("")
	check(fixture.visible and fixture.disabled and tip.get_child(0).text.contains("2 completed"),"Foreign tooltip describes actual completed level rather than next construction")
	tip.free();fixture.queue_free()
	print("v300 building UI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
