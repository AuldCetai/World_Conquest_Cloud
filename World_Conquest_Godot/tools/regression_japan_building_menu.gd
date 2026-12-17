extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const BuildingButton=preload("res://ui/building_button.gd")
const RoadBuilder=preload("res://ui/japan_road_builder.gd")
const KYOTO="JPN-000632"
const KOBE="JPN-000391"
const HILLS="JPN-000359"
var out=""
var app: Control
var failures:=0
func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):out=arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():quit(2);return
	verify.call_deferred()
func check(ok:bool,msg:String):
	if not ok:
		printerr("FAIL "+msg)
		failures+=1
func settle():
	for i in 6:await process_frame
func snap(name:String):
	await settle()
	if out.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out+"/"+name+".png")
func verify():
	root.content_scale_size=Vector2i(1540,990)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	if not app.has_method("_show_setup"):quit(1);return
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 5:
		if app.state.events.is_empty():break
		app._event_answer(0);await settle()
	app._pause_clock()
	app._province_inspector._tabs.current_tab=1
	await settle()
	var grid=app.find_child("BuildingIcons",true,false)
	var filters=app.find_child("BuildingFilters",true,false)
	var catalog=Native.read_json("res://data/content/trade_type_1.json").japan_buildings
	var roads=grid.get_node("UpgradeRoad")
	check(roads==app._road_builder and roads is RoadBuilder,"Separate road upgrade tile")
	check(filters.is_visible_in_tree(),"Filters shown in Japan")
	var images={}
	var tiles={}
	var sizes={"all":38,"economy":14,"trade":6,"military":10,"research":4,"admin":4}
	var counts={"all":0,"economy":0,"trade":0,"military":0,"research":0,"admin":0}
	# Catalogue totals include buildings locked by geography, research and development.
	for b in grid.get_children():
		if not b is BuildingButton:
			check(b==roads or (b.disabled and not b.visible),"Unexpected grid entry "+str(b.name))
			continue
		var kind:String=b.building
		tiles[kind]=b
		counts.all+=1
		check(catalog.has(kind) and b.category==catalog[kind].group,"Category "+kind)
		if counts.has(b.category):counts[b.category]+=1
		check(b.icon!=null and not b.text.is_empty(),"Tile "+kind)
		if b.icon:images[b.icon.get_instance_id()]=true
		check(not b.pressed.get_connections().is_empty(),"Action "+kind)
		var view=app._province_inspector.building_preview(kind)
		check(view.has("can_build") and view.get("group","")==b.category,"Preview "+kind)
		check(b.units.size()==21,"Roster "+kind)
		check(b.get_combined_minimum_size().x<=98,"Fits "+kind)
		var tip=b._make_custom_tooltip(kind)
		check(tip.get_child_count()>=4,"Info "+kind)
		if kind=="Gunsmith":
			check(tip.get_children().any(func(n):return n is Label and "Teppō Ashigaru" in n.text),"Local unit training")
		tip.free()
	check(counts==sizes and tiles.size()==38 and tiles.size()==catalog.size(),"Catalogue counts "+str(counts))
	check(images.size()==38,"Unique building images")
	print(counts," unique icons ",images.size())
	for province in [KYOTO,KOBE,HILLS]:
		app._select_province(province)
		await settle()
		check(app.selected_province==province and app._province_inspector.buildings_selected(),"Selected "+province)
		var river=app._irrigation
		var mine=app._mine_sites
		for sites in [river,mine]:
			var expected:bool=province==HILLS or (province==KYOTO and sites==river)
			check(sites._show.is_visible_in_tree()==expected and sites._next.is_visible_in_tree()==expected and sites._show.disabled!=expected,"Site controls "+str(sites.name)+" "+province)
		for group in sizes:
			var tab=filters.get_node(group)
			check(tab.is_visible_in_tree() and not tab.disabled,"Accessible "+group)
			tab.button_pressed=true
			tab.pressed.emit()
			await settle()
			check(tab.button_group.get_pressed_button()==tab and app._building_category==group,"Filter "+group)
			check(grid.size.x<=400,"Grid fits "+group)
			var shown=0
			for kind in tiles:
				var b=tiles[kind]
				var view=app._province_inspector.building_preview(kind)
				var relevant:bool=view.eligible or view.queued>0 or view.level>1
				var expected:bool=relevant and (group=="all" or b.category==group)
				var label=province+" "+group+" "+kind
				check(b.is_visible_in_tree()==expected,"Visibility "+label)
				if expected:
					shown+=1
					check(b.disabled!=view.can_build,"Availability "+label)
					check(not b.disabled or not str(view.reason).is_empty(),"Blocker "+label)
			check(shown>0,"Nonempty "+group)
			var road_shown:bool=group in ["admin","all"]
			check(roads.is_visible_in_tree()==road_shown,"Road filter "+group)
			if road_shown:
				var quote=Native.invoke("road_quote",{"province":province})
				check(quote.ok and roads.offer==quote and roads.disabled!=quote.can_upgrade,"Road quote "+province)
				check(roads.icon!=null and roads.text=="Upgrade Road" and roads.get_combined_minimum_size().x<=98,"Road tile")
				check("Upkeep" in roads.tooltip_text and "One-time cost" in roads.tooltip_text and "Trade" in roads.tooltip_text,"Road details")
			if group=="trade":
				for kind in ["Harbor","Artificial Island"]:
					check(tiles[kind].visible==(province!=KYOTO),"Coastal access "+kind+" "+province)
				if province==KOBE:
					check(not tiles.Harbor.disabled,"Harbor available in Kobe")
					check(tiles["Artificial Island"].disabled,"Island visible but unaffordable")
			if group=="economy":
				check(tiles["River Dam"].visible==(province!=KOBE),"Dam access "+province)
				check(not tiles["Irrigated Rice"].visible,"Rice requires a dam")
				check(tiles.Mine.visible==(province==HILLS),"Mine access "+province)
			if province==KYOTO and group in ["economy","military","research"]:await snap(group)

	var tip:=PanelContainer.new()
	app.add_child(tip)
	tip.position=Vector2(350,265)
	tip.add_child(grid.get_node("Build_Academy")._make_custom_tooltip("Academy"))
	await snap("Academy")
	tip.queue_free()
	print("Building UI errors ",failures)
	quit(0 if failures==0 else 1)
