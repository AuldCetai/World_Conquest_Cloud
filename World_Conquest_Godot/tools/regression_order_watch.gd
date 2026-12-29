extends "res://tools/regression_frontier.gd"
var app
func snap(label: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(label+".png"))==OK,"Picture "+label)

func run() -> void:
	root.gui_embed_subwindows=true
	root.set_disable_input(true)
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	root.mode=Window.MODE_WINDOWED
	root.content_scale_size=Vector2i(1420,830)
	root.size=root.content_scale_size
	await settle()
	var entry=app.scenarios[0]
	if not app.start_campaign(entry,"JASH"):
		printerr("start failed");quit(1);return
	app._pause_clock()
	app._clear_selection()
	for i in 12:
		if app.state.events.is_empty():break
		app._render_state(Native.invoke("event",{"option":0,"prime_map":true}))
	await settle()
	var tracker=app._order_watch
	var cap=app.map_catalog.countries.JASH.capital
	tracker.handle.pressed.emit()
	check(tracker.body.visible and tracker.empty.visible and tracker.watch.disabled, "Empty watch")
	app._select_province(cap)
	app._quick_bar._province_page("Buildings")
	await settle()
	var insp=app._province_inspector
	var candidate=""
	for k in insp._last_view.building_previews:
		var b=insp._last_view.building_previews[k]
		if b.can_build and k not in ["River Dam","Artificial Island","Irrigated Rice","Mine"]:
			if candidate.is_empty() or k=="Lumber Camp":candidate=k
	check(not candidate.is_empty(),"Build start")
	if not candidate.is_empty():app._act("build",{"province":cap,"building":candidate})
	await settle()
	check(tracker._orders.size()==1,"Building in watch")
	app._quick_bar._province_page("Recruitment")
	await settle()
	var r=app._province_roster
	check(not r.rows.infantry.plus.disabled, "Recruitment allowed")
	r.rows.infantry.plus.pressed.emit()
	await settle()
	check(tracker._orders.size()==2,"Recruitment in watch")
	var own={}
	for unit in app.state.armies:
		if unit.owner=="JASH":
			own=unit
			break
	check(not own.is_empty(),"Active player army")
	var dest=""
	for id in app.map_catalog.provinces[own.province].neighbors:
		if app.state.territory_owner.get(id)=="JASH":
			dest=id
			break
	check(dest!="","Friendly destination")
	app._act("move",{"army":own.id,"province":dest})
	await settle()
	check(tracker._orders.size()==3,"March in watch")
	print("Items ",tracker._orders)
	app._clear_selection()
	app.world_map.focus_province(cap,10.0)
	await snap("orders")
	for k in [3,2,1]:
		tracker.filters.get_child(k).pressed.emit()
		await settle()
		check(tracker._rows.size()>=3 and tracker._rows[0].visible and not tracker._rows[1].visible,"Single filter "+str(k))
		if tracker._rows.is_empty():continue
		tracker._rows[0].pressed.emit()
		await settle()
		if k==3:check(app._army_sidebar.visible and app.selected_army==own.id,"March selects army")
		else: check(app.selected_province==cap and insp._tabs.current_tab==insp.page_body(tracker.PAGE[k]).get_parent().get_index(),"Job opens corresponding tab")
	tracker.filters.get_child(0).pressed.emit()
	app._quick_bar._province_page("Buildings")
	await snap("jobs")
	root.content_scale_size=Vector2i(1050,740)
	root.size=Vector2i(1050,740)
	await settle()
	await snap("narrow")
	print("Interface ",app.campaign_interface.size," canvas ",app.size, " speed ",app.speed.get_global_rect())
	check(app.size.x>=app.campaign_interface.size.x and app.speed.get_global_rect().end.x<=app.size.x and app.sidebar.get_global_rect().end.x<=app.size.x,"Narrow HUD fits")
	root.content_scale_size=Vector2i(1420,830)
	root.size=root.content_scale_size
	await settle()
	app._clear_selection()
	app._toggle_borders_only()
	check(not tracker.visible,"Landscape hides tray")
	app._toggle_borders_only()
	check(tracker.visible,"Restored tray")
	tracker.watch.button_pressed=true
	app._set_clock_level(5)
	var before=app.state.day
	app._run_clock()
	while app._clock_running() and app.state.day-before<70 and app.state.events.is_empty():await process_frame
	while app._advancing:await process_frame
	check(not app._clock_running() and not tracker.watch.button_pressed and app.state.day>before and app.state.day-before<70,"Timed one-shot pause")
	print("Update ",app.state.day, " ",app.notice.text)
	await snap("update")
	tracker.handle.pressed.emit()
	check(not tracker.body.visible and tracker.handle.visible,"Collapse watch")
	app.queue_free()
	await settle()
	print("Order watch ",checks," failures ",failures)
	quit(1 if failures>0 else 0)

