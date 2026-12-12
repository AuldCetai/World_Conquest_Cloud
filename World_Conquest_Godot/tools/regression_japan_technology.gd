extends SceneTree
## Run with --script res://tools/regression_japan_technology.gd -- --smoke [--qa-output=<folder>].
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
	app._open_nation_management();await settle()
	app._nation_panel.current_tab=app._nation_panel.SECTIONS.find("Technology")
	await settle()
	var b=app._nation_panel.bodies.Technology.get_child(0)
	check(b.cards.size()==40 and b.entries.size()==120,"All CSV entries")
	check(b.picker.item_count>=34,"Japan roster")
	if b.cards.is_empty():quit(1);return
	print("Dialog size ",app._nation_dialog.size," content ",b.size," viewport ",app._nation_dialog.get_visible_rect())
	for id in b.cards:check(b.cards[id].tooltip_text.contains(b.entries[id].name_en) and b.cards[id].tooltip_text.contains(b.entries[id].description_en),"English "+id)
	check(b.points.tooltip_text.contains("Nobility") and b.points.tooltip_text.contains("Academy"),"breakdown")
	await snap("01-tech")
	b.cards.JP_MIL_08.pressed.emit()
	check(b.action.disabled and b.cards.JP_MIL_06.has_node("Selected") and b.cards.JP_MIL_07.has_node("Selected"),"capstone gates")
	await snap("02-capstone")
	var j:int=0
	for i in b.picker.item_count:
		if b.picker.get_item_metadata(i)=="JHOS": j=i
	b.picker.select(j);b.picker.item_selected.emit(j);await settle()
	check(b.country=="JHOS" and b.action.disabled,"other country read-only")
	for i in b.picker.item_count:
		if b.picker.get_item_metadata(i)=="JASH":b.picker.select(i);b.picker.item_selected.emit(i);break
	await settle()
	for id in ["JP_AGR_01","JP_ECO_01","JP_IND_01","JP_ADM_01","JP_MIL_01"]:
		b.cards[id].pressed.emit()
		check(b.art.texture!=null and not b.action.disabled,"Choose "+id)
	b.sponsor_buttons.clan.button_pressed=true
	b.sponsor_buttons.clan.pressed.emit()
	b.action.pressed.emit();await settle()
	check(b.info.active=="JP_MIL_01" and b.info.sponsor=="clan" and b.action.disabled,"Start research")
	await snap("03-start")
	for i in 12:
		if app.state.events.size()>0:
			if is_instance_valid(app.event_dialog):app._event_answer(0)
			else:app._render_state(Native.invoke("event",{"option":0}))
			await settle()
		elif app.state.date.day==31 or app.state.date.month>1:break
		else:await app.advance(31-int(app.state.date.day));await settle()
		print("date ",app.state.date," upcoming ",app.state.events.size()," native ",Native.invoke("japan_research").progress," panel ",b.info.progress)
	check(app.state.date.day==31 and b.info.progress.get("JP_MIL_01",0)>0 and b.bar.value>0,"Research shown on the final day")
	var prior: float=b.info.progress.get("JP_MIL_01",0)
	await app.advance(1);await settle()
	check(app.state.date.month==2 and b.info.progress.get("JP_MIL_01",0)==prior,"No duplicate credit at month start")
	await snap("04-month")
	b.cards.JP_ECO_01.pressed.emit()
	check(b.action.text=="Switch Research","Switch project")
	b.sponsor_buttons.court.button_pressed=true
	b.sponsor_buttons.court.pressed.emit();b.action.pressed.emit();await settle()
	check(b.info.active=="JP_ECO_01" and b.info.sponsor=="court" and b.info.progress.get("JP_MIL_01",0)>0,"Switch preserves prior progress")
	b.possibilities.select(1);b.possibilities.item_selected.emit(1);await settle()
	check(b.innovations.get_child_count()==80,"All innovations")
	b.innovations.get_child(0).pressed.emit();await settle()
	check(b.action.disabled and b.entries[b.selected].type=="innovation","Innovations automatic")
	await snap("05-innovations")
	app._nation_panel.show_section("Finance");await settle()
	print("Finance size ",app._nation_dialog.size)
	app._nation_panel.show_section("Technology");await settle()
	check(b.info.active=="JP_ECO_01","reopen")
	root.content_scale_size=Vector2i(1280,720)
	root.size=root.content_scale_size
	await snap("06-small")
	print("Dialog size ",app._nation_dialog.size," content ",b.size," viewport ",app._nation_dialog.get_visible_rect())
	print("Checks ", checks," errors ",errors)
	quit(0 if not errors else 1)
