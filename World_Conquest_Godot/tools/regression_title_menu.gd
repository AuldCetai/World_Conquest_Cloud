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

func dawn_frame(dawn, seconds: float) -> PackedByteArray:
	dawn.sample_at(seconds)
	await process_frame
	await RenderingServer.frame_post_draw
	# Only the landscape, leaving the independent music clock out of the comparison.
	var frame := root.get_texture().get_image()
	var half := frame.get_width()/2
	return frame.get_region(Rect2i(half,0,half,frame.get_height())).get_data()

func check_dawn(menu):
	var dawn = menu.dawn
	check(dawn.is_processing() and dawn.get_parent()==menu.art,"Motion behind controls")
	check((dawn.scale*dawn.CANVAS).is_equal_approx(menu.art.size),"Background registration")
	var start: float = dawn._clock
	await settle()
	check(dawn._clock!=start,"Title clock advances")
	dawn.set_process(false)
	var ferry = dawn._ferry
	dawn.sample_at(24.)
	var air: float = dawn._river.get_shader_parameter("phase")
	var water: float = dawn._river.get_shader_parameter("current_phase")
	check(is_zero_approx(air) and is_equal_approx(water,.5),"River runs at half the breeze rate")
	dawn.sample_at(14.5)
	check(ferry.position.x-122.*ferry.scale.x>dawn.CANVAS.x,"Pole clears the right edge")
	dawn.sample_at(15.45)
	check(not ferry.visible,"Quiet interval between crossings")
	dawn.sample_at(16.)
	check(ferry.position.x+90.*ferry.scale.x<648.,"Bow hidden behind the near bank")
	dawn.sample_at(20.)
	check(ferry.visible and ferry.position.x>658. and ferry.position.x<704.,"Entry under the bridge")
	var prior_x: float = ferry.position.x
	var prior_scale: float = ferry.scale.x
	var prior_heading: float = ferry._paint.get_shader_parameter("course").x
	var entry_heading := prior_heading
	var steepest := prior_heading
	var smooth_turn := true
	var continuous := true
	for tick in range(201,626):
		dawn.sample_at(tick*.1)
		var dx: float = ferry.position.x-prior_x
		continuous = continuous and ferry.visible and dx>0. and dx<4.2 and ferry.scale.x>prior_scale
		var heading: float = ferry._paint.get_shader_parameter("course").x
		smooth_turn = smooth_turn and heading>0. and absf(heading-prior_heading)<.001
		steepest=maxf(steepest,heading)
		prior_heading=heading
		prior_x=ferry.position.x
		prior_scale=ferry.scale.x
	check(continuous,"Continuous downstream motion through loop boundary")
	check(smooth_turn and steepest>entry_heading+.03 and steepest<.13 and prior_heading<steepest-.01,
		"Ferry turns into the bend and levels out before leaving the frame")
	if DisplayServer.get_name()=="headless":
		dawn.set_process(true)
		return
	var first := await dawn_frame(dawn,0.)
	var later := await dawn_frame(dawn,4.)
	var end := await dawn_frame(dawn,dawn.PERIOD)
	check(not first.is_empty() and first!=later,"Landscape moves")
	check(first==end,"Seamless dawn cycle")
	root.content_scale_size = Vector2i(1680,720)
	root.size = root.content_scale_size
	await settle()
	dawn.sample_at(11.5)
	check(menu.art.position.y+(ferry.position.y+ferry.scale.y*8.)*dawn.scale.y<=menu.size.y,"Ultrawide exit above the bottom edge")
	root.content_scale_size = Vector2i(1600,900)
	root.size = root.content_scale_size
	dawn.sample_at(start)
	dawn.set_process(true)

