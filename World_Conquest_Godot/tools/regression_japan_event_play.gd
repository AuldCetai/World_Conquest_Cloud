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

func snap(title: String):
	await settle()
	if out.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(out.path_join(title+".png"))==OK,title)

func verify():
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
	var result: Dictionary = app.state
	for batch in 65:
		if not result.get("ok",false): break
		if result.events.is_empty():
			result=native.invoke("advance",{"days":60})
		elif result.events[0].type=="jp_choice":
			break
		else:
			result=native.invoke("event",{"option":0})
	if result.get("events",[]).is_empty() or result.events[0].type!="jp_choice":
		printerr("Missing Japan decision ",result.get("message","")," ",result.get("date",{}))
		quit(1)
		return
	app._render_state(result)
	var pending: Dictionary = result.events[0].duplicate(true)
	print("First choice ",pending.id," at ",result.date)
	app._show_next_event()
	await snap("decision")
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
	var choice := 0 if pending.options[0].enabled else 1
	var button: Button = app.event_dialog.find_child("Choice"+str(choice),true,false)
	check(button.visible and not button.disabled, "Valid option")
	button.pressed.emit()
	await settle()
	check(app.state.events[0].type=="jp_outcome" and app.state.events[0].description.begins_with(pending.options[choice].label),"Decision resolved")
	app._show_next_event()
	await snap("outcome")
	app.event_dialog.find_child("Understood",true,false).pressed.emit()
	await settle()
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
	check(jp.values().any(func(record):return record.get("history",[]).size()>0 and record!=jp.JASH),"AI also decides")
	print("Playable event checks ",checks," errors ",errors)
	quit(1 if errors else 0)
