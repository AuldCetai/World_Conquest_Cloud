extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var checks:=0
var failures: Array=[]
func _initialize() -> void:call_deferred("verify")
func check(value: bool,message: String) -> void:
	checks+=1
	if not value:failures.append(message);printerr("FAIL ",message)
func settle() -> void:
	for i in 8:await process_frame
func buttons(node: Node,title: String) -> Array:
	var found: Array=[]
	if node is Button and node.text==title:found.append(node)
	for child: Node in node.get_children():found.append_array(buttons(child,title))
	return found
func capture(title: String) -> void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v248_"+title+".png")
func verify() -> void:
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(Native.invoke("ping").port_revision==248,"v248 DLL loaded")
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 5:
		if app.state.events.is_empty():break
		app._event_answer(0);await settle()
	var names: Array=[]
	for i in app.mapmode_menu.item_count:names.append(app.mapmode_menu.get_item_text(i))
	check("Terrain" in names and "Vegetation" in names and not "Terrain type" in names,"terrain renamed and vegetation added")
	check(not "Ownership (polygons)" in names and not "Infrastructure" in names and not "Army strength" in names,"removed mapmodes absent")
	var cap: String=app.state.countries.JASH.capital
	app._select_province(cap);await settle()
	check(app.sidebar.visible and not app._army_sidebar.visible,"province selection opens only province sidebar")
	var icons: Dictionary=app._province_inspector._environment_icons
	var proper:=true
	for kind: String in icons:proper=proper and icons[kind].texture!=null and icons[kind].texture.resource_path.contains("/"+kind+"/")
	check(proper,"selected province loads all four value-specific badge assets")
	var terrain: String=app.world_map.data.provinces[cap].terrain
	app._choose_map_mode("Terrain");await settle()
	check(app.world_map.political_layer.visible and app.world_map.political_layer.mode=="Terrain","Terrain draws categorical province layer")
	var before: Color=app.world_map.political_layer._color_for_mode(cap)
	app._choose_map_mode("Vegetation");await settle()
	check(app.world_map.political_layer._color_for_mode(cap)!=before,"Vegetation uses independent categorical palette")
	await capture("vegetation_province")
	var army: Dictionary={}
	for a: Dictionary in app.state.armies:
		if a.owner=="JASH":army=a;break
	app._select_army(str(army.id));await settle()
	check(not app.sidebar.visible and app._army_sidebar.visible,"army selection opens only army sidebar")
	check(app.sidebar.size==app._army_sidebar.size,"both sidebars share dimensions")
	check(app._army_inspector.rows.size()==1 and app._army_inspector.rows.has(str(army.id)),"only selected army appears")
	check(app._army_inspector.image.texture==null,"missing army artwork leaves blank frame")
	check(app._army_inspector.image.custom_minimum_size.y==app._province_inspector._image.custom_minimum_size.y,"army and province artwork heights match")
	var split:=Native.invoke("split_army",{"army":army.id,"composition":{"infantry":1}})
	check(split.get("ok",false),"split fixture provides second selected army")
	app._render_state(Native.invoke("snapshot"));await settle()
	var own: Array[String]=[]
	for a: Dictionary in app.state.armies:
		if a.owner=="JASH":own.append(str(a.id))
	app._select_army_box(own,false);await settle()
	check(app._army_inspector.rows.size()==own.size(),"drag group shows every selected army")
	await capture("army_sidebar")
	var region: String=str(app.world_map.data.provinces[cap].region).to_lower().replace(" ","_").replace("-","_")
	preload("res://ui/army_inspector.gd").art_catalog={"1400_"+region+"_army.png":"res://assets/ui/location_icons/terrain.png"}
	app._render_inspection(cap);await settle()
	check(app._army_inspector.image.texture!=null,"army artwork lookup selects matching period and capital region")
	preload("res://ui/army_inspector.gd").art_catalog.clear();app._render_inspection(cap)
	await app._act("developer_option",{"option":"reveal_map","enabled":true});await settle()
	var foreign: Dictionary={}
	for a: Dictionary in app.state.armies:
		if a.owner!="JASH":foreign=a;break
	app._select_army(str(foreign.id));await settle()
	check(app._army_inspector.rows[str(foreign.id)].label.text.contains("Unknown"),"foreign army sidebar preserves unknown information")
	var disabled:=true
	for button: Button in app._army_order_buttons:disabled=disabled and button.disabled
	check(disabled,"foreign armies do not gain command buttons")
	app._select_province(cap);await settle();check(not app._army_sidebar.visible and app.selected_army.is_empty(),"province click deselects army and switches sidebar")
	app._open_nation_management("Society");await settle()
	check(buttons(app._nation_panel,"Toleration edict").is_empty(),"tolerance policy buttons removed")
	app._nation_panel.show_section("Country");await settle()
	var tabs: TabContainer=app._nation_panel.bodies.Country.get_child(0)
	check(tabs.get_child_count()==6,"Country includes Government reform page")
	tabs.current_tab=2;await settle()
	check(buttons(tabs,"Professional offices")[0].disabled,"law Value requirement disables UI button")
	tabs.current_tab=5;await settle()
	var reform: Button=app.find_child("estate_crown",true,false)
	check(reform!=null and not reform.disabled,"family-specific first tier reform is available")
	reform.pressed.emit();await settle()
	tabs=app._nation_panel.bodies.Country.get_child(0)
	check(tabs.current_tab==5 and Native.invoke("country").country.reforms.get("1")=="estate_crown","reform commits and keeps rebuilt Government page visible")
	await capture("government_reforms")
	tabs.current_tab=3;await settle()
	var roster: Tree=app.find_child("CourtRoster",true,false);var clean:=true
	for row: TreeItem in roster.get_root().get_children():clean=clean and not row.get_text(1).contains("~")
	check(clean,"age approximation markers removed")
	app._nation_dialog.queue_free();await settle()
	app._load_saved("res://reports/v248_world_fixture.wcport");await settle()
	app._open_nation_management("Diplomacy","FRAN");await settle()
	var marriage: Button=buttons(app._nation_panel,"Royal Marriage")[0]
	check(not marriage.disabled,"eligible Christian royal marriage available in diplomacy")
	marriage.pressed.emit();await settle()
	check(not str(Native.invoke("persons").household.consort).is_empty(),"royal marriage button creates consort")
	check(buttons(app._nation_panel,"Royal Marriage")[0].disabled,"marriage action refreshes unavailable state")
	await capture("royal_marriage")
	print("PASS " if failures.is_empty() else "FAIL ",checks," focused v248 native UI checks; ",failures)
	quit(0 if failures.is_empty() else 1)
