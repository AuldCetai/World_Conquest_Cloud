extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures := 0
var app: Control
func _initialize() -> void:
	create_timer(90).timeout.connect(func(): printerr("Picker probe watchdog"); quit(1))
	run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok: failures += 1; printerr("FAIL ",message)
func settle() -> void:
	for i in 12: await process_frame
func capture(name: String) -> void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/nation_picker_v258/"+name+".png")
func picker() -> Control:
	return app._nation_picker_dialog.find_child("NationSelectionMap",true,false).get_parent()
func run() -> void:
	root.size = Vector2i(1400,900)
	DirAccess.make_dir_recursive_absolute("res://reports/nation_picker_v258")
	app = load("res://ui/Main.tscn").instantiate(); root.add_child(app); await settle()
	app._show_setup(); await settle(); app._open_nation_picker(); await settle()
	var view := picker()
	if "--before" in OS.get_cmdline_user_args():
		check(view.texture == null and view.preview.is_empty(),"Reproduced current Japan stale-preview rejection")
		await capture("japan_before")
	else:
		check(view.texture != null and view.picks != null and not view.preview.is_empty(),"Actual Other nations button opens populated Japan atlas")
		if view.texture == null: app.queue_free(); await process_frame; quit(1); return
		check(view.map.size.x > 600 and view.map.size.y > 200 and view.map_rect().has_area(),"Atlas has visible viewport dimensions")
		check(view.country_tags.size() == view.country_list.item_count and view.country_tags.size() > 25,"Every playable landed clan remains listed")
		await capture("japan_after")
		for mode: String in ["political","terrain","religious","trade"]:
			view._mode(mode); await settle()
			check(view.texture != null and view.mode == mode,mode+" preview texture loads")
			check(not view.preview_notice.visible,mode+" has no unavailable-atlas warning")
		var hits := true
		for tag: String in view.country_tags:
			if not view.preview.country_points.has(tag): continue
			var uv: Array = view.preview.country_points[tag]
			view.select_nation(tag); view.center = Vector2(uv[0],uv[1])
			var rect: Rect2 = view.map_rect()
			hits = hits and view.choose_at(rect.position+Vector2(uv[0],uv[1])*rect.size) == tag
		check(hits,"Clicking advertised country positions selects their current owner")
		check(app.state.is_empty(),"Preview selection does not start or mutate a campaign")
		view._mode("political"); view.select_nation(view.country_tags[0]); view.zoom = 4.
		view.zoom_at(view.map.size*.5,1.3); check(view.zoom > 4.,"Picker still zooms")
		var existing: AcceptDialog = app._nation_picker_dialog
		app._open_nation_picker(); check(app._nation_picker_dialog == existing,"Repeated open reuses one picker")
		app._close_nation_picker(); await settle(); app._open_nation_picker(); await settle()
		check(picker().texture != null,"Closing and reopening reloads a valid preview")
		# Controlled stale-chart fixture: keep strict guards and the full nation list.
		var stale = preload("res://ui/nation_picker.gd").new()
		app._nation_picker_dialog.add_child(stale); stale.hide()
		var entry: Dictionary = app.scenario_menu.get_item_metadata(app.scenario_menu.selected).duplicate()
		entry["map"] = "res://reports/nation_picker_v258/stale_fixture.json"
		var fixture := FileAccess.open(entry.map,FileAccess.WRITE)
		fixture.store_string('{"id":"stale-selector-fixture"}'); fixture.close()
		stale.configure(app,entry,app._setup_catalog)
		check(stale.texture == null and stale.preview.is_empty(),"Stale or mismatched preview remains rejected")
		stale.select_nation(stale.country_tags[0]); stale._mode("terrain")
		check(stale.preview_notice.visible and not stale.preview_notice.text.is_empty() and not stale.play.disabled,"Unavailable atlas warning survives selection; list can still select a nation")
		stale.queue_free()
	print("NATION PICKER v258 ",checks," checks; ",failures," failures")
	app._pause_clock(); app.queue_free(); await process_frame; quit(1 if failures else 0)