func verify():
	root.content_scale_size = Vector2i(1600,900)
	root.size = root.content_scale_size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	if not app.has_method("_show_title"): quit(1);return
	app._files.folder = "user://menu-smoke-" + str(Time.get_ticks_usec())
	app._preferences.restore("user://qa-options.cfg")
	app._show_title()
	await snap("title")
	var menu = app._title
	check(menu.art.texture != null and menu.buttons.size()==5 and menu.buttons.Continue.disabled,"Fresh launch")
	await check_dawn(menu)
	check(not app.campaign_interface.visible and not is_instance_valid(app.setup_window),"No gameplay underneath")
	menu.buttons.Options.pressed.emit()
	await snap("display")
	var dialog = app._options
	if not is_instance_valid(dialog): quit(1);return
	var detail: CheckButton = dialog.controls.japan_closeup
	check(detail.is_visible_in_tree() and "Japan" in detail.tooltip_text and "F10" in detail.tooltip_text,"Japan display option and map shortcut hint")
	var crowns: OptionButton = dialog.controls.japan_canopy
	check(crowns.is_visible_in_tree() and crowns.selected==0 and crowns.get_item_text(0)=="Detailed" and crowns.get_item_text(1)=="Classic","Detailed trees by default")
	var original: Dictionary = dialog.draft.duplicate()
	dialog.controls.performance.pressed.emit()
	check(not detail.button_pressed and crowns.selected==1 and dialog.controls.performance.button_pressed, "Performance preset selects light scenery")
	check(app._preferences.values.japan_closeup and app._preferences.values.japan_canopy, "Map preset waits for Apply")
	dialog.controls.detailed.pressed.emit()
	check(dialog.draft==original and dialog.controls.detailed.button_pressed, "Detailed preset restores previous graphics")
	crowns.item_selected.emit(1)
	check(not dialog.controls.detailed.button_pressed and not dialog.controls.performance.button_pressed, "Custom graphics are not a preset")
	detail.button_pressed = false
	dialog._select(1)
	await snap("sound")
	dialog.controls.master.value = 25
	check(is_equal_approx(app._title_audio._effects_level,.25*float(dialog.draft.effects)/100.),"Live volume")
	dialog._select(2)
	await snap("gameplay")
	dialog._select(3)
	await snap("keys")
	dialog._back()
	await settle()
	check(app._preferences.values.master!=25 and app._options==null,"Cancel")
	check(app._preferences.values.japan_closeup and app._preferences.values.japan_canopy,"Cancel keeps close-up detail and tree style")
	check(app._title_audio._music.stream!=null and app._title_audio._music.playing,"Menu theme plays")
	var song: AudioStreamWAV = app._title_audio._music.stream
	check(song.format==AudioStreamWAV.FORMAT_16_BITS and song.mix_rate==48000, "Uncompressed stereo music")
	check(song.stereo and song.loop_mode==AudioStreamWAV.LOOP_FORWARD and song.loop_begin==0 and song.loop_end==64*48000, "Complete 64 s loop")
	menu.buttons.Options.pressed.emit()
	await settle()
	dialog = app._options
	dialog.controls.performance.pressed.emit()
	dialog._select(2)
	dialog.controls.pan.value = 810
	dialog.controls.show_preview.button_pressed = false
	dialog._commit()
	await settle()
	check(is_equal_approx(app.world_map.keyboard_pan_speed,810.) and not app.world_map.show_preview, "Camera settings")
	var settings=preload("res://ui/game_preferences.gd").new()
	settings.restore("user://qa-options.cfg")
	check(settings.values.pan==810 and not settings.values.show_preview and not settings.values.japan_closeup,"Settings persisted")
	check(not settings.values.japan_canopy and not app.world_map.tree_layer.new_canopy and not app.world_map.countryside.new_canopy,"Classic trees applied and persisted")
	root.content_scale_size = Vector2i(1280,720)
	root.size=root.content_scale_size
	await snap("small")
	check((menu.dawn.scale*menu.dawn.CANVAS).is_equal_approx(menu.art.size),"Resized background")
	menu.buttons.NewCampaign.pressed.emit()
	await snap("setup")
	check(app.setup_window.visible and app.scenario_menu.get_item_metadata(app.scenario_menu.selected).id=="japan_1400","New campaign defaults to Japan")
	app.setup_window.hide()
	app.setup_window.canceled.emit()
	await settle()
	check(app._title_visible() and not app._quitting,"Cancelling setup returns to title")
	menu.buttons.LoadCampaign.pressed.emit()
	await settle()
	var chooser = app.find_children("*","FileDialog",true,false).back()
	check(chooser.visible,"Load campaign dialog")
	chooser.hide()
	chooser.canceled.emit()
	await settle()
	menu.buttons.NewCampaign.pressed.emit()
	await settle()
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	check(not menu.visible and app.campaign_interface.visible and app.state.player_tag=="JASH","Menu starts actual Japan game")
	var stopped: float = menu.dawn._clock
	await settle()
	check(not menu.dawn.is_processing() and menu.dawn._clock==stopped,"No title motion during play")
	var native=preload("res://ui/native_campaign.gd")
	for i in 12:
		if app.state.events.is_empty(): break
		app._render_state(native.invoke("event",{"option":0}))
	app.world_map.focus_province(app.state.countries.JASH.capital,16.0)
	await settle()
	check(not app.world_map.countryside.visible,"Japan starts with saved detail disabled")
	var key := InputEventKey.new()
	key.keycode = KEY_F10
	key.pressed = true
	root.push_input(key,true)
	await settle()
	settings.restore("user://qa-options.cfg")
	check(app.world_map.countryside.visible and app._preferences.values.japan_closeup and settings.values.japan_closeup,"F10 refreshes Japan and persists the setting")
	app._preferences.values.autosave=1
	app._maybe_autosave({"month":1,"year":1400},{"month":2,"year":1400})
	var path: String = app._files.recent()
	check(not path.is_empty() and FileAccess.file_exists(path),"Rotating autosave")
	app._show_title()
	await snap("resume")
	check(menu.dawn.is_processing() and menu.dawn._clock!=stopped,"Title motion resumes")
	check(not menu.buttons.Continue.disabled,"Continue live")
	menu.buttons.Continue.pressed.emit()
	await settle()
	check(not app._title_visible() and not app._clock_running(),"Return to paused game")
	app._show_title()
	menu.buttons.NewCampaign.pressed.emit()
	await settle()
	var prompt: ConfirmationDialog = app.find_children("*","ConfirmationDialog",true,false).back()
	check(prompt.visible,"Protect current campaign")
	prompt.hide()
	prompt.canceled.emit()
	await settle()
	check(app.state.player_tag=="JASH" and app._title_visible(),"Cancelled replacement")
	app.state={}
	app._show_title()
	await settle()
	menu.buttons.Continue.pressed.emit()
	for frame in 20: await process_frame
	check(not app._title_visible() and app.state.get("player_tag")=="JASH","Load last save")
	app._show_title()
	menu.buttons.ExitGame.pressed.emit()
	await settle()
	check(app.find_children("*","ConfirmationDialog",true,false).any(func(d):return d.visible),"Warn before losing live game")
	print("Menu checks ",checks," errors ",errors)
	quit(1 if errors else 0)
