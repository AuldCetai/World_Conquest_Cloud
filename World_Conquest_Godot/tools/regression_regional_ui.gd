extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL: ",label)

func settle() -> void:
	for i in 6: await process_frame

func run() -> void:
	root.size = Vector2i(1540,990)
	for mid: String in ["world_1400","north_america","japan_1400"]:
		var app = load("res://ui/Main.tscn").instantiate()
		root.add_child(app)
		await settle()
		app._show_setup()
		await settle()
		for i in app.scenario_menu.item_count:
			if app.scenario_menu.get_item_metadata(i).id == mid:
				app.scenario_menu.select(i)
				app._setup_map_selected(i)
		var japanese := mid == "japan_1400"
		var tag := "JASH" if japanese else "AUST" if mid == "world_1400" else "AZTE"
		app._choose_setup_tag(tag)
		await app._start_from_setup()
		await settle()
		for i in 16:
			if app.state.events.is_empty(): break
			if is_instance_valid(app.event_dialog): app._event_answer(0)
			else: app._render_state(Native.invoke("event",{"option":0}))
			await settle()
		app._pause_clock()
		check(app.state.get("id","")==mid,mid+" actual campaign opens")
		check(Native.invoke("ping").get("port_revision",0)==251,"v251 native module")
		var capital: String = app.state.countries[tag].capital
		app._select_province(capital)
		app._filter_buildings("all")
		for kind: String in ["River_Dam","Irrigated_Rice","Artificial_Island"]:
			var button = app.find_child("Build_"+kind,true,false)
			check(button != null and button.visible==japanese,mid+" region-specific "+kind+" visibility")
		check(app.find_child("BuildingFilters",true,false).visible,mid+" expanded building categories")
		check(Native.invoke("maritime").get("ok",false),mid+" maritime commands accessible")
		check(app.world_map.regional_scenery.active != japanese and app.world_map.tree_layer.active,mid+" correct scenery engine enabled")
		var recruitment := Native.invoke("recruit",{"province":capital,"unit":"infantry","quantity":1})
		check(recruitment.get("ok",false),mid+" local recruitment order accepted")
		var building := Native.invoke("build",{"province":capital,"building":"Market"})
		if not building.get("ok",false): printerr("BUILD REASON ",mid," ",building)
		check(building.get("ok",false),mid+" construction order accepted")
		app._render_state(Native.invoke("snapshot"))
		app.world_map.focus_province(capital,8.0)
		await settle()
		check(app.world_map.overlay_layer.recruitment.sites.has(capital),mid+" recruitment map marker")
		check(app.world_map.overlay_layer.construction.sites.has(capital),mid+" construction map marker")
		var before: int = app.world_map.regional_scenery.object_uploads
		app.world_map.apply_state(app.state)
		app.world_map.apply_state(app.state)
		check(app.world_map.regional_scenery.object_uploads==before,mid+" unchanged snapshots retain town meshes")
		app._open_nation_management("Technology")
		await settle()
		check(app.find_child("ResearchCountry",true,false)!=null,mid+" expanded research UI")
		var study := Native.invoke("japan_research")
		check(study.get("ok",false) and study.get("entries",[]).size()==120,mid+" 120 research entries")
		if DisplayServer.get_name()!="headless":
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("res://reports/regional_v251/"+mid+"_ui.png")
		app.queue_free()
		await settle()
	print("REGIONAL UI ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
