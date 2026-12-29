extends "res://tools/regression_frontier.gd"
var app
func snap(label: String):
	await settle()
	if output.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	var pic=root.get_texture().get_image()
	check(pic.save_png(output.path_join(label+".png")) == OK, "Save " + label)

func drain():
	for i in 30:
		if app.state.events.is_empty(): return
		var e=app.state.events[0]
		var opt=1 if e.get("type","")=="jp_choice" and e.get("options",[]).size()>1 and e.options[1].get("enabled",true) else 0
		var res=Native.invoke("event",{"option":opt,"prime_map":true})
		if not res.get("ok",false):printerr("Event failure ",res.get("message"));quit(1);return
		app._render_state(res)
	printerr("Event limit");quit(1)
const Keys=preload("res://ui/keybindings.gd")
func hit(win, code:int, repeated=false):
	var e=Keys.event_for(code)
	e.keycode=e.physical_keycode
	e.pressed=true
	e.echo=repeated
	win.push_input(e,true)
	e=e.duplicate()
	e.pressed=false
	e.echo=false
	win.push_input(e,true)
func right_click(widget):
	var p=widget.get_global_rect().get_center()
	var hover=InputEventMouseMotion.new()
	hover.position=p
	hover.global_position=p
	root.push_input(hover,true)
	await settle()
	for pressed in [true,false]:
		var click=InputEventMouseButton.new()
		click.button_index=MOUSE_BUTTON_RIGHT
		click.position=p
		click.global_position=p
		click.pressed=pressed
		root.push_input(click,true)
		await settle()
