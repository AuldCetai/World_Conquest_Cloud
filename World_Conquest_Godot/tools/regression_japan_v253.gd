extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func _initialize() -> void: run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok: failures+=1;printerr("FAIL ",message)
func settle() -> void:
	for i in 12: await process_frame
func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/japan_v253/"+name+".png")
func button_with_text(node: Node, text: String) -> Button:
	for child: Node in node.get_children():
		if child is Button and child.text==text:return child
		var found:=button_with_text(child,text)
		if found!=null:return found
	return null
func run() -> void:
	DirAccess.make_dir_recursive_absolute("res://reports/japan_v253")
	var marker:=FileAccess.open("res://reports/japan_v253/.gdignore",FileAccess.WRITE);marker.close()
	root.size=Vector2i(1540,990)
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup();await settle();app._choose_setup_tag("JASH")
	await app._start_from_setup();await settle()
	for i in 18:
		if app.state.events.is_empty():break
		if is_instance_valid(app.event_dialog):app._event_answer(0)
		else:app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	app._pause_clock()
	var capital: String=app.state.countries.JASH.capital
	app._select_province(capital);await settle()
	var inspector=app._province_inspector
	for tab: int in [1,4]:
		inspector._tabs.current_tab=tab;await settle()
		check(inspector._preview.is_visible_in_tree(),"Province artwork retained on "+inspector._tabs.get_tab_title(tab))
		for kind: String in inspector._environment_icons:
			var emblem: TextureRect=inspector._environment_icons[kind]
			check(emblem.is_visible_in_tree() and emblem.texture!=null,"Environment art retained: "+kind)
			check(emblem.texture.get_width()>=192,"High resolution vector source: "+kind)
			check(emblem.tooltip_text.begins_with(kind.capitalize()+":"),"Environment tooltip and selected value: "+kind)
		await capture("sidebar_"+inspector._tabs.get_tab_title(tab).to_lower())
	inspector._tabs.current_tab=2;await settle()
	check(not inspector._cultures.is_visible_in_tree(),"Sidebar culture information hidden")
	check(inspector._religions.is_visible_in_tree() and inspector._social.is_visible_in_tree(),"Religion and social status preserved")
	await capture("sidebar_society")
	inspector._tabs.current_tab=1;await settle();app._filter_buildings("admin");await settle()
	var road=app._road_builder
	check(road.get_parent().name=="BuildingIcons" and road is Button,"Road is one building-grid tile")
	check(road.text=="Upgrade Road" and road.get_child_count()==0,"One upgrade action, no separate grade buttons")
	check(road.visible and road.icon!=null and road.custom_minimum_size==Vector2(86,58),"State road tile matches other tiles")
	check("Current:" in road.tooltip_text and "Next:" in road.tooltip_text and "Supply" in road.tooltip_text and "cannot be removed" in road.tooltip_text,"Road current/next effects tooltip")
	app._filter_buildings("economy");check(not road.visible,"Road excluded from Economy category")
	app._filter_buildings("admin");check(road.visible,"Road retained in State category")
	await capture("state_road")
	var initial_icon: Texture2D=road.icon
	# Generated starting economies vary. Fund a poor start through the real loan
	# action, rather than assuming a fixed treasury or rewriting a saved world.
	if road.disabled:
		Native.invoke("take_loan")
		app._render_state(Native.invoke("snapshot"));await settle()
	check(not road.disabled,"Native funds permit the first road upgrade")
	road.pressed.emit();await settle()
	check(int(Native.invoke("road_quote",{"province":capital}).get("level",-1))==1,"Road click purchases exactly next native grade")
	check(road.icon!=initial_icon and "Current: Post Road" in road.tooltip_text,"Icon tracks current upgraded road")
	check(road.disabled and road._resource_shortage,"Unaffordable next road is disabled with red overlay")
	await capture("road_shortage")
	for i in 5: Native.invoke("take_loan")
	app._render_state(Native.invoke("snapshot"));await settle()
	check(not road.disabled,"Native funds reenable road upgrade")
	var post_icon: Texture2D=road.icon
	road.pressed.emit();await settle()
	check(int(Native.invoke("road_quote",{"province":capital}).get("level",-1))==2,"Same button upgrades to maximum road grade")
	check(road.icon!=post_icon and road.disabled and not road._resource_shortage,"Maximum grade icon and disabled state")
	check("Maximum road level" in road.tooltip_text and not "Next:" in road.tooltip_text,"No further upgrade offered at maximum")
	await capture("road_maximum")
	app._open_nation_management("Country");await settle()
	var dimensions: Vector2i=app._nation_dialog.size
	var country=app._nation_panel.bodies.Country.get_child(0)
	for title: String in ["Household","Court","Dynasties","Council"]:
		var page=country.get_node_or_null(title)
		check(page!=null and page.get_parent()==country,"Country directly contains "+title)
		country.current_tab=page.get_index();await settle()
		check(app._nation_dialog.size==dimensions,"Stable window for "+title)
		await capture("country_"+title.to_lower())
	check(country.get_node("Household").get_node_or_null("Overview")==null,"Overview merged into Household")
	check(country.household_labels.size()==3,"Ruler heir consort still present")
	country.current_tab=0;await settle()
	var quick=country.household_tabs
	check(quick.get_parent()==country.get_node("Household") and quick.get_tab_title(0)=="Household actions","Household actions in its own subtab")
	for pair: Array in [["Manage dynasty","Dynasties"],["Court and ports","Court"],["National modifiers","Council"]]:
		var link=button_with_text(quick,pair[0]);check(link!=null,"Household shortcut retained: "+pair[0])
		link.pressed.emit();await settle()
		check(country.get_tab_title(country.current_tab)==pair[1],"Shortcut targets relocated "+pair[1])
		country.current_tab=0
	app._nation_panel.invalidate("Country");app._open_nation_management("Country");await settle()
	check(app._nation_panel.bodies.Country.get_child(0).household_labels.size()==3,"Country rebuild preserves household and tab state")
	app._open_nation_management("Estates");await settle()
	var estates=app._nation_panel.bodies.Estates.get_child(0)
	check(not estates.cards.is_empty(),"Basic estate cards retained")
	for key: String in estates.cards:
		check(not key.begins_with("foreign_estates:"),"Foreign estate card hidden")
		var stats: HBoxContainer=estates.cards[key].get_node("EstateStats")
		var crown:=key=="estates:crown"
		check(stats.get_child_count()==(2 if crown else 4),"Stats in one row; Crown has no private accounts")
		for cell: Control in stats.get_children():
			check(cell.get_child(0).texture!=null and not cell.tooltip_text.is_empty(),"Estate icon and descriptive tooltip: "+cell.name)
			check(cell.size.y<=40,"Compact single-row stat")
	check(button_with_text(estates,"Accept Nobility")==null,"Foreign estate acceptance UI hidden")
	await capture("estate_icons")
	for dark: bool in [true,false]:
		app.dark_theme=dark;app._apply_theme();await settle()
		check(app.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"White tooltip text in both themes")
	# Validate all replaceable environmental/stat/road SVG assets without changing campaign data.
	for category: String in ["terrain","vegetation","weather","climate"]:
		var folder: String="res://assets/ui/location_icons/"+category
		for file: String in DirAccess.get_files_at(folder):
			if not file.ends_with(".png"):continue
			var image:=Image.new()
			var error:=image.load_svg_from_string(FileAccess.get_file_as_string(folder+"/"+file))
			check(error==OK and image.get_width()==192,"SVG rasterizes: "+category+"/"+file)
	app.queue_free();await settle()
	print("JAPAN V253 UI ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
