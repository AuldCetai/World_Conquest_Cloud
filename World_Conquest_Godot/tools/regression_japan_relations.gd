extends SceneTree
## Run with --script res://tools/regression_japan_relations.gd -- --smoke [--qa-output=<folder>].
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
	root.content_scale_size=Vector2i(1400,900)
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
	check(app.state.military.men==2400 and app.state.military.army_capacity==2600, "Opening guard")
	check(app.treasury_label.tooltip_text.contains("Shogunal tariff"),"Treasury details")
	var merchant: Button = app.agent_buttons.merchant
	check(merchant.tooltip_text.contains("Trade Routes"), "Merchant shortcut hint")
	merchant.pressed.emit()
	await settle()
	check(is_instance_valid(app._trade_routes_menu) and app._direct_trade,"Merchant opens routes")
	if is_instance_valid(app._trade_routes_menu):
		print("Merchant source ",app._selected_market)
		await snap("Trade")
		app._dismiss_economy_page()
		await settle()
		check(not is_instance_valid(app._nation_dialog), "Shortcut closes to map")
	var right:=InputEventMouseButton.new()
	right.button_index=MOUSE_BUTTON_RIGHT
	right.pressed=true
	merchant.gui_input.emit(right)
	await settle()
	var opened:=false
	for child in app.get_children():
		if child is AcceptDialog and child.title=="Merchant assignments":
			opened=true
			child.queue_free()
	check(opened,"Right click retains assignments")
	await settle()
	app._open_finance()
	await settle()
	check(app._finance_menu._tariff.text.contains("33 contributing clans") and app._finance_menu._tariff.visible, "Tariff posted on ledger")
	print("Kyoto ",app._finance_menu._tariff.text)
	await snap("Treasury")
	if not app._finance_menu._picker.disabled:
		app._open_trade_routes(str(app._finance_menu._picker.get_item_metadata(0)))
		await settle()
		app._dismiss_economy_page()
		await settle()
		check(is_instance_valid(app._finance_menu) and app._finance_menu.is_visible_in_tree(),"Finance route editor returns to finance")
	app._diplomacy("JHOS")
	await settle()
	var view = app._nation_panel.bodies.Diplomacy.get_node("ClanDiplomacy")
	check(is_instance_valid(view),"New panel")
	if not is_instance_valid(view):quit(1);return
	var before:=Native.invoke("diplomacy",{"country":"JHOS"})
	check(view.picker.item_count==34 and before.has("their_opinion"),"Active clan roster")
	check(view._last.their_opinion==before.their_opinion and view._last.our_opinion==before.our_opinion,"Directional opinion")
	check(view.find_child("TheirOpinion",true,false)!=null,"Score breakdown")
	await snap("Relations")
	var improve:Button=view.find_child("improve_relations",true,false)
	if not is_instance_valid(improve):quit(1);return
	check(not improve.disabled,"Diplomatic gift available")
	improve.pressed.emit()
	await settle()
	check(view._last.their_opinion.score>before.their_opinion.score,"Opinion responds to gift")
	check(view._feedback.visible and not view._feedback.text.is_empty(),"Result visible")
	await snap("Envoy")
	var pact:Button=view.find_child("non_aggression",true,false)
	check(is_instance_valid(pact) and pact.get_node("Caption/Outcome").text.contains("%"),"Acceptance probability")
	pact.pressed.emit()
	await settle()
	check(view.find_child("non_aggression",true,false).disabled,"Refusal cooldown or active agreement")
	app._close_diplomacy()
	await settle()
	print("Japan relations ",checks," checks, ",errors," errors")
	quit(1 if errors else 0)
