extends "res://tools/regression_frontier.gd"
## Isolated full-game settlement and cyclone acceptance with a fixed seed.
func run() -> void:
	root.gui_embed_subwindows=true
	root.set_disable_input(true)
	var app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	root.mode=Window.MODE_WINDOWED
	root.content_scale_size=SIZE
	root.size=SIZE
	await settle()
	var entry: Dictionary
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	app._show_setup(entry.map)
	await settle()
	if not check(app.start_campaign(entry,"PCAG"),"Start Cagayan"): quit(1);return
	app._pause_clock()
	app._clear_selection()
	map=app.world_map
	await settle()
	var panel=app._frontier_panel
	var payload: Dictionary=app.rule_data.duplicate()
	payload.map_json=FileAccess.get_file_as_string(entry.map)
	payload.map_path=entry.map
	payload.frontier_events_json=FileAccess.get_file_as_string("res://data/events/frontier_events.json")
	payload.japan_events_json=FileAccess.get_file_as_string(app.JP_EVENTS_PATH)
	payload.prime_map=true
	payload.country="PCAG"
	payload.seed=83
	var frame := Native.invoke("start",payload)
	for i in 12:
		if frame.get("events",[]).is_empty():break
		frame=Native.invoke("event",{"option":0,"prime_map":true})
	app._render_frame(frame)
	if is_instance_valid(app.event_dialog):
		app.event_dialog.hide()
		app.event_dialog.queue_free()
		app.event_dialog=null
	await settle()
	var list := Native.invoke("settlement_quote")
	print("Reachable ",list.get("sites",[]).size()," starting gold ",list.get("treasury",0))
	if not check(list.get("ok",false) and list.sites.size()>0,"Find settlements"):quit(1);return
	check(list.sites.any(func(r: Dictionary):return r.via=="sea"),"Sea destinations in list")
	var id: String="JPN-007247"
	panel._go(id)
	await capture("terms")
	check(panel._sign.visible and not panel._sign.disabled,"Commission button")
	panel._menu()
	await capture("choices")
	check(panel._plots.visible,"Expedition list")
	panel._plots.hide()
	await panel._commit()
	await capture("expedition")
	check(app.state.get("frontier_expeditions",[]).size()==1,"Launch using the inspector")
	var paid: float=app.state.countries.PCAG.treasury
	payload.save_json=Native.invoke_raw("save")
	frame=Native.invoke("load",payload)
	check(frame.get("ok",false) and frame.get("frontier_expeditions",[]).size()==1 and paid==frame.countries.PCAG.treasury,"Save expedition")
	if not frame.get("ok",false):print(frame.get("message"));quit(1);return
	for day in [55,134,137,148]:
		for i in 42:
			if not frame.get("events",[]).is_empty():
				var e: Dictionary=frame.events[0]
				frame=Native.invoke("event",{"option":1 if e.type=="jp_choice" else 0,"prime_map":true})
			elif int(frame.day)<day:
				frame=Native.invoke("advance",{"days":mini(60,day-int(frame.day)),"prime_map":true})
			else:break
			if not frame.get("ok",false):print(frame.get("message"));quit(1);return
		print("Day ",frame.day," ",frame.date," ",frame.get("cyclone",{}))
		app._render_frame(frame)
		await settle()
		if day==55:
			await capture("progress")
			check(panel._progress.value==1,"Paid month")
			app._clear_selection()
		elif day==134:
			if not check(frame.has("cyclone"),"Seeded May storm"):quit(1);return
			if not map.weather_enabled:app._toggle_weather()
			app._toggle_borders_only()
			panel._track()
			await capture("storm")
			if DisplayServer.get_name()!="headless":
				var eye: Sprite2D=map._weather._cyclone
				check(eye!=null and eye.texture!=null and eye.global_position.distance_to(Vector2(800.,475.5))<8.,"Storm centre on map")
			check(map._weather._cyclone.visible and panel._weather.visible,"Storm eye and report")
			app._toggle_weather()
			await settle()
			check(not map._weather._cyclone.is_visible_in_tree(),"Hide graphics")
			app._toggle_weather()
			var track: Dictionary=frame.cyclone
			payload.save_json=Native.invoke_raw("save")
			frame=Native.invoke("load",payload)
			check(frame.get("cyclone",{})==track,"Reload moving storm")
		elif day==137:
			panel._go("JPN-007968")
			map.focus_province("JPN-007968",1.3)
			await capture("flood")
			check(panel._warning.visible,"Damage in Details tab")
		else:
			await capture("repairs")
			check(not frame.has("cyclone") and not map._weather._cyclone.visible,"Storm dissipates")
			check(panel._warning.visible,"Flood damage outlasts eye")
	var completed:=Native.invoke("inspect",{"province":id})
	print("Owner day 148 ",completed.province.owner)
	app.queue_free()
	await settle()
	print("Expedition / storm checks ",checks," failures ",failures)
	quit(1 if failures else 0)
