extends SceneTree
var app: Control
var out := ""
var errors := 0
var checks := 0

func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): out = arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args(): quit(2); return
	if not out.is_empty(): DirAccess.make_dir_recursive_absolute(out)
	verify.call_deferred()

func check(ok: bool, test: String):
	checks += 1
	if not ok:
		printerr("FAIL ",test)
		errors += 1

func settle():
	for frame in 6: await process_frame

func key(code: Key) -> void:
	for phase in 3:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = phase != 2
		event.echo = phase == 1
		root.push_input(event,true)

func click(name: String) -> void:
	var button: Button = app.event_dialog.find_child(name,true,false)
	var point := button.get_global_rect().get_center() + Vector2(app.event_dialog.position)
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion,true)
	check(app.event_dialog.gui_get_hovered_control()==button,"Pointer reaches "+name)
	for down in [true,false]:
		var event := InputEventMouseButton.new()
		event.position = point
		event.global_position = point
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		root.push_input(event,true)

func frozen(day: int, level: int, resume: bool) -> void:
	var clock: Control = app.event_dialog.find_child("EventClock",true,false)
	var scroll: Control = app.event_dialog.find_child("EventScroll",true,false)
	check(clock.is_visible_in_tree() and app.event_dialog.get_visible_rect().encloses(clock.get_global_rect()) and clock.global_position.y>=scroll.get_global_rect().end.y,"Clock visible below event scroll")
	check(not app._clock_running() and not app._advancing and app.state.day==day,"Campaign frozen at decision date")
	check(app._clock_level==level and app._resume_after_event==resume and clock.speed._level==level and clock.speed._paused!=resume,"Pending speed and play state")

func snap(title: String):
	await settle()
	if out.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(out.path_join(title+".png"))==OK,title)