func run() -> void:
	root.gui_embed_subwindows=true
	root.set_disable_input(false)
	app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._preferences.apply(app, {"language":"en","dark_theme":true,"muted":true},false)
	Engine.max_fps=60
	root.mode=Window.MODE_WINDOWED
	root.content_scale_size=Vector2i(1420,830)
	root.size=root.content_scale_size
	await settle()
	var entry:Dictionary
	for item:Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	if not app.start_campaign(entry,"JASH"):
		printerr("start failed");quit(1);return
	app._pause_clock()
	app._clear_selection()
	await settle()
	print("Native events ",app.state.events.size())
	var first=app.state.events.duplicate(true)
	var sample={"type":"jp_choice","title":"A gathering storm","heading":"World Event","category":"historical","description":"The realm faces uncertain times. Decide which objective your household will pursue as the balance of power changes.","options":[{"label":"Strengthen the realm","enabled":true,"effects":[{"text_en":"Gain 5 prestige","tone":"positive"}]},{"label":"Prepare the levies","enabled":true,"effects":[{"text_en":"Gain 200 manpower","tone":"positive"}]}]}
	app.state.events=[]
	app._set_clock_level(5)
	app._run_clock()
	app.state.events=[sample]
	app._show_next_event()
	await snap("event_start")
	var dlg=app.event_dialog
	print("Dialog ",dlg," exclusive ",dlg.exclusive," resume ",app._resume_after_event)
	check(dlg!=null and not app._clock_running() and app._resume_after_event, "Clock held on event")
	check(dlg.find_child("EventClock",true,false)==null and dlg.find_child("Postpone",true,false)==null,"Keep v285 layout")
	check(dlg.find_child("AfterEventStatus",true,false)!=null,"Timing hint")
	dlg.find_child("Choice0",true,false).grab_focus()
	hit(dlg,KEY_1)
	await settle()
	check(app._clock_level==1 and not app._clock_running(),"Speed adjustment")
	hit(dlg,KEY_SPACE)
	hit(dlg,KEY_SPACE,true)
	await settle()
	check(not app._resume_after_event and app.event_dialog==dlg and app.state.events.size()==1,"Space and echo do not accept")
	check(Keys.assign("pause", Keys.event_for(KEY_P),"user://test_binding_ux.cfg",true).is_empty(),"Rebind pause")
	hit(dlg,KEY_P)
	check(app._resume_after_event and not app._clock_running(),"Remapped pause")
	check(Keys.assign("fit",Keys.event_for(KEY_3),"user://test_binding_ux.cfg",true).is_empty(),"Reserve a speed key")
	hit(dlg,KEY_3)
	check(app._clock_level==1,"Reserved number ignored")
	hit(dlg,KEY_KP_3)
	check(app._clock_level==3,"Keypad")
	await snap("event_remap")
	Keys.install()
	dlg.canceled.emit()
	await settle()
	check(app.event_dialog==null and app._pending_button.visible and not app._resume_after_event,"Postpone")
	app._pending_button.hide()
	app.state.events=first
	app._resume_after_event=true
	for i in 12:
		if app.state.events.is_empty():break
		app._show_next_event()
		await settle()
		var win=app.event_dialog
		if i==0:await snap("native_start")
		if not check(win!=null and win.visible,"Open real event"):break
		hit(win,KEY_1)
		var choice=win.find_child("Understood",true,false)
		if choice==null:
			for b in win.find_children("Choice*","Button",true,false):
				if not b.disabled:
					choice=b
					break
		print("Real event ",app.state.events[0].get("type")," choice ",choice)
		if not check(choice!=null and app._clock_level==1 and not app._clock_running(),"Decision stays paused at pending speed"):break
		choice.pressed.emit()
		await settle()
	print("Resumed ",app._clock_running()," level ",app._clock_level," timer ",app.timer.wait_time)
	check(app.state.events.is_empty() and app._clock_running() and app._clock_level==1 and is_equal_approx(app.timer.wait_time,app.DAY_INTERVALS[0]),"Real events resume at speed 1")
	app._pause_clock()
	drain()
	var visible={}
	for a in app.state.armies: visible[str(a.id)]=true
	app._toggle_fog()
	await settle()
	var spy=""
	for a in app.state.armies:
		if a.owner!=app.state.player_tag and not visible.has(str(a.id)):
			spy=str(a.id)
			break
	check(not spy.is_empty(),"Revealed distant army")
	if not spy.is_empty():
		app._select_army(spy,false)
		await snap("foreign")
		check(app._army_sidebar.visible and app.selected_army==spy,"Foreign selection")
		app._toggle_fog()
		await snap("hidden")
		check(app.selected_army.is_empty() and not app._army_sidebar.visible and app._army_inspector.rows.is_empty() and app._army_inspector.image.texture==null,"Foreign lost contact cleared")
	var cap=app.map_catalog.countries.JASH.capital
	app._select_province(cap)
	app._select_local_armies()
	await snap("own")
	var lead=app.selected_army
	check(not lead.is_empty() and app._army_sidebar.visible and app._army_inspector.visible and app._army_inspector.rows.has(lead),"Own selection recovered")
	app._show_building_site(cap)
	await settle()
	var insp=app._province_inspector
	var farm=app._building_grid.find_child("Build_Farm",true,false)
	var count=int(insp._last_view.province.buildings.Farm)
	print("Before removal ",count," disabled ",farm.disabled," position ",farm.get_global_rect()," root ",root.get_visible_rect())
	await right_click(farm)
	print("After right-click ",insp._last_view.province.buildings.Farm," notice ",app.notice.text)
	check(int(insp._last_view.province.buildings.Farm)==count-1,"Disabled but owned building removable")
	app._select_army(lead,false)
	var candidates=[]
	for id in app.state.territory_owner:
		if id!=cap and app.state.territory_owner[id]==app.state.player_tag:candidates.append(id)
	print("Move candidates ",candidates.slice(0,12))
	candidates.push_front("JPN-000633")
	var verified_arrival := false
	for id in candidates.slice(0,6):
		app._map_context(id)
		await settle()
		var unit=app._player_army(lead)
		print("Move ",cap," -> ",id," ",unit.status," ",unit.get("travel",{}))
		if unit.status!="moving":continue
		await snap("moving")
		check(app.selected_province==cap and app.world_map.selected_province==cap,"While moving, source stays selected")
		app._map_context(cap)
		await settle()
		check(app._player_army(lead).status!="moving","Right click current site stops movement")
		app._map_context(id)
		await settle()
		var eta=int(app._player_army(lead).get("travel",{}).get("days_remaining",0))
		if eta>0 and eta<=18:
			for i in 4:
				await app.advance(maxi(1,eta))
				drain()
				if app._player_army(lead).get("status")!="moving":break
				eta=int(app._player_army(lead).get("travel",{}).get("days_remaining",1))
			await settle()
			await snap("arrived")
			print("After advance ",app._player_army(lead).get("province")," selected ",app.selected_province)
			verified_arrival = app._player_army(lead).province==id
			check(app.selected_province==id, "Selection follows the army")
			check(app.world_map.selected_province==id, "Actual location highlighted")
			hit(root,KEY_F6)
			await snap("arrival_recruit")
			print("Recruitment province ",app.selected_province," expected ",id)
			check(app.selected_province==id and app.sidebar.visible and insp._tabs.get_current_tab_control()==insp.page_body("Recruitment").get_parent(),"F6 uses actual army location")
			app._select_army(lead,false)
			await settle()
			hit(root,KEY_F5)
			await snap("arrival_build")
			check(app.selected_province==id and app.sidebar.visible and insp.buildings_selected(),"F5 uses actual army location")
		break
	check(verified_arrival,"Completed a player march")
	print("checks ",checks," fails ",failures)
	app.queue_free()
	await settle()
	quit(1 if failures>0 else 0)
