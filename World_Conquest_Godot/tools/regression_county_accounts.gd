extends "res://tools/regression_ryukyu.gd"
## Run with --smoke and an isolated Godot profile. No player saves are used.

func run() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	root.content_scale_size = Vector2i(1400,900)
	root.size = root.content_scale_size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	if not output.is_empty(): app._files.folder = output
	await settle()
	app._show_setup()
	await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id == "japan_1400":
			app.scenario_menu.select(i)
			app._setup_map_selected(i)
	app._choose_setup_tag("JJOS")
	await app._start_from_setup()
	await settle()
	if not check(app.state.get("player_tag") == "JJOS", "Joseon player"):
		quit(1)
		return
	app._pause_clock()
	app._clear_selection()
	for dark in [true,false]:
		app.dark_theme = dark
		app._apply_theme()
		app._open_finance()
		await settle()
		var page = app._finance_menu
		var card = page._income_card
		var frame: Window = card.get_window()
		var totals: Dictionary = Native.invoke("finance",{"compact":true}).finance
		check(card.badge.visible and totals.counties.size()==8, "County indicator")
		check(card.tooltip_text.contains("Gyeonggi") and card.tooltip_text.contains("295"), "Eight-county census")
		var motion := InputEventMouseMotion.new()
		motion.position = card.get_global_rect().get_center()
		motion.global_position = motion.position + Vector2(frame.position)
		motion.relative = Vector2(1,0)
		if dark and frame.has_method("notify_mouse_entered"): frame.notify_mouse_entered()
		# A hidden embedded window may have no OS cursor. Check delivery
		# of the injected motion to the actual card, then its visible popup.
		var received := []
		var record := func(event: InputEvent):
			if event is InputEventMouseMotion: received.append(event.position)
		card.gui_input.connect(record)
		for x in [.12,.50,.92]:
			motion.position.x = card.get_global_rect().position.x + x * card.size.x
			motion.global_position = motion.position + Vector2(frame.position)
			frame.push_input(motion, true)
		card.gui_input.disconnect(record)
		check(received.size() >= 3,"Icon, amount and right edge of income card are interactive")
		await create_timer(.95).timeout
		await settle()
		check(is_instance_valid(card._open_tip) and card._open_tip.is_visible_in_tree(),"Real tooltip opened")
		if is_instance_valid(card._open_tip):
			var grid: GridContainer = card._open_tip.get_child(1)
			check(grid.get_child_count()==60 and grid.columns==6,"Header, eight areas and total")
			check(grid.get_child(0).get_theme_color("font_color")==Color.WHITE,"White text")
			check(card._open_tip.size.x < root.size.x and card._open_tip.size.y < root.size.y,"Fits viewport")
		await capture("Finance-Dark" if dark else "Finance-Classic")
		var reduced := totals.duplicate(true)
		reduced.counties.erase("Gyeonggi")
		page.update_totals(reduced)
		check(not card.tooltip_text.contains("Gyeonggi"),"Transfer refresh")
		reduced.erase("counties")
		page.update_totals(reduced)
		check(not card.badge.visible and card.tooltip_text.is_empty(),"No land, no stale accounts")
		page.update_totals(totals)
		check(card.badge.visible, "Regained province")
		app._nation_dialog.hide()
		await settle()
	app.queue_free()
	await settle()
	print("County UI ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
