extends "res://tools/regression_frontier.gd"
## Exercise the same controls a player uses. Requires --smoke and a rendering device.
var app
func snap(label: String):
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	var pic=root.get_texture().get_image()
	check(pic.save_png(output.path_join(label+".png")) == OK, "Save " + label)
func dismiss():
	for win in app.get_children():
		if win is AcceptDialog and win.visible:
			win.hide()
			win.canceled.emit()
	await settle()
func run() -> void:
	root.gui_embed_subwindows=true
	root.set_disable_input(true)
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	root.mode=Window.MODE_WINDOWED
	root.content_scale_size=Vector2i(1420,830)
	root.size=root.content_scale_size
	await settle()
	var entry:Dictionary
	for item:Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	app._show_setup(entry.map)
	await snap("setup")
	var setup_scroll=app.setup_window.get_node("PopupContent")
	check(not setup_scroll.get_v_scroll_bar().visible,"Standard-size realm selection needs no scroll")
	app._choose_setup_tag("JMNG")
	await settle()
	check("Ming" in app._setup_identity.text,"select Ming")
	app._choose_setup_tag("JASH")
	await settle()
	check("Ashikaga" in app._setup_identity.text,"select JASH")
	if not app.start_campaign(entry,"JASH"):
		printerr("start failed");quit(1);return
	app._pause_clock()
	app._clear_selection()
	await settle()
	var fog=app.world_map.fog_layer
	check(fog._batch!=null and not app.state.get("developer",{}).get("reveal_map",false),"Fog uses batched geometry with visibility enforced")
	check(fog._width*fog._width>=app.world_map.data.province_ids.size(),"Fog palette covers all provinces")
	await snap("map")
	app._open_options()
	await snap("options")
	app._options._select(1)
	await snap("options2")
	app._options._back()
	await settle()
	app._open_keybindings()
	await snap("keybindings")
	await dismiss()
	app._open_developer()
	await snap("developer")
	await dismiss()
	app._open_logs()
	await snap("logs")
	var bar=app._logs_dialog.find_child("SearchLog",true,false)
	bar.text="Yoshimochi"
	bar.text_changed.emit(bar.text)
	await settle()
	check("Yoshimochi" in app.journal.text and "Government model" not in app.journal.text,"Log filter")
	bar.clear()
	bar.text_changed.emit("")
	check(not app.journal.text.is_empty() and app.journal._query.is_empty(),"Clear log filter")
	await dismiss()
	app._file_dialog(true)
	await snap("files")
	await dismiss()
	for army in app.state.armies:
		if army.owner==app.state.player_tag:
			app._select_army(str(army.id))
			break
	app._open_army_commands()
	await snap("commands")
	var forms=app.find_child("Formations",true,false)
	forms.get_node("wedge").pressed.emit()
	await settle()
	var army=app._player_army(app.selected_army)
	check(army.get("formation")=="wedge" and forms.get_node("wedge").button_pressed and not forms.get_node("line").button_pressed,"select formation")
	var reg=army.regiments.size()
	var splits=app.find_child("Detachments",true,false)
	splits.get_child(1).pressed.emit()
	await settle()
	check(app._player_army(app.selected_army).regiments.size()==reg-1,"Split a regiment")
	await snap("split")
	await dismiss()
	app._open_generals()
	await snap("generals")
	await dismiss()
	for sec in ["Country","Military","Society","Finance","Diplomacy","Estates","Technology"]:
		app._open_nation_management(sec)
		await snap(sec)
		if sec=="Estates":
			var dropdown=app._nation_dialog.find_child("EstateInteractions",true,false)
			check(dropdown!=null and not dropdown.flat and dropdown.get_popup().item_count>0,"Estate interactions menu")
			var column=app._nation_dialog.find_child("EstateStats",true,false)
			check(column.get_node("Loyalty/LoyaltyValue").get_theme_font_size("font_size")>=15,"Readable estate values")
		if sec=="Military":
			root.size=Vector2i(1050,740)
			root.content_scale_size=root.size
			await settle()
			await snap("compact")
			var d=app._nation_dialog
			# Embedded window positions use canvas units. Test the title and
			# content in actual screen pixels, including the stretch transform.
			var logical := Rect2(Vector2(d.position)-Vector2(0,26),Vector2(d.size)+Vector2(0,26))
			var pixels := root.get_stretch_transform()*logical
			var screen := Rect2(Vector2.ZERO,Vector2(root.size))
			print("Compact dialog ",pixels," screen ",screen)
			check(root.size==Vector2i(1050,740) and screen.encloses(pixels),"Dialog fits on shrink")
			check(absf(pixels.get_center().x-screen.get_center().x)<=2.0 and absf(pixels.get_center().y-screen.get_center().y)<=16.0,"Dialog stays centred on shrink")
			var details
			for b in d.find_children("*","Button",true,false):
				if b.text.begins_with("Inspect Shogunal"):details=b
			if details:
				details.pressed.emit()
				await settle()
				check(not is_instance_valid(app._nation_dialog) and not app.selected_army.is_empty(),"Inspect army opens map")
			else:check(false,"army button missing")
			root.content_scale_size=Vector2i(1420,830)
			root.size=root.content_scale_size
			await settle()
	await dismiss()
	app._change_theme()
	app._open_developer()
	await snap("light")
	await dismiss()
	print("Campaign controls · ",checks," FAILURES ",failures)
	app.queue_free()
	await settle()
	quit(1 if failures>0 else 0)
