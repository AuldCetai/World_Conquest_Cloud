extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var out=""
var app: Control
var failures:=0
func _initialize():
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):out=arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():quit(2);return
	verify.call_deferred()
func check(ok:bool,msg:String):
	if not ok:
		printerr("FAIL "+msg)
		failures+=1
func settle():
	for i in 6:await process_frame
func snap(name:String):
	await settle()
	if out.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out+"/"+name+".png")
func verify():
	root.content_scale_size=Vector2i(1540,990)
	root.size=root.content_scale_size
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	if not app.has_method("_show_setup"):quit(1);return
	app._show_setup();await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id=="japan_1400":app.scenario_menu.select(i);app._setup_map_selected(i)
	app._choose_setup_tag("JASH");await app._start_from_setup();await settle()
	for i in 5:
		if app.state.events.is_empty():break
		app._event_answer(0);await settle()
	app._pause_clock()
	app._province_inspector._tabs.current_tab=1
	await settle()
	var grid=app.find_child("BuildingIcons",true,false)
	var images={}
	var total=0
	for b in grid.get_children():
		if b.visible:
			total+=1
			check(b.icon!=null and b.text!="",b.name)
			if b.icon:images[b.icon.get_instance_id()]=true
	print(total," tiles ",images.size()," unique icons. Grid ",grid.size," at ",grid.global_position, " selected ",app.selected_province)
	check(images.size()==35,"unique images")
	var filters=app.find_child("BuildingFilters",true,false)
	check(filters.visible,"Filters shown in Japan")
	for b in grid.get_children():
		if not b.visible: continue
		var view=app._province_inspector.building_preview(b.building)
		check(view.has("can_build") and not str(view.get("group","")).is_empty(),"Preview "+b.building)
		check(b.units.size()==20,"Roster "+b.building)
		check(b.get_combined_minimum_size().x<=98,"Fits "+b.building)
		var tip=b._make_custom_tooltip(b.building)
		check(tip.get_child_count()>=4,"Info "+b.building)
		if b.building=="Gunsmith":
			check(tip.get_children().any(func(n):return "Teppō Ashigaru" in n.text),"Local unit training")
		tip.free()
	var sizes={"all":35,"economy":12,"trade":5,"military":10,"research":4,"admin":4}
	for group in sizes:
		var tab=filters.get_node(group)
		tab.button_pressed=true
		tab.pressed.emit()
		await settle()
		var visible=grid.get_children().filter(func(b):return b.visible)
		check(visible.size()==sizes[group],"Filter "+group)
		check(grid.size.x<=400,"Grid fits "+group)
		for b in visible:
			check(group=="all" or b.category==group,"Grouping "+group)
		if group in ["economy","military","research"]:await snap(group)
	var tip:=PanelContainer.new()
	app.add_child(tip)
	tip.position=Vector2(350,265)
	tip.add_child(grid.get_node("Build_Academy")._make_custom_tooltip("Academy"))
	await snap("Academy")
	tip.queue_free()
	print("Building UI errors ",failures)
	quit(0 if failures==0 else 1)
