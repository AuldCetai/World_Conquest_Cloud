extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var checks:=0
var failures: Array=[]
var capture_directory := "res://reports"
func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--capture-dir="):capture_directory=argument.trim_prefix("--capture-dir=")
	call_deferred("verify")
func check(value: bool,message: String) -> void:
	checks+=1
	if not value:failures.append(message);printerr("FAIL ",message)
func settle() -> void:
	for i in 12:await process_frame
func buttons(node: Node,title: String) -> Array:
	var found: Array=[]
	if node is Button and node.text==title:found.append(node)
	for child: Node in node.get_children():found.append_array(buttons(child,title))
	return found
func capture(title: String) -> void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(capture_directory.path_join("v249_"+title+".png"))
func verify() -> void:
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(int(Native.invoke("ping").get("port_revision",0))>=249,"native DLL supports the v249 UI regression minimum")
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 5:
		if app.state.events.is_empty():break
		app._event_answer(0);await settle()
	var cap: String=app.state.countries.JASH.capital
	app._select_province(cap);await settle()
	var recruitment: Control=app._province_inspector.page_body("Recruitment")
	check(buttons(recruitment,"Select all armies in this province").is_empty(),"Recruitment has no army selector")
	for child: Node in recruitment.get_children():check(not child is OptionButton,"Recruitment has no army dropdown")
	var close: Button=app.sidebar.find_child("CloseSelection",true,false)
	check(close!=null and close.text=="X" and close.get_theme_stylebox("normal").corner_radius_top_left==14,"province circle-X close control")
	check(app._province_inspector._fields.authority.get_parent().get_parent().get_parent()==app._province_inspector.page_body("Details"),"Authority in Details")
	check(app._province_inspector._fields.unrest.get_parent().get_parent().get_parent()==app._province_inspector.page_body("Details"),"Unrest in Details")
	check(app.agent_buttons.size()==3 and app.agent_buttons.priest.icon!=null,"agent pictogram infobar")
	var proper:=true
	for icon: TextureRect in app._province_inspector._environment_icons.values():proper=proper and icon.texture!=null and icon.texture.get_width()>=96
	check(proper,"all four high resolution environment icons load")
	app._choose_map_mode("Authority");await settle()
	check(app.world_map.political_layer.mode=="Authority","Authority mapmode applied")
	await capture("authority_details")
	close.pressed.emit();await settle();check(not app.sidebar.visible,"circle-X clears selection")
	var own: Dictionary={}
	for army: Dictionary in app.state.armies:
		if army.owner=="JASH":own=army;break
	app._select_army(str(own.id));await settle()
	check(app._army_sidebar.find_child("CloseSelection",true,false)!=null,"army circle-X close control")
	var row: Dictionary=app._army_inspector.rows[str(own.id)]
	check(row.panel.get_theme_stylebox("panel").border_width_left==1,"army card explicit border")
	var displayed:=own.duplicate(true)
	displayed.travel={"destination":cap,"target":cap,"days_remaining":7,"leg_days_remaining":7,"eta_estimated":false}
	app._army_inspector.show_selection([displayed]);check(row.label.text.contains("Moving to:") and row.label.text.contains("7 days"),"destination and next-leg ETA shown")
	await capture("army_sidebar")
	var smooth:=preload("res://map/overlay_layer.gd").smooth_route(PackedVector2Array([Vector2.ZERO,Vector2(50,0),Vector2(50,50)]))
	check(smooth.size()>3 and smooth[0]==Vector2.ZERO and smooth[-1]==Vector2(50,50) and not Vector2(50,0) in smooth,"route rounds corners and preserves endpoints")
	app._open_nation_management("Country");await settle()
	var tabs: TabContainer=app._nation_panel.bodies.Country.get_child(0)
	check(tabs.get_child_count()==5 and tabs.get_child(0).name=="Household" and tabs.get_child(3).name=="Reforms" and tabs.get_child(4).name=="Decisions","Country has Household Reforms Decisions")
	var household: TabContainer=tabs.get_node("Household")
	check(household.get_child_count()==3 and household.get_child(0).name=="Overview" and household.get_child(1).name=="Court" and household.get_child(2).name=="Dynasties","Household has Overview Court Dynasties")
	var overview: Control=household.get_node("Overview")
	tabs.current_tab=3;await settle();check(buttons(tabs.get_child(3),"Feudal Monarchy").is_empty(),"Reforms has no direct government changer")
	var reform: Button=app.find_child("estate_crown",true,false)
	check(reform!=null and reform.tooltip_text.contains("Gains") and not reform.tooltip_text.contains("income_multiplier"),"reform tooltip formatted gains")
	tabs.current_tab=4;await settle();await capture("decisions")
	tabs.current_tab=0;household.current_tab=0;await settle()
	check(buttons(overview,"Fire").size()==3 and buttons(overview,"Hire advisor")[0].disabled,"Household Overview Council displays three employed advisors with cap")
	await capture("council")
	buttons(overview,"Fire")[0].pressed.emit();await settle()
	check(Native.invoke("actors").employed.size()==2,"firing advisor commits and refreshes Council")
	app._nation_panel.show_section("Technology");await settle()
	var tech: TabContainer=app._nation_panel.bodies.Technology.get_child(0)
	check(tech.get_child_count()==3 and tech.get_child(0).name=="Economy" and tech.get_child(2).name=="Governance","three technology trees without Government subtab")
	await capture("technology")
	check(not app.infamy_label.text.contains("%"),"Infamy is flat display")
	app._nation_dialog.queue_free();await settle();app._select_province(cap);app._open_agents("priest");await settle();await capture("agent_tasks")

	for child: Node in app.get_children():
		if child is AcceptDialog and child!=app._nation_dialog:child.queue_free()
	await settle()
	await app._act("developer_option",{"option":"reveal_map","enabled":true});await settle()
	var target: String=""
	for id: String in app.world_map.data.provinces:
		var p: Dictionary=app.world_map.data.provinces[id]
		if not p.get("water",false) and p.get("habitable",false) and p.get("owner") not in ["JASH","Neutral"]:
			var detail: Dictionary=Native.invoke("inspect",{"province":id}).get("province",{})
			if not detail.get("claims",{}).has("JASH") and not detail.get("cores",{}).has("JASH"):target=id;break
	app._select_province(target);await settle();app._choose_claim_advisor();await settle()
	var unassisted: Array=buttons(app,"Without advisor - Weak claim")
	check(unassisted.size()==1,"claim button opens advisor chooser with unassisted option")
	if not unassisted.is_empty():unassisted[0].pressed.emit();await settle()
	var projects: Array=Native.invoke("inspect",{"province":target}).get("projects",[])
	check(not projects.is_empty() and projects[0].get("claim_quality")==1 and projects[0].get("claim_lifetime_days")==365,"unassisted UI claim creates weak one-year claim")
	app._select_province(cap);await settle();app._open_agents("merchant");await settle()
	var merchants_before: Dictionary = Native.invoke("actors").summary.merchant
	var attraction: Array=buttons(app,"Increase market attraction")
	check(attraction.size()==1 and not attraction[0].disabled,"merchant task available for selected owned province")
	if not attraction.is_empty():attraction[0].pressed.emit();await settle()
	var merchants_after: Dictionary = Native.invoke("actors").summary.merchant
	check(merchants_after.tasks == merchants_before.tasks + 1 and merchants_after.available == merchants_before.available - 1 and app.agent_buttons.merchant.text.contains("%d/%d" % [merchants_after.available, merchants_after.max]),"agent task reserves one merchant and updates the population-based limit in the infobar")
	var short_arc:=preload("res://map/overlay_layer.gd").smooth_route(PackedVector2Array([Vector2.ZERO,Vector2(100,0)]))
	check(short_arc.size()>2 and short_arc[6].y!=0 and short_arc[-1]==Vector2(100,0),"single-leg journey also has a slight curve")
	var dark:=preload("res://ui/campaign_style.gd").parchment_theme()
	check(dark.get_color("font_color","TooltipLabel")==Color.WHITE and app._classic_theme().get_color("font_color","TooltipLabel")==Color.WHITE,"white tooltips retained in both themes")
	print("PASS " if failures.is_empty() else "FAIL ",checks," focused v249 native UI checks; ",failures)
	quit(0 if failures.is_empty() else 1)
