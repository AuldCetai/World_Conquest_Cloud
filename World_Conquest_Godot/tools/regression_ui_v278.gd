extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool,label: String) -> void:
	checks+=1;print("PASS " if ok else "FAIL ",label)
	if not ok:failures+=1
func _initialize() -> void:run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 20:await process_frame
	app._show_setup("japan_1400")
	for i in 12:await process_frame
	check(app.recommended_continents.tab_count==6 and app.recommended_continents.get_tab_title(0)=="Asia","Six continent selectors; Asia default")
	check(app.recommended_flags.get_child_count()>0,"Existing recommendations retained")
	app.recommended_continents.current_tab=1
	for i in 2:await process_frame
	check(app.recommended_empty.visible and not app.recommended_flags.get_child(0).visible,"Other continents display pending recommendations")
	app.recommended_continents.current_tab=0
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v278_setup_gui.png")
	var tip=preload("res://ui/bounded_tooltip.gd").new()
	var tip_label:=Label.new();tip_label.text="A short bounded tooltip";tip.add_child(tip_label);root.add_child(tip);tip.anchor_bottom=1;tip._fit()
	check(tip.custom_minimum_size.y<=root.size.y*.65,"Bounded tooltip uses container sizing")
	tip.queue_free()
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"XURI"),"Three Guards campaign starts")
	if failures:quit(1);return
	if is_instance_valid(app.setup_window):app.setup_window.hide()
	app._pause_clock();app._resume_after_event=false
	for i in 25:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock()
	var hidden:=0
	for id: String in app.state.visibility:
		if int(app.state.visibility[id])==0:hidden+=1
	check(hidden>1000,"TI hides distant locations in live campaign")
	check(Native.invoke("take_loan").get("ok",false),"Disposable loan funds three paid assignment checks")
	app._render_state(Native.invoke("snapshot"))
	var home: String=app.state.countries.XURI.capital
	app._select_province(home)
	for role: String in ["adventurer","merchant","priest"]:
		app._open_agents(role)
		for i in 4:await process_frame
		var panel: Control=app.find_child("AgentAssignments",true,false)
		check(panel!=null and panel.dialog.visible,"Agent menu is visible: "+role)
		if panel==null:continue
		check(panel.find_child("ProvinceTarget",true,false)!=null and panel.find_child("NationTarget",true,false)!=null,"Targets selectable: "+role)
		var expected:=0
		var rules: Dictionary=Native.read_json("res://data/content/country_governance.json").actors.tasks
		for kind: String in rules:
			if rules[kind].role!=role or rules[kind].get("internal",false):continue
			expected+=1
			check(panel.find_child("Task_"+kind,true,false)!=null,"Advertised task has action: "+kind)
		if role=="merchant":check(panel.find_child("ManageTradeRoutes",true,false)!=null,"Merchant retains route management")
		if role=="adventurer":check(panel.find_child("Task_fabricate_claim",true,false)!=null,"Fabrication opens advisor selection")
		if role=="priest":
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("res://reports/v278_agents_gui.png")
		var menu: AcceptDialog=panel.dialog
		var action: String={"adventurer":"explore","merchant":"local_supply","priest":"infrastructure"}[role]
		var action_button: Button=panel.find_child("Task_"+action,true,false)
		check(action_button!=null and not action_button.disabled,"Legal assignment enabled: "+role)
		if action_button!=null and not action_button.disabled:
			action_button.pressed.emit()
			for i in 6:await process_frame
			var assignments: Dictionary=Native.invoke("actors").get("tasks",{})
			var assignment: String=""
			for id: String in assignments:
				if assignments[id].type==action:assignment=id
			check(not assignment.is_empty(),"Button assigns a real actor: "+role)
			if not assignment.is_empty():check(Native.invoke("agent_task",{"action":"cancel","task":assignment}).get("ok",false),"Assigned actor can be recalled: "+role)
			app._render_state(Native.invoke("snapshot"))
		if is_instance_valid(menu):menu.queue_free()
		for i in 3:await process_frame
	app._open_nation_management("Diplomacy","JMNG")
	for i in 8:await process_frame
	var diplomacy=app._nation_dialog.find_child("ClanDiplomacy",true,false)
	check(diplomacy!=null,"Diplomacy renders")
	if diplomacy!=null:
		check(diplomacy._home.text=="Nations","Diplomacy uses Nations")
		var spy:=false;var all_left:=true
		for b: Button in diplomacy.find_children("*","Button",true,false):
			if b.text.contains("spy network") and b.text.contains("/ 100"):spy=true
			if b.get_parent() in diplomacy._sections and b.alignment!=HORIZONTAL_ALIGNMENT_LEFT:all_left=false
		check(spy,"Network value attached to spy action")
		check(all_left,"Diplomatic action captions align left")
		diplomacy._switch(2)
		for i in 3:await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v278_diplomacy_gui.png")
	var args:=Native.rules();args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json");args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json";args.save_json=Native.invoke_raw("save")
	check(Native.invoke("load",args).get("ok",false),"TI and reform state save/load")
	check(app.start_campaign(entry,"JASH"),"Japanese court member campaign starts")
	app._pause_clock();app._resume_after_event=false
	check(app._imperial_button.visible,"Selected Japanese clan reform exposes governing entity")
	check(Native.invoke("reform",{"tier":1,"reform":"free_charters"}).get("ok",false),"Switch away from clan reform")
	app._render_state(Native.invoke("snapshot"))
	check(not app._imperial_button.visible,"Governing entity button updates after reform change")
	print("v278 actual GUI: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
