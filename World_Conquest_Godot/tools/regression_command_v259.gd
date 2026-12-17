extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
class StarCanvas extends Control:
	var count:=0
	var marker=preload("res://map/army_map_markers.gd").new()
	func _draw() -> void:
		draw_rect(Rect2(0,0,200,100),Color("#1c2933"))
		draw_rect(Rect2(40,40,120,28),Color("#aaaaaa"))
		marker._draw_general_stars(self,Rect2(40,40,120,28),count,1.0)
func _initialize() -> void:
	create_timer(160).timeout.connect(func():printerr("GUI watchdog expired");quit(1))
	run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",message)
func settle() -> void:
	for i in 18:await process_frame
func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/command_v259/"+name+".png")
func run() -> void:
	DirAccess.make_dir_recursive_absolute("res://reports/command_v259")
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	var entry: Dictionary={"id":"japan_1400","map":"res://data/scenarios/japan_1400/map.json","polygons":"res://data/scenarios/japan_1400/polygons.json","ready":true}
	var payload: Dictionary=app.rule_data.duplicate();payload.map_json=FileAccess.get_file_as_string(entry.map);payload.country="JASH";payload.seed=259
	payload.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
	var response:=Native.invoke("start",payload);check(response.get("ok",false),"Start maintained Japan")
	if not response.get("ok",false):printerr(response);quit(1);return
	check(app._open_map(entry,response),"Open actual map UI");app._pause_clock();await settle()
	for popup: Window in app.get_viewport().get_embedded_subwindows():popup.hide()
	check(app._imperial_button.is_visible_in_tree() and app._imperial_button.get_parent().name=="BottomBar","Imperial Court is on the bottom bar")
	app._imperial_button.pressed.emit();await settle()
	check(is_instance_valid(app._imperial_dialog) and app._imperial_dialog.visible,"Bottom button opens actual Imperial Court")
	var court: AcceptDialog=app._imperial_dialog
	check(court.size.x<=root.size.x and court.size.y<=root.size.y,"Court fits viewport")
	check(court.get_theme_color("font_color","TooltipLabel")==Color.WHITE,"Court tooltip text is white")
	app._imperial_button.pressed.emit();await settle();check(app._imperial_dialog==court,"Repeated opening reuses one Court window")
	await capture("imperial_court");court.hide()
	app._open_nation_management("Country");await settle()
	check(app._nation_panel.find_child("ImperialCourt",true,false)==null,"Duplicate Country court page removed")
	app._nation_panel.show_section("Estates");await settle()
	var captions: Array=[]
	for label in app._nation_panel.find_children("*","Label",true,false):captions.append(label.text)
	for caption: String in ["Ichimon","Buke","Machishu","Jisha","Hyakusho"]:check(caption in captions,"Japanese estate name: "+caption)
	await capture("estates");app._nation_dialog.hide()
	var aid: String=""
	for army: Dictionary in app.state.armies:
		if army.owner=="JASH":aid=str(army.id);break
	check(not aid.is_empty(),"Own army available for commander UI")
	await app._act("hire_general");var leader: String=""
	for key: String in Native.invoke("society").get("nation",{}).get("leaders",{}):
		leader=key
	await app._act("assign_general",{"army":aid,"leader":leader})
	var selected: Dictionary=app._player_army(aid)
	check(selected.has("general_stars") and int(selected.general_stars) in range(4),"Authoritative snapshot carries bounded command stars")
	# Isolated rendering comparison on the live retained overlay; no simulation edits.
	app._select_army(aid);await settle();await capture("army_stars")
	if DisplayServer.get_name()!="headless":
		var canvas:=StarCanvas.new();canvas.position=Vector2(350,150);canvas.size=Vector2(200,100);app.add_child(canvas)
		var prior:=-1
		for count in 4:
			canvas.count=count;canvas.queue_redraw();await settle();await RenderingServer.frame_post_draw
			var image:=root.get_texture().get_image().get_region(Rect2i(350,150,200,100));var gold:=0
			for y in range(10,40):
				for x in range(200):
					var pixel:=image.get_pixel(x,y)
					if pixel.r>.7 and pixel.g>.55 and pixel.b<.5:gold+=1
			check(gold>prior and (gold==0 if count==0 else gold>0),"Rendered golden star count %d above badge" % count);prior=gold
			image.save_png("res://reports/command_v259/stars_%d.png" % count)
		canvas.queue_free()
	app._open_generals();await settle()
	var hints:=false
	for popup: Window in app.get_viewport().get_embedded_subwindows():
		for button in popup.find_children("*","Button",true,false):hints=hints or "45 days" in button.tooltip_text
	check(hints,"General picker explains dismissal cooldown")
	await app._act("hire_general");app._open_generals();await settle()
	var free_name:=""
	for leader_record: Dictionary in Native.invoke("society").get("nation",{}).get("leaders",{}).values():
		if str(leader_record.get("assigned_army","")).is_empty() and int(leader_record.get("unavailable_days",0))==0:free_name=str(leader_record.name)
	var candidate: Button=null
	for button in app.get_node("GeneralPicker").find_children("*","Button",true,false):
		if button.text=="Assign "+free_name:candidate=button
	check(candidate!=null and not candidate.disabled,"Picker offers an unassigned commander")
	if candidate!=null:
		candidate.pressed.emit();await settle()
		var dismissed:=false
		for button in app.get_node("GeneralPicker").find_children("*","Button",true,false):dismissed=dismissed or (button.disabled and "45 more days" in button.tooltip_text)
		check(dismissed,"Actual Assign button refreshes the 45-day disabled state")
	app._show_title();await settle()
	check(not is_instance_valid(app._imperial_dialog) and not app._imperial_button.visible,"Returning to title clears Court and bottom action")
	print("PASS %d checks; %d failures" % [checks,failures]);quit(1 if failures else 0)
