extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
var output:="C:/Riski/v264_ui"
func _initialize() -> void:
	create_timer(240).timeout.connect(func():printerr("FAIL UI timeout");quit(1))
	run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func settle() -> void:
	for i in 12:await process_frame
func snap(name: String) -> void:
	await settle();await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output.path_join(name+".png"))
func run() -> void:
	DirAccess.make_dir_recursive_absolute(output)
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED
	root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	check(not app.rule_data.get("default_reveal_map",true),"FoW enabled by default in start payload")
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JASH"),"Start rebuilt map through actual UI")
	if failures:
		print("Start reason ",app.notice.text)
		print("Map errors ",app.world_map.data.errors if app.world_map.data!=null else "no data")
		print("Native state ",Native.invoke_raw("snapshot").left(700))
		quit(1);return
	app._pause_clock();await settle()
	for window: Window in app.get_viewport().get_embedded_subwindows():window.hide()
	check(not app.state.get("developer",{}).get("reveal_map",false),"New campaign does not reveal hidden map")
	var map=app.world_map
	check(map.data.scenario.get("province_setup_revision")==264,"Current geography revision loaded")
	check(map.data.modules.size()==5,"All land packs and new coastal seas load")
	check(map._merchant_seas.routes.size()>0,"Sailing overlay retains routes after geometry changes")
	var border=map.border_layer
	var wanted:=0
	for edge: Array in border.edges:
		if not str(edge[3]).is_empty() and not map.data.is_water(edge[2]) and not map.data.is_water(edge[3]) and map.data.owner(edge[2])!=map.data.owner(edge[3]):wanted+=1
	var active:=0
	for flag: int in border._country_edge_active:active+=flag
	check(wanted>0 and active==wanted,"Every shared inland owner border is active")
	for batch in border._country_batches.values():
		check(not batch.material.get_shader_parameter("clip_inland_water"),"National borders are not clipped by old Japan-only mask")
	var army:=""
	for row: Dictionary in app.state.armies:
		if row.owner==app.state.player_tag:army=str(row.id);break
	app._select_army(army,false);await settle()
	var inspector=app._army_inspector
	var actions=inspector.get_node("ArmyActions")
	for key: String in ["MergeSelectedArmies","MergeAllArmies","CallCorePeasants","ImpressPeasants"]:
		var button=actions.get_node_or_null(key)
		check(button!=null and button.icon!=null and button.text.is_empty(),key+" is an action icon in shared sidebar row")
	for key: String in ["MergeSelectedArmies","MergeAllArmies","CallCorePeasants","ImpressPeasants"]:
		check(app._army_sidebar.get_global_rect().encloses(actions.get_node(key).get_global_rect()),key+" stays inside sidebar viewport")
	await snap("army_actions")
	app._open_nation_management("Country");await settle()
	var country=app._nation_panel.bodies.Country.get_child(0)
	var page=country.get_node("Values");country.current_tab=page.get_index();await settle()
	var board=page.get_child(0)
	check(board.axes.size()==4 and board.labels.size()==8,"Value labels/axes restored")
	await snap("values")
	app._nation_dialog.hide()
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	map.set_weather_enabled(false);app._sync_weather_button()
	map.focus_province(map.data.countries.XSAK.capital,2.5)
	map.set_borders_only(true);await snap("siberia_varied")
	map.set_borders_only(false)
	# Water cells remain pickable while armies are forbidden to traverse them.
	var picked:=false
	for id: String in map.data.province_ids:
		if map.data.provinces[id].get("region_pack")=="seaways" and map.data.provinces[id].terrain=="Sea Zone":
			map.data.visibility[id]=2
			if map.data.pick(map.data.centers[id])==id:picked=true;break
	check(picked,"New sea zones selectable through map picking")
	var hidden_test:=false
	for id: String in map.data.province_ids:
		if not map.data.is_water(id) and map.data.pick(map.data.centers[id])==id:
			map.data.visibility[id]=0
			hidden_test=map.data.pick(map.data.centers[id]).is_empty()
			map.data.visibility[id]=2;break
	check(hidden_test,"Hidden land cannot fall through to an overlapping ocean pick")
	var metrics={"scope":"Unpaired actual 1600x900 UI, paused and revealed Siberian Borders-only view; not whole-game/GT510 acceptance", "texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),"draw_calls":Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),"locations":map.data.province_ids.size()}
	var file:=FileAccess.open(output.path_join("ui_metrics.json"),FileAccess.WRITE);file.store_string(JSON.stringify(metrics,"  "))
	print("PASS " if failures==0 else "FAIL ",checks," v264 UI checks; ",failures," failures")
	quit(0 if failures==0 else 1)
