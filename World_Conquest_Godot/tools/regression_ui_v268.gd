extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var failures:=0
var checks:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func _initialize() -> void:run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 12:await process_frame
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(Native.invoke("ping").get("port_revision")==268,"Production DLL revision 268")
	check(app.start_campaign(entry,"JASH"),"Current full map starts")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	for i in 20:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();app._clear_selection()
	var sea:="";var neutral:=""
	for id: String in app.world_map.data.province_ids:
		var p: Dictionary=app.world_map.data.provinces[id]
		if p.get("water",false):sea=id
		elif p.get("owner","")=="Neutral" and not p.get("impassable",false):neutral=id
	check(not sea.is_empty() and not neutral.is_empty(),"Water and neutral land available")
	for id: String in [sea,neutral]:
		app._select_province(id)
		for i in 4:await process_frame
		var tabs: TabContainer=app._province_inspector._tabs
		var visible_tabs:=0
		for index in tabs.get_tab_count():
			if not tabs.is_tab_hidden(index):visible_tabs+=1
		check(visible_tabs==1,"Only Details for water/neutral")
		check(not app._project_buttons.core.visible and not app._project_buttons.claim.visible,"Core/claim buttons hidden")
	var home: String=app.state.countries.JASH.capital
	app._select_province(home)
	for i in 4:await process_frame
	check(not app._province_inspector._tabs.is_tab_hidden(1),"Owned province restores other tabs")
	var view: Dictionary=app._province_inspector._last_view.duplicate(true)
	view.projects=[{"kind":"claim","progress":45,"required_days":90}]
	app._province_inspector.show_province(view)
	check(app._province_inspector._progress_rows.claim.value==45 and app._province_inspector._progress_rows.claim.max_value==90,"Claim progress bar")
	app._render_inspection(home);app._clear_selection()
	var map=app.world_map
	var added: Array=Native.read_json("res://data/scenarios/japan_1400/coastal_ports.json").get("harbors",[])
	check(map.harbor_layer.records.size()==1204,"Exactly one animated port plan per physical coast")
	var chosen: Dictionary={}
	for row: Dictionary in added:
		if float(row.scale)>=.7:chosen=row;break
	map.set_weather_enabled(false);map.focus_position(Vector2(chosen.point[0],chosen.point[1]),16.)
	for i in 12:await process_frame
	var prior: Dictionary=app.state.settlement_buildings.duplicate(true)
	for row: Dictionary in added:
		if prior.has(row.province):prior[row.province].Harbor=0
	map.harbor_layer.apply_snapshot({"player_tag":"JASH","settlement_buildings":prior},true)
	for i in 5:await process_frame
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute("res://reports/v268_ui")
	root.get_texture().get_image().save_png("res://reports/v268_ui/ports_before.png")
	var before_vertices: int=map.harbor_layer._vertices.size()
	map.harbor_layer.apply_snapshot(app.state,true)
	for i in 5:await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v268_ui/ports_after.png")
	print("Controlled port overlay comparison, vertices: ",before_vertices," -> ",map.harbor_layer._vertices.size())
	app._open_mandate()
	var dialog: AcceptDialog=app.get_node("MingCourt")
	var panel=dialog.find_child("MandateReforms",true,false)
	check(dialog.visible,"Real Mandate window presented")
	var reforms:=0
	for child: Node in panel.get_children():
		if child is Button and str(child.name).begins_with("MandateReform"):reforms+=1
	check(reforms==7,"Seven imperial reform buttons")
	check(panel.get_child(0).texture!=null,"Mandate artwork imported")
	for i in 6:await process_frame
	await RenderingServer.frame_post_draw
	DirAccess.make_dir_recursive_absolute("res://reports/v268_ui")
	root.get_texture().get_image().save_png("res://reports/v268_ui/mandate.png")
	print("v268 live UI: %d checks, %d failures" % [checks,failures])
	quit(1 if failures else 0)
