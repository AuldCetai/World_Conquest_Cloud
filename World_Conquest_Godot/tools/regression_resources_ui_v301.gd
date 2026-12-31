extends "res://tools/regression_frontier.gd"
var app:Control
func snap(file:String) -> void:
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func run() -> void:
	root.set_disable_input(true);root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup(app.scenarios[0].map);await settle();app._choose_setup_tag("JMNG");app.setup_window.hide()
	check(app.start_campaign(app.scenarios[0],"JMNG"),"Expanded campaign starts with resource changes")
	app._pause_clock();app._resume_after_event=false;await settle()
	check(int(app.state.countries.JMNG.agent_summary.merchant.max)==1,"Ming's population gives no extra Merchant capacity")
	var cap:=str(app.state.countries.JMNG.capital);app._select_province(cap);await settle()
	var inspector=app._province_inspector;inspector._tabs.current_tab=1;app._render_inspection(cap);await settle()
	var preview:Dictionary=inspector.building_preview("Nitrary")
	check(preview.visible and preview.can_build and int(preview.max_level)==3,"Nitrary available without research and retains level-three cap")
	var button=app._building_grid.get_node("Build_Nitrary")
	var tip:Control=button._make_custom_tooltip("");var text:=""
	for label:Node in tip.find_children("*","Label",true,false):text+=label.text+"\n"
	check(text.find("Monthly value")>=0 and text.find("+0.01")>text.find("Monthly value"),"Military resource bonuses follow normal building benefits")
	tip.free()
	app._open_nation_management("Military");await settle()
	var supplies=app._nation_panel.find_child("Army Supplies",true,false)
	check(supplies!=null,"Army Resources panel exists")
	if supplies!=null:
		supplies.get_parent().current_tab=supplies.get_index();await settle()
		check(supplies.get_child(1).size.y>250,"Resource scroll area has a usable visible height")
		var grids:Array=supplies.find_children("*","GridContainer",true,false)
		check(grids.size()==4 and grids.all(func(grid:GridContainer):return grid.columns==4),"Four aligned themed resource/readiness/weapon/production tables")
		var bounded:=true;var sourced:=false
		for label:Node in supplies.find_children("*","Label",true,false):
			bounded=bounded and label.get_global_rect().end.x<=root.size.x
			sourced=sourced or label.tooltip_text.contains("Projected monthly Iron")
		check(bounded and sourced,"Resource table fits window and amounts have source tooltips")
		await snap("v301_army_resources")
	var projection:=Native.invoke("army_supplies");var previous:float=float(projection.country.weapon_iron)
	Native.invoke("army_supplies");check(float(Native.invoke("army_supplies").country.weapon_iron)==previous,"Repeated table reads do not credit stocks")
	app._open_nation_management("Technology");await settle()
	var technology=app._nation_panel.find_child("JapanTechnology",true,false)
	check(technology!=null,"Technology panel exists")
	if technology!=null:
		check("Allow Gunsmith lvl 3" in technology._building_unlocks("JP_MIL_07"),"Technology lists building level unlocked")
		check("Allow Pasture lvl 5" in technology._summary(technology.entries.JP_AGR_01),"Building unlock is included in technology tooltip effects")
		check(not "Nitrary" in "\n".join(technology._building_unlocks("JP_IND_02")),"Nitrary no longer appears as a gated research unlock")
		technology._select("JP_MIL_07",true);await settle();await snap("v301_technology_unlocks")
	print("v301 resource UI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
