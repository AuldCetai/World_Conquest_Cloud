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
	var native=preload("res://ui/native_campaign.gd")
	var entry: Dictionary = app.scenarios.filter(func(e):return e.id=="japan_1400")[0]
	if not app.start_campaign(entry,"JASH"): quit(1);return
	for i in 12:
		if app.state.events.is_empty():break
		app._render_state(native.invoke("event",{"option":0}))
	await settle()
	app._quick_bar.get_node("clan").pressed.emit()
	await settle()
	var control = app.find_child("ClanRegister",true,false)
	if not is_instance_valid(control) or not control.is_visible_in_tree():
		printerr("Clan tab not visible");quit(1);return
	await snap("succession")
	check(control.data.clan.regent=="yoshimitsu","Historical regency")
	print("Window ",app._nation_dialog.size," content ",control.size)
	check(app._nation_dialog.size.x>control.size.x and app._nation_dialog.size.y>650,"Fit on first open")
	control._execute("adopt")
	check(control.find_child("ConfirmOrder",true,false)!=null and not control.data.clan.has("designated"),"Irreversible action requests confirmation")
	control._select(0)
	control.find_child("CouncilLink",true,false).pressed.emit()
	await snap("council")
	var modifiers=app.find_child("CouncilEffects",true,false)
	check(modifiers!=null and modifiers.is_visible_in_tree() and modifiers.content.get_child_count()>=6,"Live council contributions")
	app._nation_panel.bodies.Country.get_child(0).household_tabs.current_tab=2
	await settle()
	control.find_child("Education",true,false).pressed.emit()
	await snap("education")
	control.find_child("diplomatic",true,false).pressed.emit()
	await settle()
	check(control.data.clan.get("student")=="yoshimochi","Start course")
	control.find_child("Marriages",true,false).pressed.emit()
	await snap("marriages")
	var choice: Button = control.find_child("marry",true,false)
	check(not choice.disabled,"Valid wedding")
	choice.pressed.emit()
	await settle()
	var person: Dictionary = control.data.people[control.data.household.heir]
	check(person.has("spouse_name"),"Marriage applied")
	control.find_child("Legacy",true,false).pressed.emit()
	await snap("legacy")
	control.find_child("festival",true,false).pressed.emit()
	await settle()
	check(control.data.clan.legitimacy==85,"Festival and marriage legitimacy")
	control.find_child("Chronicle",true,false).pressed.emit()
	await snap("chronicle")
	control.find_child("OpenTree",true,false).pressed.emit()
	await snap("family")
	var graph = app.find_child("FamilyGraph",true,false)
	check(is_instance_valid(graph) and graph.is_visible_in_tree(),"Graph")
	if is_instance_valid(graph):
		graph.get_window().hide()
		graph.get_window().queue_free()
	await settle()
	root.content_scale_size=Vector2i(1280,720)
	root.size=root.content_scale_size
	await settle()
	control._select(0)
	app.PopupLayout.fit(app._nation_dialog)
	await snap("small")
	check(app._nation_dialog.size.x<root.size.x and app._nation_dialog.size.y<root.size.y,"Fits 720p")
	control._court()
	await snap("court")
	print("House register checks ",checks," errors ",errors)
	quit(1 if errors else 0)