func verify():
	if DisplayServer.get_name()=="headless": root.notify_mouse_entered()
	root.content_scale_size = Vector2i(1600,900)
	root.size = root.content_scale_size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	if not app.has_method("_show_title"): quit(1);return
	app._files.folder = "user://jp-event-smoke-" + str(Time.get_ticks_usec())
	var native=preload("res://ui/native_campaign.gd")
	var japan: Dictionary = app.scenarios.filter(func(entry):return entry.id=="japan_1400")[0]
	if not app.start_campaign(japan,"JASH"):
		printerr("No campaign")
		quit(1)
		return
	await settle()
	var preview := preload("res://map/japan_closeup.gd").enabled
	var initial_day: int = app.state.day
	key(KEY_F10)
	check(preload("res://map/japan_closeup.gd").enabled != preview,"F10 switches the close-up artwork")
	key(KEY_F10)
	check(preload("res://map/japan_closeup.gd").enabled == preview and app.state.day == initial_day,"F10 restores preview without advancing time")
	var result: Dictionary = app.state
	var before: Dictionary = result
	for batch in 65:
		if not result.get("ok",false): break
		if result.events.is_empty():
			before = result
			result=native.invoke("advance",{"days":60})
		elif result.events[0].type=="jp_choice":
			break
		else:
			result=native.invoke("event",{"option":0})
	if result.get("events",[]).is_empty() or result.events[0].type!="jp_choice":
		printerr("Missing Japan decision ",result.get("message","")," ",result.get("date",{}))
		quit(1)
		return
	# Deliver the native decision before the queued maximum-speed tick runs.
	app._render_state(before)
	key(KEY_5)
	check(not app._clock_running() and app._clock_level==5,"Paused hotkey selects maximum speed")
	key(KEY_SPACE)
	check(app._max_speed_running,"Maximum speed running before event")
	app._render_state(result)
	var pending: Dictionary = result.events[0].duplicate(true)
	var choice := 0 if pending.options[0].enabled else 1
	print("First choice ",pending.id," at ",result.date)
	app._show_next_event()
	await snap("decision")
	frozen(result.day,5,true)
	click("Speed1")
	await snap("slow")
	frozen(result.day,1,true)
	check(app._files.autosave(native.invoke_raw("save"))==OK,"Save decision for paused replay")
	click("Choice"+str(choice))
	# Choices now resolve in the same response, without a second outcome dialog.
	check(app.state.events.is_empty() and not is_instance_valid(app.event_dialog),"Decision closes on the original day")
	check(app.state.day==result.day,"Closing a decision never advances the calendar")
	check(app._clock_running() and not app._max_speed_running and is_equal_approx(app.timer.wait_time,app.DAY_INTERVALS[0]),"Last event resumes at speed 1")
	key(KEY_SPACE)
	key(KEY_KP_3)
	check(not app._clock_running() and app._clock_level==3,"Paused keypad speed change")
	app._load_saved(app._files.recent())
	await settle()
	app._show_next_event()
	await settle()
	check(app.event_dialog.visible and not app._clock_running(),"Decision pauses the campaign")
	app.event_dialog.find_child("Postpone",true,false).pressed.emit()
	await settle()
	check(app.event_dialog == null and app._pending_button.visible and app.state.events[0]==pending,"Deferred without answering")
	app._pending_button.pressed.emit()
	await settle()
	check(app.event_dialog.visible and not app._pending_button.visible,"Open pending decision")
	app.event_dialog.canceled.emit()
	await settle()
	check(app._files.autosave(native.invoke_raw("save"))==OK,"Save pending decision")
	app._load_saved(app._files.recent())
	await settle()
	check(app.state.events[0]==pending,"Same options, odds, price and target on reload")
	app._toggle_clock()
	await settle()
	if not is_instance_valid(app.event_dialog):
		printerr("Missing event dialog")
		quit(1)
		return
	var button: Button = app.event_dialog.find_child("Choice"+str(choice),true,false)
	check(button.visible and not button.disabled, "Valid option")
	click("PauseResume")
	key(KEY_2)
	frozen(result.day,2,true)
	button.grab_focus()
	key(KEY_SPACE)
	await settle()
	check(app.state.events[0]==pending and button.has_focus(),"Space never answers a focused decision")
	frozen(result.day,2,false)
	button.pressed.emit()
	await settle()
	check(app.state.events.is_empty() and not is_instance_valid(app.event_dialog),"Paused decision resolved")
	await snap("resolved")
	check(not app._clock_running() and app._clock_level==2 and app.state.day==result.day,"Stay paused after outcome")
	var full := native.invoke("snapshot")
	for field in ["visibility","territory_owner","territory_controller","settlement_buildings","map_markers","events"]:
		check(app.state[field]==full[field],"Resolved event matches authoritative "+field)
	var saved: Dictionary = native.invoke("save")
	var total_in := 0
	var total_out := 0
	var people := 0
	var natural := 0
	var site := ""
	for id in saved.state.provinces:
		var province: Dictionary = saved.state.provinces[id]
		if not province.has("jp_population"): continue
		var census: Dictionary = province.jp_population
		total_in += int(census.incoming)
		total_out += int(census.outgoing)
		people += int(province.urban + province.rural)
		natural += int(census.natural)
		if province.owner == "JASH" and (site.is_empty() or census.incoming+census.outgoing>0): site = id
	check(total_in==total_out and people>0 and total_in>0,"Migration conservation")
	print("Month population ",people,", natural ",natural,", migrations ",total_in)
	if not site.is_empty():
		app._select_province(site)
		app._province_inspector._tabs.current_tab = 2
		await snap("population")
		var report = app._province_inspector._population_panel
		check(report.is_visible_in_tree() and "Net migration" in report.tooltip_text, "Live society report")
	var jp: Dictionary = saved.state.events.jp
	check(jp.JASH.history.size()==1 and jp.JASH.choices.has(pending.id),"Exactly one choice applied")
	check(jp.keys()==["JASH"],"Only the player rolls decisions and tracks event income")
	check(saved.state.events.objectives.keys().all(func(tag):return tag=="JASH"),"No AI secret objectives")
	print("Playable event checks ",checks," errors ",errors)
	quit(1 if errors else 0)
