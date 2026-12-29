extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
func _initialize()->void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1400,900);root.content_scale_size=root.size
	run.call_deferred()
func frames(n: int=8)->void:
	for i in n:await process_frame
func run()->void:
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	if not app.start_campaign(entry,"XURI"):push_error("Three Guards start failed");quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();await frames()
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	app.sidebar.hide()
	var map=app.world_map
	map.set_display_options({"show_country_names":false,"show_borders":true})
	map.minimum_zoom=.30
	map.focus_position(Vector2(-1292.54,-46.32),.43)
	app._choose_map_mode("Provinces")
	await frames(20)
	await RenderingServer.frame_post_draw
	var phase: String="after" if "--after" in OS.get_cmdline_user_args() else "before"
	root.get_texture().get_image().save_png("res://reports/v291_three_guards_"+phase+".png")
	print("PASS real Three Guards map capture ",phase)
	quit()
