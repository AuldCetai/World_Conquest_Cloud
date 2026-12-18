extends SceneTree
# Exercise the real map camera, sidebars and limited information from fog.
const Native = preload("res://ui/native_campaign.gd")
var output := ""
var errors := 0
var checks := 0

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	verify.call_deferred()

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ",message)
		errors += 1

func settle() -> void:
	for frame in 7: await process_frame

func capture(title: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(title+".png"))==OK,title)

func verify() -> void:
	root.content_scale_size=Vector2i(1540,990)
	root.size=root.content_scale_size
	var app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	if not app.has_method("_show_setup"):
		quit(1)
		return
	app._show_setup()
	await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":
			app.scenario_menu.select(i)
			app._setup_map_selected(i)
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	for i in 18:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	app._pause_clock()
	app._clear_selection()
	var map=app.world_map
	var capital: String = app.state.countries.JASH.capital
	app._quick_bar.get_node("build").pressed.emit()
	await settle()
	map.focus_province(capital,1.)
	var free: Rect2=map.visible_map_rect()
	check(free.size.x < map.size.x and free.size.x > map.size.x*.4,"Visible area accounts for inspector")
	check(map.world_to_screen(map.data.centers[capital]).distance_to(free.get_center())<1.,"Focus inside uncovered map")
	await capture("01-strategy")
	map.focus_province(capital,7.)
	await settle()
	var p: Vector2 = free.get_center()
	var anchor: Vector2 = map.screen_to_world(p+Vector2(120,60))
	var wheel := InputEventMouseButton.new()
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.factor = .5
	wheel.pressed = true
	wheel.position = p+Vector2(120,60)
	map._gui_input(wheel)
	check(is_equal_approx(map.zoom,7.*sqrt(map.wheel_zoom_factor)),"Fractional wheel step")
	check(anchor.distance_to(map.screen_to_world(wheel.position))<.01,"Anchor stays fixed")
	map.focus_province(capital,8.)
	await settle()
	var tip = map._preview
	for n in range(10,110,5):
		p=free.get_center()+Vector2(-n*.35,n)
		tip.show_at(capital,p)
		if tip.visible: break
	check(tip.visible and tip._title.text=="Kyoto" and "Dev " in tip._detail.text,"Visible province preview")
	check(tip.mouse_filter==Control.MOUSE_FILTER_IGNORE,"Never consumes clicks")
	await capture("02-province")
	check(free.encloses(tip.get_rect()),"Tooltip avoids sidebar")
	for marker: Dictionary in map.overlay_layer.army_hit_boxes:
		check(not tip.get_rect().intersects(marker.rect),"Preview avoids army markers in Kyoto")
	map.apply_state({"visibility":{capital:1}})
	check(tip.visible and "Last known" in tip._detail.text and "Dev" not in tip._detail.text,"Remembered province hides development")
	map.apply_state({"visibility":{capital:0}})
	check(not tip.visible and map.get_province_at_screen(p)!=capital,"Unknown land has no hover or click")
	map.apply_state({"visibility":app.state.visibility})
	map._track_pointer(p)
	check(not tip.visible and not tip._delay.is_stopped(),"Wait for deliberate hover")
	map._pan(Vector2(50,0))
	check(not tip.visible and map.hovered_province=="" and tip._delay.is_stopped(),"No stale card after pan")
	map._drag_button=MOUSE_BUTTON_LEFT
	map._drag_distance=40
	map._update_box()
	map._cancel_map_input()
	check(map._drag_button==0 and map.overlay_layer.selection_box==Rect2(),"Window focus loss cancels marquee")
	map._pan(Vector2(10000000,10000000))
	# Expansions can start west of the original origin and extend beyond Japan.
	var first_corner: Vector2 = map.world_to_screen(map.data.world_rect.position)
	check(first_corner.x < free.size.x and first_corner.y < free.size.y,"Pan does not lose map")
	map._pan(Vector2(-10000000,-10000000))
	var corner: Vector2 = map.world_to_screen(map.data.world_rect.end)
	check(corner.x>0 and corner.y>0,"Opposite pan limit")
	map.focus_province(capital,24.)
	var previous: Vector2=map.offset
	map.zoom_in()
	check(map.zoom==24.0 and previous==map.offset,"Zoom cap")
	app._clear_selection()
	map.focus_province(capital,3.8)
	await capture("03-kansai")
	print("Camera and province checks ",checks," errors ",errors)
	quit(1 if errors else 0)
