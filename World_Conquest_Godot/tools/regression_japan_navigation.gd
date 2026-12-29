extends SceneTree
## Run with --script res://tools/regression_japan_navigation.gd -- --smoke [--qa-output=<folder>].
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var output := ""
var errors:=0
var checks:=0
func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):output=arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():quit(2);return
	if not output.is_empty():DirAccess.make_dir_recursive_absolute(output)
	verify.call_deferred()
func check(value:bool,message:String):
	checks+=1
	if not value:
		printerr("FAIL ",message)
		errors+=1
func settle():
	for i in 7:await process_frame
func snap(name:String):
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output+"/"+name+".png")
func verify():
	root.content_scale_size=Vector2i(1280,720)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	if not app.has_method("_show_setup"):quit(1);return
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 18:
		if app.state.events.is_empty():break
		if is_instance_valid(app.event_dialog):app._event_answer(0)
		else:app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	app._pause_clock()
	var bar = app._quick_bar
	var tabs = app._province_inspector._tabs
	var capital: String = app.state.countries.JASH.capital
	check(bar.is_visible_in_tree() and bar.get_child_count() == 8, "Eight Japan shortcuts")
	check(app.world_map.get_meta("inspector") == app.sidebar, "Map can avoid sidebar")
	check(bar.get_global_rect().end.x <= app.size.x, "Quick actions fit at 720p")
	print("Window ",root.size," app ",app.size," bar ",bar.get_global_rect())
	app._clear_selection()
	bar.get_node("build").pressed.emit()
	await snap("nav-build")
	check(tabs.current_tab == 1 and app.selected_province == capital, "Build fallback at the capital")
	# Building and recruitment pages keep the close control and terrain icons
	# in a compact header. Their height budget belongs to the scrollable grid.
	var inspector = app._province_inspector
	check(inspector._preview.visible and inspector._preview.size.y <= 74 and inspector._page_scrolls.Buildings.size.y >= 260, "Compact building header leaves room for the grid")
	press(KEY_F6)
	await snap("nav-recruit")
	check(tabs.current_tab == 4 and app._province_roster.visible, "Recruitment")
	press(KEY_F4)
	await snap("nav-army")
	check(not app.selected_army.is_empty() and app._army_sidebar.visible, "Next own army")
	press(KEY_F3)
	await snap("nav-home")
	check(tabs.current_tab == 0 and app.selected_province == capital and app._province_inspector._preview.visible, "Return to capital")
	var field := LineEdit.new()
	app.add_child(field)
	field.grab_focus()
	check(not bar.handle_key(event(KEY_F4)), "Skip text input")
	field.release_focus()
	field.queue_free()
	press(KEY_F7)
	await settle()
	check(is_instance_valid(app._nation_dialog) and app._nation_dialog.visible and app._nation_panel.current_tab == 2, "Finance")
	if is_instance_valid(app._nation_dialog):
		app._nation_dialog.hide()
		app._nation_dialog.queue_free()
		await settle()
	press(KEY_F8)
	await settle()
	check(is_instance_valid(app._nation_dialog) and app._nation_dialog.visible and app._nation_panel.current_tab == 4, "Technology")
	if is_instance_valid(app._nation_dialog):
		app._nation_dialog.hide()
		app._nation_dialog.queue_free()
		await settle()
	app._open_keybindings()
	await snap("nav-keys")
	check(app._bindings_dialog.find_child("Binding_capital",true,false) != null,"Japan keys included")
	app._bindings_dialog.exclusive = true
	check(not bar.handle_key(event(KEY_F4)), "No commands under a modal")
	var bind: Button = app._bindings_dialog.find_child("Binding_capital",true,false)
	bind.pressed.emit()
	var cancel := event(KEY_ESCAPE)
	cancel.keycode = KEY_ESCAPE
	root.push_input(cancel)
	await settle()
	check(app._binding_action == "" and is_instance_valid(app._bindings_dialog) and app._bindings_dialog.visible, "Escape stops capture without closing menu")
	if is_instance_valid(app._bindings_dialog): app._bindings_dialog.hide()
	await settle()
	var path := "user://nav-test.cfg"
	check(Keys.reset(path) == OK, "Test defaults")
	check(Keys.assign("fit",event(KEY_F3),path).is_empty() and Keys.code("capital") == 0, "Prior custom binding wins")
	check(not Keys.assign("capital",event(KEY_F3),path,true).is_empty(), "Reject duplicate")
	check(Keys.assign("capital",event(KEY_F10),path,true).is_empty(), "Assign alternate key")
	Keys.install(path)
	app._refresh_binding_hints()
	app._clear_selection()
	press(KEY_F10)
	check(app.selected_province == capital and bar.get_node("capital").tooltip_text.contains("F10"), "Stored key and tooltip")
	Keys.install()
	root.content_scale_size=Vector2i(1400,900)
	root.size=root.content_scale_size
	await snap("nav-wide")
	check(bar.get_global_rect().end.x <= app.size.x,"Wide layout fits")
	print("Checks ", checks," errors ",errors)
	quit(0 if not errors else 1)

const Keys = preload("res://ui/keybindings.gd")
func event(code: int) -> InputEventKey:
	var key := Keys.event_for(code)
	key.pressed = true
	return key

func press(code: int) -> void:
	app._unhandled_key_input(event(code))
