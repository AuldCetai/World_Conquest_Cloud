extends SceneTree
## Render a paused fixture without writing a save. Optional --qa-output=ABSOLUTE_DIRECTORY.
var output := ""
var fail := 0

func _initialize() -> void:
	create_timer(70.).timeout.connect(func(): printerr("Army marker test timeout"); quit(2))
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):
			output = arg.trim_prefix("--qa-output=")
			if not output.is_absolute_path() or DirAccess.make_dir_recursive_absolute(output) != OK:
				quit(2)
				return
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		fail += 1
		printerr("FAIL ",message)

func shot(label: String) -> void:
	for i in 6: await process_frame
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	check(frame.save_png(output.path_join(label+".png")) == OK,label)

func run() -> void:
	root.gui_embed_subwindows = true
	root.set_disable_input(true)
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	root.mode = Window.MODE_WINDOWED
	root.content_scale_size = Vector2i(1440,840)
	root.size = root.content_scale_size
	for i in 6: await process_frame
	var entry: Dictionary
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400": entry=item
	app._show_setup(entry.map)
	for i in 6: await process_frame
	if not app.start_campaign(entry,"PTON"):
		printerr("Could not start Tondo")
		quit(2)
		return
	app._pause_clock()
	app._clear_selection()
	var map = app.world_map
	if map.weather_enabled: app._toggle_weather()
	var left := "JPN-007220"
	var right := "JPN-007462"
	map.focus_province(left,1.8)
	await shot("regional")
	var overlay = map.overlay_layer
	for id in [left,right,"JPN-007284","JPN-007285"]: map.data.visibility[id] = 2
	var party := [
		{"id":"march","owner":"PTON","province":left,"men":1640,"morale":.68,"general_stars":3,"selected":true,
		 "travel":{"progress":.43,"route":[left,right],"days_remaining":5,"leg_days_remaining":5,
		 "battle_forecast":"expected","expected_battle_target":right}},
		{"id":"guard","owner":"PTON","province":left,"men":600,"morale":.91,"general_stars":2},
		{"id":"enemy","owner":"PPAM","province":right,"hostile":true,"known_strength":false,"general_stars":2},
		{"id":"scouts","owner":"PBIK","province":"JPN-007285","friendly":true,"men":240,"morale":.27},
		{"id":"neutral","owner":"PPAN","province":"JPN-007284","known_strength":false}]
	map.set_armies(party)
	var mid: Vector2 = map.data.centers[left].lerp(map.data.centers[right],.44)
	for z: float in [4.1,10.5]:
		map.focus_position(mid,z)
		await shot("march" if z>5 else "formations")
		var markers = overlay.army_markers
		check(markers.forecasts.size()==1,"Forecast appears once")
		for row: Dictionary in markers.records:
			if not row.on_screen: continue
			check(overlay.pick_army(row.body_rect.get_center())==row.id,"Picking "+row.id)
			if row.id=="march":
				check(row.hit_rect.encloses(row.eta_rect) and row.eta_text=="5d","Clickable ETA")
				check(row.progress_points[-1].distance_to(row.anchor)<.01,"March position")
			if row.id=="enemy": check(row.caption=="??","No strength leak")
	party[0].erase("travel")
	party[0].province=right
	party[0].status="engaged"
	party[2].status="engaged"
	overlay.tactical_records.assign([{"kind":"battle","province":right,"flags":["PTON","PPAM"]}])
	map.set_armies(party)
	map.focus_province(right,11.)
	await shot("clash")
	check(overlay.pick_battle(overlay.battle_card(overlay._point(right)).get_center())==right,"Battle picker")
	app.queue_free()
	for i in 4: await process_frame
	print("Army banner failures ",fail)
	quit(1 if fail else 0)
