extends SceneTree
# --script res://tools/regression_japan_maritime_live.gd -- --smoke [--qa-output=ABS]
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var panel: Control
var output := ""
var checks := 0
var failures := 0

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output=arg.trim_prefix("--qa-output=")
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks+=1
	if not ok:
		printerr("FAIL ",label)
		failures+=1
	return ok

func settle() -> void:
	for i in 6: await process_frame

func snap(label: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(panel.get_window().get_texture().get_image().save_png(output.path_join(label+".png"))==OK,"saved image")

func answer() -> void:
	for i in 25:
		if app.state.events.is_empty(): break
		var pick := 0
		var options: Array = app.state.events[0].get("options",[])
		for index in options.size():
			if options[index].get("enabled",true):
				pick=index
				break
		if is_instance_valid(app.event_dialog): app._event_answer(pick)
		else: app._render_state(Native.invoke("event",{"option":pick}))
		await settle()

func run() -> void:
	root.content_scale_size = Vector2i(1280,720)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup()
	await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":
			app.scenario_menu.select(i)
			app._setup_map_selected(i)
	app._choose_setup_tag("JHOS")
	await app._start_from_setup()
	await settle()
	if not check(app.state.get("player_tag","")=="JHOS","Japan campaign starts"):
		quit(1)
		return
	await answer()
	app._pause_clock()
	if Native.invoke("maritime").get("treasury",0)<200: await app._act("take_loan")
	app._open_nation_management("Country")
	await settle()
	var country = app._nation_panel.bodies.Country.get_child(0)
	country.household_tabs.current_tab=1
	await settle()
	var link: Button=country.find_child("MaritimeCommandButton",true,false)
	if not check(link!=null and link.is_visible_in_tree(),"available in Household > Court"):
		quit(1)
		return
	link.pressed.emit()
	await settle()
	panel=app.find_child("MaritimeOrders",true,false)
	if not check(panel!=null and not panel.build.disabled,"first port offered"):
		quit(1)
		return
	var id: String=panel.port_id
	await snap("live-coast")
	panel.build.pressed.emit()
	await settle()
	check(panel.build.disabled and "construction" in panel.build.tooltip_text,"build accepted and duplicate blocked")
	for i in 20:
		if Native.invoke("maritime").ports[id].level>=1: break
		await app.advance(30)
		await settle()
		await answer()
	panel._refresh()
	if not check(not panel.hire.disabled,"completed harbor unlocks appointment"):
		printerr(panel.hire.tooltip_text)
		quit(1)
		return
	panel.hire.pressed.emit()
	await settle()
	check(panel.model.admirals.size()==1,"admiral hired and registered in the same window")
	if not check(not panel.cards.escort.command.disabled,"escort accessible"):
		quit(1)
		return
	panel.cards.escort.command.pressed.emit()
	await snap("live-escort")
	check(panel.model.posts[id].mission=="escort","escort assigned to the selected port")
	panel.cards.fishing.command.pressed.emit()
	await settle()
	check(panel.model.posts[id].mission=="fishing","switch duty")
	await app.advance(32)
	await answer()
	panel._refresh()
	check(Native.invoke("finance").finance.get("maritime_dues",0)>0,"live monthly income")
	panel.recall.pressed.emit()
	await settle()
	check(panel.model.posts.is_empty() and panel.recall.disabled,"recall")
	print("Maritime live ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
